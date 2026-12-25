from __future__ import annotations

import math

import numpy as np
import pytest

from features.fingerprint import (
    Segment,
    build_segment_features,
    classify_fingerprint_quality,
    compute_merge_loss,
    feature_column_names,
    fingerprint_vectors,
    merge_adjacent_segments,
    merge_loss_pair,
    partition_durations,
)
from preprocessing import (
    MIN_POINTS_FOR_SEGMENTATION,
    insufficient_data_fingerprint_status,
    prepare_window_series,
)
from segmentation import InsufficientDataError, segment_series


def _toy_segments(slopes, durs, n_points_per=4):
    """Build toy Segment objects with contiguous point ranges and given d/slopes."""
    segs = []
    a = 0
    T = 1800.0
    for i, (b, d) in enumerate(zip(slopes, durs)):
        b_idx = a + n_points_per
        segs.append(
            Segment(
                index=i,
                start_idx=a,
                end_idx=b_idx,
                n_points=n_points_per,
                t_partition_start_s=sum(durs[:i]) * T,
                t_partition_end_s=sum(durs[: i + 1]) * T,
                duration_s=d * T,
                duration_norm=d,
                slope_mib_per_min=b,
                intercept_mib=0.0,
                ols_slope_mib_per_min=b,
                ols_intercept_mib=0.0,
                rmse_theil_sen_mib=0.0,
                rmse_ols_mib=0.0,
                original_indices=(i,),
            )
        )
        a = b_idx
    return segs


def test_mask_distinguishes_real_zero_slope_from_padding():
    segs = _toy_segments([0.0, 2.0], [0.5, 0.5])
    fp = fingerprint_vectors(segs, K=4, variant="C")
    assert fp["b"].tolist() == [0.0, 2.0, 0.0, 0.0]
    assert fp["d"].tolist() == [0.5, 0.5, 0.0, 0.0]
    assert fp["m"].tolist() == [1.0, 1.0, 0.0, 0.0]
    # real zero slope has m=1, absent segment has m=0 even though b=d=0
    assert fp["m"][0] == 1.0 and fp["b"][0] == 0.0
    assert fp["m"][2] == 0.0 and fp["b"][2] == 0.0


def test_padding_shapes_and_variants_N_less_K():
    segs = _toy_segments([1.0, 3.0], [0.4, 0.6])
    fa = fingerprint_vectors(segs, K=8, variant="A")
    fb = fingerprint_vectors(segs, K=8, variant="B")
    fc = fingerprint_vectors(segs, K=8, variant="C")
    assert len(fa["x"]) == 8
    assert len(fb["x"]) == 16
    assert len(fc["x"]) == 24
    assert fa["x"].tolist() == [1.0, 3.0, 0, 0, 0, 0, 0, 0]
    assert fb["x"].tolist() == [1.0, 3.0, 0, 0, 0, 0, 0, 0, 0.4, 0.6, 0, 0, 0, 0, 0, 0]
    assert fc["x"][16:].tolist() == [1, 1, 0, 0, 0, 0, 0, 0]
    assert feature_column_names(8, "C")[-1] == "m_8"
    assert len(feature_column_names(8, "A")) == 8


def test_N_equals_K_no_merge_and_order():
    slopes = [1.0, 2.0, 3.0, 4.0]
    durs = [0.25, 0.25, 0.25, 0.25]
    segs = _toy_segments(slopes, durs)
    t = np.concatenate([np.array([0, 10, 20, 30]) + i * 450 for i in range(4)]).astype(float)
    y = np.ones_like(t)
    merged, log = merge_adjacent_segments(segs, K=4, t_rel_s=t, heap_mib=y)
    assert log == []
    assert [s.slope_mib_per_min for s in merged] == slopes
    assert [s.original_indices for s in merged] == [(0,), (1,), (2,), (3,)]


def test_N_less_K_no_merge():
    segs = _toy_segments([1.0, 2.0], [0.3, 0.7])
    t = np.arange(8, dtype=float) * 10
    merged, log = merge_adjacent_segments(segs, K=8, t_rel_s=t, heap_mib=np.ones(8))
    assert len(merged) == 2 and log == []
    assert merged[0].original_indices == (0,)
    assert merged[1].original_indices == (1,)


def test_greedy_merge_picks_min_E_and_weighted_formula():
    slopes = [1.0, 1.1, 5.0]
    durs = [0.4, 0.4, 0.2]
    segs = _toy_segments(slopes, durs, n_points_per=5)
    e01 = merge_loss_pair(1.0, 0.4 * 1800, 1.1, 0.4 * 1800)
    e12 = merge_loss_pair(1.1, 0.4 * 1800, 5.0, 0.2 * 1800)
    assert e01 < e12
    t = np.arange(15, dtype=float) * 120
    y = 2.0 + 0.01 * t
    merged, log = merge_adjacent_segments(segs, K=2, t_rel_s=t, heap_mib=y)
    assert len(merged) == 2 and len(log) == 1
    assert log[0]["left_original_indices"] == "0"
    assert log[0]["right_original_indices"] == "1"
    expected_b = (1.0 * 0.4 + 1.1 * 0.4) / (0.4 + 0.4)
    assert merged[0].original_indices == (0, 1)
    assert math.isclose(merged[0].slope_mib_per_min, expected_b, rel_tol=1e-12)
    assert math.isclose(merged[0].duration_norm, 0.8, rel_tol=1e-12)
    assert merged[1].original_indices == (2,)
    assert sum(s.duration_norm for s in merged) == pytest.approx(1.0)


