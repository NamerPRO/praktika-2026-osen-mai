"""Attempt 2 segmentation: robust Tukey DP + oscillation-regime representation.

Motivation (supervisor review of attempt 1):
* OLS (CostLinear) chases spikes and dense GC bursts, producing absurd slopes
  and 18-34 segments on noisy/oscillatory windows.
* Bounded robust loss (Tukey biweight) + minimum segment duration ignores
  isolated spikes and short bursts, keeps clean linear/plateau structure.
* Periodic oscillations (alternating high/low states) are represented by an
  explicit oscillation regime: centre trend line(s) + amplitude band, rather
  than fitting steep lines through individual spikes.
* Every segment stores both fitted and observed heap start/end values, because
  the piecewise-linear model is generally discontinuous at segment boundaries.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from scipy.stats import theilslopes

from .changepoints import InsufficientDataError


@dataclass
class Attempt2Config:
    tukey_c_frac: float = 0.10      # c = max(c_floor, frac * (q90-q10))
    tukey_c_floor_mib: float = 0.5
    penalty_frac_cap: float = 1.0   # penalty = max(floor, frac * c^2/6)
    penalty_floor_mib2: float = 0.1
    min_size: int = 3
    min_duration_frac: float = 0.08  # minimum segment duration as fraction of T
    dense_median_dt_min: float = 0.5  # 30 s -> dense/high-frequency window
    dense_n_threshold: int = 60
    oscillation_min_amplitude_mib: float = 5.0
    oscillation_min_state_frac: float = 0.05
    oscillation_min_transitions: int = 4
    oscillation_center_penalty_frac: float = 0.4

    def as_dict(self) -> dict[str, object]:
        return self.__dict__.copy()


DEFAULT_ATTEMPT2_CONFIG = Attempt2Config()


@dataclass
class SegmentV2:
    index: int
    start_idx: int          # inclusive original point index
    end_idx: int            # exclusive original point index
    n_points: int
    segment_type: str       # 'linear', 'plateau', 'oscillation_plateau', 'oscillation_trend'
    slope_mib_per_min: float
    intercept_mib: float
    t_start_s: float = 0.0
    t_end_s: float = 0.0
    duration_s: float = 0.0
    duration_norm: float = 0.0
    heap_start_fit_mib: float = float("nan")
    heap_end_fit_mib: float = float("nan")
    heap_start_obs_mib: float = float("nan")
    heap_end_obs_mib: float = float("nan")
    heap_start_inlier_mib: float = float("nan")
    heap_end_inlier_mib: float = float("nan")
    inlier_start_idx: int = -1
    inlier_end_idx: int = -1
    heap_min_obs_mib: float = float("nan")
    heap_max_obs_mib: float = float("nan")
    osc_low_mib: float = float("nan")
    osc_high_mib: float = float("nan")
    robust_rmse_mib: float = float("nan")
    n_outliers: int = 0
    original_indices: tuple[int, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "segment_index": int(self.index),
            "start_idx": int(self.start_idx),
            "end_idx": int(self.end_idx),
            "n_points": int(self.n_points),
            "segment_type": self.segment_type,
            "slope_mib_per_min": float(self.slope_mib_per_min),
            "intercept_mib": float(self.intercept_mib),
            "t_start_s": float(self.t_start_s),
            "t_end_s": float(self.t_end_s),
            "duration_s": float(self.duration_s),
            "duration_norm": float(self.duration_norm),
            "heap_start_fit_mib": float(self.heap_start_fit_mib),
            "heap_end_fit_mib": float(self.heap_end_fit_mib),
            "heap_start_obs_mib": float(self.heap_start_obs_mib),
            "heap_end_obs_mib": float(self.heap_end_obs_mib),
            "heap_start_inlier_mib": float(self.heap_start_inlier_mib),
            "heap_end_inlier_mib": float(self.heap_end_inlier_mib),
            "inlier_start_idx": int(self.inlier_start_idx),
            "inlier_end_idx": int(self.inlier_end_idx),
            "heap_min_obs_mib": float(self.heap_min_obs_mib),
            "heap_max_obs_mib": float(self.heap_max_obs_mib),
            "osc_low_mib": float(self.osc_low_mib),
            "osc_high_mib": float(self.osc_high_mib),
            "robust_rmse_mib": float(self.robust_rmse_mib),
            "n_outliers": int(self.n_outliers),
            "original_indices": ";".join(str(i) for i in self.original_indices),
        }


def theil_sen_fast(t: np.ndarray, y: np.ndarray) -> tuple[float, float]:
    n = len(t)
    if n <= 1:
        return 0.0, float(y[0]) if n else 0.0
    if np.all(t == t[0]):
        return 0.0, float(np.median(y))
    try:
        res = theilslopes(y, t, method="joint")
        return float(res[0]), float(res[1])
    except Exception:
        X = np.c_[t, np.ones_like(t)]
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        return float(beta[0]), float(beta[1])


def _wls_line(t: np.ndarray, y: np.ndarray, w: np.ndarray) -> tuple[float, float]:
    X = np.c_[t, np.ones_like(t)]
    s = np.sqrt(np.maximum(w, 1e-15))
    beta, *_ = np.linalg.lstsq(X * s[:, None], y * s, rcond=None)
    return float(beta[0]), float(beta[1])


def tukey_fit_line(
    t: np.ndarray,
    y: np.ndarray,
    c: float,
    *,
    iters: int = 30,
    return_params: bool = False,
) -> tuple[float, float, float] | tuple[float, float, float, np.ndarray]:
    """Tukey biweight regression with capped loss.

    Returns (slope, intercept, tukey_loss).  Multi-start: OLS and Theil-Sen.
    """
    n = len(t)
    if n == 0:
        if return_params:
            return 0.0, 0.0, 0.0, np.array([])
        return 0.0, 0.0, 0.0
    if n == 1:
        if return_params:
            return 0.0, float(y[0]), 0.0, np.zeros(1)
        return 0.0, float(y[0]), 0.0
    starts = [np.polyfit(t, y, 1)]
    if n >= 3:
        starts.append(theil_sen_fast(t, y))
    best: tuple[float, float, float, np.ndarray] | None = None
    for a0, b0 in starts:
        a, b = float(a0), float(b0)
        for _ in range(iters):
            r = y - (a * t + b)
            u = np.abs(r) / c
            w = np.where(u < 1.0, (1.0 - u * u) ** 2, 0.0)
            if np.sum(w > 0) < 2:
                break
            a2, b2 = _wls_line(t, y, w)
            if abs(a2 - a) * (float(np.max(t)) - float(np.min(t))) + abs(b2 - b) < 1e-8:
                a, b = a2, b2
                break
            a, b = a2, b2
        r = y - (a * t + b)
        u = np.abs(r) / c
        loss = float(np.sum(np.where(u < 1.0, (c * c / 6.0) * (1.0 - (1.0 - u * u) ** 3), c * c / 6.0)))
        if best is None or loss < best[2]:
            best = (a, b, loss, r)
    assert best is not None
    a, b, loss, r = best
    if return_params:
        return a, b, loss, r
    return a, b, loss


def adaptive_tukey_c(y: np.ndarray, cfg: Attempt2Config) -> float:
    if len(y) < 2:
        return cfg.tukey_c_floor_mib
    q10, q90 = np.quantile(y, [0.10, 0.90])
    return float(max(cfg.tukey_c_floor_mib, cfg.tukey_c_frac * (q90 - q10)))


def dp_tukey_segments(
    t: np.ndarray,
    y: np.ndarray,
    cfg: Attempt2Config,
    *,
    c: float | None = None,
    min_dur: float | None = None,
) -> tuple[list[tuple[int, int]], list[tuple[float, float]], float]:
    """Optimal partition with Tukey loss, min_size and minimum time duration."""
    n = len(t)
    if c is None:
        c = adaptive_tukey_c(y, cfg)
    if n < cfg.min_size:
        a, b, _ = tukey_fit_line(t, y, c)
        return [(0, n)], [(a, b)], c
    pen = max(cfg.penalty_floor_mib2, cfg.penalty_frac_cap * (c * c / 6.0))
    if min_dur is None:
        T = float(t[-1] - t[0]) if n > 1 else 0.0
        min_dur = cfg.min_duration_frac * max(T, 1e-9)
    cost = np.full((n + 1, n + 1), np.inf)
    params: dict[tuple[int, int], tuple[float, float]] = {}
    for i in range(n):
        for j in range(i + cfg.min_size, n + 1):
            if t[j - 1] - t[i] < min_dur - 1e-12:
                continue
            a, b, loss = tukey_fit_line(t[i:j], y[i:j], c)
            cost[i, j] = loss
            params[(i, j)] = (a, b)
    F = np.full(n + 1, np.inf)
    F[0] = -pen
    prev = np.zeros(n + 1, dtype=int)
    for j in range(cfg.min_size, n + 1):
        for i in range(0, j - cfg.min_size + 1):
            if i != 0 and i < cfg.min_size:
                continue
            if np.isfinite(F[i]) and np.isfinite(cost[i, j]):
                v = F[i] + cost[i, j] + pen
                if v < F[j]:
                    F[j] = v
                    prev[j] = i
    if not np.isfinite(F[n]):
        a, b, _ = tukey_fit_line(t, y, c)
        return [(0, n)], [(a, b)], c
    segs: list[tuple[int, int]] = []
    j = n
    while j > 0:
        i = int(prev[j])
        segs.append((i, j))
        j = i
    segs = segs[::-1]
    out_params = []
    for a_i, b_i in segs:
        if (a_i, b_i) in params:
            out_params.append(params[(a_i, b_i)])
        else:
            aa, bb, _ = tukey_fit_line(t[a_i:b_i], y[a_i:b_i], c)
            out_params.append((aa, bb))
    return segs, out_params, c


def kmeans1d_2(y: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Deterministic 1-D 2-means; returns (centers_low_high, labels 0/1)."""
    c = np.array([float(np.min(y)), float(np.max(y))], dtype=float)
    labels = np.zeros(len(y), dtype=int)
    for _ in range(100):
        labels = np.argmin(np.abs(y[:, None] - c[None, :]), axis=1)
        new_c = np.array(
            [float(y[labels == k].mean()) if np.any(labels == k) else c[k] for k in (0, 1)]
        )
        if np.allclose(new_c, c):
            break
        c = new_c
    if c[0] > c[1]:
        c = c[::-1]
        labels = 1 - labels
    return c, labels


