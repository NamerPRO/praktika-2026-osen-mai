#!/usr/bin/env python3
"""Синтетическая проверка ДИ Сена (ревизия раздела B.2 attempt-2 по рецензии).

Вопросы рецензии, на которые отвечает скрипт:
  Q1: покрытие номинального 95% ДИ на чистых рядах (iid шум);
  Q2: что делают близкие пары (Δt~0.1) с ДИ, если НЕ устранять дублирование;
  Q3: ломает ли исключение пар Δt<med/2 (правило attempt-2) покрытие рангового ДИ;
  Q4: восстанавливает ли схлопывание близких пар (collapse) покрытие;
  Q5: покрытие при автокорреляции AR(1);
  Q6: что такое min/max диапазон при n=4 (дескриптив, не ДИ);
  Q7: согласие нашей формулы с эталоном scipy.stats.theilslopes (индексация).
"""
import numpy as np
from scipy.stats import theilslopes, norm

RNG = np.random.default_rng(20261127)
B_TRUE = 0.1          # истинный наклон
SIGMA = 3.0           # шум ряда
TRIALS = 4000


def grid_regular(n, med=120.0, dup_pairs=0, dup_dt=0.1, jitter=0.05):
    """Нестрогая сетка ~ med c dup_pairs близкими парами (как инспекционные)."""
    base = np.sort(RNG.exponential(med, n - dup_pairs)) if dup_pairs else np.sort(RNG.exponential(med, n))
    base = np.cumsum(base)
    if dup_pairs:
        extra_t, extra_y = [], []
        pick = RNG.choice(len(base), dup_pairs, replace=False)
        for i in pick:
            extra_t.append(base[i] + dup_dt)
        base = np.sort(np.concatenate([base, np.array(extra_t)]))
    return base


def series(ts, b=B_TRUE, sigma=SIGMA, ar=0.0):
    n = len(ts)
    if ar == 0.0:
        eps = RNG.normal(0, sigma, n)
    else:
        eps = np.zeros(n)
        w = RNG.normal(0, sigma / np.sqrt(1 - ar ** 2), n)
        for i in range(n):
            eps[i] = (ar * eps[i - 1] + w[i]) if i > 0 else w[i]
    return b * ts + eps


def sen_ci_ranks(ts, ys, alpha=0.05):
    """Формула attempt-2 (полный набор пар, ранговая, нормальное приближение)."""
    n = len(ts)
    idx = [(i, j) for i in range(n) for j in range(i + 1, n)]
    slopes = np.sort([(ys[j] - ys[i]) / (ts[j] - ts[i]) for i, j in idx])
    N = len(slopes)
    C = norm.ppf(1 - alpha / 2) * np.sqrt(n * (n - 1) * (2 * n + 5) / 18.0)
    M1 = max(1, int(round((N - C) / 2)))
    M2 = min(N, int(round((N + C) / 2)) + 1)
    return slopes[M1 - 1], slopes[M2 - 1]


def sen_ci_excl(ts, ys, alpha=0.05):
    """Правило attempt-2: исключить пары с dt < median(dt)/2, ранговая формула НА ИЗМЕНЁННОМ наборе."""
    n = len(ts)
    dts = [(ts[j] - ts[i], i, j) for i in range(n) for j in range(i + 1, n)]
    med = np.median([d for d, _, _ in dts])
    keep = [(i, j) for d, i, j in dts if d >= med / 2]
    slopes = np.sort([(ys[j] - ys[i]) / (ts[j] - ts[i]) for i, j in keep])
    N = len(slopes)
    C = norm.ppf(1 - alpha / 2) * np.sqrt(n * (n - 1) * (2 * n + 5) / 18.0)
    M1 = max(1, int(round((N - C) / 2)))
    M2 = min(N, int(round((N + C) / 2)) + 1)
    return slopes[M1 - 1], slopes[M2 - 1]


