"""Cuts one long take of a speaker into the line files of a scene, at its longest pauses.

    python -I tools/split_takes.py scenes/ch01-cs02/scene.json <speaker> <take> <output folder>

For voices made in one go, all lines of a speaker in order with a long pause between them: the pace and tone stay the
same from line to line. Warns when the pauses between lines are not clearly longer than those inside lines.
"""
import json, os, sys, wave
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from assemble_lines import SR, frame_rms, load, read_lines


def main(scene, speaker, take, out):
    sc = json.load(open(scene, encoding='utf-8'))
    ids = [r['id'] for r in read_lines(os.path.join(os.path.dirname(os.path.abspath(scene)), sc['lines']))
           if r['speaker'].lower() == speaker.lower()]
    if len(ids) < 2:
        raise SystemExit(f'fewer than two lines for speaker {speaker}')
    x = load(take)
    e = frame_rms(x)
    on = np.nonzero(e > e.max() * 0.01)[0]
    gaps = np.diff(on)
    order = np.argsort(gaps)[::-1]
    used, rest = gaps[order[len(ids) - 2]] / 100, gaps[order[len(ids) - 1]] / 100
    if used < 1.5 * rest:
        print(f'warning: shortest pause between lines {used:.2f} s, longest inside a line {rest:.2f} s: check the cuts')
    os.makedirs(out, exist_ok=True)
    for i, run in zip(ids, np.split(on, np.sort(order[:len(ids) - 1]) + 1)):
        y = x[max(0, int((run[0] / 100 - 0.05) * SR)):int((run[-1] / 100 + 0.08) * SR)]
        with wave.open(os.path.join(out, f'{i}.wav'), 'wb') as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(np.round(np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
        print(f'{i}: {run[0] / 100:.2f}-{(run[-1] + 1) / 100:.2f} s')


if __name__ == '__main__':
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
