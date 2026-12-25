from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parents[1]
DATA_M1 = ROOT / "data" / "datasets" / "m1"
TABLES = ROOT / "reports" / "tables" / "m1_catboost"
MODELS_M1 = ROOT / "models" / "m1"

VARIANT_FILES = {
    "A2": ("dataset_m1_A2_b.csv", 8),
    "B2": ("dataset_m1_B2_bd.csv", 16),
    "C2": ("dataset_m1_C2_bdmask.csv", 24),
    "D": ("dataset_m1_D_b_d_hs_he_mask.csv", 42),
}


def test_m1_dataset_variants_and_quality_flags():
    service = pd.read_csv(DATA_M1 / "dataset_m1_service_fields.csv")
    assert len(service) == 160
    assert service["sample_id"].is_unique
    assert service["label"].value_counts().to_dict() == {0: 130, 1: 30}
    assert service["data_quality"].value_counts().to_dict() == {"OK_M1": 156, "MERGED_DENSE_M1": 4}
    dense = service.loc[service["data_quality"] == "MERGED_DENSE_M1"].set_index("sample_id")
    assert set(dense.index) == {"BENIGN_040", "BENIGN_051", "BENIGN_082", "BENIGN_098"}
    assert dense["original_segment_count"].to_dict() == {
        "BENIGN_040": 50,
        "BENIGN_051": 33,
        "BENIGN_082": 60,
        "BENIGN_098": 22,
    }
    service_ids = service["sample_id"].tolist()
    for variant, (fname, dim) in VARIANT_FILES.items():
        df = pd.read_csv(DATA_M1 / fname)
        assert len(df) == 160
        assert df["sample_id"].tolist() == service_ids
        feat_cols = [
            c for c in df.columns
            if c.startswith(("b_", "d_", "m_", "hs_", "he_")) or c.startswith("H_window")
        ]
        assert len(feat_cols) == dim, variant
        assert not df[feat_cols].isna().any().any()
    # mask / padding / duration invariants on variant D
    D = pd.read_csv(DATA_M1 / "dataset_m1_D_b_d_hs_he_mask.csv")
    b_cols = [f"b_{i}" for i in range(1, 9)]
    d_cols = [f"d_{i}" for i in range(1, 9)]
    m_cols = [f"m_{i}" for i in range(1, 9)]
    for _, row in D.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        assert 1 <= n_real <= 8
        m = row[m_cols].to_numpy(float)
        assert np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)
        assert np.all(row[d_cols].to_numpy(float)[n_real:] == 0)
        assert np.all(row[b_cols].to_numpy(float)[n_real:] == 0)
        assert abs(row[d_cols].to_numpy(float).sum() - 1.0) < 1e-8


def test_m1_grouped_outer_folds_are_leakage_free():
    folds = pd.read_csv(TABLES / "m1_outer_group_folds.csv")
    service = pd.read_csv(DATA_M1 / "dataset_m1_service_fields.csv")
    groups = service.set_index("sample_id")["group_key"]
    assert set(folds["sample_id"]) == set(service["sample_id"])
    test_counts = folds[folds["split"] == "test"].groupby("sample_id").size()
    assert (test_counts == 1).all()
    for fold, g in folds.groupby("fold"):
        test_ids = set(g.loc[g["split"] == "test", "sample_id"])
        train_ids = set(g.loc[g["split"] == "train", "sample_id"])
        assert len(test_ids) == 32 and len(train_ids) == 128
        assert set(groups[list(test_ids)]).isdisjoint(set(groups[list(train_ids)]))
        y = service.set_index("sample_id")["label"]
        assert int(y[list(test_ids)].sum()) == 6


def test_m1_catboost_final_model_metadata_and_prediction():
    meta = json.loads((MODELS_M1 / "m1_final_models_metadata.json").read_text(encoding="utf-8"))
    assert meta["primary_model"] == "catboost_D_balanced"
    primary = meta["primary_model_file"]
    assert primary == "models/m1/catboost_m1_D_balanced_final.cbm"
    model_path = ROOT / primary
    assert model_path.exists()
    info = meta["final_models"]["catboost_D_balanced"]
    assert info["n_features"] == 42
    assert info["params"]["auto_class_weights"] == "Balanced"
    assert len(info["feature_columns"]) == 42
    model = CatBoostClassifier()
    model.load_model(str(model_path))
    D = pd.read_csv(DATA_M1 / "dataset_m1_D_b_d_hs_he_mask.csv")
    X = D[info["feature_columns"]]
    proba = model.predict_proba(X)[:, 1]
    assert proba.shape == (160,)
    assert np.all(np.isfinite(proba))
    assert proba.min() >= 0.0 and proba.max() <= 1.0
    cal = joblib.load(MODELS_M1 / "platt_calibrator_m1_final.joblib")
    logits = np.log(np.clip(proba, 1e-6, 1 - 1e-6) / (1 - np.clip(proba, 1e-6, 1 - 1e-6)))
    cal_proba = cal.predict_proba(logits.reshape(-1, 1))[:, 1]
    assert cal_proba.shape == (160,)
    assert np.all(np.isfinite(cal_proba))


def test_m1_catboost_metrics_and_confusion_artifacts_consistent():
    wide = pd.read_csv(TABLES / "m1_metrics_wide.csv")
    for col in ["TPR_ci_low", "TPR_ci_high", "F1_ci_low", "F1_ci_high", "PR_AUC_ci_low", "PR_AUC_ci_high"]:
        assert col in wide.columns
    primary = wide[wide["model"] == "catboost_D_balanced"]
    assert set(primary["protocol"]) == {"raw_05", "inner_threshold", "calibrated_05"}
    for _, row in primary.iterrows():
        assert row["F1_ci_low"] <= row["F1"] <= row["F1_ci_high"]
        assert row["PR_AUC_ci_low"] <= row["PR_AUC"] <= row["PR_AUC_ci_high"]
    counts = pd.read_csv(TABLES / "m1_confusion_counts.csv")
    for _, row in counts.iterrows():
        assert row["TP"] + row["FP"] + row["TN"] + row["FN"] == 160
        assert row["TP"] + row["FN"] == 30
    cal = pd.read_csv(TABLES / "m1_calibration_summary.csv")
    assert set(cal["model"]) >= {"catboost_D_balanced", "random_forest_C2"}
    assert set(cal["probability_type"]) == {"raw", "platt_nested"}
    assert (cal["ECE"] >= 0).all() and (cal["ECE"] <= 1).all()
