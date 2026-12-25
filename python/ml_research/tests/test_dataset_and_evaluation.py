from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from sklearn.model_selection import StratifiedGroupKFold

from dataset import REQUIRED_SERVICE_FIELDS, SERVICE_FIELDS, VARIANT_FILES
from evaluation import (
    binary_metrics_from_pred,
    bootstrap_custom_ci,
    calibration_slope_intercept,
    expected_calibration_error,
)
from evaluation.metrics import binary_metrics

ROOT = Path(__file__).resolve().parents[1]
DATASETS = ROOT / "data" / "datasets"


def test_dataset_files_exist_and_variants_consistent():
    frames = {v: pd.read_csv(DATASETS / f"{f}.csv") for v, f in VARIANT_FILES.items()}
    C = frames["C"]
    assert len(C) == 160
    assert C["sample_id"].is_unique
    assert C["label"].value_counts().to_dict() == {0: 130, 1: 30}
    for req in REQUIRED_SERVICE_FIELDS:
        assert req in C.columns
    for v, df in frames.items():
        assert df["sample_id"].tolist() == C["sample_id"].tolist()
        feat_cols = [c for c in df.columns if c not in SERVICE_FIELDS]
        # numeric features and required service fields must have no NaN;
        # optional string flag fields may be empty after CSV round-trip.
        assert not df[feat_cols].isna().any().any()
        assert not df[["sample_id", "scenario_id", "run_id", "family", "label", "K",
                       "original_segment_count", "merge_count", "data_quality"]].isna().any().any()
        assert not (set(feat_cols) & set(SERVICE_FIELDS))
        expected = {"A": 8, "B": 16, "C": 24}[v]
        assert len(feat_cols) == expected
    # mask/padding/duration invariants
    b_cols = [f"b_{i}" for i in range(1, 9)]
    d_cols = [f"d_{i}" for i in range(1, 9)]
    m_cols = [f"m_{i}" for i in range(1, 9)]
    for _, row in C.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        assert 1 <= n_real <= 8
        m = row[m_cols].to_numpy(float)
        assert np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)
        assert np.all(row[d_cols].to_numpy(float)[n_real:] == 0)
        assert np.all(row[b_cols].to_numpy(float)[n_real:] == 0)
        assert row[d_cols].to_numpy(float).sum() == pytest.approx(1.0, abs=1e-8)


def test_grouped_cv_does_not_split_groups():
    C = pd.read_csv(DATASETS / "dataset_C_bdmask.csv")
    y = C["label"].to_numpy(int)
    groups = C["group_key"].to_numpy(str)
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42)
    for tr, te in sgkf.split(C, y, groups):
        assert set(groups[tr]).isdisjoint(set(groups[te]))
        assert len(set(y[tr])) == 2 and len(set(y[te])) == 2


def test_metrics_confusion_and_bootstrap():
    y = [0, 0, 1, 1]
    prob = [0.1, 0.8, 0.7, 0.2]
    pred = [0, 1, 1, 0]
    m = binary_metrics_from_pred(y, pred, prob)
    assert (m["TP"], m["FP"], m["TN"], m["FN"]) == (1, 1, 1, 1)
    assert m["TPR"] == 0.5 and m["FPR"] == 0.5 and m["Precision"] == 0.5 and m["F1"] == 0.5
    assert m["BalancedAccuracy"] == 0.5
    m2 = binary_metrics(y, prob, threshold=0.5)
    assert m2["TP"] == 1 and m2["FP"] == 1


def test_bootstrap_ci_structure():
    rng = np.random.default_rng(0)
    y = np.array([0] * 30 + [1] * 15)
    prob = np.clip(0.2 + 0.5 * y + rng.normal(0, 0.1, len(y)), 0, 1)
    pred = (prob >= 0.5).astype(int)
    groups = np.array([f"g{i}" for i in range(len(y))])

    def fn(idx):
        m = binary_metrics_from_pred(y[idx], pred[idx], prob[idx])
        return {"F1": float(m["F1"]), "ROC_AUC": float(m["ROC_AUC"])}

    ci = bootstrap_custom_ci(y, groups, fn, n_boot=50, seed=1)
    for k in ("F1", "ROC_AUC"):
        assert ci[k]["ci_low"] <= ci[k]["ci_high"]
        assert np.isfinite(ci[k]["estimate"])


def test_calibration_metrics_basic():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.2, 0.8, 0.9])
    ece, bins = expected_calibration_error(y, p, n_bins=2)
    assert 0.0 <= ece <= 1.0
    assert len(bins) >= 1
    slope, intercept = calibration_slope_intercept(y, p)
    assert slope > 0 and np.isfinite(intercept)
