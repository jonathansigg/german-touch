"""Checks every chosen line of a line scene against the original voice track and lists the lines to record again.

    <venv python> tools/check_takes.py <scene.json> <original voice track .wav> [--lines <folder>] [--raw <folder>]
                  [--model large-v3] [--report <file>]

Checked per line: exact words (local recogniser), cut-off start or end, start / end / inner pauses against the original
speech (lip movement), pitch and energy against the original line, and jumps between neighbouring lines of one speaker
that the original does not have. --raw adds the recording (generation) each line was cut from. Also used by pick_takes.py.
"""
import argparse, difflib, glob, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from assemble_lines import load, trim, frame_rms, read_lines, SR
from match_takes import profile, center, distance, SCALE

MAX_SPEED = 1.15                 # as assemble_lines.py
ONSET_MS, END_MS, PAUSE_S = 150, 250, 0.25
ABS_PITCH_ST = 5.0               # absolute pitch against the original speaker
TOTAL = 1.45                     # match_takes distance
# limits of the match_takes parts, in their real units (st, dB, log of the length)
LIMITS = dict(pitch=(4.0, 'st', 'pitch'), range=(6.0, 'st', 'pitch range'), melody=(6.0, 'st', 'melody'),
              level=(8.0, 'dB', 'loudness'), colour=(8.0, 'dB', 'voice colour/effort'), pace=(0.5, '', 'pace'))
JUMP = dict(pitch=(4.0, 'st'), colour=(6.0, 'dB'), level=(7.0, 'dB'))
CHAIN_GAP = 8.0                  # seconds; lines of one speaker further apart are not compared
# colloquial spellings the recogniser writes either way
SPOKEN = dict(ne='eine', nen='einen', nem='einem', ner='einer', hab='habe', grad='gerade', gerad='gerade',
              ists='ist es', gehts='geht es', gibts='gibt es', wars='war es', kanns='kann es', okey='okay', ok='okay')
SPOKEN.update({'empingau': 'empingao', 'machstn': 'machst denn', 'lou': 'lu', 'is': 'ist', 'käl': 'cal', 'lussía': 'lucia', 'lussia': 'lucia', 'schonmal': 'schon mal'})


def words(s):
    s = s.lower().replace('’', "'").replace('lussía', 'lucia').replace('ß', 'ss')
    return re.sub(r"[^a-zäöüßáéíóúñ0-9 ]", ' ', s.replace("'", '')).split()


def spoken(s):
    """Words as compared: colloquial spellings unified, a final -e (komm / komme) ignored."""
    return [w[:-1] if len(w) > 4 and w.endswith('e') else w for t in words(s) for w in SPOKEN.get(t, t).split()]


def word_diff(text, heard):
    a, b = spoken(text), spoken(heard)
    if ''.join(a) == ''.join(b):
        return ''
    out = []
    for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        x, y = ''.join(a[i:j]), ''.join(b[k:l])
        # contractions (wolln / wollen, gehn / gehen) are fine, a different sound (Steuer / Stuhl, Scheisse / Scheitte) is not
        if op != 'equal' and not (op == 'replace' and x[:1] == y[:1] and difflib.SequenceMatcher(None, x, y).ratio() >= .85):
            out.append(f'"{" ".join(a[i:j]) or "-"}" heard as "{" ".join(b[k:l]) or "-"}"')
    return '; '.join(out)


