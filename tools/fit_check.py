"""Estimates, before anything is recorded, whether each German line fits its window.

    python -I tools/fit_check.py <scene> [--speaker Cal] [--max-speed 1.15] [--safety 1.2] [--tsv [fit.tsv]]
                                 [--game "<game folder>"] [--calibrate] [--input input] [--scenes scenes]

<scene> is a scene id (scenes/<id>/lines.tsv, window = latest - start) or a path to a lines.tsv or clips.tsv. For clips.tsv
the window is the room of the original clip after its first speech (needs --game; without it the clips are skipped).

The estimate is the syllables of the text (vowel groups) divided by the speaker's speaking rate, measured on the takes
chosen so far (input/<scene>/lines/<id>.wav against the scene's text; speakers without takes get the median of all),
plus a pause per inner punctuation mark, times --safety. A line is TOO LONG when the sped-up take would pass --max-speed
(the limit of assemble_lines.py and replace_clips.py, which include their own 1 % margin).
--calibrate compares the estimate with the real take lengths, each line judged with its own take left out.
"""
import argparse, glob, json, os, re, statistics, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PAUSE = 0.12       # seconds added per inner comma, dash or ellipsis
TAIL = 0.20        # seconds of breath and attack around any line
HIATUS = ('ia', 'io', 'ua', 'eo', 'ea', 'oe', 'ue')


def syllables(text):
    n = 0
    for run in re.findall(r'[aeiouyäöü]+', text.lower()):
        n += 2 if len(run) == 2 and run in HIATUS else 1
    return max(n, 1)


def pauses(text):
    inner = re.sub(r'[\s.!?…]+$', '', text)
    return len(re.findall(r'[,;:–—]|\.\.\.|…|\s-\s', inner))


def read_rows(path):
    """Rows of a lines.tsv or clips.tsv: dict(id, speaker, text, window) with window None where it is not known."""
    rows, clips = [], os.path.basename(path).startswith('clips')
    for line in open(path, encoding='utf-8'):
        if not line.strip() or line.startswith('#'):
            continue
        c = line.rstrip('\n').split('\t')
        if clips:
            if len(c) >= 7:
                rows.append(dict(id=c[0], speaker=c[5], text=c[6], window=None, clip=c[1:4], direction=c[7] if len(c) > 7 else ''))
        else:
            rows.append(dict(id=c[0], speaker=c[2], text=c[6], window=float(c[5]) - float(c[3]), direction=c[7] if len(c) > 7 else ''))
    return rows


def scene_file(scene, scenes):
    if os.path.isfile(scene):
        return scene
    for name in ('lines.tsv', 'clips.tsv'):
        p = os.path.join(scenes, scene, name)
        if os.path.isfile(p):
            return p
    raise SystemExit(f'{scene}: no lines.tsv or clips.tsv')


def clip_windows(rows, game):
    """Room of each clip after the start of its English speech, in seconds."""
    import numpy as np
    import opus_ct as O
    from awc_extract import opus_packets
    from replace_clips import find_clip, speech
    for r in rows:
        rpf, bank, clip = r['clip']
        with open(os.path.join(game, rpf), 'rb') as f:
            where, samples = find_clip(f, int(bank, 0), int(clip, 16))
            f.seek(int(bank, 0) + where[0x55][0])
            data = f.read(where[0x55][1])
        old = O.decode(opus_packets(data, 0, len(data)))[:samples] / 32768
        r['window'] = (samples - speech(old)[0]) / 48000


def take_seconds(path, cache):
    """Length of a take without its silence; cached in a json file next to the takes, keyed by size and time."""
    from assemble_lines import SR, load, trim
    st = os.stat(path)
    key = f'{path} {st.st_size} {int(st.st_mtime)}'
    if key not in cache:
        cache[key] = len(trim(load(path))) / SR
    return cache[key]


def measured(scenes, inp):
    """[(speaker, scene, id, text, seconds)] of every chosen take found under input/."""
    out, file = [], os.path.join(inp, '.take_seconds.json')
    cache = json.load(open(file)) if os.path.exists(file) else {}
    for tsv in sorted(glob.glob(os.path.join(scenes, '*', 'lines.tsv'))):
        scene = os.path.basename(os.path.dirname(tsv))
        for r in read_rows(tsv):
            for p in glob.glob(os.path.join(inp, scene, 'lines', r['id'] + '.*')):
                out.append((r['speaker'], scene, r['id'], r['text'], take_seconds(p, cache)))
                break
    if os.path.isdir(inp):
        json.dump(cache, open(file, 'w'), indent=0)
    return out


def spend(text):
    """Seconds of speech the text asks for, as syllables plus pauses at the nominal rate of one."""
    return syllables(text), pauses(text)


def rates(data, skip=None):
    """{speaker: syllables per second}, with '*' for the median over everyone. skip leaves one take out."""
    by = {}
    for sp, scene, i, text, sec in data:
        if (scene, i) == skip:
            continue
        syl, p = spend(text)
        sec -= TAIL + PAUSE * p
        if sec > .2:
            by.setdefault(sp, []).append(syl / sec)
    r = {sp: statistics.median(v) for sp, v in by.items() if len(v) >= 3}
    r['*'] = statistics.median(x for v in by.values() for x in v) if by else 4.8
    return r


