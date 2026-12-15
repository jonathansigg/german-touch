"""Puts new speech into single dialogue clips (gameplay lines) and writes one patch per clip.

    python -I tools/replace_clips.py <clips.tsv> <takes folder> --game "<game folder>" [--dist dist] [--preview folder]

clips.tsv: <take id> <tab> <archive, e.g. pack/story000/story000.rpf> <tab> <bank offset> <tab> <clip id, hex>
           [<tab> <subtitle code> <tab> <speaker> <tab> <text> <tab> <direction> [<tab> <keep from, s>]]
Where a clip goes on after the speech (breath, effort), `keep from` keeps its own sound from there on.
With a subtitle code, the texts of the written clips go to <scene folder>-text.ftt.
The take of a line is <takes folder>/<take id>.wav (or .mp3, .flac, .ogg, .m4a).

A gameplay line is one Opus stream of its bank, in 2048-byte pages (docs/FORMATS.md). The new speech keeps the size, the
length and the packet count of the clip; its packets are spread evenly over the pages and the seek table follows. The
peak and loudness tables of the clip are computed again: the game mutes a voice where its peaks say silence, so with the
English tables the new line is cut in the English pauses. A take must fit in the length of the original clip; it starts
where the English speech starts and is matched to its level. Lips follow the English line.
"""
import argparse, os, struct, sys, zlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import opus_ct as O
from assemble_lines import SR, find, frame_rms, load, trim
from awc import parse
from awc_extract import opus_packets

PAGE = 2048


def find_clip(f, bank, clip):
    """(chunks {type: (offset from the bank, size)}, sample count) of a clip."""
    f.seek(bank)
    head = f.read(1 << 20)
    for sid, tags in parse(head, 0)['streams']:
        t = {x[0]: (x[2], x[1]) for x in tags}
        if sid == clip & 0x1FFFFFFF and 0x55 in t and 0x76 in t:
            f.seek(bank + t[0x76][0])
            fmt = f.read(32)
            samples, rate = struct.unpack_from('<I', fmt)[0], struct.unpack_from('<H', fmt, 8)[0]
            if fmt[28] != 0x0B or fmt[29] != 1 or rate != SR:
                raise SystemExit(f'{clip:08x}: not a 48 kHz mono Opus clip')
            return t, samples
    raise SystemExit(f'{clip:08x}: no such clip in the bank at {bank:#x}')


def speech(x, rel_db=-32):
    """(first, last) sample of the speech."""
    e = frame_rms(x)
    on = np.nonzero(e > max(e.max() * 10 ** (rel_db / 20), 1e-4))[0]
    return (int(on[0] * SR / 100), int((on[-1] + 1) * SR / 100)) if len(on) else (0, len(x))


def loudness(x):
    e = frame_rms(x)
    act = e[e > e.max() * 10 ** (-25 / 20)]
    return float(np.sqrt((act ** 2).mean())) if len(act) else 0.0