@dataclass
class OscillationInterval:
    start_idx: int          # inclusive
    end_idx: int            # exclusive
    kind: str               # 'window' or 'local'
    low_level: float
    high_level: float
    center_level: float
    dense: bool = False
    centers_t: np.ndarray = field(default_factory=lambda: np.array([]))
    centers_y: np.ndarray = field(default_factory=lambda: np.array([]))
    cycle_amp: np.ndarray = field(default_factory=lambda: np.array([]))


def _state_transitions(labels: np.ndarray) -> np.ndarray:
    return np.where(labels[1:] != labels[:-1])[0]


def detect_oscillation_intervals(
    t: np.ndarray,
    y: np.ndarray,
    cfg: Attempt2Config = DEFAULT_ATTEMPT2_CONFIG,
) -> list[OscillationInterval]:
    """Detect full-window or localised high/low oscillation regimes."""
    n = len(y)
    if n < 6:
        return []
    q10, q90 = np.quantile(y, [0.10, 0.90])
    robust_range = float(q90 - q10)
    if robust_range < cfg.oscillation_min_amplitude_mib:
        return []
    centers, labels = kmeans1d_2(y)
    sep = float(centers[1] - centers[0])
    if sep < cfg.oscillation_min_amplitude_mib:
        return []
    frac_hi = float(np.mean(labels == 1))
    frac_lo = 1.0 - frac_hi
    trans = _state_transitions(labels)
    T = float(t[-1] - t[0])
    min_dur = max(1.0, cfg.min_duration_frac * T)
    dts = np.diff(t)
    median_dt = float(np.median(dts)) if len(dts) else 0.0
    dense = (median_dt < cfg.dense_median_dt_min) or (n > cfg.dense_n_threshold)

    # Dense or strongly alternating window: symmetric two-state oscillation
    if dense:
        if (
            frac_hi >= cfg.oscillation_min_state_frac
            and frac_lo >= cfg.oscillation_min_state_frac
            and len(trans) >= cfg.oscillation_min_transitions
            and sep > max(5.0, 0.20 * float(np.max(np.abs(y))))
        ):
            iv = _build_oscillation_interval(t, y, labels, 0, n, "window", centers)
            iv.dense = True
            return [iv]
        return []

    # Non-dense: rapid alternation over the whole window or local clusters
    global_rate = len(trans) / max(1, n - 1)
    if global_rate >= 0.65 and frac_hi >= 0.2 and frac_lo >= 0.2:
        return [_build_oscillation_interval(t, y, labels, 0, n, "window", centers)]

    # local rapid-alternation clusters: any 4-point span with >=3 transitions
    # and values close to the two local states (bimodal), not a smooth ramp.
    w = 4
    marked = np.zeros(n, dtype=bool)
    near_state = np.minimum(np.abs(y - centers[0]), np.abs(y - centers[1])) <= max(1.0, 0.15 * sep)
    for i in range(0, n - w + 1):
        if len(_state_transitions(labels[i : i + w])) >= 3 and np.mean(near_state[i : i + w]) >= 0.6:
            marked[i : i + w] = True
    intervals: list[OscillationInterval] = []
    if marked.any():
        # merge marked runs with gap <=1 index
        idx = np.where(marked)[0]
        groups: list[tuple[int, int]] = []
        s = int(idx[0])
        prev = int(idx[0])
        for v in idx[1:]:
            if int(v) > prev + 2:
                groups.append((s, prev + 1))
                s = int(v)
            prev = int(v)
        groups.append((s, prev + 1))
        for a, b in groups:
            # trim/extend to actual transitions and require enough span/points
            if b - a < 3:
                continue
            if t[b - 1] - t[a] < min_dur:
                continue
            loc_centers, loc_labels = kmeans1d_2(y[a:b])
            loc_sep = float(loc_centers[1] - loc_centers[0])
            if loc_sep < max(cfg.oscillation_min_amplitude_mib, 0.25 * (float(np.max(y[a:b])) - float(np.min(y[a:b])))):
                continue
            intervals.append(
                _build_oscillation_interval(t, y, loc_labels, a, b, "local", loc_centers)
            )
    return intervals


