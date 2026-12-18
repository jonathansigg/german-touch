"""Cuts scene recordings into lines and chooses one take per line, for the whole dialogue at once.

    <venv python> tools/pick_takes.py <scene.json> <original voice track .wav> --raw <folder> [--cast LU=Lucia,ST=Stefanie]
                  [--model large-v3] [--only 04,05] [--out <folder>]

--raw holds one recording per pass, named <tag><number>.mp3 (or .wav) (LU1.mp3, LU2.mp3): all lines of that speaker in the order
of the scene's lines.tsv, with a clear pause between them. Retakes of single lines: <tag>@<id>-<id>.<number>.mp3. --cast is
read from raw/sources.json when left out. Every take is judged by tools/check_takes.py (exact words, cut-offs, lip timing,
pitch and energy); the choice is made over each speaker's run of lines, so that neighbouring lines match in voice and come
from one generation (a switch costs SWITCH, so single lines only leave the main pass when they are wrong), later recordings winning ties. Takes of a voice that docs/CAST.md no longer lists are
skipped. Writes lines/<id>.wav (or --out), picks.json and report.txt, which lists the lines to record again.
"""
import argparse, difflib, glob, json, os, re, subprocess, sys, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from assemble_lines import load, trim, frame_rms, SR
from match_takes import profile, center
import check_takes as ck
from check_takes import words

END_UNIT = 300.0
SWITCH = float(os.environ.get('PICK_SWITCH', 4))     # a change of recording between neighbouring lines of a speaker: only worth it for a take that is wrong, cut or too long
SOFT = float(os.environ.get('PICK_SOFT', .25))       # weight of the acting/pitch/timing faults against the hard ones (words, cut, length)
OVER = float(os.environ.get('PICK_OVER', 10))        # cost per x1.0 of speed-up beyond 1.15
HARD = ('text', 'cut', 'long', 'missing')
COST = dict(text=20, cut=12, long=8, missing=30, mumble=2, fast=.4, onset=0, end=.6, pause=.4, acting=.5, pitch=1.0)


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


def voices():
    """Voice ids of the cast tables."""
    doc = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'docs', 'CAST.md')
    return {m for line in open(doc, encoding='utf-8') if line.startswith('|') for m in re.findall(r'`(\w{20})`', line)}


