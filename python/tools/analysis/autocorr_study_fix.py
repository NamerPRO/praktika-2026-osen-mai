#!/usr/bin/env python3
"""Дельта к tools/autocorr_study.py после анализа его результатов.

1. Исправление бага блочного бутстрэпа: реплики с дублированными точками дают
   пары с dt=0 (inf-наклоны) -> медиана NaN -> покрытие 0.0. Фикс: пары с
   dt<=0 исключаются из каждой реплики (nanmedian), как и требует метод.
2. Часть C в жёстком режиме: sigma=8 (шум сопоставим с 2xполом роста) -
   проверка, при каких условиях вообще возможен ложный сброс.
3. Достройка сетки до phi=0.9 (реальные ряды показали phi_hat1=0.86-0.96).
4. Сверка исправленного бутстрэпа по покрытию (n=8,16; phi=0,0.5,0.8).
"""
import numpy as np
from scipy.stats import norm

RNG = np.random.default_rng(20261128)
FLOOR = 10.0
TRIALS = 3000
BLOCK = 3
REPS = 200


def ts_slope(t, y):
    n = len(t)
    i, j = np.triu_indices(n, 1)
    return np.median((y[j] - y[i]) / (t[j] - t[i]))


def sen_ci(t, y, inflate=1.0, alpha=0.05):
    n = len(t)
    i, j = np.triu_indices(n, 1)
    slopes = np.sort((y[j] - y[i]) / (t[j] - t[i]))
    N = len(slopes)
    C = norm.ppf(1 - alpha / 2) * np.sqrt(n * (n - 1) * (2 * n + 5) / 18.0) * inflate
    C = min(C, N - 2)
    M1 = max(1, int(round((N - C) / 2)))
    M2 = min(N, int(round((N + C) / 2)) + 1)
    if M1 >= M2:
        M1, M2 = 1, N
    return slopes[M1 - 1], slopes[M2 - 1]


def phi_hat1(t, y):
    b = ts_slope(t, y)
    e = y - b * t
    return float(np.sum(e[:-1] * e[1:]) / np.sum(e * e))


def block_boot_ci_fixed(t, y, L=BLOCK, reps=REPS, alpha=0.05):
    """Кюнш с заворотом; ИСПРАВЛЕНИЕ: пары с dt<=0 исключаются (nanmedian)."""
    n = len(t)
    nblk = int(np.ceil(n / L))
    all_idx = (np.arange(n)[:, None] + np.arange(L)[None, :]) % n
    reps_starts = RNG.choice(n, size=(reps, nblk))
    idx = all_idx[reps_starts].reshape(reps, nblk * L)[:, :n]
    ts_ = t[idx]
    ys_ = y[idx]
    ii, jj = np.triu_indices(n, 1)
    dt = ts_[:, jj] - ts_[:, ii]
    slopes = np.where(dt > 0, (ys_[:, jj] - ys_[:, ii]) / np.where(dt > 0, dt, 1.0), np.nan)
    meds = np.nanmedian(slopes, axis=1)
    meds = meds[~np.isnan(meds)]
    if len(meds) < 10:
        return -np.inf, np.inf   # реплик не выжило - консервативно неопределённо
    return np.percentile(meds, [100 * alpha / 2, 100 * (1 - alpha / 2)])


def _ar1(n, phi, sigma):
    if phi <= 0:
        return RNG.normal(0, sigma, n)
    from scipy.signal import lfilter
    e0 = sigma * RNG.normal()
    w = RNG.normal(0, sigma * np.sqrt(1 - phi ** 2), max(n - 1, 0))
    zi = np.array([phi * e0])
    rest, _ = lfilter([1.0], [1.0, -phi], w, zi=zi)
    return np.concatenate([[e0], rest])[:n]


def grid(n):
    return np.cumsum(RNG.exponential(120.0, n))


def state(bL, bU, T, floor=FLOOR):
    lo, hi = bL * T, bU * T
    if lo > floor:
        return 'GROWTH'
    if hi < -floor:
        return 'DECLINE'
    if lo >= -floor and hi <= floor:
        return 'FLAT'
    if hi <= floor:
        return 'RULED_OUT'
    return 'UNRESOLVED'


