"""Attempt-2 fingerprint including heap start/end (discontinuity-aware).

Because a piecewise-linear representation is generally discontinuous at
segment boundaries, slope and duration alone do not determine the level of a
segment.  The Attempt-2 fingerprint therefore includes for every real segment:
    b_i        Theil-Sen / robust slope, MiB/min
    d_i        normalized duration, sum=1
    hs_i       heap at segment start (robust inlier observation), MiB
    he_i       heap at segment end   (robust inlier observation), MiB
    m_i        mask (1 real segment, 0 padding)
plus global window endpoints:
    H_start    observed heap at the first Full GC point of the window
    H_end      observed heap at the last Full GC point of the window
Order for K segments:
    [b_1..b_K, d_1..d_K, hs_1..hs_K, he_1..he_K, m_1..m_K, H_start, H_end]
Dimension = 5K + 2 (K=8 -> 42).
"""
from __future__ import annotations

import numpy as np

from segmentation.attempt2 import SegmentV2


def feature_column_names_v2(K: int, variant: str = "D") -> list[str]:
    b = [f"b_{i}" for i in range(1, K + 1)]
    d = [f"d_{i}" for i in range(1, K + 1)]
    hs = [f"hs_{i}" for i in range(1, K + 1)]
    he = [f"he_{i}" for i in range(1, K + 1)]
    m = [f"m_{i}" for i in range(1, K + 1)]
    if variant == "A2":
        return b
    if variant == "B2":
        return b + d
    if variant == "C2":
        return b + d + m
    if variant == "D":
        return b + d + hs + he + m + ["H_window_start", "H_window_end"]
    raise ValueError(variant)


def fingerprint_v2_vectors(
    segments: list[SegmentV2],
    K: int,
    window_heap_start_mib: float,
    window_heap_end_mib: float,
    variant: str = "D",
) -> dict[str, np.ndarray]:
    N = len(segments)
    if N > K:
        raise ValueError(f"N={N} exceeds K={K}")
    b = np.zeros(K)
    d = np.zeros(K)
    hs = np.zeros(K)
    he = np.zeros(K)
    m = np.zeros(K)
    for i, seg in enumerate(segments):
        b[i] = seg.slope_mib_per_min
        d[i] = seg.duration_norm
        hs_i = seg.heap_start_inlier_mib if np.isfinite(seg.heap_start_inlier_mib) else seg.heap_start_obs_mib
        he_i = seg.heap_end_inlier_mib if np.isfinite(seg.heap_end_inlier_mib) else seg.heap_end_obs_mib
        hs[i] = hs_i
        he[i] = he_i
        m[i] = 1.0
    out = {"b": b, "d": d, "hs": hs, "he": he, "m": m}
    if variant == "A2":
        out["x"] = b.copy()
    elif variant == "B2":
        out["x"] = np.concatenate([b, d])
    elif variant == "C2":
        out["x"] = np.concatenate([b, d, m])
    elif variant == "D":
        out["x"] = np.concatenate([b, d, hs, he, m, np.array([float(window_heap_start_mib), float(window_heap_end_mib)])])
    else:
        raise ValueError(variant)
    return out
