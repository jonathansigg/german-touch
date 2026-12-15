"""Puts one audio file per line at its game time: one recording for the scene, plus its segments file.

    python -I tools/assemble_lines.py scenes/ch01-cs02/scene.json [--input input/ch01-cs02/lines] [--partial]

For voices recorded or generated line by line. Such files carry no game music, so align_dub.py cannot place them;
the times come from the scene's lines.tsv instead:
    id <tab> subtitle code <tab> speaker <tab> start <tab> end <tab> latest <tab> text <tab> direction
Each take is trimmed, brought to one level, and starts at `start`. One that would run past `latest` is sped up, pitch
kept, by at most --max-speed; beyond that it is an error (shorten the text or take it again).
Files are <id>.wav/.mp3/.flac/.ogg/.m4a in the input folder. --partial leaves missing takes silent.

In scene.json, "lines" names the table, and "line_repeats" copies a span the game has twice on its track:
[{"from": s, "to": s, "shift": s}]. "dub_spans" ([[from, to], ...]) limits the dub to these spans, where other voices
between the lines must stay (without it: from the first line to the last). Writes the recording of dubs[0].file and the segments of dubs[0].segments.
"""
import argparse, csv, json, os, subprocess, wave
import numpy as np

SR = 48000
EXT = ('.wav', '.flac', '.mp3', '.ogg', '.m4a')
LEAD = 0.2          # silence kept around the first and last line
LEVEL_DB = -20.0    # speech level of every take; place_dub.py matches it to the game afterwards


def read_lines(path):
    rows = []
    with open(path, encoding='utf-8', newline='') as f:
        for r in csv.reader((l for l in f if l.strip() and not l.startswith('#')), delimiter='\t', quoting=csv.QUOTE_NONE):
            if len(r) != 8:
                raise SystemExit(f'{path}: 8 columns expected, got {len(r)}: {r}')
            rows.append(dict(id=r[0], code=r[1], speaker=r[2], start=float(r[3]), end=float(r[4]),
                             latest=float(r[5]), text=r[6], direction=r[7]))
    for a, b in zip(rows, rows[1:]):
        if not a['start'] < a['latest'] <= b['start']:
            raise SystemExit(f'{path}: line {a["id"]} overlaps {b["id"]}')
    if len({r['id'] for r in rows}) != len(rows):
        raise SystemExit(f'{path}: an id is used twice')
    return rows


def load(path, speed=1.0):
    args = ['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(SR)]
    if speed != 1.0:
        args += ['-af', f'atempo={speed:.5f}']
    raw = subprocess.run(args + ['-f', 'f32le', '-'], check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def frame_rms(x):
    f = SR // 100
    n = len(x) // f
    return np.sqrt((x[:n * f].reshape(n, f) ** 2).mean(1)) if n else np.zeros(0)


def trim(x, rel_db=-38, pad=0.02):
    """Cuts the silence around the speech, relative to the loudest 10 ms."""
    e = frame_rms(x)
    if not len(e) or e.max() < 1e-4:
        return x[:0]
    on = np.nonzero(e > e.max() * 10 ** (rel_db / 20))[0]
    a = max(0, int((on[0] / 100 - pad) * SR))
    return x[a:int(((on[-1] + 1) / 100 + pad) * SR)]


def level(x):
    e = frame_rms(x)
    act = e[e > e.max() * 10 ** (-25 / 20)]
    x = x * 10 ** (LEVEL_DB / 20) / np.sqrt((act ** 2).mean())
    peak = np.abs(x).max()
    return x * min(1.0, 0.89 / peak)


def find(folder, line_id):
    hits = [os.path.join(folder, line_id + e) for e in EXT if os.path.exists(os.path.join(folder, line_id + e))]
    if len(hits) > 1:
        raise SystemExit(f'several files for line {line_id}: {", ".join(map(os.path.basename, hits))}')
    return hits[0] if hits else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('scene')
    ap.add_argument('--input', help='folder of the takes (default: lines/ next to the recording)')
    ap.add_argument('--max-speed', type=float, default=1.15)
    ap.add_argument('--partial', action='store_true')
    a = ap.parse_args()
    sc = json.load(open(a.scene, encoding='utf-8'))
    scene_dir = os.path.dirname(os.path.abspath(a.scene))
    dub = sc['dubs'][0]
    folder = a.input or os.path.join(os.path.dirname(dub['file']), 'lines')
    rows = read_lines(os.path.join(scene_dir, sc['lines']))
    t0 = round(rows[0]['start'] - LEAD, 3)
    t1 = round(rows[-1]['latest'] + LEAD, 3)
    out = np.zeros(int(round((t1 - t0) * SR)))
    missing, errors = [], []
    print(f'{"id":4} {"speaker":10} {"start":>6} {"take":>5} {"room":>5}  note')
    for r in rows:
        path = find(folder, r['id'])
        if not path:
            missing.append(r['id'])
            continue
        x = trim(load(path))
        if not len(x):
            errors.append(f'{r["id"]}: silent file')
            continue
        room, dur, note = r['latest'] - r['start'], len(x) / SR, ''
        if dur > room:
            speed = dur / room * 1.01
            if speed > a.max_speed:
                errors.append(f'{r["id"]}: {dur:.2f} s for {room:.2f} s of room (would need speed x{speed:.2f})')
                continue
            x = trim(load(path, speed))[:int(room * SR)]
            note = f'sped up x{speed:.2f}'
        x = level(x)
        k = min(int(0.005 * SR), len(x) // 2)
        x[:k] *= np.linspace(0, 1, k)
        x[-k:] *= np.linspace(1, 0, k)
        p = int(round((r['start'] - t0) * SR))
        out[p:p + len(x)] += x
        print(f'{r["id"]:4} {r["speaker"]:10} {r["start"]:6.2f} {dur:5.2f} {room:5.2f}  {note}')
    if missing:
        print(f'missing: {", ".join(missing)}')
    for e in errors:
        print(f'ERROR {e}')
    if errors or (missing and not a.partial) or len(missing) == len(rows):
        raise SystemExit('nothing written')

    segs = [dict(rec_start=round(s['from'] - t0, 3), rec_end=round(s['to'] - t0, 3), offset=round(t0 + s['shift'], 5),
                 game_start=round(s['from'] + s['shift'], 5), game_end=round(s['to'] + s['shift'], 5))
            for s in sc.get('line_repeats', [])]
    for s0, s1 in sc.get('dub_spans', [[t0, t1]]):
        s0, s1 = max(s0, t0), min(s1, t1)
        segs.append(dict(rec_start=round(s0 - t0, 3), rec_end=round(s1 - t0, 3), offset=t0, game_start=s0, game_end=s1))
    os.makedirs(os.path.dirname(dub['file']) or '.', exist_ok=True)
    with wave.open(dub['file'], 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(np.round(np.clip(out, -1, 1) * 32767).astype(np.int16).tobytes())
    with open(os.path.join(scene_dir, dub['segments']), 'w', encoding='utf-8', newline='\n') as f:
        json.dump(segs, f, indent=1)
        f.write('\n')
    print(f'{len(rows) - len(missing)} takes: {dub["file"]} ({t1 - t0:.1f} s, game {t0}-{t1} s), {dub["segments"]}')


if __name__ == '__main__':
    main()