QUIET = ('FLAT', 'RULED_OUT')


def part_b3():
    print('=== B3: ИСПРАВЛЕННЫЙ бутстрэп (dt>0), покрытие 95% ДИ, сетка exp ===')
    print('%-4s %5s | %9s %9s %9s | %9s' % ('n', 'phi', 'C0', 'C2plug', 'C3fix', 'ширина C3'))
    for n in (8, 16):
        for phi in (0.0, 0.5, 0.8, 0.9):
            T = (n - 1) * 120.0
            b = 0.1
            hits = {'C0': 0, 'C2': 0, 'C3': 0}
            w3 = []
            for _ in range(TRIALS):
                t = grid(n)
                y = b * t + _ar1(n, phi, 3.0)
                lo, hi = sen_ci(t, y)
                hits['C0'] += lo <= b <= hi
                ph = phi_hat1(t, y)
                infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
                lo, hi = sen_ci(t, y, inflate=infl)
                hits['C2'] += lo <= b <= hi
                lo, hi = block_boot_ci_fixed(t, y)
                hits['C3'] += lo <= b <= hi
                w3.append(hi - lo)
            print('%-4d %5.1f | %9.3f %9.3f %9.3f | %9.3f' %
                  (n, phi, hits['C0'] / TRIALS, hits['C2'] / TRIALS,
                   hits['C3'] / TRIALS, float(np.median(w3))))


def part_c_hard():
    print('\n=== C-HARD: P(ложный сброс | рост 2xпола), sigma=8 (жёсткий шум) ===')
    print('%-4s %5s | %9s %9s %9s %9s %9s' % ('n', 'phi', 'C0', 'C1gate', 'C2plug', 'C3fix', 'C5=g+C2'))
    for n in (8, 16):
        for phi in (0.0, 0.5, 0.8, 0.9):
            T = (n - 1) * 120.0
            b = 2 * FLOOR / T
            res = {'C0': 0, 'C1': 0, 'C2': 0, 'C3': 0, 'C5': 0}
            for _ in range(TRIALS):
                t = grid(n)
                y = b * t + _ar1(n, phi, 8.0)
                ph = phi_hat1(t, y)
                gate = abs(ph) > 0.3
                lo, hi = sen_ci(t, y)
                res['C0'] += state(lo, hi, T) in QUIET
                res['C1'] += (state(lo, hi, T) in QUIET) and not gate
                infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
                lo2, hi2 = sen_ci(t, y, inflate=infl)
                res['C2'] += state(lo2, hi2, T) in QUIET
                c3 = block_boot_ci_fixed(t, y)
                res['C3'] += state(c3[0], c3[1], T) in QUIET
                res['C5'] += (state(lo2, hi2, T) in QUIET) and not gate
            print('%-4d %5.1f | %9.3f %9.3f %9.3f %9.3f %9.3f' %
                  (n, phi, *(res[k] / TRIALS for k in ('C0', 'C1', 'C2', 'C3', 'C5'))))


def part_b_phi09():
    print('\n=== B-EXT: phi=0.9 (реальный диапазон), покрытие C0/C2plug, n=16,24 ===')
    for n in (16, 24):
        T = (n - 1) * 120.0
        b = 0.1
        hits = {'C0': 0, 'C2': 0}
        widths = {'C0': [], 'C2': []}
        for _ in range(TRIALS):
            t = grid(n)
            y = b * t + _ar1(n, 0.9, 3.0)
            lo, hi = sen_ci(t, y)
            hits['C0'] += lo <= b <= hi
            widths['C0'].append(hi - lo)
            ph = phi_hat1(t, y)
            infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
            lo, hi = sen_ci(t, y, inflate=infl)
            hits['C2'] += lo <= b <= hi
            widths['C2'].append(hi - lo)
        print('n=%d phi=0.9: C0=%7.3f (w=%8.4f)  C2plug=%7.3f (w=%8.4f)' %
              (n, hits['C0'] / TRIALS, float(np.median(widths['C0'])),
               hits['C2'] / TRIALS, float(np.median(widths['C2']))))


if __name__ == '__main__':
    part_b3()
    part_c_hard()
    part_b_phi09()
