from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
META = ROOT / "models" / "m1_analytic" / "m1_analytic_experiments_metadata.json"
TABLES = ROOT / "reports" / "tables" / "m1_analytic"


def test_analytic_experiments_artifacts_and_feature_blocks():
    if not META.exists():
        return
    meta = json.loads(META.read_text(encoding="utf-8"))
    for name in [
        "E1_C2", "E2_C2_G1", "E3_C2_G2", "E4_C2_G1_G2",
        "E5_C2_G1_G2_G3_Q", "E6_D_G1_G2_G3",
        "E5_F_C2_G1_G2_G3_Q_F", "E6_F_D_G1_G2_G3_F",
    ]:
        assert name in meta["final_models"]
        info = meta["final_models"][name]
        assert (ROOT / info["file"]).exists()
        cols = info["feature_columns"]
        assert len(cols) == info["n_features"]
        if name == "E2_C2_G1":
            assert any(c.startswith("g1_") for c in cols)
            assert not any(c.startswith(("g2_", "g3_", "q_")) for c in cols)
        if name == "E5_C2_G1_G2_G3_Q":
            assert any(c.startswith("g1_") for c in cols)
            assert any(c.startswith("g2_") for c in cols)
            assert any(c.startswith("g3_") for c in cols)
            assert any(c.startswith("q_") for c in cols)
        if name == "E6_D_G1_G2_G3":
            assert "H_window_start" in cols and "H_window_end" in cols
            assert any(c.startswith("g1_") for c in cols)
            assert any(c.startswith("g2_") for c in cols)
            assert any(c.startswith("g3_") for c in cols)
            assert not any(c.startswith("q_") for c in cols)
    wide = pd.read_csv(TABLES / "m1_analytic_metrics_wide.csv")
    assert len(wide) == 24  # 8 experiments x 3 protocols
    for _, row in wide.iterrows():
        assert row["F1_ci_low"] <= row["F1"] <= row["F1_ci_high"]
        assert row["PR_AUC_ci_low"] <= row["PR_AUC"] <= row["PR_AUC_ci_high"]


def test_random_forest_analytic_artifacts():
    meta_path = ROOT / "models" / "m1_analytic" / "m1_analytic_rf_metadata.json"
    if not meta_path.exists():
        return
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    exp_names = ["E1_C2", "E2_C2_G1", "E3_C2_G2", "E4_C2_G1_G2", "E5_C2_G1_G2_G3_Q", "E6_D_G1_G2_G3"]
    for name in exp_names:
        info = meta["final_models"][name]
        assert info["file"].endswith(f"random_forest_{name}_final.joblib")
        assert (ROOT / info["file"]).exists()
        assert meta["experiments"][name]["n_features"] == info["n_features"]
    wide = pd.read_csv(TABLES / "m1_analytic_rf_metrics_wide.csv")
    assert len(wide) == 24
    # same outer folds as CatBoost: experiments produce identical number of rows/protocols
    preds = pd.read_csv(TABLES / "m1_analytic_rf_oof_predictions.csv")
    assert len(preds) == 160 * 8
    assert set(preds["experiment"].unique()) == set(meta["experiments"].keys())


def test_e1_reproduces_previous_m1_catboost_c2_baseline():
    old = ROOT / "reports" / "tables" / "m1_catboost" / "m1_oof_predictions.csv"
    new = TABLES / "m1_analytic_oof_predictions.csv"
    if not old.exists() or not new.exists():
        return
    old_c2 = pd.read_csv(old)
    old_c2 = old_c2[old_c2["model"] == "catboost_C2"].set_index("sample_id").sort_index()
    new_e1 = pd.read_csv(new)
    new_e1 = new_e1[new_e1["experiment"] == "E1_C2"].set_index("sample_id").sort_index()
    assert old_c2.index.tolist() == new_e1.index.tolist()
    assert np.allclose(old_c2["prob_raw"], new_e1["prob_raw"], atol=1e-10)
    assert np.array_equal(old_c2["pred_raw_05"].to_numpy(), new_e1["pred_raw_05"].to_numpy())
