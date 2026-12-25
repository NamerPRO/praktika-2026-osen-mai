"""Adaptive change-point detection on Full GC After-GC heap series.

Primary configuration: PELT with ruptures ``CostLinear`` (OLS line per
segment) on the actual timestamps, with heap standardised within the window
(affine-invariant for boundaries) and a dimensionless penalty.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

import numpy as np
import ruptures as rpt

from preprocessing.timeseries import MIN_POINTS_FOR_SEGMENTATION

Method = Literal["pelt", "binseg", "bottomup", "window"]
CostModel = Literal["linear", "l2"]


class InsufficientDataError(ValueError):
    """Raised when a window has too few Full GC points for segmentation."""


@dataclass(frozen=True)
class SegmentationConfig:
    method: Method = "pelt"
    cost_model: CostModel = "linear"
    penalty: float = 0.1
    min_size: int = 3
    jump: int = 1
    standardize: bool = True
    # Absolute heap scale floor (MiB) used when standardising.  Full-GC live
    # set jitter of a few MiB on a 512 MiB heap is measurement/allocator noise
    # and must not create pseudo-segments on flat windows.
    heap_scale_floor_mib: float = 2.0
    window_width: int = 7  # only for method='window'

    def as_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "cost_model": self.cost_model,
            "penalty": self.penalty,
            "min_size": self.min_size,
            "jump": self.jump,
            "standardize": self.standardize,
            "heap_scale_floor_mib": self.heap_scale_floor_mib,
            "window_width": self.window_width,
        }


DEFAULT_CONFIG = SegmentationConfig()


def _heap_scale(y: np.ndarray, scale_floor_mib: float) -> float:
    scale = float(y.std(ddof=0))
    if scale_floor_mib is not None and scale_floor_mib > 0:
        scale = max(scale, float(scale_floor_mib))
    return scale if scale > 1e-12 else 1.0


def build_cost_linear_signal(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    *,
    standardize: bool = True,
    scale_floor_mib: float = 2.0,
) -> np.ndarray:
    """Build ruptures CostLinear signal: [y, covariate_t, intercept].

    CostLinear fits ``signal[:, 0] ~ signal[:, 1:]`` without an implicit
    intercept, therefore a constant column of ones is included explicitly.
    Time is mapped to [0, 1] using the actual min/max of the window; if heap
    standardisation is enabled, y is centred and divided by
    ``max(std(y), scale_floor_mib)``.  The absolute floor prevents jitter of a
    few MiB on flat windows from creating pseudo-segments.
    """
    t = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    if t.ndim != 1 or y.ndim != 1 or len(t) != len(y):
        raise ValueError("t and y must be 1-D arrays of equal length")
    if len(t) < 2:
        raise InsufficientDataError("At least two points are required")
    span = float(t.max() - t.min())
    t_norm = (t - t.min()) / span if span > 0 else np.zeros_like(t)
    if standardize:
        y_scale = _heap_scale(y, scale_floor_mib)
        y_proc = (y - y.mean()) / y_scale
    else:
        y_proc = y.copy()
    return np.column_stack([y_proc, t_norm, np.ones_like(t)])


def build_l2_signal(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    *,
    standardize: bool = True,
    scale_floor_mib: float = 2.0,
) -> np.ndarray:
    """Signal for piecewise-constant L2 cost (contrast experiment)."""
    y = np.asarray(heap_mib, dtype=float)
    if standardize:
        y_scale = _heap_scale(y, scale_floor_mib)
        y_proc = (y - y.mean()) / y_scale
    else:
        y_proc = y.copy()
    return y_proc.reshape(-1, 1)


def bkps_to_ranges(bkps_internal: list[int] | tuple[int, ...], n: int) -> list[tuple[int, int]]:
    """Convert internal change-point indices (exclusive ends) to ranges."""
    cuts = [0] + sorted(int(b) for b in bkps_internal) + [int(n)]
    return [(a, b) for a, b in zip(cuts[:-1], cuts[1:]) if b > a]


def ranges_to_bkps(ranges: list[tuple[int, int]]) -> list[int]:
    """Return internal breakpoints (exclusive segment ends incl. n)."""
    return [b for _, b in ranges]


def segment_series(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    config: SegmentationConfig = DEFAULT_CONFIG,
    *,
    min_points: int = MIN_POINTS_FOR_SEGMENTATION,
) -> tuple[list[int], list[tuple[int, int]]]:
    """Segment one window.

    Returns
    -------
    bkps_internal : list of change-point indices (segment-exclusive ends,
                    without the terminal n)
    ranges : list of (start_idx, end_idx) in original point order
    """
    t = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    if n != len(t):
        raise ValueError("t and y must have equal length")
    if n < min_points:
        raise InsufficientDataError(
            f"Window has {n} Full GC points; at least {min_points} required"
        )
    if config.min_size < 2:
        raise ValueError("min_size must be >= 2 for linear cost")
    if n < 2 * config.min_size:
        return [], [(0, n)]

    if config.cost_model == "linear":
        signal = build_cost_linear_signal(
            t, y, standardize=config.standardize, scale_floor_mib=config.heap_scale_floor_mib
        )
    elif config.cost_model == "l2":
        signal = build_l2_signal(
            t, y, standardize=config.standardize, scale_floor_mib=config.heap_scale_floor_mib
        )
    else:
        raise ValueError(f"Unsupported cost_model: {config.cost_model}")

    if config.method == "pelt":
        algo = rpt.Pelt(model=config.cost_model, min_size=config.min_size, jump=config.jump)
        result = algo.fit(signal).predict(pen=config.penalty)
    elif config.method == "binseg":
        algo = rpt.Binseg(model=config.cost_model, min_size=config.min_size, jump=config.jump)
        result = algo.fit(signal).predict(pen=config.penalty)
    elif config.method == "bottomup":
        algo = rpt.BottomUp(model=config.cost_model, min_size=config.min_size, jump=config.jump)
        result = algo.fit(signal).predict(pen=config.penalty)
    elif config.method == "window":
        algo = rpt.Window(
            model=config.cost_model,
            width=config.window_width,
            min_size=config.min_size,
            jump=config.jump,
        )
        result = algo.fit(signal).predict(pen=config.penalty)
    else:
        raise ValueError(f"Unsupported method: {config.method}")

    result = [int(b) for b in result]
    if not result or result[-1] != n:
        result = sorted(set(result + [n]))
    # ruptures may return empty breakpoint list for 1 segment? It returns [n].
    internal = [b for b in result if 0 < b < n]
    ranges = bkps_to_ranges(internal, n)
    # verify contiguity
    assert ranges[0][0] == 0 and ranges[-1][1] == n
    assert all(ranges[i][1] == ranges[i + 1][0] for i in range(len(ranges) - 1))
    return internal, ranges


def fit_ols_line(t_min: np.ndarray, y: np.ndarray) -> tuple[float, float, float]:
    """OLS line y = slope*t + intercept; returns (slope, intercept, sse)."""
    t = np.asarray(t_min, dtype=float)
    yy = np.asarray(y, dtype=float)
    if len(t) == 0:
        return float("nan"), float("nan"), float("nan")
    if len(t) == 1 or np.all(t == t[0]):
        slope, intercept = 0.0, float(np.mean(yy))
    else:
        X = np.column_stack([t, np.ones_like(t)])
        beta, *_ = np.linalg.lstsq(X, yy, rcond=None)
        slope, intercept = float(beta[0]), float(beta[1])
    pred = slope * t + intercept
    sse = float(np.sum((yy - pred) ** 2))
    return slope, intercept, sse


def approximation_error(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    ranges: list[tuple[int, int]],
    *,
    fit: str = "ols",
) -> dict[str, float | int]:
    """Piecewise-linear approximation error (OLS or Theil-Sen).

    The headline error uses the same OLS linear model as ruptures CostLinear
    (``fit='ols'``).  Theil-Sen error is also available for reference.
    """
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    sse = 0.0
    abs_err = 0.0
    for a, b in ranges:
        ts, ys = t_min[a:b], y[a:b]
        if fit == "ols":
            slope, intercept, sse_seg = fit_ols_line(ts, ys)
        elif fit == "theil_sen":
            from features.theil_sen import theil_sen_fit

            slope, intercept = theil_sen_fit(ts, ys)
            if not np.isfinite(slope):
                slope = 0.0
            pred = slope * ts + intercept
            sse_seg = float(np.sum((ys - pred) ** 2))
        else:
            raise ValueError(fit)
        pred = slope * ts + intercept
        sse += sse_seg
        abs_err += float(np.sum(np.abs(ys - pred)))
    mean_y = float(y.mean()) if n else 0.0
    ss_tot = float(np.sum((y - mean_y) ** 2)) if n else 0.0
    std_y = float(y.std(ddof=0)) if n else 0.0
    rmse = float(np.sqrt(sse / n)) if n else float("nan")
    mae = float(abs_err / n) if n else float("nan")
    return {
        "sse": float(sse),
        "rmse_mib": rmse,
        "mae_mib": mae,
        "r2": float(1.0 - sse / ss_tot) if ss_tot > 0 else 0.0,
        "normalized_rmse": float(rmse / std_y) if std_y > 0 else 0.0,
        "n_points": int(n),
        "n_segments": int(len(ranges)),
        "n_parameters": int(2 * len(ranges)),
    }