def estimate(text, rate, safety):
    syl, p = spend(text)
    return (syl / rate + TAIL + PAUSE * p) * safety


def check(rows, rate_table, max_speed=1.15, safety=1.1):
    """Adds est, ratio, flag and max_syl to each row that has a window."""
    for r in rows:
        rate = rate_table.get(r['speaker'], rate_table['*'])
        r['rate'], r['syl'], r['own'] = rate, syllables(r['text']), r['speaker'] in rate_table
        if r['window'] is None:
            r.update(est=None, ratio=None, flag='NO WINDOW', max_syl=None)
            continue
        r['est'] = estimate(r['text'], rate, safety)
        r['ratio'] = r['est'] / r['window']
        r['flag'] = 'TOO LONG' if r['ratio'] * 1.01 > max_speed else ''
        r['max_syl'] = max(int((r['window'] * max_speed / 1.01 / safety - TAIL - PAUSE * pauses(r['text'])) * rate), 1)
    return rows


def table(rows):
    print(f'{"id":6} {"speaker":10} {"win":>5} {"est":>5} {"x":>5} {"syl":>4} {"max":>4}  flag      text')
    for r in rows:
        e = '-' if r['est'] is None else f'{r["est"]:.2f}'
        x = '-' if r['ratio'] is None else f'{r["ratio"]:.2f}'
        w = '-' if r['window'] is None else f'{r["window"]:.2f}'
        m = '-' if r['max_syl'] is None else str(r['max_syl'])
        print(f'{r["id"]:6} {r["speaker"][:10]:10} {w:>5} {e:>5} {x:>5} {r["syl"]:>4} {m:>4}  {r["flag"]:9} {r["text"]}')


def write_tsv(rows, path):
    with open(path, 'w', encoding='utf-8') as f:
        f.write('# id\tspeaker\twindow_s\testimate_s\tratio\tsyllables\tmax_syllables\tflag\ttext\n')
        for r in rows:
            f.write('\t'.join('' if v is None else (f'{v:.2f}' if isinstance(v, float) else str(v)) for v in
                              (r['id'], r['speaker'], r['window'], r['est'], r['ratio'], r['syl'], r['max_syl'], r['flag'], r['text'])) + '\n')


def calibrate(data, rate_table, safety, only=None):
    errs, by = [], {}
    for sp, scene, i, text, sec in data:
        if only and sp != only:
            continue
        own = rates(data, skip=(scene, i))
        e = estimate(text, own.get(sp, own['*']), 1.0)
        errs.append((e - sec) / sec)
        by.setdefault(sp, []).append((e - sec) / sec)
    print(f'{len(errs)} takes, estimate without safety factor against the real length (each take left out of its own rate):')
    for sp, v in sorted(by.items()):
        print(f'  {sp:12} n={len(v):3}  rate {rate_table.get(sp, rate_table["*"]):.2f} syl/s  mean error {statistics.mean(v) * 100:+5.1f} %  mean |error| {statistics.mean(abs(x) for x in v) * 100:4.1f} %  worst under {min(v) * 100:+5.1f} %')
    e = [x for v in by.values() for x in v]
    print(f'all: mean error {statistics.mean(e) * 100:+.1f} %, mean |error| {statistics.mean(abs(x) for x in e) * 100:.1f} %, median |error| {statistics.median(abs(x) for x in e) * 100:.1f} %')
    for k in (1.0, 1.1, 1.2, 1.3, 1.4):
        print(f'  --safety {k}: {sum(1 for x in e if (1 + x) * k >= 1) * 100 / len(e):.0f} % of the takes were not longer than the estimate')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('--speaker')
    ap.add_argument('--max-speed', type=float, default=1.15)
    ap.add_argument('--safety', type=float, default=1.2)
    ap.add_argument('--tsv', nargs='?', const='', help='write fit.tsv (default input/<scene>/fit.tsv)')
    ap.add_argument('--game')
    ap.add_argument('--calibrate', action='store_true')
    ap.add_argument('--input', default='input')
    ap.add_argument('--scenes', default='scenes')
    a = ap.parse_args()
    data = measured(a.scenes, a.input)
    table_ = rates(data)
    if a.calibrate:
        calibrate(data, table_, a.safety, a.speaker)
        return
    path = scene_file(a.scene, a.scenes)
    rows = [r for r in read_rows(path) if not a.speaker or r['speaker'] == a.speaker]
    if os.path.basename(path).startswith('clips') and a.game:
        clip_windows(rows, a.game)
    check(rows, table_, a.max_speed, a.safety)
    table(rows)
    bad = [r for r in rows if r['flag'] == 'TOO LONG']
    print(f'{len(bad)} of {len(rows)} lines too long' + ('' if all(r['own'] for r in rows) else '; rate of speakers without takes is the median of all'))
    if a.tsv is not None:
        write_tsv(rows, a.tsv or os.path.join(a.input, os.path.basename(os.path.dirname(os.path.abspath(path))), 'fit.tsv'))


if __name__ == '__main__':
    main()
