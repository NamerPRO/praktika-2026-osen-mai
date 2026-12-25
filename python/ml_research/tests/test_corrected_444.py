from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CORR = ROOT / "data" / "corrected_444"
EVAL = ROOT / "reports" / "tables" / "corrected_444"


def test_corrected_444_schema_sources_and_grouping():
    svc = pd.read_csv(CORR / "dataset_444_service_fields.csv")
    C2 = pd.read_csv(CORR / "dataset_444_C2_bdmask.csv")
    D = pd.read_csv(CORR / "dataset_444_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(CORR / "dataset_444_analytic_features.csv")
    assert len(svc) == len(C2) == len(D) == len(an) == 444
    assert svc["sample_id"].is_unique
    assert svc["label"].value_counts().to_dict() == {0: 230, 1: 214}
    agg = svc.groupby("analysis_source")["label"].agg(["size", "sum"]).to_dict()
    assert agg["size"] == {"real_v10": 184, "real_challenge": 60, "synthetic": 200}
    assert agg["sum"] == {"real_v10": 84, "real_challenge": 30, "synthetic": 100}
    assert svc["family_id"].nunique() == 44
    assert svc["mechanism_id"].nunique() == 113
    # all variants of one mechanism must share mechanism_id; LEAK_004/005/006 same group
    assert svc.loc[svc.sample_id.isin(["LEAK_004", "LEAK_005", "LEAK_006"]), "mechanism_id"].nunique() == 1
    assert svc.loc[svc.sample_id == "LEAK_004", "mechanism_id"].iloc[0] == "MECH::InnerClassReference"
    # synthetic v2: all G2/G3 channels available
    syn = an[an["provenance_source"] == "synthetic"]
    assert len(syn) == 200
    assert syn["g1_status_valid"].sum() == 200
    assert syn["g2_status_valid"].sum() == 200
    assert syn["g3_status_valid"].sum() == 200
    assert syn["g2_status_missing"].sum() == 0 and syn["g3_status_missing"].sum() == 0
    # no direct service IDs as features
    forbid = {"sample_id", "scenario_id", "run_id", "label", "group_key", "family_id", "mechanism_id", "provenance_source", "analysis_source"}
    for df in (C2, D):
        fcols = [c for c in df.columns if c.startswith(("b_", "d_", "m_", "hs_", "he_", "H_"))]
        assert fcols and not (set(fcols) & forbid)
    an_cols = [c for c in an.columns if c.startswith(("g1_", "g2_", "g3_", "q_", "f_"))]
    assert an_cols and not (set(an_cols) & forbid)


def test_corrected_444_eval_folds_oof_and_source_diagnostics():
    audit = json.loads((EVAL / "corrected_444_fold_audit.json").read_text(encoding="utf-8"))
    assert audit["family"]["overlap_groups"] == 0
    assert audit["mechanism"]["overlap_groups"] == 0
    assert set(audit["loso"]["sources"]) == {"real_v10", "real_challenge", "synthetic"}
    m = pd.read_csv(EVAL / "corrected_444_metrics_all.csv")
    assert set(m["protocol_grouping"]) == {"family", "mechanism", "loso"}
    assert set(m["model_family"]) == {"catboost", "random_forest"}
    assert len(m) == 3 * 2 * 8 * 3
    # OOF rows for all corrected protocols exist and cover 444 * 8 observations
    for prot in ["family", "mechanism", "loso"]:
        for mod in ["catboost", "rf"]:
            p = pd.read_csv(EVAL / f"corrected_{prot}_{mod}_oof_predictions.csv")
            assert len(p) == 444 * 8
            assert p.groupby("experiment")["sample_id"].nunique().eq(444).all()
    sc = pd.read_csv(EVAL / "source_classifier_diagnostics.csv")
    assert len(sc) == 24
    assert sc["accuracy"].between(0, 1).all()
    # mechanism folds: InnerClassReference only in one test fold
    mf = pd.read_csv(EVAL / "mechanism_folds.csv")
    sub = mf[(mf["mechanism_id"] == "MECH::InnerClassReference") & (mf["split"] == "test")]
    assert sub["fold"].nunique() == 1
    assert set(sub["sample_id"]) == {"LEAK_004", "LEAK_005", "LEAK_006"}


def test_source_diagnostics_old_v1_oof_evidence_exists():
    ev = json.loads((EVAL / "original_v1_oof_evidence.json").read_text(encoding="utf-8"))
    for name in ["m1_444_oof_predictions.csv", "m1_444_rf_oof_predictions.csv"]:
        assert ev[name]["exists"] is True
        assert ev[name]["rows"] == 3552
        assert len(ev[name]["sha256"]) == 64