def resample16(y):
    return np.interp(np.arange(len(y) // 3) * 3, np.arange(len(y)), np.convolve(y, np.ones(3) / 3, 'same')).astype(np.float32)


def recognise(m, y, text):
    """(diff to the text, what was heard, lowest word probability, probability of the last word)"""
    z = np.concatenate([np.zeros(4000, np.float32), resample16(y), np.zeros(8000, np.float32)])
    best = None
    for lang in ('de', 'es'):
        W = [w for g in m.transcribe(z, language=lang, beam_size=5, word_timestamps=True,
                                     condition_on_previous_text=False)[0] for w in g.words]
        heard = ''.join(w.word for w in W).strip()
        d = word_diff(text, heard)
        r = (d, heard, min((w.probability for w in W), default=0), W[-1].probability if W else 0)
        best = best or r
        if not d or difflib.SequenceMatcher(None, ''.join(spoken(text)), ''.join(spoken(heard))).ratio() > .7:
            return r
    return best


def edges(y):
    """Level of the first and last 25 ms against the loudest 10 ms, in dB. Loud edges mean a cut through speech."""
    peak = frame_rms(y).max() + 1e-12
    k = int(.025 * SR)
    return tuple(20 * np.log10(np.sqrt((s ** 2).mean()) / peak + 1e-9) for s in (y[:k], y[-k:]))


def speech(y, rel_db=-32, floor=0.0):
    """(onset, offset, inner pauses) in seconds. floor: noise level of the track, speech has to be clearly above it."""
    e = frame_rms(y)
    if not len(e) or e.max() < 1e-4:
        return None
    on = np.nonzero(e > max(e.max() * 10 ** (rel_db / 20), floor))[0]
    if not len(on):
        return None
    pauses = [((a + 1) / 100, b / 100) for a, b in zip(on, on[1:]) if (b - a - 1) / 100 >= PAUSE_S]
    return on[0] / 100, (on[-1] + 1) / 100, pauses


class Scene:
    def __init__(self, scene, track):
        self.sc = json.load(open(scene, encoding='utf-8'))
        self.rows = read_lines(os.path.join(os.path.dirname(os.path.abspath(scene)), self.sc['lines']))
        X = load(track)
        e = frame_rms(X)
        floor = np.percentile(e[e > 1e-5], 10) * 8          # the voice track of the game carries a noise floor
        self.orig, self.timing = {}, {}
        for i, r in enumerate(self.rows):
            prev, nxt = self.rows[i - 1] if i else None, self.rows[i + 1] if i + 1 < len(self.rows) else None
            lo = max(r['start'] - .25, min(r['start'], (prev['end'] + r['start']) / 2) if prev else 0)
            hi = min(r['end'] + .35, max(r['end'] + .02, (r['end'] + nxt['start']) / 2) if nxt else r['end'] + .35)
            y = X[int(max(0, lo) * SR):int(hi * SR)]
            self.orig[r['id']] = profile(X[int((r['start'] - .02) * SR):int((r['end'] + .04) * SR)])
            s = speech(y, -24, floor)
            self.timing[r['id']] = s and (lo + s[0], lo + s[1], [(lo + a, lo + b) for a, b in s[2]])
        self.ref = {who: center([self.orig[r['id']] for r in self.rows if r['speaker'] == who])
                    for who in {r['speaker'] for r in self.rows}}


def judge(sc, r, y, prof, ref, heard):
    """Faults of one take on its own: list of (kind, message), and the measures."""
    diff, said, pmin, plast = heard
    bad, m = [], {}
    if diff:
        bad.append(('text', f'wrong words: {diff} (heard "{said}")'))
    elif plast < .35:
        bad.append(('cut', f'last word unclear or swallowed (p={plast:.2f})'))
    elif pmin < .15:
        bad.append(('mumble', f'a word is unclear (p={pmin:.2f})'))
    head, tail = edges(y)
    if head > -18:
        bad.append(('cut', f'starts in the middle of a sound ({head:.0f} dB)'))
    if tail > -22:
        bad.append(('cut', f'ends in the middle of a sound ({tail:.0f} dB)'))
    z = trim(y)
    room = r['latest'] - r['start']
    speed = max(1.0, len(z) / SR / room * 1.01)
    if speed > MAX_SPEED:
        bad.append(('long', f'too long: {len(z) / SR:.2f} s for {room:.2f} s'))
    elif speed > 1.08:
        bad.append(('fast', f'has to be sped up x{speed:.2f}'))
    o, t = sc.timing[r['id']], speech(z)
    if o and t:
        on = (r['start'] + t[0] / speed - o[0]) * 1000
        end = (r['start'] + t[1] / speed - o[1]) * 1000
        m.update(onset_ms=on, end_ms=end, speed=speed)
        if abs(on) > ONSET_MS:
            bad.append(('onset', f'starts {abs(on):.0f} ms {"early" if on < 0 else "late"} (start in lines.tsv should be {o[0]:.2f})'))
        if abs(end) > END_MS:
            bad.append(('end', f'mouth {"still moves" if end < 0 else "is closed"} for {abs(end):.0f} ms {"after the voice ends" if end < 0 else "while the voice goes on"}'))
        mid = lambda p, a, n: [((u + v) / 2 - a) / n for u, v in p]
        po = mid(o[2], o[0], o[1] - o[0])
        pt = mid(t[2], t[0], t[1] - t[0])
        length = o[1] - o[0]
        for q, p in zip(po, o[2]):
            if p[1] - p[0] >= .3 and not any(abs(q - w) * length < .4 for w in pt):
                bad.append(('pause', f'no pause where the original stops at {p[0]:.2f}-{p[1]:.2f} s'))
        for w, p in zip(pt, t[2]):
            if p[1] - p[0] >= .3 and not any(abs(q - w) * length < .4 for q in po):
                bad.append(('pause', f'pause of {p[1] - p[0]:.2f} s inside the line that the original does not have'))
    total, parts = distance(sc.orig[r['id']], sc.ref[r['speaker']], prof, ref, room)
    m['distance'] = total
    a = sc.orig[r['id']]
    short = a['len'] < .6
    for k, (lim, unit, name) in LIMITS.items():
        if k in parts and not (short and k in ('melody', 'range', 'pace')) and parts[k] * SCALE[k] > lim and parts[k] < 3.01:
            sign = ''
            if k in ('pitch', 'level', 'colour'):
                sign = '+' if (prof[k] - ref[k]) > (a[k] - sc.ref[r['speaker']][k]) else '-'
            bad.append(('acting', f'{name} off by {sign}{parts[k] * SCALE[k]:.1f} {unit}'.rstrip()))
    if total > TOTAL:
        bad.append(('acting', f'acting differs from the original (distance {total:.2f})'))
    if a['pitch'] is not None and prof['pitch'] is not None:
        m['abs_st'] = prof['pitch'] - a['pitch']
    return bad, m


def chains(rows):
    """Lines of one speaker that belong to one stretch of dialogue, in order."""
    out = []
    for who in dict.fromkeys(r['speaker'] for r in rows):
        last = None
        for r in (r for r in rows if r['speaker'] == who):
            if last is None or r['start'] - last['latest'] > CHAIN_GAP:
                out.append([])
            out[-1].append(r)
            last = r
    return out


def jumps(sc, a, pa, b, pb):
    """How much take b differs from take a beyond what the original does between these two lines."""
    oa, ob = sc.orig[a['id']], sc.orig[b['id']]
    return {k: (pb[k] - pa[k]) - (ob[k] - oa[k]) for k in JUMP
            if None not in (pa[k], pb[k], oa[k], ob[k])}


def find_source(y, raws):
    """The recording a saved line was cut from, by cross-correlation; raws is {name: sound at 8 kHz}."""
    q = y[::6]
    q = q - q.mean()
    best = (0.9, None)
    for name, x in raws.items():
        if len(x) < len(q) - 400:
            continue
        x = np.pad(x, 200)
        n2 = 1 << int(np.ceil(np.log2(len(x) + len(q))))
        c = np.fft.irfft(np.fft.rfft(x, n2) * np.conj(np.fft.rfft(q, n2)), n2)[:len(x) - len(q) + 1]
        s = np.concatenate([[0], np.cumsum(x ** 2)])
        n = np.sqrt(np.maximum(s[len(q):] - s[:-len(q)], 1e-9) * (q ** 2).sum())
        v = float((c / n).max())
        if v > best[0]:
            best = (v, name)
    return best[1]


def generation(raw, name, sources):
    """(history item or file name, date of the recording)"""
    src = sources.get('files', {}).get(name)
    if src:
        item = src.split()[0]
        return item, item[:17]
    return name, time.strftime('%Y-%m-%d_%H%M%S', time.localtime(os.path.getmtime(os.path.join(raw, name))))


def read_sources(raw):
    p = os.path.join(raw, 'sources.json')
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def check(sc, folder, model, raw=None):
    """{line id: faults} and the report lines for the takes in folder."""
    takes = {}
    for r in sc.rows:
        p = os.path.join(folder, r['id'] + '.wav')
        if os.path.exists(p):
            y = load(p)
            takes[r['id']] = (y, profile(y))
    ref = {who: center([takes[r['id']][1] for r in sc.rows if r['speaker'] == who and r['id'] in takes])
           for who in {r['speaker'] for r in sc.rows if r['id'] in takes}}
    gen = {}
    if raw:
        src = read_sources(raw)
        tags = {who: c['tag'] for who, c in src.get('cast', {}).items()}
        cache = {}
        for r in sc.rows:
            if r['id'] not in takes or r['speaker'] not in tags:
                continue
            raws = {}
            for p in glob.glob(os.path.join(raw, tags[r['speaker']] + '*')):
                if p.endswith(('.mp3', '.wav')):
                    n = os.path.basename(p)
                    if n not in cache:
                        cache[n] = load(p)[::6]
                    raws[n] = cache[n]
            name = find_source(takes[r['id']][0], raws)
            if name:
                gen[r['id']] = (generation(raw, name, src)[0], name)
    faults, measures = {}, {}
    for r in sc.rows:
        i = r['id']
        if i not in takes:
            faults[i] = [('missing', 'no take')]
            continue
        y, prof = takes[i]
        faults[i], measures[i] = judge(sc, r, y, prof, ref[r['speaker']], recognise(model, y, r['text']))
    for c in chains(sc.rows):
        for a, b in zip(c, c[1:]):
            if a['id'] not in takes or b['id'] not in takes:
                continue
            for k, v in jumps(sc, a, takes[a['id']][1], b, takes[b['id']][1]).items():
                if abs(v) > JUMP[k][0]:
                    other = gen.get(a['id'], (0,))[0] != gen.get(b['id'], (0,))[0]
                    faults[b['id']].append(('jump', f'{k} jumps {v:+.1f} {JUMP[k][1]} from line {a["id"]} beyond the original'
                                            + (' (other generation)' if gen and other else '')))
    out = [f'{sc.sc["id"]}: {folder}', f'{"id":4} {"speaker":14} {"onset":>6} {"end":>6} {"abs st":>6} {"dist":>5}  source']
    for r in sc.rows:
        i, m = r['id'], measures.get(r['id'], {})
        f = lambda k, p: f'{m[k]:{p}}' if k in m else '-'
        out.append(f'{i:4} {r["speaker"][:14]:14} {f("onset_ms", "+.0f"):>6} {f("end_ms", "+.0f"):>6} {f("abs_st", "+.1f"):>6} '
                   f'{f("distance", ".2f"):>5}  {gen.get(i, ("", ""))[1]}{"  FAIL" if faults[i] else ""}')
        out += [f'       {k}: {msg}' for k, msg in faults[i]]
    for who in dict.fromkeys(r['speaker'] for r in sc.rows):
        st = [measures[r['id']]['abs_st'] for r in sc.rows if r['speaker'] == who and 'abs_st' in measures.get(r['id'], {})]
        if st and abs(np.median(st)) > ABS_PITCH_ST:
            out.append(f'WARNING {who}: the voice sits {abs(np.median(st)):.1f} semitones {"above" if np.median(st) > 0 else "below"} the original speaker')
    failed = [i for i, f in faults.items() if f]
    table = [i for i in failed if {k for k, _ in faults[i]} == {'onset'}]
    kinds = {}
    for f in faults.values():
        for k in {k for k, _ in f}:
            kinds[k] = kinds.get(k, 0) + 1
    redo = [i for i in failed if i not in table]
    out.append(f'{len(sc.rows)} lines, {len(sc.rows) - len(failed)} pass, {len(failed)} fail')
    out.append(f'record again ({len(redo)}): {", ".join(redo) or "none"}')
    out.append(f'only the start in lines.tsv is off ({len(table)}): {", ".join(table) or "none"}')
    out.append('lines per fault: ' + ', '.join(f'{k} {n}' for k, n in sorted(kinds.items(), key=lambda x: -x[1])))
    return faults, out


def load_model(name):
    import transcribe_clips  # noqa: F401  (adds the CUDA libraries)
    from faster_whisper import WhisperModel
    return WhisperModel(name, device='cuda', compute_type='float16')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('track')
    ap.add_argument('--lines', help='folder of the chosen takes (default: lines/ next to the recording)')
    ap.add_argument('--raw', help='folder of the recordings, to name the source of each line')
    ap.add_argument('--model', default='large-v3')
    ap.add_argument('--report')
    o = ap.parse_args()
    sc = Scene(o.scene, o.track)
    folder = o.lines or os.path.join(os.path.dirname(sc.sc['dubs'][0]['file']), 'lines')
    _, out = check(sc, folder, load_model(o.model), o.raw)
    print('\n'.join(out))
    if o.report:
        with open(o.report, 'w', encoding='utf-8', newline='\n') as f:
            f.write('\n'.join(out) + '\n')


if __name__ == '__main__':
    main()
