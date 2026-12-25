#!/usr/bin/env python3
"""Задача 1 рецензии attempt-4: доводка математической проверки C2.

X1: анатомия ширины C2 при phi=0.8/0.9 — распределение phi_hat1, множителя,
    доля вырожденных интервалов (C_inflated >= N-2 -> [min,max]); объяснение x36.
X2: b=0 — ложное подтверждение роста P(GROWTH_CONFIRMED|b=0) и компромисс
    (подтверждение/сброс/неопределённость) для C0 vs C2; рост 2xпола — мощность.
X3: форма распределения ошибок: гаусс vs t(3) vs uniform (n=16, phi=0.5).
X4: корреляция по фактическому интервалу времени: exp(-dt/tau), tau=120/360 c.
Все вероятности — с 95% ДИ Вильсона (Монте-Карло), испытаний 5000.
"""
import numpy as np
from scipy.stats import norm, t as tdist

RNG = np.random.default_rng(20261128)
FLOOR = 10.0
TRIALS = 5000


def ts_slope(t, y):
    n = len(t)
    i, j = np.triu_indices(n, 1)
    return np.median((y[j] - y[i]) / (t[j] - t[i]))


def sen_ci_parts(t, y, inflate=1.0, alpha=0.05):
    """Возвращает (bL, bU, N, C_inflated, degenerate)."""
    n = len(t)
    i, j = np.triu_indices(n, 1)
    slopes = np.sort((y[j] - y[i]) / (t[j] - t[i]))
    N = len(slopes)
    C = norm.ppf(1 - alpha / 2) * np.sqrt(n * (n - 1) * (2 * n + 5) / 18.0) * inflate
    degen = C >= N - 2
    C = min(C, N - 2)
    M1 = max(1, int(round((N - C) / 2)))
    M2 = min(N, int(round((N + C) / 2)) + 1)
    if M1 >= M2:
        M1, M2 = 1, N
    return slopes[M1 - 1], slopes[M2 - 1], N, C, degen


def phi_hat1(t, y):
    b = ts_slope(t, y)
    e = y - b * t
    return float(np.sum(e[:-1] * e[1:]) / np.sum(e * e))


def _ar1(n, phi, sigma):
    if phi <= 0:
        return RNG.normal(0, sigma, n)
    from scipy.signal import lfilter
    e0 = sigma * RNG.normal()
    w = RNG.normal(0, sigma * np.sqrt(1 - phi ** 2), max(n - 1, 0))
    zi = np.array([phi * e0])
    rest, _ = lfilter([1.0], [1.0, -phi], w, zi=zi)
    return np.concatenate([[e0], rest])[:n]


def noise(n, sigma, kind):
    if kind == 'gauss':
        return RNG.normal(0, sigma, n)
    if kind == 't3':
        return RNG.standard_t(3, n) * sigma / np.sqrt(3.0 / (3.0 - 2.0))
    if kind == 'uniform':
        return RNG.uniform(-np.sqrt(3) * sigma, np.sqrt(3) * sigma, n)
    raise ValueError(kind)


def noise_gp_expdt(t, sigma, tau):
    """Гауссовский процесс с Corr(e_i,e_j)=exp(-|t_i-t_j|/tau)."""
    n = len(t)
    D = np.abs(t[:, None] - t[None, :])
    K = sigma ** 2 * np.exp(-D / tau)
    L = np.linalg.cholesky(K + 1e-12 * np.eye(n))
    return L @ RNG.normal(0, 1, n)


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


def wilson(k, nn):
    if nn == 0:
        return (0.0, 1.0)
    p = k / nn
    z = 1.959964
    d = 1 + z * z / nn
    c = p + z * z / (2 * nn)
    h = z * np.sqrt(p * (1 - p) / nn + z * z / (4 * nn * nn))
    return ((c - h) / d, (c + h) / d)


def wline(tag, k, nn):
    lo, hi = wilson(k, nn)
    return '%s=%7.4f [%.4f, %.4f]' % (tag, k / nn, lo, hi)


def x1():
    print('=== X1: анатомия ширины C2 (объяснение x36) ===')
    for phi in (0.8, 0.9):
        for n in (8, 16):
            T = (n - 1) * 120.0
            phs, mults, deg_frac = [], [], 0
            wratio_deg, wratio_nodeg = [], []
            for _ in range(TRIALS):
                t = grid(n)
                y = 0.1 * t + _ar1(n, phi, 3.0)
                ph = phi_hat1(t, y)
                phs.append(ph)
                infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
                mults.append(infl)
                lo0, hi0, N, C0, _ = sen_ci_parts(t, y)
                lo2, hi2, N, C2, deg = sen_ci_parts(t, y, inflate=infl)
                deg_frac += deg
                wr = (hi2 - lo2) / (hi0 - lo0)
                (wratio_deg if deg else wratio_nodeg).append(wr)
            phs = np.array(phs); mults = np.array(mults)
            print('phi=%.1f n=%d: phi_hat1: med=%.3f P5=%.3f P95=%.3f max=%.3f | >0.8: %.3f >0.9: %.3f' %
                  (phi, n, np.median(phs), np.percentile(phs, 5), np.percentile(phs, 95), phs.max(),
                   np.mean(phs > 0.8), np.mean(phs > 0.9)))
            print('           множитель: med=%.2f P95=%.2f | доля вырожденных (C>=N-2 -> [min,max]): %.3f' %
                  (np.median(mults), np.percentile(mults, 95), deg_frac / TRIALS))
            for tag, arr in (('невырожденные', wratio_nodeg), ('вырожденные', wratio_deg)):
                if arr:
                    print('           ширина C2/C0, %-14s: мед=%.1fx  P95=%.1fx' %
                          (tag, np.median(arr), np.percentile(arr, 95)))


