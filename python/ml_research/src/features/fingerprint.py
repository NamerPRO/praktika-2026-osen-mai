"""Segment features, padding/mask fingerprints and controlled merging.

Fingerprint definition
----------------------
For each window the change-point detector produces N contiguous segments in
temporal order.  For each segment i:
    b_i = Theil-Sen slope of heap (MiB) vs time (minutes), MiB/min
    d_i = partition duration of segment i, normalised by window duration T
The segments partition [window_start, window_end] contiguously: cuts between
adjacent segments are placed at the temporal midpoint between the last point
of the left segment and the first point of the right segment; the first cut
is window start and the last cut is window end.  Therefore sum_i d_i = 1
before and after merging.

Fixed-size fingerprint for N <= K:
    b_padded = [b_1..b_N, 0..0]
    d_padded = [d_1..d_N, 0..0]
    m        = [1..1 (N), 0..0 (K-N)]
    X_A = b_padded
    X_B = [b_padded, d_padded]
    X_C = [b_padded, d_padded, m]

If N > K, adjacent segments are merged greedily by minimum information loss
    E = (d1*d2/(d1+d2)) * (b1-b2)^2
with merged slope b = (b1*d1 + b2*d2)/(d1+d2) and duration d1+d2.  Temporal
order is always preserved.
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Literal

import numpy as np

from features.theil_sen import theil_sen_fit
from segmentation.changepoints import fit_ols_line

Variant = Literal["A", "B", "C"]

TRANSITION_DELTA_MIB_PER_MIN = 0.25
SHARP_SLOPE_MIB_PER_MIN = 1.0
SHARP_MAX_DURATION_FRAC = 0.15


@dataclass(frozen=True)
class Segment:
    index: int  # 0-based position in current sequence
    start_idx: int  # inclusive point index
    end_idx: int  # exclusive point index in window series
    n_points: int
    t_partition_start_s: float
    t_partition_end_s: float
    duration_s: float
    duration_norm: float
    slope_mib_per_min: float
    intercept_mib: float
    ols_slope_mib_per_min: float
    ols_intercept_mib: float
    rmse_theil_sen_mib: float
    rmse_ols_mib: float
    original_indices: tuple[int, ...] = ()

    def as_dict(self) -> dict[str, object]:
        return {
            "segment_index": int(self.index),
            "start_idx": int(self.start_idx),
            "end_idx": int(self.end_idx),
            "n_points": int(self.n_points),
            "t_partition_start_s": float(self.t_partition_start_s),
            "t_partition_end_s": float(self.t_partition_end_s),
            "duration_s": float(self.duration_s),
            "duration_norm": float(self.duration_norm),
            "slope_mib_per_min": float(self.slope_mib_per_min),
            "intercept_mib": float(self.intercept_mib),
            "ols_slope_mib_per_min": float(self.ols_slope_mib_per_min),
            "ols_intercept_mib": float(self.ols_intercept_mib),
            "rmse_theil_sen_mib": float(self.rmse_theil_sen_mib),
            "rmse_ols_mib": float(self.rmse_ols_mib),
            "original_indices": ";".join(str(i) for i in self.original_indices),
        }


def partition_durations(
    t_rel_s: np.ndarray,
    ranges: list[tuple[int, int]],
    window_duration_s: float,
) -> list[tuple[float, float, float]]:
    """Return [(start_s, end_s, duration_s)] partitioning [0, T]."""
    t = np.asarray(t_rel_s, dtype=float)
    T = float(window_duration_s)
    if T <= 0:
        raise ValueError("window_duration_s must be positive")
    if not ranges:
        raise ValueError("ranges must not be empty")
    if sorted(ranges) != list(ranges) or ranges[0][0] != 0 or ranges[-1][1] != len(t):
        raise ValueError("ranges must be contiguous and cover the series")
    cuts = [0.0]
    for j in range(1, len(ranges)):
        last_left = ranges[j - 1][1] - 1
        first_right = ranges[j][0]
        cut = 0.5 * (float(t[last_left]) + float(t[first_right]))
        if not (0.0 < cut < T):
            raise ValueError("Invalid midpoint cut outside window")
        cuts.append(cut)
    cuts.append(T)
    if any(b <= a for a, b in zip(cuts[:-1], cuts[1:])):
        raise ValueError("Non-increasing partition cuts")
    return [(cuts[j], cuts[j + 1], cuts[j + 1] - cuts[j]) for j in range(len(ranges))]


def _segment_stats(
    start_idx: int,
    end_idx: int,
    slope: float,
    t_min: np.ndarray,
    y: np.ndarray,
) -> tuple[float, float, float, float, float]:
    """Theil-Sen intercept/RMSE (with given slope) and OLS slope/intercept/RMSE."""
    ts, ys = t_min[start_idx:end_idx], y[start_idx:end_idx]
    # Theil-Sen intercept with the specified slope: median residual
    intercept = float(np.median(ys - slope * ts))
    pred_ts = slope * ts + intercept
    rmse_ts = float(np.sqrt(np.mean((ys - pred_ts) ** 2)))
    ols_slope, ols_intercept, sse = fit_ols_line(ts, ys)
    ols_rmse = float(np.sqrt(sse / len(ys)))
    return intercept, rmse_ts, ols_slope, ols_intercept, ols_rmse


def build_segment_features(
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    ranges: list[tuple[int, int]],
    window_duration_s: float,
) -> list[Segment]:
    """Calculate Theil-Sen slope and partition duration for every segment."""
    t = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    t_min = t / 60.0
    parts = partition_durations(t, ranges, window_duration_s)
    T = float(window_duration_s)
    out: list[Segment] = []
    for i, ((a, b), (ps, pe, dur)) in enumerate(zip(ranges, parts)):
        slope, _ = theil_sen_fit(t_min[a:b], y[a:b])
        if not np.isfinite(slope):
            slope = 0.0
        intercept, rmse_ts, ols_s, ols_i, ols_rmse = _segment_stats(a, b, slope, t_min, y)
        out.append(
            Segment(
                index=i,
                start_idx=int(a),
                end_idx=int(b),
                n_points=int(b - a),
                t_partition_start_s=float(ps),
                t_partition_end_s=float(pe),
                duration_s=float(dur),
                duration_norm=float(dur / T),
                slope_mib_per_min=float(slope),
                intercept_mib=float(intercept),
                ols_slope_mib_per_min=float(ols_s),
                ols_intercept_mib=float(ols_i),
                rmse_theil_sen_mib=float(rmse_ts),
                rmse_ols_mib=float(ols_rmse),
                original_indices=(i,),
            )
        )
    return out


def merge_loss_pair(b1: float, d1: float, b2: float, d2: float) -> float:
    """Weighted information loss E for merging two adjacent segments."""
    if d1 <= 0 or d2 <= 0:
        return float("inf")
    return float((d1 * d2 / (d1 + d2)) * (b1 - b2) ** 2)


def merge_adjacent_segments(
    segments: list[Segment],
    K: int,
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
) -> tuple[list[Segment], list[dict[str, object]]]:
    """Greedy controlled merging of adjacent segments down to K segments.

    If N <= K, returns unchanged segments and empty log.
    """
    if K < 1:
        raise ValueError("K must be >= 1")
    if not segments:
        raise ValueError("No segments to merge")
    t = np.asarray(t_rel_s, dtype=float)
    y = np.asarray(heap_mib, dtype=float)
    t_min = t / 60.0
    current = [replace(s) for s in segments]
    log: list[dict[str, object]] = []
    step = 0
    while len(current) > K:
        step += 1
        best_i = -1
        best_e = float("inf")
        for i in range(len(current) - 1):
            e = merge_loss_pair(
                current[i].slope_mib_per_min,
                current[i].duration_s,
                current[i + 1].slope_mib_per_min,
                current[i + 1].duration_s,
            )
            # deterministic tie-break: earliest adjacent pair
            if e < best_e - 1e-15:
                best_e, best_i = e, i
        if best_i < 0:
            raise RuntimeError("Merging failed to find a pair")
        left, right = current[best_i], current[best_i + 1]
        d1, d2 = left.duration_s, right.duration_s
        b1, b2 = left.slope_mib_per_min, right.slope_mib_per_min
        d_merged = d1 + d2
        b_merged = (b1 * d1 + b2 * d2) / d_merged
        start_idx = left.start_idx
        end_idx = right.end_idx
        intercept, rmse_ts, ols_s, ols_i, ols_rmse = _segment_stats(
            start_idx, end_idx, b_merged, t_min, y
        )
        merged = Segment(
            index=best_i,
            start_idx=start_idx,
            end_idx=end_idx,
            n_points=left.n_points + right.n_points,
            t_partition_start_s=left.t_partition_start_s,
            t_partition_end_s=right.t_partition_end_s,
            duration_s=float(d_merged),
            duration_norm=float(left.duration_norm + right.duration_norm),
            slope_mib_per_min=float(b_merged),
            intercept_mib=float(intercept),
            ols_slope_mib_per_min=float(ols_s),
            ols_intercept_mib=float(ols_i),
            rmse_theil_sen_mib=float(rmse_ts),
            rmse_ols_mib=float(ols_rmse),
            original_indices=tuple(left.original_indices) + tuple(right.original_indices),
        )
        log.append(
            {
                "step": step,
                "left_position_1based": best_i + 1,
                "right_position_1based": best_i + 2,
                "left_original_indices": ";".join(str(i) for i in left.original_indices),
                "right_original_indices": ";".join(str(i) for i in right.original_indices),
                "b1": float(b1),
                "d1_s": float(d1),
                "b2": float(b2),
                "d2_s": float(d2),
                "merge_error_E": float(best_e),
                "b_merged": float(b_merged),
                "d_merged_s": float(d_merged),
                "d_merged_norm": float(left.duration_norm + right.duration_norm),
            }
        )
        new_list = current[:best_i] + [merged] + current[best_i + 2 :]
        # re-index sequence positions, preserve original_indices
        current = [replace(seg, index=i) for i, seg in enumerate(new_list)]
        assert len(current) == len(segments) - step
    # verify contiguous blocks and total duration preservation
    assert len(current) == min(len(segments), K)
    assert abs(sum(s.duration_s for s in current) - sum(s.duration_s for s in segments)) < 1e-8
    return current, log


def compute_merge_loss(
    original: list[Segment],
    merged: list[Segment],
    *,
    n_total_points: int,
) -> dict[str, float | int]:
    """Information-loss metrics for a merge transformation."""
    # map each original index to merged group
    group_of: dict[int, Segment] = {}
    for m in merged:
        for oi in m.original_indices:
            group_of[oi] = m
    T = sum(s.duration_s for s in original)
    if T <= 0:
        raise ValueError("Total duration must be positive")

    # slope-profile distortion weighted by duration
    sq = 0.0
    max_abs = 0.0
    for s in original:
        bm = group_of[s.index].slope_mib_per_min
        delta = abs(s.slope_mib_per_min - bm)
        max_abs = max(max_abs, delta)
        sq += s.duration_s * (s.slope_mib_per_min - bm) ** 2
    profile_rmse = float(np.sqrt(sq / T))

    # reconstruction RMSE (piecewise Theil-Sen lines on raw points)
    if n_total_points <= 0:
        raise ValueError("n_total_points must be positive")
    sse_orig = sum((s.rmse_theil_sen_mib**2) * s.n_points for s in original)
    sse_merged = sum((s.rmse_theil_sen_mib**2) * s.n_points for s in merged)
    rec_rmse_orig = float(np.sqrt(sse_orig / n_total_points))
    rec_rmse_merged = float(np.sqrt(sse_merged / n_total_points))

    def _count_transitions(segs: list[Segment]) -> tuple[int, int]:
        jumps = 0
        sign_changes = 0
        for a, b in zip(segs[:-1], segs[1:]):
            if abs(b.slope_mib_per_min - a.slope_mib_per_min) > TRANSITION_DELTA_MIB_PER_MIN:
                jumps += 1
            if a.slope_mib_per_min * b.slope_mib_per_min < 0:
                sign_changes += 1
        return jumps, sign_changes

    trans_before, sign_before = _count_transitions(original)
    trans_after, sign_after = _count_transitions(merged)

    # short sharp growth segments before / after merging
    sharp_before = [
        s
        for s in original
        if s.slope_mib_per_min >= SHARP_SLOPE_MIB_PER_MIN
        and s.duration_norm <= SHARP_MAX_DURATION_FRAC
    ]
    sharp_lost = 0
    sharp_attenuations: list[float] = []
    for s in sharp_before:
        bm = group_of[s.index].slope_mib_per_min
        if bm < 0.5 * s.slope_mib_per_min:
            sharp_lost += 1
        if s.slope_mib_per_min > 0:
            sharp_attenuations.append(max(0.0, 1.0 - bm / s.slope_mib_per_min))

    max_b_before = max((s.slope_mib_per_min for s in original), default=0.0)
    max_b_after = max((s.slope_mib_per_min for s in merged), default=0.0)
    max_atten = (
        max(0.0, (max_b_before - max_b_after) / max_b_before) if max_b_before > 0 else 0.0
    )
    min_b_before = min((s.slope_mib_per_min for s in original), default=0.0)
    min_b_after = min((s.slope_mib_per_min for s in merged), default=0.0)

    return {
        "n_original_segments": int(len(original)),
        "n_merged_segments": int(len(merged)),
        "merge_count": int(max(0, len(original) - len(merged))),
        "profile_rmse_mib_per_min": profile_rmse,
        "profile_max_abs_slope_delta_mib_per_min": float(max_abs),
        "reconstruction_rmse_original_mib": rec_rmse_orig,
        "reconstruction_rmse_merged_mib": rec_rmse_merged,
        "reconstruction_rmse_increase_mib": float(rec_rmse_merged - rec_rmse_orig),
        "reconstruction_rmse_ratio": float(
            rec_rmse_merged / rec_rmse_orig if rec_rmse_orig > 1e-12 else 1.0
        ),
        "transitions_before": int(trans_before),
        "transitions_after": int(trans_after),
        "transitions_lost": int(max(0, trans_before - trans_after)),
        "sign_changes_before": int(sign_before),
        "sign_changes_after": int(sign_after),
        "sign_changes_lost": int(max(0, sign_before - sign_after)),
        "sharp_growth_segments_before": int(len(sharp_before)),
        "sharp_growth_segments_lost": int(sharp_lost),
        "max_sharp_slope_attenuation_frac": float(max(sharp_attenuations)) if sharp_attenuations else 0.0,
        "max_slope_before_mib_per_min": float(max_b_before),
        "max_slope_after_mib_per_min": float(max_b_after),
        "max_slope_attenuation_frac": float(max_atten),
        "min_slope_before_mib_per_min": float(min_b_before),
        "min_slope_after_mib_per_min": float(min_b_after),
    }


def fingerprint_vectors(
    segments: list[Segment],
    K: int,
    variant: Variant = "C",
) -> dict[str, np.ndarray]:
    """Build padded b, d and mask vectors for a fingerprint variant."""
    if variant not in ("A", "B", "C"):
        raise ValueError(f"Unknown variant: {variant}")
    if K < 1:
        raise ValueError("K must be >= 1")
    N = len(segments)
    if N > K:
        raise ValueError(f"N={N} exceeds K={K}; merge segments first")
    b = np.zeros(K, dtype=float)
    d = np.zeros(K, dtype=float)
    m = np.zeros(K, dtype=float)
    for i, seg in enumerate(segments):
        b[i] = seg.slope_mib_per_min
        d[i] = seg.duration_norm
        m[i] = 1.0
    out = {"b": b, "d": d, "m": m}
    if variant == "B":
        out["x"] = np.concatenate([b, d])
    elif variant == "C":
        out["x"] = np.concatenate([b, d, m])
    else:
        out["x"] = b.copy()
    return out


def feature_column_names(K: int, variant: Variant) -> list[str]:
    if variant == "A":
        return [f"b_{i}" for i in range(1, K + 1)]
    if variant == "B":
        return [f"b_{i}" for i in range(1, K + 1)] + [f"d_{i}" for i in range(1, K + 1)]
    if variant == "C":
        return (
            [f"b_{i}" for i in range(1, K + 1)]
            + [f"d_{i}" for i in range(1, K + 1)]
            + [f"m_{i}" for i in range(1, K + 1)]
        )
    raise ValueError(variant)


def classify_fingerprint_quality(
    *,
    n_original_segments: int,
    K: int,
    loss: dict[str, float | int] | None = None,
) -> tuple[str, list[str]]:
    """Assign a transparent data-quality status for a fingerprint.

    Returns (status, flags).  Status is one of:
      * ``OK`` - no merging required;
      * ``MERGED`` - N > K but merging did not strongly degrade profile;
      * ``MERGED_DEGRADED`` - N > K and merge loss crossed a reporting threshold;
      * ``EXCESSIVE_SEGMENTS`` - N > 2K (special quality status required).
    Reporting thresholds are fixed conventions, not tuned on labels:
      * profile RMSE increase of slope profile > 0.25 MiB/min;
      * raw reconstruction RMSE increase > 1.0 MiB;
      * any short sharp growth segment lost (>50% attenuation);
      * any strong transition (|db| > 0.25 MiB/min) lost.
    """
    flags: list[str] = []
    if n_original_segments <= K:
        return "OK", flags
    if n_original_segments > 2 * K:
        flags.append("EXCESSIVE_SEGMENTS_N_GT_2K")
    degraded = False
    if loss is not None:
        if float(loss.get("profile_rmse_mib_per_min", 0.0)) > 0.25:
            degraded = True
            flags.append("PROFILE_RMSE_GT_0.25_MIB_PER_MIN")
        if float(loss.get("reconstruction_rmse_increase_mib", 0.0)) > 1.0:
            degraded = True
            flags.append("RECONSTRUCTION_RMSE_INCREASE_GT_1_MIB")
        if int(loss.get("sharp_growth_segments_lost", 0)) > 0:
            degraded = True
            flags.append("SHARP_GROWTH_SEGMENT_LOST")
        if int(loss.get("transitions_lost", 0)) > 0:
            degraded = True
            flags.append("STRONG_TRANSITION_LOST")
    if degraded or "EXCESSIVE_SEGMENTS_N_GT_2K" in flags:
        return "EXCESSIVE_SEGMENTS" if "EXCESSIVE_SEGMENTS_N_GT_2K" in flags else "MERGED_DEGRADED", flags
    return "MERGED", flags
