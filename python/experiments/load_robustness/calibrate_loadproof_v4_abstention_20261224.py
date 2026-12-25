# -*- coding: utf-8 -*-
"""Calibrate abstention policy for LOADPROOF V4 on TRAIN ONLY (OOF CV).

Train = 300 load-matched rows (full original 150 w01-w12 + 150 extended), no synthetic.
Uses the exact CatBoost/RandomForest configuration and threshold 0.5.
Selects per-model confidence margin so OOF abstention <= 5% (largest grid
point satisfying the budget) and derives input-health references from train.
External tests are never read here.
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.metrics import f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
sys.path.insert(0, str(ROOT / "src"))
from models import make_catboost, make_random_forest  # noqa: E402

TRAIN = ROOT / "data" / "loadproof_v4_20261224" / "train_loadproof_v4.csv.gz"
SELECTED = ROOT / "data" / "loadproof_v4_20261224" / "selected_features.json"
OUT = ROOT / "config" / "abstention_loadproof_v4_20261224.json"
OUT.parent.mkdir(parents=True, exist_ok=True)

MARGIN_GRID = [0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.10, 0.15]
OOF_ABSTAIN_BUDGET = 0.05
BATCH_CONSTANT_THRESHOLD = 0.20
NAN_FRACTION_THRESHOLD = 0.05
MIN_BATCH_SIZE = 10
CRITICAL_MISSING = ["native_b_heap", "lif_live_yield_late_per_alloc"]
SEED = 42
CV_SEED = 2026


def make_rf():
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([
        ("prep", prep),
        ("rf", make_random_forest(seed=SEED)),
    ])


def main():
    t0 = time.perf_counter()
    df = pd.read_csv(TRAIN)
    sel_doc = json.loads(SELECTED.read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    assert len(selected) == 336
    assert set(selected) <= set(df.columns)
    X = df[selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    y = df["label"].astype(int).to_numpy()
    assert len(df) == 300 and int(y.sum()) == 150

    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)
    oof = {"catboost": np.zeros(len(df)), "random_forest": np.zeros(len(df))}
    for fold, (tr, va) in enumerate(skf.split(X, y), 1):
        cb = make_catboost(seed=SEED)
        cb.fit(X.iloc[tr], y[tr], verbose=False)
        oof["catboost"][va] = cb.predict_proba(X.iloc[va])[:, 1]
        rf = make_rf()
        rf.fit(X.iloc[tr], y[tr])
        oof["random_forest"][va] = rf.predict_proba(X.iloc[va])[:, 1]
        print("fold", fold, "done", flush=True)

    margin_by_model, oof_summary = {}, {}
    for kind, p in oof.items():
        margin = np.abs(p - 0.5)
        chosen = None
        rows = []
        for th in MARGIN_GRID:
            abst = margin < th
            covered = ~abst
            acc_all = float(np.mean((p >= 0.5) == y))
            acc_cov = float(np.mean((p[covered] >= 0.5) == y[covered])) if covered.any() else float("nan")
            rows.append({
                "margin": th,
                "abstain_fraction": float(abst.mean()),
                "coverage": float(covered.mean()),
                "covered_accuracy": acc_cov,
                "accuracy_all": acc_all,
            })
            if float(abst.mean()) <= OOF_ABSTAIN_BUDGET + 1e-12:
                chosen = th
        if chosen is None:
            chosen = MARGIN_GRID[0]
        margin_by_model[kind] = float(chosen)
        oof_summary[kind] = {
            "auc": float(roc_auc_score(y, p)),
            "f1_at_0_5": float(f1_score(y, (p >= 0.5).astype(int))),
            "chosen_margin": float(chosen),
            "chosen_abstain_fraction": float((margin < chosen).mean()),
            "chosen_covered_accuracy": float(np.mean((p[margin >= chosen] >= 0.5) == y[margin >= chosen]))
            if (margin >= chosen).any() else float("nan"),
            "accuracy_all": float(np.mean((p >= 0.5) == y)),
            "grid": rows,
        }
        print(kind, "chosen margin", chosen, "oof_abstain", (margin < chosen).mean(), flush=True)

    finite = np.isfinite(X.to_numpy(dtype=float))
    nan_frac = 1.0 - finite.mean(axis=1)
    constant_mask_all = X.nunique(dropna=True) <= 1
    rng = np.random.default_rng(CV_SEED)
    batch_fracs = []
    for _ in range(300):
        idx = rng.choice(len(df), 50, replace=False)
        sub = X.iloc[idx]
        batch_fracs.append(float((sub.nunique(dropna=True) <= 1).mean()))
    missing_both = int((X["native_b_heap"].isna() & X["lif_live_yield_late_per_alloc"].isna()).sum())
    policy = {
        "schema_version": "1.0",
        "policy_id": "LOADPROOF_V4_ABSTENTION_20261224",
        "model_package": "CANDIDATE_FINAL_MODEL_2",
        "model_metadata_path": "models/loadproof_v4_20261224/model_metadata.json",
        "threshold": 0.5,
        "selected_features": selected,
        "nan_fraction_max": NAN_FRACTION_THRESHOLD,
        "batch_constant_fraction_max": BATCH_CONSTANT_THRESHOLD,
        "min_batch_size_for_batch_gate": MIN_BATCH_SIZE,
        "critical_missing_features": CRITICAL_MISSING,
        "margin_min_by_model": margin_by_model,
        "margin_grid": MARGIN_GRID,
        "oof_abstention_budget": OOF_ABSTAIN_BUDGET,
        "calibration": {
            "source": str(TRAIN.relative_to(WORKSPACE)).replace("\\", "/"),
            "source_sha256": hashlib.sha256(TRAIN.read_bytes()).hexdigest(),
            "n_rows": int(len(df)), "n_leak": int(y.sum()),
            "train_composition": {
                "loadmatched150": int((df["row_type"] == "loadmatched150").sum()),
                "extended150": int((df["row_type"] == "extended150").sum()),
                "synthetic": 0,
            },
            "oof_cv": f"StratifiedKFold(n_splits=5, shuffle=True, random_state={CV_SEED})",
            "models": oof_summary,
            "train_reference": {
                "nan_fraction_row_max": float(nan_frac.max()),
                "constant_feature_count_whole_train": int(constant_mask_all.sum()),
                "batch50_constant_fraction_quantiles": {
                    str(q): float(np.quantile(batch_fracs, q)) for q in [0.0, 0.5, 0.9, 0.95, 0.99, 1.0]
                },
                "critical_missing_both_rows_train": missing_both,
                "note": "Thresholds fixed from train/CV only; external tests were not used.",
            },
        },
    }
    OUT.write_text(json.dumps(policy, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, "elapsed", round(time.perf_counter() - t0, 1), flush=True)
    print(json.dumps({
        "margin_by_model": margin_by_model,
        "oof": {k: {kk: vv for kk, vv in v.items() if kk != "grid"} for k, v in oof_summary.items()},
        "train_ref": policy["calibration"]["train_reference"],
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
