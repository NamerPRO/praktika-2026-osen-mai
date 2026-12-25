"""Helpers for M1 fingerprints: controlled merging when N > K."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from segmentation.attempt2 import SegmentV2


def merge_segments_to_k(
    segments: list[SegmentV2],
    K: int,
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
) -> tuple[list[SegmentV2], list[dict]]:
    """Greedy adjacent merging down to K segments (for dense M1 windows).

    E = (d1*d2/(d1+d2)) * (b1-b2)^2; b_merged = (b1*d1+b2*d2)/(d1+d2);
    d_merged = d1+d2; temporal order preserved; all points remain assigned.
    """
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(heap_mib, dtype=float)
    cur = [replace(s) for s in segments]
    log = []
    step = 0
    while len(cur) > K:
        step += 1
        best_i, best_e = -1, float("inf")
        for i in range(len(cur) - 1):
            d1, d2 = cur[i].duration_s, cur[i + 1].duration_s
            b1, b2 = cur[i].slope_mib_per_min, cur[i + 1].slope_mib_per_min
            e = (d1 * d2 / (d1 + d2)) * (b1 - b2) ** 2
            if e < best_e - 1e-15:
                best_e, best_i = e, i
        left, right = cur[best_i], cur[best_i + 1]
        d1, d2 = left.duration_s, right.duration_s
        b1, b2 = left.slope_mib_per_min, right.slope_mib_per_min
        d_m = d1 + d2
        b_m = (b1 * d1 + b2 * d2) / d_m
        a, b = left.start_idx, right.end_idx
        ts, ys = t_min[a:b], y[a:b]
        # line with weighted slope, anchored at the mean of the merged block
        ic = float(np.mean(ys - b_m * ts))
        rmse = float(np.sqrt(np.mean((ys - (b_m * ts + ic)) ** 2)))
        ps, pe = left.t_start_s, right.t_end_s
        dur = left.duration_s + right.duration_s
        merged = SegmentV2(
            index=best_i,
            start_idx=a,
            end_idx=b,
            n_points=left.n_points + right.n_points,
            segment_type="plateau" if abs(b_m) < 1e-6 else "linear",
            slope_mib_per_min=float(b_m),
            intercept_mib=float(ic),
            t_start_s=float(ps),
            t_end_s=float(pe),
            duration_s=float(dur),
            duration_norm=float(left.duration_norm + right.duration_norm),
            heap_start_fit_mib=float(b_m * (ps / 60.0) + ic),
            heap_end_fit_mib=float(b_m * (pe / 60.0) + ic),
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
            original_indices=tuple(left.original_indices) + tuple(right.original_indices),
        )
        log.append(
            {
                "step": step,
                "left_position_1based": best_i + 1,
                "right_position_1based": best_i + 2,
                "left_original_indices": ";".join(str(i) for i in left.original_indices),
                "right_original_indices": ";".join(str(i) for i in right.original_indices),
                "b1": float(b1), "d1_s": float(d1), "b2": float(b2), "d2_s": float(d2),
                "merge_error_E": float(best_e), "b_merged": float(b_m), "d_merged_s": float(d_m),
                "d_merged_norm": float(left.duration_norm + right.duration_norm),
            }
        )
        new_list = cur[:best_i] + [merged] + cur[best_i + 2 :]
        cur = [replace(s, index=i) for i, s in enumerate(new_list)]
    return cur, log
