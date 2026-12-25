"""Candidate segmentation methods M1-M4 for possible_fixes experiment.

All methods partition the full ordered point sequence into contiguous segments;
every point (including the last) always belongs to exactly one segment.  No
point is marked or removed as an outlier.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

import numpy as np


@dataclass
class Seg:
    start: int
    end: int          # exclusive
    slope: float
    intercept: float

    def value(self, t: np.ndarray) -> np.ndarray:
        return self.slope * t + self.intercept


def ols_fit(t: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    if len(t) == 0:
        return 0.0, 0.0, 0.0
    if len(t) == 1 or np.allclose(t, t[0]):
        return 0.0, float(np.mean(y)), float(np.sum((y - np.mean(y)) ** 2))
    X = np.c_[t, np.ones_like(t)]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ beta
    rss = float(np.sum((y - pred) ** 2))
    return float(beta[0]), float(beta[1]), rss


def _dp_from_cost(t: np.ndarray, y: np.ndarray, cost_fn: Callable[[int, int], float], pen: float, min_size: int) -> list[Seg]:
    n = len(y)
    cost = np.full((n + 1, n + 1), np.inf)
    params = {}
    for i in range(n):
        for j in range(i + min_size, n + 1):
            params[(i, j)] = ols_fit(t[i:j], y[i:j])[:2]
            cost[i, j] = cost_fn(i, j)
    F = np.full(n + 1, np.inf)
    F[0] = -pen
    prev = np.full(n + 1, -1, dtype=int)
    for j in range(min_size, n + 1):
        for i in range(0, j - min_size + 1):
            if i != 0 and i < min_size:
                continue
            if np.isfinite(F[i]) and np.isfinite(cost[i, j]):
                v = F[i] + cost[i, j] + pen
                if v < F[j]:
                    F[j] = v
                    prev[j] = i
    if not np.isfinite(F[n]):
        a, b = ols_fit(t, y)[:2]
        return [Seg(0, n, a, b)]
    segs = []
    j = n
    while j > 0:
        i = int(prev[j])
        a, b = params[(i, j)]
        segs.append(Seg(i, j, a, b))
        j = i
    return segs[::-1]


# ---------------------------------------------------------------------------
# M1: Gaussian piecewise-linear DP with segment-specific variance
# ---------------------------------------------------------------------------
def m1_gaussian_variance_dp(t: np.ndarray, y: np.ndarray, *, gamma: float = 1.0, sigma0_mib: float = 0.1, min_size: int = 3) -> list[Seg]:
    n = len(y)
    floor = sigma0_mib ** 2

    def c(i: int, j: int) -> float:
        m = j - i
        rss = ols_fit(t[i:j], y[i:j])[2]
        return m * float(np.log(rss / m + floor))

    pen = gamma * float(np.log(n))
    return _dp_from_cost(t, y, c, pen, min_size)


# ---------------------------------------------------------------------------
# M2: standardized OLS piecewise-linear DP with BIC/AIC-like penalty
# ---------------------------------------------------------------------------
def m2_ols_dp(t: np.ndarray, y: np.ndarray, *, penalty: float = 0.15, min_size: int = 3, scale_floor: float = 0.0) -> list[Seg]:
    scale = max(float(np.std(y, ddof=0)), scale_floor, 1e-12)

    def c(i: int, j: int) -> float:
        return ols_fit(t[i:j], y[i:j])[2] / (scale * scale)

    return _dp_from_cost(t, y, c, penalty, min_size)


# ---------------------------------------------------------------------------
# M3: robust Tukey cost without point removal + tunable penalty (from Attempt 2)
# ---------------------------------------------------------------------------
def _wls(t: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    X = np.c_[t, np.ones_like(t)]
    sw = np.sqrt(np.maximum(w, 1e-15))
    beta, *_ = np.linalg.lstsq(X * sw[:, None], y * sw, rcond=None)
    return float(beta[0]), float(beta[1])


def tukey_fit(t: np.ndarray, y: np.ndarray, c: float, iters: int = 25) -> tuple[float, float, float]:
    n = len(t)
    if n == 0:
        return 0.0, 0.0, 0.0
    if n == 1:
        return 0.0, float(y[0]), 0.0
    starts = [np.polyfit(t, y, 1)]
    # robust start (LAD-ish via repeated median not needed here; OLS + IRLS)
    best = None
    for a0, b0 in starts:
        a, b = float(a0), float(b0)
        for _ in range(iters):
            r = y - (a * t + b)
            u = np.abs(r) / c
            w = np.where(u < 1.0, (1.0 - u * u) ** 2, 0.0)
            if np.sum(w > 0) < 2:
                break
            a2, b2 = _wls(t, y, w)
            if abs(a2 - a) * (float(np.max(t)) - float(np.min(t))) + abs(b2 - b) < 1e-8:
                a, b = a2, b2
                break
            a, b = a2, b2
        r = y - (a * t + b)
        u = np.abs(r) / c
        loss = float(np.sum(np.where(u < 1.0, (c * c / 6.0) * (1.0 - (1.0 - u * u) ** 3), c * c / 6.0)))
        if best is None or loss < best[2]:
            best = (a, b, loss)
    assert best is not None
    return best


def m3_tukey_dp(t: np.ndarray, y: np.ndarray, *, c_frac: float = 0.10, c_floor: float = 0.5, penalty_mult: float = 0.5, min_size: int = 3) -> list[Seg]:
    n = len(y)
    q10, q90 = np.quantile(y, [0.10, 0.90])
    c = max(c_floor, c_frac * float(q90 - q10))
    pen = penalty_mult * (c * c / 6.0)
    params = {}
    cost = np.full((n + 1, n + 1), np.inf)
    for i in range(n):
        for j in range(i + min_size, n + 1):
            a, b, loss = tukey_fit(t[i:j], y[i:j], c)
            cost[i, j] = loss
            params[(i, j)] = (a, b)
    F = np.full(n + 1, np.inf)
    F[0] = -pen
    prev = np.full(n + 1, -1, dtype=int)
    for j in range(min_size, n + 1):
        for i in range(0, j - min_size + 1):
            if i != 0 and i < min_size:
                continue
            if np.isfinite(F[i]) and np.isfinite(cost[i, j]):
                v = F[i] + cost[i, j] + pen
                if v < F[j]:
                    F[j] = v
                    prev[j] = i
    if not np.isfinite(F[n]):
        a, b, _ = tukey_fit(t, y, c)
        return [Seg(0, n, a, b)]
    segs = []
    j = n
    while j > 0:
        i = int(prev[j])
        a, b = params[(i, j)]
        segs.append(Seg(i, j, a, b))
        j = i
    return segs[::-1]


# ---------------------------------------------------------------------------
# M4: hierarchical merging of local point clusters (slope + dispersion cost)
# ---------------------------------------------------------------------------
def m4_hierarchical_clusters(
    t: np.ndarray,
    y: np.ndarray,
    *,
    threshold: float = 1.0,
    sigma0_mib: float = 0.1,
    initial_block: int = 3,
    min_final: int = 2,
) -> list[Seg]:
    """Start with consecutive small clusters (blocks), greedily merge neighbours.

    Merge delta = variance-cost(merged) - variance-cost(left) - variance-cost(right)
    where variance cost = m*log(RSS/m + sigma0^2).  Merges with smallest delta
    are performed while delta < threshold.  This is local clustering by slope
    and Y-scatter; all points remain assigned.
    """
    n = len(y)
    floor = sigma0_mib ** 2

    def seg_cost(a: int, b: int) -> float:
        m = b - a
        rss = ols_fit(t[a:b], y[a:b])[2]
        return m * float(np.log(rss / m + floor))

    # initial partition into consecutive blocks of size initial_block (last block absorbs remainder)
    bounds = list(range(0, n, initial_block))
    if len(bounds) > 1 and n - bounds[-1] < min_final:
        bounds.pop()
    if bounds[-1] != n:
        bounds.append(n)
    blocks = [(a, b) for a, b in zip(bounds[:-1], bounds[1:]) if b > a]
    # avoid single-point interior blocks
    cleaned = []
    for a, b in blocks:
        if b - a < 2 and cleaned:
            cleaned[-1] = (cleaned[-1][0], b)
        else:
            cleaned.append((a, b))
    blocks = cleaned
    while len(blocks) > 1:
        deltas = []
        for k in range(len(blocks) - 1):
            a, b = blocks[k]
            c, d = blocks[k + 1]
            delta = seg_cost(a, d) - seg_cost(a, b) - seg_cost(c, d)
            deltas.append((delta, k))
        delta, k = min(deltas, key=lambda x: x[0])
        if delta < threshold:
            blocks[k : k + 2] = [(blocks[k][0], blocks[k + 1][1])]
        else:
            break
    segs = []
    for a, b in blocks:
        sl, ic = ols_fit(t[a:b], y[a:b])[:2]
        segs.append(Seg(a, b, sl, ic))
    return segs


def predict_from_segments(segs: list[Seg], t: np.ndarray) -> np.ndarray:
    pred = np.full(len(t), np.nan)
    for s in segs:
        pred[s.start:s.end] = s.value(t[s.start:s.end])
    return pred
