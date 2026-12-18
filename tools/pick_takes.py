"""Cuts scene recordings into lines and keeps, for every line, the take whose acting is closest to the original.

    <venv python> tools/pick_takes.py <scene.json> <original voice track .wav> --raw <folder> --cast LU=Lucia,ST=Stefanie
                  --model <whisper folder> [--only 04,05]

--raw holds one recording per pass, named <tag><number>.mp3 (or .wav) (LU1.mp3, LU2.mp3): all lines of that speaker in the order
of the scene's lines.tsv, with a clear pause between them. Retakes of single lines: <tag>@<id>-<id>.<number>.mp3. Takes are compared with tools/match_takes.py, read back by
the local recogniser (wrong or missing words are refused) and written to lines/<id>.wav next to the recording.
"""
import argparse, difflib, glob, json, os, re, subprocess, sys, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import transcribe_clips  # noqa: F401  (adds the CUDA libraries)
from faster_whisper import WhisperModel
from assemble_lines import load, trim, frame_rms, read_lines, SR
from match_takes import profile, center, distance


def words(s):
    s = s.lower().replace('’', "'").replace('lussía', 'lucia')
    return re.sub(r"[^a-zäöüßáéíóúñ0-9 ]", ' ', s.replace("'", '')).split()


def like(a, b):
    return difflib.SequenceMatcher(None, ''.join(words(a)), ''.join(words(b))).ratio()


def hear(m, y):
    z = np.interp(np.arange(len(y) // 3) * 3, np.arange(len(y)), np.convolve(y, np.ones(3) / 3, 'same')).astype(np.float32)
    s, _ = m.transcribe(np.concatenate([np.zeros(4000, np.float32), z, np.zeros(8000, np.float32)]), language='de',
                        beam_size=5, condition_on_previous_text=False)
    return ' '.join(g.text.strip() for g in s)


def cut(m, path, texts):
    """Monotone word alignment, then the widest silence between neighbouring lines."""
    tw, own = [], []
    for k, t in enumerate(texts):
        for w in words(t):
            tw.append(w)
            own.append(k)
    pcm = np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 'f32le', '-'],
                                       capture_output=True, check=True).stdout, np.float32)
    W = [(q, w.start, w.end) for g in m.transcribe(pcm, language='de', beam_size=5, word_timestamps=True,
                                                   condition_on_previous_text=False)[0] for w in g.words for q in words(w.word)]
    a, b = len(tw), len(W)

    def sim(x, y):
        return 1 if x == y else .6 if difflib.SequenceMatcher(None, x, y).ratio() > .6 else -1
    G = [[0] * (b + 1) for _ in range(a + 1)]
    for i in range(1, a + 1):
        for j in range(1, b + 1):
            G[i][j] = max(G[i - 1][j], G[i][j - 1], G[i - 1][j - 1] + sim(tw[i - 1], W[j - 1][0]))
    i, j, M = a, b, {}
    while i and j:
        v = sim(tw[i - 1], W[j - 1][0])
        if v > 0 and G[i][j] == G[i - 1][j - 1] + v:
            M[i - 1] = j - 1
            i -= 1
            j -= 1
        elif G[i][j] == G[i - 1][j]:
            i -= 1
        else:
            j -= 1
    A = []
    for k in range(len(texts)):
        z = [W[M[x]] for x in range(a) if own[x] == k and x in M]
        A.append((min(q[1] for q in z), max(q[2] for q in z)) if z else None)
    x = load(path)
    e = frame_rms(x)
    es = np.convolve(e, np.ones(3) / 3, 'same')
    cuts = []
    for k in range(len(texts) - 1):
        x0 = A[k][1] if A[k] else (cuts[-1] if cuts else 0) + .3
        nx = next((q[0] for q in A[k + 1:] if q), len(x) / SR)
        lo, hi = int(max(0, x0 - .25) * 100), int((nx + .15) * 100)
        best, run = (0, (lo + max(hi, lo + 5)) // 2), 0
        for z, v in enumerate(es[lo:max(hi, lo + 5)] < e.max() * .01):
            run = run + 1 if v else 0
            if run > best[0]:
                best = (run, lo + z - run // 2)
        cuts.append(best[1] / 100)
    ed = [0] + cuts + [len(x) / SR]
    return [trim(x[int(ed[k] * SR):int(ed[k + 1] * SR)]) for k in range(len(texts))]


def save(p, y):
    with wave.open(p, 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.round(np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('track')
    ap.add_argument('--raw', required=True)
    ap.add_argument('--cast', required=True)
    ap.add_argument('--model', required=True)
    ap.add_argument('--only', default='')
    o = ap.parse_args()
    sc = json.load(open(o.scene, encoding='utf-8'))
    rows = read_lines(os.path.join(os.path.dirname(os.path.abspath(o.scene)), sc['lines']))
    out = os.path.join(os.path.dirname(sc['dubs'][0]['file']), 'lines')
    os.makedirs(out, exist_ok=True)
    X = load(o.track)
    orig = {r['id']: profile(X[int((r['start'] - .02) * SR):int((r['end'] + .04) * SR)]) for r in rows}
    m = WhisperModel(o.model, device='cuda', compute_type='float16')
    only = {x for x in o.only.split(',') if x}
    dist, bad = [], []
    for tag, who in (c.split('=') for c in o.cast.split(',')):
        mine = [r for r in rows if r['speaker'] == who]
        ro = center([orig[r['id']] for r in mine])
        takes = {r['id']: [] for r in mine}
        prof = []
        raw = lambda pat: sorted(p for e in ('mp3', 'wav') for p in glob.glob(os.path.join(o.raw, f'{pat}.{e}')))
        files = [(p, mine) for p in raw(tag + '[0-9]*')]
        for p in raw(tag + '@*'):
            ids = os.path.basename(p)[len(tag) + 1:].split('.')[0].split('-')
            files.append((p, [next(r for r in mine if r['id'] == i) for i in ids]))
        for p, said in files:
            for r, y in zip(said, cut(m, p, [r['text'] for r in said])):
                if len(y) > 3000 and np.abs(y).max() > .01:
                    q = profile(y)
                    prof.append(q)
                    takes[r['id']].append((os.path.basename(p)[:-4], y, q))
        if not prof:
            raise SystemExit(f'no recordings for {tag}')
        rt = center(prof)
        for r in mine:
            if only and r['id'] not in only:
                continue
            room = r['latest'] - r['start']
            c = []
            for name, y, q in takes[r['id']]:
                h = hear(m, y)
                c.append((like(r['text'], h), distance(orig[r['id']], ro, q, rt, room)[0], len(y) / SR, name, y, h))
            good = [z for z in c if z[0] > .88 and z[2] <= room * 1.12] or [z for z in c if z[0] > .75 and z[2] <= room * 1.15]
            note = ''
            if good:
                z = min(good, key=lambda z: z[1])
            elif c:
                z = min([z for z in c if z[0] > .7] or c, key=lambda z: z[2])
                note = '  <<< too long' if z[2] > room * 1.15 else '  <<< unclear'
                bad.append(r['id'])
            else:
                print(r['id'], who, 'NO TAKE')
                bad.append(r['id'])
                continue
            save(os.path.join(out, r['id'] + '.wav'), z[4])
            dist.append(z[1])
            print(f'{r["id"]:4} {who[:9]:9} {z[1]:.2f} {z[3]:4} {z[2]:.2f}/{room:.2f} | {r["text"][:55]} | {z[5][:55]}{note}')
    print(f'{len(dist)} lines, mean distance {np.mean(dist):.3f}; to look at: {", ".join(bad) or "none"}')


if __name__ == '__main__':
    main()
