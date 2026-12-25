"""M1 segmentation: variance-aware Gaussian piecewise-linear DP.

Objective (selected in new-analises/possible_fixes):
    segment cost = m * log(RSS/m + sigma0^2)
    total = sum(cost) + gamma * (K - 1) * log(n)
where RSS is the OLS residual sum of squares of a straight line fitted to the
segment, m is the number of points in the segment, K is the number of
segments, sigma0 is the dispersion floor (MiB), gamma is the balance
coefficient.  Every point belongs to exactly one contiguous segment, including
the last point; no outlier is removed.  OLS fits for all intervals are
computed in O(1) from prefix sums, so the DP is O(n^2) and works for dense
windows too.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .attempt2 import SegmentV2
from .changepoints import InsufficientDataError


@dataclass
class M1Config:
    sigma0_mib: float = 0.05
    gamma: float = 0.5
    min_size: int = 3

    def as_dict(self) -> dict[str, object]:
        return self.__dict__.copy()


DEFAULT_M1_CONFIG = M1Config()


def _prefix_sums(t: np.ndarray, y: np.ndarray):
    n = len(y)
    P = np.zeros(n + 1)
    X = np.zeros(n + 1)
    XX = np.zeros(n + 1)
    Y = np.zeros(n + 1)
    YY = np.zeros(n + 1)
    XY = np.zeros(n + 1)
    # vectorized prefix via cumsum
    X[1:] = np.cumsum(t)
    XX[1:] = np.cumsum(t * t)
    Y[1:] = np.cumsum(y)
    YY[1:] = np.cumsum(y * y)
    XY[1:] = np.cumsum(t * y)
    return X, XX, Y, YY, XY


def _rss_matrix(t: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return slope[i,j], intercept[i,j], RSS[i,j] for intervals [i,j)."""
    n = len(y)
    X, XX, Y, YY, XY = _prefix_sums(t, y)
    # matrices indexed [i, j]
    Sx = X[None, :] - X[:, None]
    Sy = Y[None, :] - Y[:, None]
    Sxx = XX[None, :] - XX[:, None]
    Syy = YY[None, :] - YY[:, None]
    Sxy = XY[None, :] - XY[:, None]
    m = (np.arange(n + 1)[None, :] - np.arange(n + 1)[:, None]).astype(float)
    with np.errstate(divide="ignore", invalid="ignore"):
        denom = m * Sxx - Sx * Sx
        slope = np.where(denom > 1e-15, (m * Sxy - Sx * Sy) / denom, 0.0)
        intercept = np.where(m > 0, (Sy - slope * Sx) / m, 0.0)
        # RSS = Syy - Sy^2/m - slope^2 * (Sxx - Sx^2/m)
        rss_center = Syy - Sy * Sy / m
        rss_expl = slope * slope * (Sxx - Sx * Sx / m)
        rss = np.where(denom > 1e-15, rss_center - rss_expl, rss_center)
    rss = np.maximum(rss, 0.0)
    # only valid upper-triangular entries are used
    return slope, intercept, rss


def segment_m1_with_lines(t: np.ndarray, y: np.ndarray, cfg: M1Config = DEFAULT_M1_CONFIG):
    """Run M1 DP and return (ranges, slopes, intercepts, total_cost)."""
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n != len(t):
        raise ValueError("t and y must have equal length")
    if n < max(6, 2 * cfg.min_size):
        raise InsufficientDataError(f"Window has {n} points; too few for M1 segmentation")
    slope_m, int_m, rss_m = _rss_matrix(t, y)
    ms = (np.arange(n + 1)[None, :] - np.arange(n + 1)[:, None]).astype(float)
    floor = cfg.sigma0_mib ** 2
    with np.errstate(divide="ignore", invalid="ignore"):
        cost = ms * np.log(rss_m / ms + floor)
    cost[~np.isfinite(cost)] = np.inf
    # only intervals length >= min_size
    valid_len = (ms >= cfg.min_size)
    cost = np.where(valid_len, cost, np.inf)
    pen = cfg.gamma * float(np.log(n))
    dp = np.full(n + 1, np.inf)
    prev = np.full(n + 1, -1, dtype=int)
    dp[0] = -pen
    for j in range(cfg.min_size, n + 1):
        i_max = j - cfg.min_size
        vals = dp[: i_max + 1] + cost[: i_max + 1, j] + pen
        k = int(np.argmin(vals))
        if np.isfinite(vals[k]):
            dp[j] = float(vals[k])
            prev[j] = k
    if not np.isfinite(dp[n]):
        a = float(slope_m[0, n]); b = float(int_m[0, n])
        return [(0, n)], [a], [b], float(cost[0, n])
    ranges = []
    j = n
    while j > 0:
        i = int(prev[j])
        if i < 0:
            raise RuntimeError("M1 DP backtracking failed")
        ranges.append((i, j))
        j = i
    ranges = ranges[::-1]
    slopes = [float(slope_m[a, b]) for a, b in ranges]
    intercepts = [float(int_m[a, b]) for a, b in ranges]
    return ranges, slopes, intercepts, float(dp[n])


