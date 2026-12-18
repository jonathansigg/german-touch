"""Listens to the single dialogue clips of an archive with a local Whisper model, to find which clip says which line.

    <venv python> tools/transcribe_clips.py <archive> <out.jsonl> --model <folder> [--batch 48] [--pause-for larp.exe]

Needs faster-whisper and an NVIDIA card. Everything stays on this PC; the transcripts are the game's text: never commit
them. One JSON line per clip: {"bank", "clip", "s", "text", "p"}. It goes on where it stopped when run again, and waits
while the program named by --pause-for runs.
"""
import argparse, ctypes, glob, json, os, queue, struct, subprocess, sys, sysconfig, threading, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
for d in glob.glob(os.path.join(sysconfig.get_paths()['purelib'], 'nvidia', '*', 'bin')) if os.name == 'nt' else []:
    os.add_dll_directory(d)
    os.environ['PATH'] = d + os.pathsep + os.environ['PATH']
if os.name != 'nt':   # CTranslate2 wants the CUDA 12 cuBLAS and cuDNN 9 of the pip packages
    for lib in ('cublas', 'cudnn'):
        for f in sorted(glob.glob(os.path.join(sysconfig.get_paths()['purelib'], 'nvidia', lib, 'lib', 'lib*.so.*'))):
            ctypes.CDLL(f, mode=ctypes.RTLD_GLOBAL)
import re
import numpy as np
from awc import parse
from awc_extract import opus_packets
import opus_ct as O

SR = 16000


def decode16(packets):
    err = ctypes.c_int()
    st = O.lib.opus_decoder_create(SR, 1, ctypes.byref(err))
    out = np.zeros(len(packets) * 320, np.int16)
    for i, p in enumerate(packets):
        O.lib.opus_decode(st, p, len(p), out.ctypes.data + i * 640, 320, 0)
    O.lib.opus_decoder_destroy(st)
    return out.astype(np.float32) / 32768


def clips(path, done, only=None):
    """(bank, clip, seconds, sound) of every dialogue clip, in archive order."""
    size, ch, ov = os.path.getsize(path), 64 << 20, 24 << 20
    with open(path, 'rb') as f:
        for pos in range(0, size, ch):
            f.seek(pos)
            b = f.read(ch + ov)
            for m in re.finditer(b'ADAT\x01\x00', b[:ch]):
                o = m.start()
                if only is not None and pos + o not in only:
                    continue
                try:
                    streams = parse(b, o)['streams']
                except (struct.error, AssertionError):
                    continue
                for sid, tags in streams:
                    t = {x[0]: x for x in tags}
                    if not (0x5C in t or 0xB2 in t) or 0x76 not in t or 0x55 not in t or (pos + o, sid) in done:
                        continue
                    fm = b[o + t[0x76][2]:o + t[0x76][2] + 32]
                    if len(fm) < 32 or fm[28] != 0x0B or fm[29] != 1 or o + t[0x55][2] + t[0x55][1] > len(b):
                        continue
                    n = struct.unpack_from('<I', fm)[0] / 48000
                    yield pos + o, sid, n, decode16(opus_packets(b, o + t[0x55][2], t[0x55][1]))[:SR * 30]


def running(name):
    r = subprocess.run(['tasklist', '/FI', f'IMAGENAME eq {name}', '/NH'], capture_output=True, text=True)
    return name.lower() in r.stdout.lower()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('archive')
    ap.add_argument('out')
    ap.add_argument('--model', required=True)
    ap.add_argument('--batch', type=int, default=48)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--banks', help='JSON list of bank offsets: only these')
    ap.add_argument('--pause-for', default='larp.exe')
    a = ap.parse_args()
    import ctranslate2
    from faster_whisper import WhisperModel
    from faster_whisper.tokenizer import Tokenizer
    while running(a.pause_for):
        time.sleep(20)
    model = WhisperModel(a.model, device='cuda', compute_type='float16')
    tok = Tokenizer(model.hf_tokenizer, True, task='transcribe', language='en')
    prompt = list(tok.sot_sequence) + [tok.no_timestamps]
    done = set()
    if os.path.exists(a.out):
        for line in open(a.out, encoding='utf-8'):
            j = json.loads(line)
            done.add((int(j['bank'], 16), int(j['clip'], 16)))
    only = {int(x, 16) for x in json.load(open(a.banks))} if a.banks else None
    q = queue.Queue(6)

    def feed():
        batch = []
        for c in clips(a.archive, done, only):
            batch.append((c, model.feature_extractor(np.pad(c[3], (0, SR * 30 - len(c[3]))))[:, :3000]))
            if len(batch) == a.batch:
                q.put(batch)
                batch = []
        q.put(batch)
        q.put(None)
    threading.Thread(target=feed, daemon=True).start()
    n, t0, last = 0, time.time(), 0
    with open(a.out, 'a', encoding='utf-8', newline='\n') as f:
        while (batch := q.get()) is not None and (not a.limit or n < a.limit):
            if not batch:
                continue
            if time.time() - last > 15:
                if running(a.pause_for):
                    print(f'{a.pause_for} runs: waiting, graphics memory freed', flush=True)
                    model.model.unload_model()
                    while running(a.pause_for):
                        time.sleep(20)
                    model.model.load_model()
                last = time.time()
            x = ctranslate2.StorageView.from_array(np.ascontiguousarray(np.stack([z[1] for z in batch]), dtype=np.float32))
            res = model.model.generate(x, [prompt] * len(batch), beam_size=1, max_length=224, return_scores=True)
            for (bank, sid, s, _), _f, r in ((z[0], z[1], r) for z, r in zip(batch, res)):
                f.write(json.dumps({'bank': f'{bank:x}', 'clip': f'{sid:x}', 's': round(s, 2),
                                    'text': tok.decode(r.sequences_ids[0]).strip(), 'p': round(r.scores[0], 2)}) + '\n')
            f.flush()
            n += len(batch)
            if n % (a.batch * 100) < len(batch):
                print(f'{n} clips, {n / (time.time() - t0):.0f}/s', flush=True)
    print(f'done: {n} clips in {time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
