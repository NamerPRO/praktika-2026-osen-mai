from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from features.theil_sen import theil_sen_fit, theil_sen_slope_mib_per_min
from ingestion.load_corpus import (
    extract_full_gc_series,
    family_of,
    label_from_folder_name,
)
from preprocessing.timeseries import prepare_window_series
from segmentation import build_cost_linear_signal, segment_series, DEFAULT_CONFIG


def test_label_from_folder_name_and_family():
    assert label_from_folder_name("CS_LEAK_01") == 1
    assert label_from_folder_name("BENIGN_001") == 0
    assert label_from_folder_name("CS_BENIGN_01") == 0
    assert label_from_folder_name("apps.newtests.NtLeakAccel") == 1
    assert label_from_folder_name("apps.newtests.NtBenignChurn") == 0
    assert label_from_folder_name("unclear_name") is None
    assert family_of({"scenario_type": "benign", "scenario_class": "benign_stable"}, "benign_v10a") == "benign_stable"
    assert family_of({"scenario_type": "leak", "scenario_class": "whatever"}, "controlling-stake") == "cs_leak"


def test_extract_full_gc_only_g1full_after_in_window():
    bundle = {
        "recording": {"startSec": 100.0, "endSec": 200.0},
        "gc": [
            {"t": 110.0, "gcId": 1, "when": "Before GC", "name": "G1Full", "heapUsedMiB": 50.0},
            {"t": 110.1, "gcId": 1, "when": "After GC", "name": "G1Full", "heapUsedMiB": 20.0},
            {"t": 110.1, "gcId": 1, "when": "After GC", "name": "G1New", "heapUsedMiB": 999.0},
            {"t": 110.1, "gcId": 2, "when": "After GC", "name": "G1Old", "heapUsedMiB": 888.0},
            {"t": 150.0, "gcId": 3, "when": "Before GC", "name": "G1Full", "heapUsedMiB": 60.0},
            {"t": 150.1, "gcId": 3, "when": "After GC", "name": "G1Full", "heapUsedMiB": 25.0},
            {"t": 208.0, "gcId": 4, "when": "Before GC", "name": "G1Full", "heapUsedMiB": 70.0},
            {"t": 210.0, "gcId": 4, "when": "After GC", "name": "G1Full", "heapUsedMiB": 26.0},
            {"t": 88.0, "gcId": 5, "when": "Before GC", "name": "G1Full", "heapUsedMiB": 55.0},
            {"t": 90.0, "gcId": 5, "when": "After GC", "name": "G1Full", "heapUsedMiB": 19.0},
        ],
    }
    ex = extract_full_gc_series(bundle)
    assert ex.series["heap_mib"].tolist() == [20.0, 25.0]
    assert ex.series["t_rel_s"].tolist() == pytest.approx([10.1, 50.1])
    assert ex.n_after_total == 4 and ex.n_after_in_window == 2
    assert ex.n_after_after_end == 1 and ex.n_after_before_start == 1
    assert ex.unmatched_after_ids == []
    assert ex.unmatched_before_ids == []


def test_prepare_window_series_monotonicity_duplicates_no_interpolation():
    df = pd.DataFrame(
        {
            "t_abs": [220.0, 100.0, 160.0, 160.0],
            "heap_mib": [6.0, 5.0, 5.5, 5.6],
            "gc_id": [2, 1, 3, 4],
        }
    )
    ps = prepare_window_series(df, 0.0, 1800.0)
    assert not ps.is_usable
    assert "DUPLICATE_TIMESTAMPS" in ps.quality_flags
    assert ps.n_points == 4  # no interpolation / no silent row deletion
    # valid unsorted input is sorted stably
    df2 = pd.DataFrame({"t_abs": [200.0, 100.0, 150.0, 300.0, 500.0, 700.0], "heap_mib": [7, 5, 6, 8, 9, 10], "gc_id": range(6)})
    ps2 = prepare_window_series(df2, 0.0, 1800.0)
    assert ps2.is_usable
    assert np.all(np.diff(ps2.t_rel_s) > 0)
    assert ps2.diagnostics["time_monotonic"] is True
    assert ps2.t_rel_s.tolist() == [100.0, 150.0, 200.0, 300.0, 500.0, 700.0]


def test_theil_sen_exact_small_example_and_units():
    # points: (0,0), (1,1), (2,4) -> pairwise slopes 1,2,3 -> median 2, intercept median(y-2x)=0
    slope, intercept = theil_sen_fit(np.array([0.0, 1.0, 2.0]), np.array([0.0, 1.0, 4.0]))
    assert slope == pytest.approx(2.0)
    assert intercept == pytest.approx(0.0)
    # time in seconds: 1 MiB per 60 s = 1 MiB/min
    s = theil_sen_slope_mib_per_min(np.array([0.0, 60.0, 120.0]), np.array([0.0, 1.0, 2.0]))
    assert s == pytest.approx(1.0)


def test_segmentation_constant_and_curved_series():
    t = np.linspace(100, 1780, 15)
    y_linear = 5.0 + 0.05 * t
    bkps, ranges = segment_series(t, y_linear, DEFAULT_CONFIG)
    assert len(ranges) == 1 and bkps == []
    # accelerating curve should be split
    y_curve = 5.0 + 0.0002 * (t - 100) ** 2
    bkps2, ranges2 = segment_series(t, y_curve, DEFAULT_CONFIG)
    assert len(ranges2) >= 2
    sig = build_cost_linear_signal(t, y_curve)
    assert sig.shape == (15, 3)
    assert np.allclose(sig[:, 2], 1.0)