def choose(sc, chain, cands, ref):
    """Viterbi over the lines of one chain: each take's own faults plus how badly it joins the one before."""
    cost, back = [[c['cost'] for c in cands[chain[0]['id']]]], []
    for a, b in zip(chain, chain[1:]):
        A, B = cands[a['id']], cands[b['id']]
        row, bk = [], []
        for y in B:
            t = []
            for k, x in enumerate(A):
                j = ck.jumps(sc, a, x['prof'], b, y['prof'])
                p = sum(.1 * (v / ck.JUMP[n][0]) ** 2 + (.8 if abs(v) > ck.JUMP[n][0] else 0) for n, v in j.items())
                t.append(cost[-1][k] + p + (SWITCH if x['gen'] != y['gen'] else 0))
            k = int(np.argmin(t))
            row.append(t[k] + y['cost'])
            bk.append(k)
        cost.append(row)
        back.append(bk)
    k = int(np.argmin(cost[-1]))
    out = {}
    for i in range(len(chain) - 1, -1, -1):
        out[chain[i]['id']] = cands[chain[i]['id']][k]
        if i:
            k = back[i - 1][k]
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('track')
    ap.add_argument('--raw', required=True)
    ap.add_argument('--cast')
    ap.add_argument('--model', default='large-v3')
    ap.add_argument('--only', default='', help='replace only these lines; the others stay as they are in the output folder')
    ap.add_argument('--out')
    o = ap.parse_args()
    sc = ck.Scene(o.scene, o.track)
    out = o.out or os.path.join(os.path.dirname(sc.sc['dubs'][0]['file']), 'lines')
    os.makedirs(out, exist_ok=True)
    src = ck.read_sources(o.raw)
    known = voices()
    cast = dict(c.split('=')[::-1] for c in o.cast.split(',')) if o.cast else {w: c['tag'] for w, c in src['cast'].items()}
    m = ck.load_model(o.model)
    cands, refs = {}, {}
    cache = os.environ.get('PICK_CACHE')
    if cache and os.path.exists(cache):
        import pickle
        cands, refs = pickle.load(open(cache, 'rb'))
        cast = {}
    for who, tag in cast.items():
        mine = [r for r in sc.rows if r['speaker'] == who]
        if not mine:
            continue
        old = src.get('cast', {}).get(who, {}).get('voice_id')
        old = bool(old) and old not in known          # recast: the listed recordings are of the dropped voice
        raw = lambda pat: sorted(p for e in ('mp3', 'wav') for p in glob.glob(os.path.join(o.raw, f'{pat}.{e}')))
        files = [(p, mine) for p in raw(tag + '[0-9]*')]
        for p in raw(tag + '@*'):
            ids = os.path.basename(p)[len(tag) + 1:].split('.')[0].split('-')
            said = [r for i in ids for r in mine if r['id'] == i]
            if len(said) == len(ids):
                files.append((p, said))
        for r in mine:
            cands[r['id']] = []
        for p, said in files:
            name = os.path.basename(p)
            if old and name in src['files']:
                continue
            gen, date = ck.generation(o.raw, name, src)
            for r, y in zip(said, cut(m, p, [r['text'] for r in said])):
                if len(y) > 3000 and np.abs(y).max() > .01:
                    try:
                        pr = profile(y)
                    except ValueError:      # a cut of a few frames: no usable take
                        continue
                    cands[r['id']].append(dict(name=name, gen=gen, date=date, y=y, prof=pr))
        prof = [c['prof'] for r in mine for c in cands[r['id']]]
        if not prof:
            raise SystemExit(f'no recordings for {tag}')
        refs[who] = center(prof)
        print(f'{who}: {len(prof)} takes of {len(mine)} lines{" (old voice skipped)" if old else ""}', flush=True)
    for r in sc.rows:
        C = cands.get(r['id'])
        if not C:
            continue
        dates = sorted({c['date'] for c in C})
        for c in C:
            c['over'] = max(0, len(c['y']) / SR / (r['latest'] - r['start']) - 1.15)     # speed-up beyond the usual limit: prefer the shorter take
            if 'hard' in c:
                continue
            bad, me = ck.judge(sc, r, c['y'], c['prof'], refs[r['speaker']], ck.recognise(m, c['y'], r['text']))
            kinds = [k for k, _ in bad]
            hard = sum(COST[k] for k in kinds if k in HARD)
            soft = (sum(COST[k] for k in kinds if k not in HARD) + me.get('distance', 3) + .3 * abs(me.get('end_ms', 0)) / END_UNIT
                    + .05 * max(0, abs(me.get('abs_st', 0)) - 3) - .15 * (dates.index(c['date']) + 1) / len(dates))
            c['hard'], c['soft'] = hard, soft
    if cache and not os.path.exists(cache):
        import pickle
        pickle.dump((cands, refs), open(cache, 'wb'))
    for C in cands.values():
        for c in C:
            c['cost'] = c['hard'] + SOFT * c['soft'] + OVER * c['over']
    only = {x for x in o.only.split(',') if x}
    picks = {}
    for chain in ck.chains(sc.rows):
        part = []
        for r in chain + [None]:
            if r and cands.get(r['id']):
                part.append(r)
            elif part:
                picks.update(choose(sc, part, cands, refs))
                part = []
    for i, c in picks.items():
        if not only or i in only:
            save(os.path.join(out, i + '.wav'), c['y'])
    with open(os.path.join(out, 'picks.json'), 'w', encoding='utf-8', newline='\n') as f:
        json.dump({r['id']: dict(file=picks[r['id']]['name'], generation=picks[r['id']]['gen'])
                   for r in sc.rows if r['id'] in picks}, f, indent=1)
        f.write('\n')
    _, report = ck.check(sc, out, m, o.raw)
    with open(os.path.join(out, 'report.txt'), 'w', encoding='utf-8', newline='\n') as f:
        f.write('\n'.join(report) + '\n')
    print('\n'.join(report))


if __name__ == '__main__':
    main()