def collapse(ts, ys, eps=0.5):
    """Схлопывание событий ближе eps в ОДНУ точку (оставляем последнюю)."""
    out_t, out_y = [], []
    for t, y in sorted(zip(ts, ys)):
        if out_t and t - out_t[-1] < eps:
            out_t[-1], out_y[-1] = t, y   # последнее значение в кластере
        else:
            out_t.append(t)
            out_y.append(y)
    return np.array(out_t), np.array(out_y)


def coverage(mk_ci, gen, trials=TRIALS, b=B_TRUE):
    hits, widths, lohi = 0, [], []
    for _ in range(trials):
        ts, ys = gen()
        lo, hi = mk_ci(ts, ys)
        ok = lo <= b <= hi
        hits += ok
        widths.append(hi - lo)
        lohi.append((lo, hi))
    return hits / trials, float(np.mean(widths)), float(np.median(widths))


def report(tag, res):
    print('%-46s покрытие=%6.3f  ширинаДИ: сред=%8.3f мед=%8.3f' % (tag, res[0], res[1], res[2]))


# --- Q1: чистый ряд, n=8 и n=16, iid ---
for n in (8, 16):
    gen = lambda n=n: (lambda t: (t, series(t)))(grid_regular(n))
    report('Q1 iid n=%-2d, scipy.theilslopes' % n, coverage(lambda t, y: theilslopes(y, t, alpha=0.95)[1::-1][::-1][0:2] if False else (theilslopes(y, t, alpha=0.95).low_slope, theilslopes(y, t, alpha=0.95).high_slope), gen))
    report('Q1 iid n=%-2d, наша формула' % n, coverage(sen_ci_ranks, gen))

# --- Q7: согласование формул на одинаковых рядах ---
agree = 0
for _ in range(300):
    t = grid_regular(9)
    y = series(t)
    lo1, hi1 = sen_ci_ranks(t, y)
    r = theilslopes(y, t, alpha=0.95)
    agree += abs(lo1 - r.low_slope) < 1e-9 and abs(hi1 - r.high_slope) < 1e-9
print('Q7 совпадение границ с scipy на 300 рядах n=9: %d/300' % agree)

# --- Q2: близкие пары, БЕЗ устранения дублирования ---
gen_dup = lambda: (lambda t: (t, series(t)))(grid_regular(8, dup_pairs=2))
report('Q2 близкие пары БЕЗ обработки, n=10', coverage(sen_ci_ranks, gen_dup))

# --- Q3: попытка attempt-2 (исключение пар dt<med/2) ---
report('Q3 правило attempt-2 (исключение пар)', coverage(sen_ci_excl, gen_dup))

# --- Q4: схлопывание близких пар до одной точки, затем ранговый ДИ ---
def ci_collapse(t, y):
    tc, yc = collapse(t, y)
    return sen_ci_ranks(tc, yc)
report('Q4 collapse -> стандартный ранговый ДИ', coverage(ci_collapse, gen_dup))

# --- Q5: автокорреляция AR(1) phi=0.5, чистая сетка ---
for phi in (0.0, 0.5, 0.8):
    def gen(phi=phi):
        t = grid_regular(10)
        return t, series(t, ar=phi)
    report('Q5 AR(1) phi=%.1f, scipy ДИ' % phi,
           coverage(lambda t, y: (theilslopes(y, t, alpha=0.95).low_slope, theilslopes(y, t, alpha=0.95).high_slope), gen))

# --- Q6: n=4, min/max диапазон (дескриптив) ---
gen4 = lambda: (lambda t: (t, series(t)))(grid_regular(4))
def ci_minmax(t, y):
    n = len(t)
    sl = [(y[j] - y[i]) / (t[j] - t[i]) for i in range(n) for j in range(i + 1, n)]
    return min(sl), max(sl)
report('Q6 n=4 диапазон min/max (НЕ ДИ, дескриптив)', coverage(ci_minmax, gen4))
report('Q6 n=4 ранговый ДИ (формально)', coverage(sen_ci_ranks, gen4))
