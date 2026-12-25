"""Exact Theil-Sen regression utilities (slope in MiB/min).

We use ``scipy.stats.theilslopes`` (exact median of all pairwise slopes with
the median-residual intercept, method="joint").  This is deterministic and
does not suffer from the spatial-median convergence issues of iterative
multi-dimensional estimators on bursty series.  Results are cross-checked
against a direct pairwise implementation in the test-suite.
"""
from __future__ import annotations

import numpy as np
from scipy.stats import theilslopes


def theil_sen_fit(t_min: np.ndarray, heap_mib: np.ndarray) -> tuple[float, float]:
    """Fit heap = slope * t_min + intercept using exact Theil-Sen.

    Parameters
    ----------
    t_min : time in minutes (1-D array)
    heap_mib : heap after Full GC in MiB (1-D array)

    Returns
    -------
    (slope_mib_per_min, intercept_mib)
    """
    t = np.asarray(t_min, dtype=float).reshape(-1)
    y = np.asarray(heap_mib, dtype=float).reshape(-1)
    if t.shape[0] != y.shape[0]:
        raise ValueError("t and heap must have equal length")
    if t.shape[0] == 0:
        raise ValueError("Cannot fit Theil-Sen on empty data")
    if not (np.all(np.isfinite(t)) and np.all(np.isfinite(y))):
        raise ValueError("Non-finite values in Theil-Sen input")
    if t.shape[0] == 1:
        return float("nan"), float(y[0])
    if np.all(t == t[0]):
        return 0.0, float(np.median(y))
    slope, intercept, _, _ = theilslopes(y, t, method="joint")
    return float(slope), float(intercept)


def theil_sen_slope_mib_per_min(t_sec: np.ndarray, heap_mib: np.ndarray) -> float:
    """Convenience wrapper accepting time in seconds."""
    t_min = np.asarray(t_sec, dtype=float) / 60.0
    return theil_sen_fit(t_min, heap_mib)[0]


def theil_sen_line(t_min: np.ndarray, slope: float, intercept: float) -> np.ndarray:
    return slope * np.asarray(t_min, dtype=float) + intercept