def _build_oscillation_interval(
    t: np.ndarray,
    y: np.ndarray,
    labels: np.ndarray,
    a: int,
    b: int,
    kind: str,
    centers: np.ndarray,
) -> OscillationInterval:
    """Extract cycle centres (alternating state pairs) inside [a,b)."""
    t_loc = t[a:b]
    y_loc = y[a:b]
    lab = labels
    runs: list[tuple[int, int]] = []  # label, point count -> store indices ranges
    run_starts = [0]
    for i in range(1, len(lab)):
        if lab[i] != lab[i - 1]:
            run_starts.append(i)
    run_starts.append(len(lab))
    run_ranges = [(run_starts[i], run_starts[i + 1], int(lab[run_starts[i]])) for i in range(len(run_starts) - 1)]

    centers_t: list[float] = []
    centers_y: list[float] = []
    amps: list[float] = []
    # pair adjacent runs of opposite states; leftover single run becomes its own centre
    i = 0
    while i < len(run_ranges):
        s1, e1, l1 = run_ranges[i]
        if i + 1 < len(run_ranges) and run_ranges[i + 1][2] != l1:
            s2, e2, l2 = run_ranges[i + 1]
            m1 = float(np.mean(y_loc[s1:e1]))
            m2 = float(np.mean(y_loc[s2:e2]))
            tt = np.concatenate([t_loc[s1:e1], t_loc[s2:e2]])
            ww = np.array([e1 - s1] * (e1 - s1) + [e2 - s2] * (e2 - s2), dtype=float)
            centers_t.append(float(np.sum(tt * ww) / np.sum(ww)))
            centers_y.append(0.5 * (m1 + m2))
            amps.append(0.5 * abs(m1 - m2))
            i += 2
        else:
            # leftover unpaired boundary run: keep only if it is the sole run
            if len(run_ranges) == 1:
                m1 = float(np.mean(y_loc[s1:e1]))
                centers_t.append(float(np.mean(t_loc[s1:e1])))
                centers_y.append(m1)
                amps.append(0.0)
            i += 1
    low = float(np.min(centers)) if len(centers) >= 2 else float(np.min(y_loc))
    high = float(np.max(centers)) if len(centers) >= 2 else float(np.max(y_loc))
    # robust observed low/high levels from the two states
    low_level = float(centers[0])
    high_level = float(centers[1])
    return OscillationInterval(
        start_idx=a,
        end_idx=b,
        kind=kind,
        low_level=low_level,
        high_level=high_level,
        center_level=0.5 * (low_level + high_level),
        centers_t=np.asarray(centers_t, dtype=float),
        centers_y=np.asarray(centers_y, dtype=float),
        cycle_amp=np.asarray(amps, dtype=float),
    )