def x2():
    print('\n=== X2: b=0 (ложное подтверждение роста) и компромисс, sigma=3 ===')
    for n in (8, 16):
        T = (n - 1) * 120.0
        for phi in (0.0, 0.5, 0.9):
            for b in (0.0, 2 * FLOOR / T):
                cnt = {'C0': {'G': 0, 'Q': 0, 'U': 0}, 'C2': {'G': 0, 'Q': 0, 'U': 0}}
                for _ in range(TRIALS):
                    t = grid(n)
                    y = b * t + _ar1(n, phi, 3.0)
                    ph = phi_hat1(t, y)
                    infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
                    for tag, inf in (('C0', 1.0), ('C2', infl)):
                        lo, hi, *_ = sen_ci_parts(t, y, inflate=inf)
                        st = state(lo, hi, T)
                        cnt[tag]['G' if st == 'GROWTH' else 'Q' if st in ('FLAT', 'RULED_OUT') else 'U'] += 1
                print('n=%d phi=%.1f b*T=%4.0f: C0: %s %s %s | C2: %s %s %s' %
                      (n, phi, b * T,
                       wline('GROWTH', cnt['C0']['G'], TRIALS),
                       wline('quiet', cnt['C0']['Q'], TRIALS),
                       wline('UNRES', cnt['C0']['U'], TRIALS),
                       wline('GROWTH', cnt['C2']['G'], TRIALS),
                       wline('quiet', cnt['C2']['Q'], TRIALS),
                       wline('UNRES', cnt['C2']['U'], TRIALS)))


def x3():
    print('\n=== X3: форма распределения ошибок (n=16, phi=0.5, покрытие C0/C2) ===')
    for kind in ('gauss', 't3', 'uniform'):
        hits = {'C0': 0, 'C2': 0}
        w = {'C0': [], 'C2': []}
        n = 16
        T = (n - 1) * 120.0
        b = 0.1
        for _ in range(TRIALS):
            t = grid(n)
            y = b * t + noise(n, 3.0, kind)
            ph = phi_hat1(t, y)
            infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
            lo, hi, *_ = sen_ci_parts(t, y)
            hits['C0'] += lo <= b <= hi
            w['C0'].append(hi - lo)
            lo, hi, *_ = sen_ci_parts(t, y, inflate=infl)
            hits['C2'] += lo <= b <= hi
            w['C2'].append(hi - lo)
        print('%-8s: C0=%7.3f (w=%7.4f)  C2=%7.3f (w=%7.4f)' %
              (kind, hits['C0'] / TRIALS, float(np.median(w['C0'])),
               hits['C2'] / TRIALS, float(np.median(w['C2']))))


def x4():
    print('\n=== X4: корреляция по фактическому dt: exp(-dt/tau), n=16, b=0.1 ===')
    for tau in (120.0, 360.0):
        hits = {'C0': 0, 'C2': 0}
        w = {'C0': [], 'C2': []}
        phs = []
        n = 16
        T = (n - 1) * 120.0
        b = 0.1
        for _ in range(TRIALS):
            t = grid(n)
            y = b * t + noise_gp_expdt(t, 3.0, tau)
            ph = phi_hat1(t, y)
            phs.append(ph)
            infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
            lo, hi, *_ = sen_ci_parts(t, y)
            hits['C0'] += lo <= b <= hi
            w['C0'].append(hi - lo)
            lo, hi, *_ = sen_ci_parts(t, y, inflate=infl)
            hits['C2'] += lo <= b <= hi
            w['C2'].append(hi - lo)
        phs = np.array(phs)
        print('tau=%5.0fs: C0=%7.3f (w=%7.4f)  C2=%7.3f (w=%7.4f) | phi_hat1 med=%.3f P95=%.3f' %
              (tau, hits['C0'] / TRIALS, float(np.median(w['C0'])),
               hits['C2'] / TRIALS, float(np.median(w['C2'])),
               np.median(phs), np.percentile(phs, 95)))


if __name__ == '__main__':
    x1()
    x2()
    x3()
    x4()
