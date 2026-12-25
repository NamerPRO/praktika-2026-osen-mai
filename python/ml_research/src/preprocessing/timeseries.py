"""Preprocessing / quality checks for Full-GC After-GC window series."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

MIN_POINTS_FOR_SEGMENTATION = 6  # at least two segments of min_size=3
DEFAULT_MIN_SEGMENT_SIZE = 3


@dataclass
class PreparedSeries:
    """Validated, ordered window time series."""

    t_abs: np.ndarray
    t_rel_s: np.ndarray
    heap_mib: np.ndarray
    gc_id: np.ndarray
    window_start_sec: float
    window_end_sec: float
    window_duration_s: float
    n_points: int
    is_usable: bool
    quality_flags: list[str] = field(default_factory=list)
    diagnostics: dict[str, float | int | bool] = field(default_factory=dict)


def prepare_window_series(
    df: pd.DataFrame,
    window_start_sec: float,
    window_end_sec: float,
    *,
    min_points: int = MIN_POINTS_FOR_SEGMENTATION,
) -> PreparedSeries:
    """Validate one window and prepare the series used by the pipeline.

    Rules:
    * Only Full GC After GC values (already extracted) are used.
    * Heap is in MiB, time is converted to seconds relative to window start.
    * Missing observations are NEVER interpolated: they are simply absent and
      quality flags record gaps/short series.
    * An empty / too-short series is marked unusable; it is never treated as
      evidence of "no leak".
    """
    q: list[str] = []
    t_abs = pd.to_numeric(df.get("t_abs"), errors="coerce").to_numpy(dtype=float)
    h = pd.to_numeric(df.get("heap_mib"), errors="coerce").to_numpy(dtype=float)

    n_raw = len(t_abs)
    finite = np.isfinite(t_abs) & np.isfinite(h)
    if not finite.all():
        q.append("NON_FINITE_VALUES")
    t_abs = t_abs[finite]
    if "gc_id" in df.columns:
        gc_id = df["gc_id"].to_numpy()[finite]
    else:
        gc_id = np.arange(len(t_abs))
    h = h[finite]

    # sort chronologically (stable)
    if len(t_abs):
        order = np.argsort(t_abs, kind="mergesort")
        t_abs, h, gc_id = t_abs[order], h[order], gc_id[order]

    # duplicate timestamps
    dup_count = int(np.sum(np.diff(t_abs) == 0)) if len(t_abs) > 1 else 0
    if dup_count:
        q.append("DUPLICATE_TIMESTAMPS")
    # strictly monotone (after dedupe? we keep all observations but flag; duplicates
    # would make time non-strictly monotone -> unusable for regression)
    monotonic = bool(np.all(np.diff(t_abs) > 0)) if len(t_abs) > 1 else True
    if not monotonic and not dup_count:
        q.append("NON_MONOTONIC_TIME")

    t_rel = t_abs - float(window_start_sec)
    outside = int(np.sum((t_abs < window_start_sec) | (t_abs > window_end_sec)))
    if outside:
        q.append("OUTSIDE_WINDOW_VALUES")

    duration = float(window_end_sec) - float(window_start_sec)
    n = int(len(t_abs))
    gaps = np.diff(t_rel) if n > 1 else np.array([], dtype=float)

    if n == 0:
        q.append("NO_FULL_GC_OBSERVATIONS")
    elif n < min_points:
        q.append("INSUFFICIENT_FULL_GC_OBSERVATIONS")

    if not monotonic or dup_count or (not finite.all()):
        # regression/segmentation requires strictly increasing finite times
        usable = False
    else:
        usable = n >= min_points

    diagnostics: dict[str, float | int | bool] = {
        "n_raw_rows": int(n_raw),
        "n_points": n,
        "duplicate_timestamps": dup_count,
        "non_monotonic": int(not monotonic),
        "time_monotonic": monotonic,
        "outside_window_count": outside,
        "heap_min_mib": float(np.min(h)) if n else float("nan"),
        "heap_max_mib": float(np.max(h)) if n else float("nan"),
        "heap_first_mib": float(h[0]) if n else float("nan"),
        "heap_last_mib": float(h[-1]) if n else float("nan"),
        "first_full_gc_rel_s": float(t_rel[0]) if n else float("nan"),
        "last_full_gc_rel_s": float(t_rel[-1]) if n else float("nan"),
        "dt_min_s": float(np.min(gaps)) if len(gaps) else float("nan"),
        "dt_median_s": float(np.median(gaps)) if len(gaps) else float("nan"),
        "dt_max_s": float(np.max(gaps)) if len(gaps) else float("nan"),
        "max_gap_s": float(np.max(gaps)) if len(gaps) else float("nan"),
    }
    return PreparedSeries(
        t_abs=t_abs,
        t_rel_s=t_rel,
        heap_mib=h,
        gc_id=np.asarray(gc_id, dtype=object),
        window_start_sec=float(window_start_sec),
        window_end_sec=float(window_end_sec),
        window_duration_s=duration,
        n_points=n,
        is_usable=usable,
        quality_flags=q,
        diagnostics=diagnostics,
    )


def insufficient_data_fingerprint_status() -> dict[str, object]:
    """Explicit handling for windows with insufficient Full GC observations.

    Such a window is NOT classified as benign.  It receives no fingerprint and
    is excluded from supervised training/evaluation, with a quality status.
    """
    return {
        "usable": False,
        "data_quality": "INSUFFICIENT_FULL_GC_OBSERVATIONS",
        "include_in_ml_dataset": False,
    }