def _segment_oscillation_centers(
    osc: OscillationInterval,
    cfg: Attempt2Config,
) -> list[dict[str, object]]:
    """Fit centre trend (plateau or up to two trend segments) to cycle centres.

    Dense burst windows and localised oscillation clusters are represented by
    one plateau at the mid-level between the low and high states (matching the
    supervisor's plateau intuition).  For non-dense alternating windows
    (e.g. sawtooth at every GC), cycle centres are checked for a level shift /
    two-regime centre trend; otherwise one plateau is used.
    """
    amp_med = float(np.median(osc.cycle_amp)) if len(osc.cycle_amp) else 0.5 * (osc.high_level - osc.low_level)
    if amp_med <= 0:
        amp_med = 0.5 * (osc.high_level - osc.low_level)
    plateau_center = float(osc.center_level)
    if osc.kind == "local" or osc.dense:
        return [{"t_start": float(osc.centers_t[0]) if len(osc.centers_t) else 0.0,
                 "t_end": float(osc.centers_t[-1]) if len(osc.centers_t) else 0.0,
                 "slope": 0.0, "intercept": plateau_center, "type": "oscillation_plateau", "amp": amp_med}]
    ct = osc.centers_t
    cy = osc.centers_y
    n = len(ct)
    if n <= 2:
        return [{"t_start": float(ct[0]) if n else 0.0, "t_end": float(ct[-1]) if n else 0.0,
                 "slope": 0.0, "intercept": plateau_center, "type": "oscillation_plateau", "amp": amp_med}]
    # Check if centre values are essentially constant relative to oscillation amplitude
    center_spread = float(np.max(cy) - np.min(cy))
    if center_spread <= max(2.0, 0.20 * 2.0 * amp_med):
        return [{"t_start": float(ct[0]), "t_end": float(ct[-1]), "slope": 0.0,
                 "intercept": float(np.mean(cy)), "type": "oscillation_plateau", "amp": amp_med}]
    # Try one split into two independent lines on centres (min 2 centres per segment)
    if n < 4:
        return [{"t_start": float(ct[0]), "t_end": float(ct[-1]), "slope": 0.0,
                 "intercept": float(np.mean(cy)), "type": "oscillation_plateau", "amp": amp_med}]

    def _sse(x: np.ndarray, yy: np.ndarray) -> tuple[float, float, float]:
        if len(x) < 2 or np.allclose(x, x[0]):
            return 0.0, 0.0, float(np.mean(yy))
        X = np.c_[x, np.ones(len(x))]
        beta, *_ = np.linalg.lstsq(X, yy, rcond=None)
        sse = float(np.sum((yy - X @ beta) ** 2))
        return sse, float(beta[0]), float(beta[1])

    sse_all, _, _ = _sse(ct, cy)
    best = None
    for k in range(2, n - 1):
        s1, a1, b1 = _sse(ct[:k], cy[:k])
        s2, a2, b2 = _sse(ct[k:], cy[k:])
        tot = s1 + s2
        if best is None or tot < best[0]:
            best = (tot, k, a1, b1, a2, b2)
    # accept split only if it removes a substantial share of centre SSE
    if best is not None and sse_all > 1e-9 and best[0] < 0.35 * sse_all:
        _, k, a1, b1, a2, b2 = best
        return [
            {"t_start": float(ct[0]), "t_end": float(ct[k - 1]), "slope": float(a1), "intercept": float(b1),
             "type": "oscillation_trend" if abs(a1) > 1e-6 else "oscillation_plateau", "amp": amp_med},
            {"t_start": float(ct[k]), "t_end": float(ct[-1]), "slope": float(a2), "intercept": float(b2),
             "type": "oscillation_trend" if abs(a2) > 1e-6 else "oscillation_plateau", "amp": amp_med},
        ]
    a, b = theil_sen_fast(ct, cy)
    if abs(a) * float(ct[-1] - ct[0]) < max(2.0, 0.15 * 2.0 * amp_med):
        return [{"t_start": float(ct[0]), "t_end": float(ct[-1]), "slope": 0.0,
                 "intercept": float(np.mean(cy)), "type": "oscillation_plateau", "amp": amp_med}]
    return [{"t_start": float(ct[0]), "t_end": float(ct[-1]), "slope": float(a), "intercept": float(b),
             "type": "oscillation_trend", "amp": amp_med}]