def test_merge_N_greater_K_preserves_order_sum_formula_and_log():
    rng = np.random.default_rng(0)
    nseg = 12
    slopes = rng.normal(0, 2, nseg).tolist()
    durs = rng.dirichlet(np.ones(nseg)).tolist()
    segs = _toy_segments(slopes, durs, n_points_per=3)
    n_pts = nseg * 3
    t = np.linspace(0, 1800, n_pts)
    y = np.linspace(0, 10, n_pts)
    merged, log = merge_adjacent_segments(segs, K=8, t_rel_s=t, heap_mib=y)
    assert len(merged) == 8
    assert len(log) == nseg - 8
    # temporal order: original indices concatenated must be 0..N-1
    concat = [i for s in merged for i in s.original_indices]
    assert concat == list(range(nseg))
    # each merged slope equals duration-weighted average of its original members
    for s in merged:
        members = list(s.original_indices)
        exp_d = sum(durs[i] for i in members)
        exp_b = sum(slopes[i] * durs[i] for i in members) / exp_d
        assert s.duration_norm == pytest.approx(exp_d)
        assert s.slope_mib_per_min == pytest.approx(exp_b, rel=1e-10)
    assert sum(s.duration_norm for s in merged) == pytest.approx(1.0)
    assert sum(s.duration_s for s in merged) == pytest.approx(1800.0)


def test_partition_durations_and_segment_features_sum_to_one():
    t = np.array([100.0, 220.0, 340.0, 460.0, 580.0, 700.0, 820.0, 940.0])
    y = np.array([5.0, 6.0, 7.0, 20.0, 24.0, 28.0, 32.0, 36.0])
    T = 1800.0
    ranges = [(0, 3), (3, 8)]
    parts = partition_durations(t, ranges, T)
    assert sum(p[2] for p in parts) == pytest.approx(T)
    segs = build_segment_features(t, y, ranges, T)
    assert sum(s.duration_norm for s in segs) == pytest.approx(1.0)
    assert [s.original_indices for s in segs] == [(0,), (1,)]
    # first segment rises, second rises faster
    assert segs[0].slope_mib_per_min < segs[1].slope_mib_per_min


def test_compute_merge_loss_zero_when_not_merged():
    segs = _toy_segments([1.0, 2.0], [0.5, 0.5], n_points_per=4)
    loss = compute_merge_loss(segs, segs, n_total_points=8)
    assert loss["merge_count"] == 0
    assert loss["profile_rmse_mib_per_min"] == 0.0
    assert loss["reconstruction_rmse_increase_mib"] == 0.0
    assert loss["transitions_lost"] == 0


def test_insufficient_data_handling():
    with pytest.raises(InsufficientDataError):
        segment_series(np.arange(5, dtype=float), np.arange(5, dtype=float))
    import pandas as pd

    df = pd.DataFrame({"t_abs": [100.0, 220.0, 340.0], "heap_mib": [5.0, 6.0, 7.0], "gc_id": [1, 2, 3]})
    ps = prepare_window_series(df, 0.0, 1800.0)
    assert not ps.is_usable
    assert "INSUFFICIENT_FULL_GC_OBSERVATIONS" in ps.quality_flags
    status = insufficient_data_fingerprint_status()
    assert status["include_in_ml_dataset"] is False
    assert status["data_quality"] == "INSUFFICIENT_FULL_GC_OBSERVATIONS"
    # no interpolation: number of points preserved
    df2 = pd.DataFrame({"t_abs": [100.0, 500.0, 900.0, 1300.0, 1700.0, 1750.0], "heap_mib": [5, 6, 7, 8, 9, 10], "gc_id": range(6)})
    ps2 = prepare_window_series(df2, 0.0, 1800.0)
    assert ps2.n_points == 6 and ps2.is_usable
    assert ps2.diagnostics["max_gap_s"] == pytest.approx(400.0)


def test_quality_classification():
    st, fl = classify_fingerprint_quality(n_original_segments=5, K=8)
    assert st == "OK" and fl == []
    loss_bad = {
        "profile_rmse_mib_per_min": 1.0,
        "reconstruction_rmse_increase_mib": 5.0,
        "sharp_growth_segments_lost": 1,
        "transitions_lost": 2,
    }
    st2, fl2 = classify_fingerprint_quality(n_original_segments=17, K=8, loss=loss_bad)
    assert st2 == "EXCESSIVE_SEGMENTS"
    assert any("N_GT_2K" in f for f in fl2)
    st3, fl3 = classify_fingerprint_quality(n_original_segments=12, K=8, loss=loss_bad)
    assert st3 == "MERGED_DEGRADED"
