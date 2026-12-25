from __future__ import annotations

import numpy as np

from features.fingerprint_v2 import feature_column_names_v2, fingerprint_v2_vectors
from segmentation.attempt2 import (
    DEFAULT_ATTEMPT2_CONFIG,
    SegmentV2,
    segment_window_attempt2,
)
from synthetic import FAMILY_COUNTS, generate_synthetic_corpus


def test_attempt2_linear_with_isolated_spike_is_robust():
    t = np.linspace(100, 1680, 14)
    y = 5.0 + 0.04 * t
    y[5] += 40.0
    segs, diag = segment_window_attempt2(t, y, 1800.0)
    assert len(segs) == 1
    assert segs[0].n_outliers >= 1
    # 0.04 MiB per second = 2.4 MiB/min
    assert abs(segs[0].slope_mib_per_min - 2.4) < 0.05
    assert abs(sum(s.duration_norm for s in segs) - 1.0) < 1e-9


def test_attempt2_oscillation_plateau_produces_single_center_segment():
    t = np.linspace(100, 1680, 24)
    y = np.where(np.arange(24) % 2 == 0, 140.0, 60.0) + 0.01 * np.arange(24)
    segs, diag = segment_window_attempt2(t, y, 1800.0)
    assert len(segs) == 1
    assert segs[0].segment_type == "oscillation_plateau"
    assert abs(segs[0].slope_mib_per_min) < 1e-9
    assert abs(segs[0].intercept_mib - 100.0) < 5.0
    assert segs[0].osc_low_mib < segs[0].osc_high_mib


def test_attempt2_discontinuity_endpoints_and_feature_D():
    t = np.linspace(100, 1680, 15)
    segs = [
        SegmentV2(0, 0, 5, 5, "linear", 2.0, 5.0, 0, 600, 600, 1 / 3, 5, 25, 5, 25, 5, 25, 0, 4),
        SegmentV2(1, 5, 10, 5, "plateau", 0.0, 30.0, 600, 1200, 600, 1 / 3, 30, 30, 30, 30, 30, 30, 5, 9),
        SegmentV2(2, 10, 15, 5, "linear", -1.0, 60.0, 1200, 1800, 600, 1 / 3, 40, 30, 40, 30, 40, 30, 10, 14),
    ]
    fp = fingerprint_v2_vectors(segs, K=8, window_heap_start_mib=5.0, window_heap_end_mib=30.0, variant="D")["x"]
    names = feature_column_names_v2(8, "D")
    assert len(fp) == 42 and len(names) == 42
    assert fp[names.index("hs_1")] == 5.0 and fp[names.index("he_2")] == 30.0
    # discontinuity is visible: seg1 end 25 vs seg2 start 30
    assert fp[names.index("hs_2")] != fp[names.index("he_1")]
    assert fp[names.index("H_window_start")] == 5.0 and fp[names.index("H_window_end")] == 30.0
    assert fp[names.index("m_3")] == 1.0 and fp[names.index("m_4")] == 0.0


def test_synthetic_corpus_size_and_families():
    assert sum(FAMILY_COUNTS.values()) == 200
    assert len(FAMILY_COUNTS) == 20
    scs = generate_synthetic_corpus(seed=20261217)
    assert len(scs) == 200
    assert sum(sc.label for sc in scs) == 100
    assert all(len(sc.java_source) > 100 and "public class" in sc.java_source for sc in scs)
    assert all(len(sc.ground_truth) >= 1 for sc in scs)