def _partition_bounds(t: np.ndarray, segment_point_ranges: list[tuple[int, int]], T: float) -> list[tuple[float, float, float]]:
    cuts = [0.0]
    for j in range(1, len(segment_point_ranges)):
        left_end = segment_point_ranges[j - 1][1] - 1
        right_start = segment_point_ranges[j][0]
        cut = 0.5 * (float(t[left_end]) + float(t[right_start]))
        cuts.append(cut)
    cuts.append(T)
    if any(b <= a for a, b in zip(cuts[:-1], cuts[1:])):
        # fallback monotone: tiny shifting not expected
        cuts = [0.0] + sorted(set(cuts[1:-1])) + [T]
    return [(cuts[j], cuts[j + 1], cuts[j + 1] - cuts[j]) for j in range(len(segment_point_ranges))]


def segment_window_attempt2(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    window_duration_s: float,
    cfg: Attempt2Config = DEFAULT_ATTEMPT2_CONFIG,
) -> tuple[list[SegmentV2], dict[str, object]]:
    """Run Attempt-2 segmentation on one window.

    Returns (segments in temporal order, diagnostics).
    """
    t_s = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    if len(t_s) != n:
        raise ValueError("t and heap must have equal length")
    if n < 6:
        raise InsufficientDataError(f"Window has {n} points; at least 6 required")
    T = float(window_duration_s)
    t_min = t_s / 60.0
    T_min = T / 60.0
    c_global = adaptive_tukey_c(y, cfg)
    min_dur_global = cfg.min_duration_frac * T_min
    osc_intervals = detect_oscillation_intervals(t_min, y, cfg)

    # Build segments as point-range assignments over original indices.
    raw_segments: list[dict[str, object]] = []
    diagnostics: dict[str, object] = {
        "method": "attempt2_robust_tukey_dp_oscillation",
        "config": cfg.as_dict(),
        "oscillation_intervals": [vars(o) | {"centers_t": None, "centers_y": None, "cycle_amp": None} for o in osc_intervals],
    }
    if not osc_intervals and ((np.median(np.diff(t_min)) < cfg.dense_median_dt_min) or n > cfg.dense_n_threshold):
        # Dense non-oscillatory window (e.g. sparse spikes over smooth baseline):
        # robust line/segments on binned medians.
        # Use bins (~60 points per bin max 12 bins) medians, then DP Tukey on bins.
        n_bins = int(min(12, max(4, n // 25)))
        edges = np.linspace(0, n, n_bins + 1, dtype=int)
        bt, by = [], []
        for a, b in zip(edges[:-1], edges[1:]):
            if b > a:
                bt.append(float(np.median(t_min[a:b])))
                by.append(float(np.median(y[a:b])))
        bt_arr, by_arr = np.asarray(bt), np.asarray(by)
        tb = bt_arr - bt_arr[0]
        c_bins = adaptive_tukey_c(y, cfg)
        ranges_b, params_b, _ = dp_tukey_segments(
            bt_arr, by_arr, cfg, c=c_bins, min_dur=min_dur_global
        )
        # map bin ranges back to original point ranges via nearest bin boundaries
        for (a_b, b_b), (sl, ic) in zip(ranges_b, params_b):
            # time boundaries between bins -> point index boundaries
            t0 = bt_arr[a_b] if a_b == 0 else 0.5 * (bt_arr[a_b - 1] + bt_arr[a_b])
            t1 = bt_arr[b_b - 1] if b_b == len(bt_arr) else 0.5 * (bt_arr[b_b - 1] + bt_arr[b_b])
            start_i = 0 if a_b == 0 else int(np.searchsorted(t_min, t0, side="left"))
            end_i = n if b_b == len(bt_arr) else int(np.searchsorted(t_min, t1, side="left"))
            start_i = max(0, min(n - 1, start_i))
            end_i = max(start_i + 1, min(n, end_i))
            raw_segments.append(
                {"start": start_i, "end": end_i, "type": "linear", "slope": float(sl), "intercept": float(ic),
                 "osc": None}
            )
        # ensure coverage contiguous
        raw_segments[0]["start"] = 0
        raw_segments[-1]["end"] = n
        for k in range(1, len(raw_segments)):
            raw_segments[k]["start"] = raw_segments[k - 1]["end"]
    else:
        # Normal path: oscillation intervals + DP Tukey on remaining contiguous blocks.
        # Sort intervals and force non-overlap
        osc_sorted = sorted(osc_intervals, key=lambda o: o.start_idx)
        cursor = 0
        for osc in osc_sorted:
            a, b = osc.start_idx, osc.end_idx
            if a > cursor:
                raw_segments.extend(
                    _normal_block_segments(t_min, y, cursor, a, cfg, c_global, min_dur_global)
                )
            # oscillation segment(s)
            center_segs = _segment_oscillation_centers(osc, cfg)
            if len(center_segs) == 1:
                cs = center_segs[0]
                raw_segments.append(
                    {"start": a, "end": b, "type": cs["type"], "slope": cs["slope"],
                     "intercept": cs["intercept"], "osc": osc, "amp": cs["amp"]}
                )
            else:
                # split interval points by nearest centre time boundaries
                tsub = t_min[a:b]
                boundaries = [a]
                for k in range(1, len(center_segs)):
                    tb = 0.5 * (center_segs[k - 1]["t_end"] + center_segs[k]["t_start"])
                    bi = a + int(np.searchsorted(tsub, tb, side="left"))
                    bi = max(boundaries[-1] + 1, min(b - 1, bi))
                    boundaries.append(bi)
                boundaries.append(b)
                for k, cs in enumerate(center_segs):
                    raw_segments.append(
                        {"start": boundaries[k], "end": boundaries[k + 1], "type": cs["type"],
                         "slope": cs["slope"], "intercept": cs["intercept"], "osc": osc, "amp": cs["amp"]}
                    )
            cursor = b
        if cursor < n:
            raw_segments.extend(
                _normal_block_segments(t_min, y, cursor, n, cfg, c_global, min_dur_global)
            )

    # Deduplicate/validate contiguous coverage
    raw_segments = sorted(raw_segments, key=lambda r: int(r["start"]))
    # fix overlaps/gaps deterministically
    cleaned: list[dict[str, object]] = []
    for rs in raw_segments:
        if int(rs["end"]) <= int(rs["start"]):
            continue
        cleaned.append(rs)
    if not cleaned:
        a, b, _ = tukey_fit_line(t_min, y, adaptive_tukey_c(y, cfg))
        cleaned = [{"start": 0, "end": n, "type": "linear", "slope": a, "intercept": b, "osc": None}]
    cleaned[0]["start"] = 0
    cleaned[-1]["end"] = n
    for k in range(1, len(cleaned)):
        cleaned[k]["start"] = int(cleaned[k - 1]["end"])
        if int(cleaned[k]["end"]) <= int(cleaned[k]["start"]):
            cleaned[k]["end"] = int(cleaned[k]["start"]) + 1

    # Post-merge adjacent near-flat segments caused by stationary jitter:
    # both slopes are tiny (< 0.5 MiB/min) and the level jump at the boundary
    # is small (< max(3 MiB, 5% of median level)).
    def _flat_mergeable(r1: dict, r2: dict) -> bool:
        if r1.get("osc") is not None or r2.get("osc") is not None:
            return False
        t1 = str(r1["type"])
        t2 = str(r2["type"])
        if t1.startswith("oscillation") or t2.startswith("oscillation"):
            return False
        s1 = float(r1["slope"])
        s2 = float(r2["slope"])
        if abs(s1) >= 0.5 or abs(s2) >= 0.5:
            return False
        idx = int(r1["end"]) - 1
        t_b = float(t_min[idx]) if idx < n else float(t_min[-1])
        lvl1 = s1 * t_b + float(r1["intercept"])
        # anchor line 2 at its own first point value
        a2 = int(r2["start"])
        lvl2 = s2 * float(t_min[a2]) + float(r2["intercept"])
        med_level = float(np.median(y))
        jump = abs(lvl2 - lvl1)
        return jump < max(3.0, 0.05 * abs(med_level))

    merged_flag = True
    while merged_flag and len(cleaned) > 1:
        merged_flag = False
        for k in range(len(cleaned) - 1):
            if _flat_mergeable(cleaned[k], cleaned[k + 1]):
                a = int(cleaned[k]["start"])
                b = int(cleaned[k + 1]["end"])
                sl, ic, _ = tukey_fit_line(t_min[a:b], y[a:b], c_global)
                cleaned[k : k + 2] = [
                    {"start": a, "end": b, "type": "plateau" if abs(sl) < 0.5 else "linear",
                     "slope": float(sl), "intercept": float(ic), "osc": None}
                ]
                merged_flag = True
                break

    point_ranges = [(int(r["start"]), int(r["end"])) for r in cleaned]
    parts_min = _partition_bounds(t_min, point_ranges, T_min)
    segments: list[SegmentV2] = []
    for idx, (rs, (ps_m, pe_m, dur_m)) in enumerate(zip(cleaned, parts_min)):
        ps, pe, dur = ps_m * 60.0, pe_m * 60.0, dur_m * 60.0
        a, b = int(rs["start"]), int(rs["end"])
        sl = float(rs["slope"])
        ic = float(rs["intercept"])
        typ = str(rs["type"])
        if typ == "linear":
            sl, ic, loss, res = tukey_fit_line(t_min[a:b], y[a:b], c_global, return_params=True)  # type: ignore[misc]
            out_mask = np.abs(res) > c_global
            n_out = int(np.sum(out_mask))
            rmse = float(np.sqrt(np.mean(res * res)))
            if abs(sl) < 1e-6:
                typ = "plateau"
            inliers = np.where(~out_mask)[0]
            if len(inliers) >= 2:
                in_s = int(inliers[0])
                in_e = int(inliers[-1])
            else:
                in_s, in_e = 0, int(b - a - 1)
        else:
            n_out = 0
            rmse = float(np.sqrt(np.mean((y[a:b] - (sl * t_min[a:b] + ic)) ** 2)))
            in_s, in_e = 0, int(b - a - 1)
        fit_start = sl * (ps / 60.0) + ic
        fit_end = sl * (pe / 60.0) + ic
        obs_start = float(y[a])
        obs_end = float(y[b - 1])
        inlier_start = float(y[a + in_s])
        inlier_end = float(y[a + in_e])
        seg = SegmentV2(
            index=idx,
            start_idx=a,
            end_idx=b,
            n_points=b - a,
            segment_type=typ,
            slope_mib_per_min=sl,
            intercept_mib=ic,
            t_start_s=float(ps),
            t_end_s=float(pe),
            duration_s=float(dur),
            duration_norm=float(dur / T),
            heap_start_fit_mib=float(fit_start),
            heap_end_fit_mib=float(fit_end),
            heap_start_obs_mib=obs_start,
            heap_end_obs_mib=obs_end,
            heap_start_inlier_mib=inlier_start,
            heap_end_inlier_mib=inlier_end,
            inlier_start_idx=a + in_s,
            inlier_end_idx=a + in_e,
            heap_min_obs_mib=float(np.min(y[a:b])),
            heap_max_obs_mib=float(np.max(y[a:b])),
            osc_low_mib=float(rs["osc"].low_level) if rs.get("osc") is not None else float("nan"),
            osc_high_mib=float(rs["osc"].high_level) if rs.get("osc") is not None else float("nan"),
            robust_rmse_mib=rmse,
            n_outliers=n_out,
            original_indices=tuple(range(a, b)),
        )
        segments.append(seg)
    diagnostics["n_segments"] = len(segments)
    diagnostics["sum_duration_norm"] = float(sum(s.duration_norm for s in segments))
    return segments, diagnostics


def _normal_block_segments(
    t_min: np.ndarray,
    y: np.ndarray,
    a: int,
    b: int,
    cfg: Attempt2Config,
    c_global: float,
    min_dur_global: float,
) -> list[dict[str, object]]:
    if b - a <= 0:
        return []
    if b - a < cfg.min_size:
        sl, ic, _ = tukey_fit_line(t_min[a:b], y[a:b], c_global)
        return [{"start": a, "end": b, "type": "linear", "slope": sl, "intercept": ic, "osc": None}]
    segs, params, _ = dp_tukey_segments(
        t_min[a:b], y[a:b], cfg, c=c_global, min_dur=min_dur_global
    )
    out = []
    for (sa, sb), (sl, ic) in zip(segs, params):
        out.append({"start": a + sa, "end": a + sb, "type": "linear", "slope": float(sl), "intercept": float(ic), "osc": None})
    return out
