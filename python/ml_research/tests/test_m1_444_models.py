from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models" / "m1_444_models"
TABLES = ROOT / "reports" / "tables" / "m1_444"

EXPS = [
    "E1_C2", "E2_C2_G1", "E3_C2_G2", "E4_C2_G1_G2",
    "E5_C2_G1_G2_G3_Q", "E6_D_G1_G2_G3",
    "E5_F_C2_G1_G2_G3_Q_F", "E6_F_D_G1_G2_G3_F",
]


def test_444_model_artifacts_both_families():
    cb_meta = json.loads((MODELS / "m1_444_experiments_metadata.json").read_text(encoding="utf-8"))
    rf_meta = json.loads((MODELS / "m1_444_rf_metadata.json").read_text(encoding="utf-8"))
    assert cb_meta["n_train_samples"] == 444 and cb_meta["n_leak"] == 214
    assert rf_meta["n_train_samples"] == 444 and rf_meta["n_leak"] == 214
    for name in EXPS:
        cb = cb_meta["final_models"][name]
        rf = rf_meta["final_models"][name]
        assert (ROOT / cb["file"]).exists() and cb["file"].startswith("models/m1_444_models/catboost_")
        assert (ROOT / rf["file"]).exists() and rf["file"].startswith("models/m1_444_models/random_forest_")
        assert cb["file"].endswith(".cbm") and rf["file"].endswith(".joblib")
        assert cb["n_features"] == rf["n_features"]
        assert cb["variant"] == rf["variant"]
    allm = pd.read_csv(TABLES / "m1_444_all_metrics_wide.csv")
    assert len(allm) == 48
    assert set(allm["model_family"]) == {"catboost", "random_forest"}
    assert set(allm["experiment"]) == set(EXPS)
    assert set(allm["protocol"]) == {"raw_05", "inner_threshold", "calibrated_05"}
    for fam, fname in [("catboost", "m1_444_confusion_counts.csv"), ("random_forest", "m1_444_rf_confusion_counts.csv")]:
        c = pd.read_csv(TABLES / fname)
        assert len(c) == 24
        for _, row in c.iterrows():
            assert row["TP"] + row["FP"] + row["TN"] + row["FN"] == 444
            assert row["TP"] + row["FN"] == 214
    by_src = pd.read_csv(TABLES / "m1_444_by_source_metrics.csv")
    assert {"real_160", "leak_tests", "synthetic"} <= set(by_src["source_group"])
    assert (by_src.groupby(["model_family", "experiment", "protocol"])["n"].sum() == 444).all()
    assert (by_src.groupby("source_group")["n"].max().to_dict() == {"leak_tests": 84, "real_160": 160, "synthetic": 200})
