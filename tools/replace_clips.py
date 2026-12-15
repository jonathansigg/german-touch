"""Puts new speech into single dialogue clips (gameplay lines) and writes one patch per clip.

    python -I tools/replace_clips.py <clips.tsv> <takes folder> --game "<game folder>" [--dist dist] [--preview folder]

clips.tsv: <take id> <tab> <archive, e.g. pack/story000/story000.rpf> <tab> <bank offset> <tab> <clip id, hex>
           [<tab> <subtitle code> <tab> <speaker> <tab> <text> <tab> <direction>]
With a subtitle code, the texts of the written clips go to <scene folder>-text.ftt.
The take of a line is <takes folder>/<take id>.wav (or .mp3, .flac, .ogg, .m4a).

A gameplay line is one Opus stream of its bank, in the same 2048-byte pages as a cutscene track (docs/FORMATS.md).
The new speech is coded into the same pages with the same number of packets in each, so only the data chunk changes:
its size, seek table, length and facial animation stay. A take must therefore fit in the length of the original clip;
it starts where the English speech starts and is matched to its level. Lips follow the English line.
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
    """(data offset from the bank, data size, sample count) of a clip."""
    f.seek(bank)
    head = f.read(1 << 20)
    for sid, tags in parse(head, 0)['streams']:
        t = {x[0]: x for x in tags}
        if sid == clip & 0x1FFFFFFF and 0x55 in t and 0x76 in t:
            f.seek(bank + t[0x76][2])
            fmt = f.read(32)
            samples, rate = struct.unpack_from('<I', fmt)[0], struct.unpack_from('<H', fmt, 8)[0]
            if fmt[28] != 0x0B or fmt[29] != 1 or rate != SR:
                raise SystemExit(f'{clip:08x}: not a 48 kHz mono Opus clip')
            return t[0x55][2], t[0x55][1], samples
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
    """The data chunk with y coded into the pages of `data`."""
    counts = [len(opus_packets(data, p, PAGE)) for p in range(0, len(data), PAGE)]
    caps = np.concatenate([np.full(n, min(160, (PAGE - 2) // n - 2)) for n in counts if n]).astype(int)
    enc = O.Encoder()
    n = len(caps) * O.FRAME
    x = np.concatenate([y, np.zeros(n + enc.lookahead)])[enc.lookahead:enc.lookahead + n]    # decoders here drop no pre-skip
    x = np.round(np.clip(x, -1, 1) * 32767).astype(np.int16)
    packets = enc.encode(x, caps, np.minimum(caps * 400, 64000))
    out, i = bytearray(len(data)), 0
    for k, c in enumerate(counts):
        p = k * PAGE
        for q in packets[i:i + c]:
            struct.pack_into('<H', out, p, len(q))
            out[p + 2:p + 2 + len(q)] = q
            p += 2 + len(q)
        assert p <= (k + 1) * PAGE - 2
        i += c
    return bytes(out)


def write_patch(path, archive, offset, old, new):
    """The whole range is new bytes: op 2 (docs/FORMATS.md)."""
    name = os.path.basename(archive).encode()
    body = b'FTPATCH1' + struct.pack('<QQIIIH', offset, len(old), zlib.crc32(old), zlib.crc32(new), 1, len(name)) + name
    open(path, 'wb').write(body + struct.pack('<BI', 2, len(new)) + new)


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
            off, size, samples = find_clip(f, bank, clip)
            f.seek(bank + off)
            old = f.read(size)
        original = O.decode(opus_packets(old, 0, size)) / 32768
        y, note = fit(trim(load(path)), path, original, samples, a.max_speed)
        if y is None:
            print(f'ERROR {tid}: {note}')
            errors += 1
            continue
        new = encode(old, y)
        assert [len(opus_packets(new, p, PAGE)) for p in range(0, size, PAGE)] == \
               [len(opus_packets(old, p, PAGE)) for p in range(0, size, PAGE)]
        back = O.decode(opus_packets(new, 0, size))[:samples] / 32768
        m = min(len(back), len(y))
        snr = 10 * np.log10((y[:m] ** 2).sum() / max(((y[:m] - back[:m]) ** 2).sum(), 1e-12))
        arc = os.path.splitext(os.path.basename(rpf))[0]
        write_patch(os.path.join(patches, f'{scene}-{tid}-audio-{arc}-{bank + off:x}.ftp'), rpf, bank + off, old, new)
        if len(col) >= 7 and col[4]:
            texts.setdefault(col[4], []).append(col[6])
        if a.preview:
            os.makedirs(a.preview, exist_ok=True)
            from streamed_exact import write_wav
            write_wav(os.path.join(a.preview, f'{tid}_original.wav'), np.round(original[:samples] * 32767).astype(np.int16))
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