def _partition_bounds(t_min: np.ndarray, ranges: list[tuple[int, int]], T_min: float) -> list[tuple[float, float, float]]:
    cuts = [0.0]
    for k in range(1, len(ranges)):
        left_last = ranges[k - 1][1] - 1
        right_first = ranges[k][0]
        cuts.append(0.5 * (float(t_min[left_last]) + float(t_min[right_first])))
    cuts.append(T_min)
    if any(b <= a for a, b in zip(cuts[:-1], cuts[1:])):
        raise ValueError("Non-increasing partition cuts in M1")
    return [(cuts[k], cuts[k + 1], cuts[k + 1] - cuts[k]) for k in range(len(ranges))]


def segment_window_m1(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    window_duration_s: float,
    cfg: M1Config = DEFAULT_M1_CONFIG,
) -> tuple[list[SegmentV2], dict[str, object]]:
    """M1 segmentation producing SegmentV2 objects (all points included)."""
    t_s = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    if n != len(t_s):
        raise ValueError("t and heap must have equal length")
    if n < max(6, 2 * cfg.min_size):
        raise InsufficientDataError(f"Window has {n} points; too few for M1 segmentation")
    T = float(window_duration_s)
    T_min = T / 60.0
    t_min = t_s / 60.0
    ranges, slopes, intercepts, total = segment_m1_with_lines(t_min, y, cfg)
    parts_min = _partition_bounds(t_min, ranges, T_min)
    segments: list[SegmentV2] = []
    for k, ((a, b), sl, ic, (ps_m, pe_m, dur_m)) in enumerate(zip(ranges, slopes, intercepts, parts_min)):
        ps, pe, dur = ps_m * 60.0, pe_m * 60.0, dur_m * 60.0
        resid = y[a:b] - (sl * t_min[a:b] + ic)
        rmse = float(np.sqrt(np.mean(resid * resid))) if len(resid) else float("nan")
        typ = "plateau" if abs(sl) < 1e-6 else "linear"
        seg = SegmentV2(
            index=k,
            start_idx=int(a),
            end_idx=int(b),
            n_points=int(b - a),
            segment_type=typ,
            slope_mib_per_min=float(sl),
            intercept_mib=float(ic),
            t_start_s=float(ps),
            t_end_s=float(pe),
            duration_s=float(dur),
            duration_norm=float(dur / T),
            heap_start_fit_mib=float(sl * (ps / 60.0) + ic),
            heap_end_fit_mib=float(sl * (pe / 60.0) + ic),
            heap_start_obs_mib=float(y[a]),
            heap_end_obs_mib=float(y[b - 1]),
            heap_start_inlier_mib=float(y[a]),
            heap_end_inlier_mib=float(y[b - 1]),
            inlier_start_idx=int(a),
            inlier_end_idx=int(b - 1),
            heap_min_obs_mib=float(np.min(y[a:b])),
            heap_max_obs_mib=float(np.max(y[a:b])),
            osc_low_mib=float("nan"),
            osc_high_mib=float("nan"),
            robust_rmse_mib=rmse,
            n_outliers=0,
            original_indices=tuple(range(a, b)),
        )
        segments.append(seg)
    diagnostics = {
        "method": "M1_variance_aware_gaussian_dp",
        "config": cfg.as_dict(),
        "n_segments": len(segments),
        "sum_duration_norm": float(sum(s.duration_norm for s in segments)),
        "total_dp_cost": total,
        "all_points_covered": bool(segments[0].start_idx == 0 and segments[-1].end_idx == n
                                   and all(segments[i].end_idx == segments[i + 1].start_idx for i in range(len(segments) - 1))),
    }
    return segments, diagnostics