def fit(take, path, original, samples, max_speed):
    """The take at its place in a clip of `samples` samples."""
    a, _ = speech(original)
    room = samples - a
    note = ''
    if len(take) > room:
        speed = len(take) / room * 1.01
        if speed > max_speed:
            return None, f'{len(take) / SR:.2f} s for {room / SR:.2f} s of room (x{speed:.2f})'
        take, note = trim(load(path, speed))[:room], f'sped up x{speed:.2f}'
    y = np.zeros(samples)
    g = loudness(original[:samples]) / max(loudness(take), 1e-9)
    take = take * min(g, 0.95 / np.abs(take).max())
    k = min(int(0.005 * SR), len(take) // 2)
    take[:k] *= np.linspace(0, 1, k)
    take[-k:] *= np.linspace(1, 0, k)
    y[a:a + len(take)] = take
    return y, note


def encode(data, y):
    """(data chunk with y coded into the pages of `data`, packets per page)."""
    pages = len(data) // PAGE
    n = len(opus_packets(data, 0, len(data)))
    per = int(np.ceil(n / pages))
    counts = [min(per, n - i * per) for i in range(pages)] if per * (pages - 1) < n else \
        [n // pages + (i < n % pages) for i in range(pages)]
    cap = min(160, (PAGE - 2) // max(counts) - 2)
    enc = O.Encoder()
    x = np.concatenate([y, np.zeros(n * O.FRAME + enc.lookahead)])[enc.lookahead:enc.lookahead + n * O.FRAME]
    x = np.round(np.clip(x, -1, 1) * 32767).astype(np.int16)        # decoders here drop no pre-skip
    packets = enc.encode(x, cap)
    out, i = bytearray(len(data)), 0
    for k, c in enumerate(counts):
        p = k * PAGE
        for q in packets[i:i + c]:
            struct.pack_into('<H', out, p, len(q))
            out[p + 2:p + 2 + len(q)] = q
            p += 2 + len(q)
        assert p <= (k + 1) * PAGE - 2
        i += c
    return bytes(out), counts


def k_weighted(x):
    """BS.1770 K weighting at 48 kHz."""
    f = np.exp(-2j * np.pi * np.fft.rfftfreq(2 * len(x)))
    h = (1.53512485958697 - 2.69169618940638 * f + 1.19839281085285 * f ** 2) / \
        (1 - 1.69065929318241 * f + 0.73248077421585 * f ** 2) * \
        (1 - 2 * f + f ** 2) / (1 - 1.99004745483398 * f + 0.99007225036621 * f ** 2)
    return np.fft.irfft(np.fft.rfft(x, 2 * len(x)) * h)[:len(x)]


def momentary(x, count):
    """Loudness over 400 ms, every 100 ms."""
    c = np.concatenate([[0], np.cumsum(k_weighted(x) ** 2)])
    i = np.minimum(np.arange(count) * 4800, len(x))
    return 10 * np.log10((c[np.minimum(i + 19200, len(x))] - c[i]) / 19200 + 1e-9)


def tables(chunk, original, sound, counts):
    """The small chunks that describe the sound, for the new one. chunk: {type: original bytes}."""
    out = {}
    if 0xA3 in chunk:                                   # first sample of each page, then of the last packet
        seek = np.frombuffer(chunk[0xA3], np.uint32).copy()
        assert len(seek) == len(counts) + 1
        seek[:-1] = np.concatenate([[0], np.cumsum(counts)[:-1]]) * O.FRAME
        out[0xA3] = seek.tobytes()
    peak = [min(65535, int(np.abs(sound[i:i + 4096]).max() * 65535)) for i in range(0, len(sound), 4096)]
    fmt = bytearray(chunk[0x76])
    struct.pack_into('<H', fmt, 26, peak[0])            # the first 4096 samples; the others are in 0x36
    out[0x76] = bytes(fmt)
    if 0x36 in chunk:
        p = np.frombuffer(chunk[0x36], np.uint16).copy()
        new = np.array(peak[1:], np.uint16)[:len(p)]
        p[:] = 0
        p[:len(new)] = new
        out[0x36] = p.tobytes()
    if 0xB2 in chunk:                                   # (sample, loudness) pairs
        v = np.frombuffer(chunk[0xB2], np.dtype([('at', '<u4'), ('db', '<f4')])).copy()
        if len(v) and (v['at'] == np.arange(len(v)) * 4800).all():
            was, now = momentary(original, len(v)), momentary(sound, len(v))
            loud = was > was.max() - 12
            v['db'] = np.maximum(now + np.median(v['db'][loud] - was[loud]), v['db'].min())
            out[0xB2] = v.tobytes()
    return out


def write_patch(path, archive, offset, old, parts):
    """parts: {offset in old: new bytes}; the rest is copied from the player's file (docs/FORMATS.md)."""
    ops, new, p = [], bytearray(old), 0
    for at in sorted(parts):
        if at > p:
            ops.append(struct.pack('<BII', 1, at - p, p))
        ops.append(struct.pack('<BI', 2, len(parts[at])) + parts[at])
        new[at:at + len(parts[at])] = parts[at]
        p = at + len(parts[at])
    assert p == len(old) == len(new)
    name = os.path.basename(archive).encode()
    body = b'FTPATCH1' + struct.pack('<QQIIIH', offset, len(old), zlib.crc32(old), zlib.crc32(bytes(new)), len(ops), len(name)) + name
    open(path, 'wb').write(body + b''.join(ops))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('clips')
    ap.add_argument('takes')
    ap.add_argument('--game', required=True)
    ap.add_argument('--dist', default='dist')
    ap.add_argument('--preview', help='folder for the original and the new clip as WAV')
    ap.add_argument('--max-speed', type=float, default=1.15)
    a = ap.parse_args()
    patches = os.path.join(a.dist, 'patches')
    os.makedirs(patches, exist_ok=True)
    scene = os.path.basename(os.path.dirname(os.path.abspath(a.clips)))
    errors, texts = 0, {}
    for line in open(a.clips, encoding='utf-8'):
        if not line.strip() or line.startswith('#'):
            continue
        col = line.rstrip('\n').split('\t')
        tid, rpf, bank, clip = col[:4]
        bank, clip = int(bank, 0), int(clip, 16)
        path = find(a.takes, tid)
        if not path:
            print(f'{tid}: no take, skipped')
            continue
        with open(os.path.join(a.game, rpf), 'rb') as f:
            where, samples = find_clip(f, bank, clip)
            chunk = {}
            for kind, (off, size) in where.items():
                f.seek(bank + off)
                chunk[kind] = f.read(size)
            lo = min(where[k][0] for k in (0x55, 0x76, 0x36, 0xA3, 0xB2) if k in where)
            hi = max(sum(where[k]) for k in (0x55, 0x76, 0x36, 0xA3, 0xB2) if k in where)
            f.seek(bank + lo)
            old = f.read(hi - lo)
        size = len(chunk[0x55])
        original = O.decode(opus_packets(chunk[0x55], 0, size))[:samples] / 32768
        y, note = fit(trim(load(path)), path, original, samples, a.max_speed)
        if y is None:
            print(f'ERROR {tid}: {note}')
            errors += 1
            continue
        if len(col) >= 9 and col[8]:
            k, n = int(float(col[8]) * SR), int(0.03 * SR)
            y[k:] = original[k:]
            y[k:k + n] *= np.linspace(0, 1, len(y[k:k + n]))
        data, counts = encode(chunk[0x55], y)
        back = O.decode(opus_packets(data, 0, size))[:samples] / 32768
        m = min(len(back), len(y))
        snr = 10 * np.log10((y[:m] ** 2).sum() / max(((y[:m] - back[:m]) ** 2).sum(), 1e-12))
        new = {0x55: data, **tables(chunk, original, back, counts)}
        parts = {where[k][0] - lo: v for k, v in new.items()}
        tail = max(parts)
        if tail + len(parts[tail]) < len(old):
            parts[tail] += old[tail + len(parts[tail]):]
        arc = os.path.splitext(os.path.basename(rpf))[0]
        write_patch(os.path.join(patches, f'{scene}-{tid}-audio-{arc}-{bank + lo:x}.ftp'), rpf, bank + lo, old, parts)
        if len(col) >= 7 and col[4]:
            texts.setdefault(col[4], [col[6]])          # the same line recorded twice: one subtitle
        if a.preview:
            os.makedirs(a.preview, exist_ok=True)
            from streamed_exact import write_wav
            write_wav(os.path.join(a.preview, f'{tid}_original.wav'), np.round(original * 32767).astype(np.int16))
            write_wav(os.path.join(a.preview, f'{tid}_new.wav'), np.round(back * 32767).astype(np.int16))
        print(f'{tid}: clip {samples / SR:.2f} s, SNR {snr:.1f} dB  {note}')
    if texts:
        with open(os.path.join(patches, f'{scene}-text.ftt'), 'w', encoding='utf-8', newline='\n') as f:
            f.write(f'# German Touch texts, {scene}: <key> = <text>\n')
            f.writelines(f'{k} = {" ".join(v)}\n' for k, v in texts.items())
        print(f'{len(texts)} texts')
    if errors:
        raise SystemExit(f'{errors} line(s) not written')


if __name__ == '__main__':
    main()
