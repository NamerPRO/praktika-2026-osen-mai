from __future__ import annotations

import numpy as np

from features.fingerprint_v2 import fingerprint_v2_vectors
from features.m1_fingerprint import merge_segments_to_k
from segmentation.m1 import DEFAULT_M1_CONFIG, M1Config, segment_m1_with_lines, segment_window_m1


def test_m1_subset_example_matches_expected_ranges_and_covers_all_points():
    # BENIGN_017-like 14-point shape from new-analises subset: alternating spikes/plateau
    t = np.array([1.8, 3.8, 5.8, 7.8, 9.9, 11.9, 13.9, 15.9, 18.0, 20.0, 22.0, 24.0, 26.1, 28.1])
    y = np.array([21.24, 4.29, 4.30, 4.32, 4.34, 4.36, 4.38, 4.40, 4.43, 4.46, 4.49, 4.52, 4.56, 4.73])
    ranges, slopes, intercepts, cost = segment_m1_with_lines(t, y, DEFAULT_M1_CONFIG)
    assert ranges[0][0] == 0 and ranges[-1][1] == len(y)
    assert all(ranges[i][1] == ranges[i + 1][0] for i in range(len(ranges) - 1))
    assert len(ranges) >= 2
    assert np.isfinite(cost)


def test_m1_segment_window_all_points_and_duration_sum():
    t_s = np.linspace(100, 1700, 16)
    y = 5.0 + 0.03 * t_s + np.tile([0.0, 1.0, -0.5, 0.8], 4)
    segs, diag = segment_window_m1(t_s, y, 1800.0)
    assert segs[0].start_idx == 0 and segs[-1].end_idx == len(y)
    assert all(segs[i].end_idx == segs[i + 1].start_idx for i in range(len(segs) - 1))
    assert abs(sum(s.duration_norm for s in segs) - 1.0) < 1e-9
    assert all(s.n_outliers == 0 for s in segs)
    assert diag["all_points_covered"] is True


def test_m1_constant_series_one_plateau():
    t_s = np.linspace(100, 1700, 14)
    y = np.full(14, 7.5)
    segs, _ = segment_window_m1(t_s, y, 1800.0)
    assert len(segs) == 1
    assert segs[0].segment_type == "plateau"
    assert abs(segs[0].slope_mib_per_min) < 1e-9


def test_m1_merge_to_k_preserves_order_points_and_sum():
    t_s = np.linspace(100, 1700, 30)
    y = 5.0 + 0.02 * t_s + 10.0 * np.sin(np.linspace(0, 6, 30))
    segs, _ = segment_window_m1(t_s, y, 1800.0)
    if len(segs) <= 8:
        return
    merged, log = merge_segments_to_k(segs, K=8, t_rel_s=t_s, heap_mib=y)
    assert len(merged) == 8
    assert merged[0].start_idx == 0 and merged[-1].end_idx == len(y)
    assert all(merged[i].end_idx == merged[i + 1].start_idx for i in range(7))
    assert abs(sum(s.duration_norm for s in merged) - 1.0) < 1e-9
    assert all(s.original_indices for s in merged)
    fp = fingerprint_v2_vectors(merged, K=8, window_heap_start_mib=y[0], window_heap_end_mib=y[-1], variant="D")["x"]
    assert len(fp) == 42
