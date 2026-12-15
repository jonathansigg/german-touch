"""Compares spoken takes with the original line by melody, loudness, pace and voice colour, to find the closest acting.

Everything is measured on this PC. Values are relative to the speaker's own average, so a different voice or a lower
register does not count; only how the line is played does. Used as a module:
    prof = profile(sound)                     # one line, 48 kHz mono
    ref = center([profile of every line of this speaker])
    d, parts = distance(prof_original, ref_original, prof_take, ref_takes)   # 0 = same acting
"""
import numpy as np

SR = 48000
DEC = 4                      # pitch is tracked at 12 kHz
FMIN, FMAX = 70.0, 480.0
WEIGHTS = dict(pitch=1.0, range=0.8, melody=1.2, level=0.8, dynamics=0.7, pace=0.8, colour=0.6)
SCALE = dict(pitch=2.5, range=3.0, melody=2.5, level=4.0, dynamics=5.0, pace=0.25, colour=4.0)


def pitch(x):
    """F0 per 10 ms in Hz, 0 where unvoiced: normalised autocorrelation, best path through the candidates."""
    k = np.hanning(2 * DEC + 1)
    y = np.convolve(x, k / k.sum(), 'same')[::DEC]
    sr, hop, win = SR // DEC, SR // DEC // 100, int(SR / DEC * 0.04)
    lo, hi = int(sr / FMAX), int(sr / FMIN)
    n = max(0, (len(y) - win - hi) // hop)
    if n < 3:
        return np.zeros(n)
    cands, loud = [], np.array([np.sqrt((y[i * hop:i * hop + win] ** 2).mean()) for i in range(n)])
    for i in range(n):
        a = y[i * hop:i * hop + win]
        a = a - a.mean()
        b = y[i * hop:i * hop + win + hi]
        c = np.correlate(b, a, 'valid')[:hi + 1]
        s = np.concatenate([[0], np.cumsum(b ** 2)])
        e = np.sqrt((s[win:win + hi + 1] - s[:hi + 1]) * (a ** 2).sum()) + 1e-12
        r = c / e
        p = [j for j in range(lo + 1, hi - 1) if r[j] > r[j - 1] and r[j] >= r[j + 1] and r[j] > 0.5]
        # a peak that also has one at half or a third of its lag is a multiple of the real period (creak, rough voice)
        sc = {j: r[j] - 0.0004 * j - 0.3 * any(abs(q - j / m) <= 0.04 * j / m + 1 and r[q] > 0.72 * r[j] for m in (2, 3) for q in p) for j in p}
        p = sorted(p, key=lambda j: -sc[j])[:6]
        cands.append([(0.0, 0.55)] + [(sr / j, sc[j]) for j in p] if loud[i] > loud.max() * 0.03 else [(0.0, 1.0)])
    cost, back = [[-s for _, s in cands[0]]], []
    for i in range(1, n):
        c, b = [], []
        for f, s in cands[i]:
            t = [cost[-1][j] + (0.15 if (f == 0) != (g == 0) else 0 if f == 0 else min(1.5, 2.0 * abs(np.log2(f / g))))
                 for j, (g, _) in enumerate(cands[i - 1])]
            j = int(np.argmin(t))
            c.append(t[j] - s)
            b.append(j)
        cost.append(c)
        back.append(b)
    j, out = int(np.argmin(cost[-1])), np.zeros(n)
    for i in range(n - 1, -1, -1):
        out[i] = cands[i][j][0]
        if i:
            j = back[i - 1][j]
    return out


def curve(t, v, points=12):
    g = np.linspace(0, 1, points)
    return np.interp(g, t, v)


def profile(x):
    f = SR // 100
    n = len(x) // f
    fr = x[:n * f].reshape(n, f)
    e = np.sqrt((fr ** 2).mean(1)) + 1e-9
    on = np.nonzero(e > e.max() * 10 ** (-30 / 20))[0]
    a, b = on[0], on[-1] + 1
    db = 20 * np.log10(e)
    f0 = pitch(x)
    i = np.nonzero(f0[a:b])[0]
    st = 12 * np.log2(f0[a:b][i] / 100) if len(i) > 4 else np.zeros(0)
    P = np.abs(np.fft.rfft(fr[on] * np.hanning(f), axis=1)) ** 2
    q = np.fft.rfftfreq(f, 1 / SR)
    colour = 10 * np.log10(P[:, (q > 1500) & (q < 5000)].sum() / P[:, (q > 80) & (q < 1000)].sum() + 1e-9)
    s = np.convolve(np.maximum(db[a:b], db.max() - 35), np.ones(5) / 5, 'same')
    return dict(len=(b - a) / 100, level=float(db[on].mean()), colour=float(colour),
                pitch=float(np.median(st)) if len(st) else None,
                range=float(np.percentile(st, 90) - np.percentile(st, 10)) if len(st) else None,
                melody=curve(i / max(1, b - a - 1), st - np.median(st)) if len(st) else None,
                dynamics=curve(np.linspace(0, 1, b - a), s - s.mean()))


def center(profs):
    m = lambda k: float(np.median([p[k] for p in profs if p[k] is not None]))
    return dict(pitch=m('pitch'), level=m('level'), colour=m('colour'))


def distance(a, ra, b, rb, room=None):
    """Distance of take b from original a; the parts are in units of what one clearly hears."""
    d = {}
    for k in ('pitch', 'level', 'colour'):
        if a[k] is not None and b[k] is not None:
            d[k] = abs((a[k] - ra[k]) - (b[k] - rb[k]))
    if a['pitch'] is not None and b['pitch'] is not None:
        d['range'] = abs(a['range'] - b['range'])
        d['melody'] = float(np.sqrt(((a['melody'] - b['melody']) ** 2).mean()))
    elif (a['pitch'] is None) != (b['pitch'] is None):
        d['melody'] = 2 * SCALE['melody']
    d['dynamics'] = float(np.sqrt(((a['dynamics'] - b['dynamics']) ** 2).mean()))
    d['pace'] = abs(np.log(b['len'] / a['len']))
    d = {k: min(3.0, v / SCALE[k]) for k, v in d.items()}
    total = np.sqrt(sum(WEIGHTS[k] * v ** 2 for k, v in d.items()) / sum(WEIGHTS[k] for k in d))
    if room and b['len'] > room * 1.12:          # would have to be sped up audibly
        total += 4 * (b['len'] / room - 1.12)
    return float(total), d
