"""Finds which subtitle line is spoken when in a cutscene: local recogniser + the game's English text table.

    <venv python> tools/scene_lines.py <voice track .wav> <text table .json: {code: text}> --model <folder> [--from s] [--to s]

Prints one row per spoken run: start, end, level, pitch, best matching code, text. Transcripts are the game's text: never commit them.
"""
import argparse, difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import transcribe_clips  # noqa: F401  (adds the CUDA libraries)
from faster_whisper import WhisperModel
from assemble_lines import load, frame_rms, SR
from match_takes import pitch


def norm(t):
    return ' '.join(re.sub(r"[^a-z0-9 ]", '', re.sub(r'~[^~]*~|\[[^\]]*\]', ' ', t).lower().replace('’', "'")).split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('track')
    ap.add_argument('texts')
    ap.add_argument('--model', required=True)
    ap.add_argument('--from', dest='a', type=float, default=0)
    ap.add_argument('--to', dest='b', type=float, default=1e9)
    ap.add_argument('--gap', type=float, default=0.22)
    ap.add_argument('--db', type=float, default=-42)
    o = ap.parse_args()
    T = {k: norm(v) for k, v in json.load(open(o.texts, encoding='utf-8')).items()}
    x = load(o.track)
    e = frame_rms(x)
    on = np.nonzero(e > 10 ** (o.db / 20))[0]
    on = on[(on >= o.a * 100) & (on < o.b * 100)]
    m = WhisperModel(o.model, device='cuda', compute_type='float16')
    for r in np.split(on, np.nonzero(np.diff(on) > o.gap * 100)[0] + 1):
        if len(r) < 9:
            continue
        a, b = r[0] / 100, (r[-1] + 1) / 100
        y = x[int(max(0, a - .08) * SR):int((b + .12) * SR)]
        z = np.interp(np.arange(len(y) // 3) * 3, np.arange(len(y)), np.convolve(y, np.ones(3) / 3, 'same')).astype(np.float32)
        z /= max(.05, np.abs(z).max())
        s, _ = m.transcribe(np.concatenate([np.zeros(5000, np.float32), z, np.zeros(8000, np.float32)]), language='en', beam_size=5, condition_on_previous_text=False)
        t = ' '.join(g.text.strip() for g in s)
        w = norm(t)
        best = max(((difflib.SequenceMatcher(None, w, n).ratio(), k) for k, n in T.items() if n), default=(0, '')) if w else (0, '')
        p = pitch(y)
        p = p[p > 0]
        print(f'{a:7.2f} {b:7.2f} {20 * np.log10(e[r].max()):4.0f} {int(np.median(p)) if len(p) > 4 else 0:4d} {best[1] if best[0] > .6 else "-":8} {best[0]:.2f} {t}')


if __name__ == '__main__':
    main()
