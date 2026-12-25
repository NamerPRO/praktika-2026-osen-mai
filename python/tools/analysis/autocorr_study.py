#!/usr/bin/env python3
"""Автокорреляционное исследование ДИ Сена — задание рецензии attempt-3 (§7).

База tools/sen_ci_sim.py сохранена нетронутой; здесь — расширение:
  Часть A: надёжность оценки phi_hat1 (гейт CI_AUTOCORR_SUSPECT при |phi1|>0.3):
           распределение phi_hat1 против истинного phi по сеткам и n;
           главная величина - P(phi_hat1<=0.3 | phi) (пропуск гейта).
  Часть B: покрытие ДИ с коррекциями:
           C0 - ранговый ДИ без коррекции;
           C2' - инфляция дисперсии по ИСТИННОМУ phi (оракул, верхняя граница);
           C2  - инфляция по ОЦЕНЁННОМУ phi_hat1 (практический кандидат);
           C3  - движущийся блочный бутстрэп (Kunsch, L=3, 200 реплик).
  Часть C: ГЛАВНАЯ МЕТРИКА - вероятность ошибочного сброса подозрения
           при реальном значимом росте (b*T_obs = 2*пола):
           C0 (без защиты), C1 (гейт phi1>0.3), C2, C3, C5 (гейт+инфляция).
  Часть D: нелинейный рост и смена режима (насыщение; рост-затем-плато):
           P(тихое состояние | значимый суммарный рост).
Одни и те же случайные ряды подаются всем коррекциям (парное сравнение).
"""
import numpy as np
from scipy.stats import norm

RNG = np.random.default_rng(20261127)
SIGMA = 3.0
FLOOR = 10.0
TRIALS = 3000
BLOCK = 3
REPS = 200


# ---------- базовые инструменты ------------------------------------------
def ts_slope(t, y):
    n = len(t)
    i, j = np.triu_indices(n, 1)
    return np.median((y[j] - y[i]) / (t[j] - t[i]))


def sen_ci(t, y, inflate=1.0, alpha=0.05):
    """Ранговый ДИ Сена; inflate >= 1 растягивает C_alpha (инфляция дисперсии)."""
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
    """Лаг-1 автокорреляция остатков (после съёма Theil-Sen тренда)."""
    b = ts_slope(t, y)
    e = y - b * t
    if np.allclose(e, 0):
        return 0.0
    return float(np.sum(e[:-1] * e[1:]) / np.sum(e * e))


def block_boot_ci(t, y, L=BLOCK, reps=REPS, alpha=0.05):
    """Движущийся блочный бутстрэп (Kunsch, с заворотом), векторизовано по репликам."""
    n = len(t)
    nblk = int(np.ceil(n / L))
    all_idx = (np.arange(n)[:, None] + np.arange(L)[None, :]) % n
    reps_starts = RNG.choice(n, size=(reps, nblk))
    idx = all_idx[reps_starts].reshape(reps, nblk * L)[:, :n]  # (reps, n)
    ts_ = t[idx]
    ys_ = y[idx]
    # попарные наклоны по всем репликам сразу: (reps, N)
    ii, jj = np.triu_indices(n, 1)
    slopes = (ys_[:, jj] - ys_[:, ii]) / (ts_[:, jj] - ts_[:, ii])
    meds = np.median(slopes, axis=1)
    return np.percentile(meds, [100 * alpha / 2, 100 * (1 - alpha / 2)])


def grid(n, kind):
    if kind == 'uniform':
        return np.arange(1, n + 1) * 120.0
    if kind == 'exp':
        return np.cumsum(RNG.exponential(120.0, n))
    # mixed: половина точек на регулярной сетке, половина экспоненциально
    k = n // 2
    a = np.arange(1, k + 1) * 121.5
    b = a[-1] + np.cumsum(RNG.exponential(120.0, n - k))
    return np.concatenate([a, b])


def series(t, b, sigma=SIGMA, phi=0.0):
    n = len(t)
    eps = RNG.normal(0, sigma, n) if phi <= 0 else _ar1(n, phi, sigma)
    return b * t + eps


def _ar1(n, phi, sigma):
    """Стационарная AR(1), векторизовано (lfilter с корректным начальным условием)."""
    if phi <= 0:
        return RNG.normal(0, sigma, n)
    from scipy.signal import lfilter
    e0 = sigma * RNG.normal()
    w = RNG.normal(0, sigma * np.sqrt(1 - phi ** 2), max(n - 1, 0))
    zi = np.array([phi * e0])
    rest, _ = lfilter([1.0], [1.0, -phi], w, zi=zi)
    return np.concatenate([[e0], rest])[:n]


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


# ---------- Часть A: надёжность phi_hat1 ---------------------------------
def part_a():
    print('=== ЧАСТЬ A: оценка phi_hat1 (гейт |phi1|>0.3) ===')
    print('%-10s %-9s %5s | %8s %8s | %10s' % ('grid', 'n', 'phi', 'mean_ph1', 'std_ph1', 'P(ph1<=0.3)'))
    for gk in ('uniform', 'exp', 'mixed'):
        for n in (6, 8, 10, 16, 24):
            for phi in (0.0, 0.2, 0.3, 0.5, 0.8):
                est = []
                for _ in range(TRIALS):
                    t = grid(n, gk)
                    y = series(t, b=0.1, phi=phi)
                    est.append(phi_hat1(t, y))
                est = np.array(est)
                print('%-10s %-9d %5.1f | %8.3f %8.3f | %10.3f' %
                      (gk, n, phi, est.mean(), est.std(), np.mean(est <= 0.3)))


# ---------- Часть B: покрытие с коррекциями ------------------------------
def corrections(t, y):
    out = {}
    out['C0'] = sen_ci(t, y)
    ph = phi_hat1(t, y)
    infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
    out['C2'] = sen_ci(t, y, inflate=infl)
    out['C3'] = block_boot_ci(t, y)
    return out


def part_b():
    print('\n=== ЧАСТЬ B: покрытие 95% ДИ (сетка exp), оракул C2* по истинному phi ===')
    print('%-4s %5s | %7s %7s %7s %7s | %7s' % ('n', 'phi', 'C0', 'C2*', 'C2(plug)', 'C3', 'ширина: C0/C2*/C2/C3'))
    for n in (6, 8, 10, 16, 24):
        for phi in (0.0, 0.2, 0.3, 0.5, 0.8):
            T = (n - 1) * 120.0
            b = 0.1
            hits = {'C0': 0, 'C2o': 0, 'C2': 0, 'C3': 0}
            widths = {'C0': [], 'C2o': [], 'C2': [], 'C3': []}
            infl_true = np.sqrt((1 + phi) / (1 - phi)) if phi > 0 else 1.0
            for _ in range(TRIALS):
                t = grid(n, 'exp')
                y = series(t, b, phi=phi)
                lo, hi = sen_ci(t, y)
                hits['C0'] += lo <= b <= hi
                widths['C0'].append(hi - lo)
                lo, hi = sen_ci(t, y, inflate=infl_true)
                hits['C2o'] += lo <= b <= hi
                widths['C2o'].append(hi - lo)
                c = corrections(t, y)
                hits['C2'] += c['C2'][0] <= b <= c['C2'][1]
                widths['C2'].append(c['C2'][1] - c['C2'][0])
                hits['C3'] += c['C3'][0] <= b <= c['C3'][1]
                widths['C3'].append(c['C3'][1] - c['C3'][0])
            w = {k: float(np.median(v)) for k, v in widths.items()}
            print('%-4d %5.1f | %7.3f %7.3f %7.3f %7.3f | %5.3f/%5.3f/%5.3f/%5.3f' %
                  (n, phi, hits['C0'] / TRIALS, hits['C2o'] / TRIALS,
                   hits['C2'] / TRIALS, hits['C3'] / TRIALS,
                   w['C0'], w['C2o'], w['C2'], w['C3']))


# ---------- Часть C: вероятность ошибочного сброса -----------------------
def part_c():
    print('\n=== ЧАСТЬ C: P(ошибочный сброс | реальный значимый рост, b*T=2*пола) ===')
    print('%-4s %5s | %7s %7s %7s %7s %7s' % ('n', 'phi', 'C0', 'C1gate', 'C2plug', 'C3boot', 'C5=g+C2'))
    for n in (8, 16):
        for phi in (0.0, 0.3, 0.5, 0.8):
            T = (n - 1) * 120.0
            b = 2 * FLOOR / T
            res = {'C0': 0, 'C1': 0, 'C2': 0, 'C3': 0, 'C5': 0}
            for _ in range(TRIALS):
                t = grid(n, 'exp')
                y = series(t, b, phi=phi)
                ph = phi_hat1(t, y)
                gate = abs(ph) > 0.3
                lo, hi = sen_ci(t, y)
                st = state(lo, hi, T)
                res['C0'] += st in QUIET
                res['C1'] += (st in QUIET) and not gate
                infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
                lo2, hi2 = sen_ci(t, y, inflate=infl)
                res['C2'] += state(lo2, hi2, T) in QUIET
                c3 = block_boot_ci(t, y)
                res['C3'] += state(c3[0], c3[1], T) in QUIET
                res['C5'] += (state(lo2, hi2, T) in QUIET) and not gate
            print('%-4d %5.1f | %7.3f %7.3f %7.3f %7.3f %7.3f' %
                  (n, phi, *(res[k] / TRIALS for k in ('C0', 'C1', 'C2', 'C3', 'C5'))))


# ---------- Часть D: нелинейность и смена режима --------------------------
def part_d():
    print('\n=== ЧАСТЬ D: P(тихое состояние | значимый рост нелинейной формы), n=16, phi=0.5 ===')
    n = 16
    phi = 0.5
    T = (n - 1) * 120.0
    G = 2 * FLOOR / (1 - np.exp(-3))       # насыщение: итоговый рост = 2*пола
    tau = T / 3
    for kind in ('saturate', 'switch'):
        res = {'C0': 0, 'C1': 0, 'C2': 0}
        for _ in range(TRIALS):
            t = grid(n, 'exp')
            eps = _ar1(n, phi, SIGMA)
            if kind == 'saturate':
                y = G * (1 - np.exp(-(t - t[0]) / tau)) + eps
            else:
                half = t[len(t) // 2]
                b1 = 2 * FLOOR / (half - t[0])
                y = np.where(t <= half, b1 * (t - t[0]), 2 * FLOOR) + eps
            ph = phi_hat1(t, y)
            gate = abs(ph) > 0.3
            lo, hi = sen_ci(t, y)
            st = state(lo, hi, T)
            res['C0'] += st in QUIET
            res['C1'] += (st in QUIET) and not gate
            infl = np.sqrt((1 + max(ph, 0)) / max(1 - max(ph, 0), 0.05))
            lo2, hi2 = sen_ci(t, y, inflate=infl)
            res['C2'] += state(lo2, hi2, T) in QUIET
        print('%-9s | C0=%7.3f  C1gate=%7.3f  C2plug=%7.3f' %
              (kind, res['C0'] / TRIALS, res['C1'] / TRIALS, res['C2'] / TRIALS))


if __name__ == '__main__':
    part_a()
    part_b()
    part_c()
    part_d()
