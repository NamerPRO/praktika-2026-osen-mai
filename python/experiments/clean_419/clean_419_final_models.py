"""Train final CatBoost/RF models on clean 419 (Heap+Metaspace only)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, columns_for_blocks  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import MODELS_DIR, ensure_dir  # noqa: E402
from models import CONSERVATIVE_CATBOOST_PARAMS, make_catboost, make_random_forest  # noqa: E402

K = 8
SEED = 42
DATA = ROOT / "data" / "clean_419"
OUT = ensure_dir(MODELS_DIR / "m1_clean_419")
EXPERIMENTS = {
    "E1_C2": ("C2", []),
    "E2_C2_G1": ("C2", ["G1"]),
    "E3_C2_G2": ("C2", ["G2"]),
    "E4_C2_G1_G2": ("C2", ["G1", "G2"]),
    "E5_C2_G1_G2_G3_Q": ("C2", ["G1", "G2", "G3", "Q"]),
    "E6_D_G1_G2_G3": ("D", ["G1", "G2", "G3"]),
    "E5_F_C2_G1_G2_G3_Q_F": ("C2", ["G1", "G2", "G3", "Q", "F"]),
    "E6_F_D_G1_G2_G3_F": ("D", ["G1", "G2", "G3", "F"]),
}


def main() -> None:
    svc = pd.read_csv(DATA / "dataset_419_service_fields.csv")
    C2 = pd.read_csv(DATA / "dataset_419_C2_bdmask.csv")
    D = pd.read_csv(DATA / "dataset_419_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(DATA / "dataset_419_analytic_features.csv")
    ids = svc["sample_id"].tolist()
    y = svc["label"].to_numpy(int)
    groups = svc["group_key_mechanism"].to_numpy(str)
    analytic_cols = [c for c in an.columns if c in ANALYTIC_FEATURE_COLUMNS]
    base_features = {"C2": feature_column_names_v2(K, "C2"), "D": feature_column_names_v2(K, "D")}
    metadata = {
        "dataset": "clean_419_heap_metaspace",
        "scope": "Java Heap + Metaspace only; 25 out-of-scope/unconfirmed rows excluded",
        "n_train": int(len(svc)), "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "group_key_for_inner_early_stopping": "group_key_mechanism",
        "segmentation": "M1 K=8; analytic v2",
        "final_models": {},
    }
    for exp, (variant, blocks) in EXPERIMENTS.items():
        cols = list(base_features[variant])
        if blocks:
            cols += columns_for_blocks(analytic_cols, blocks)
        base = C2 if variant == "C2" else D
        X = pd.DataFrame({"sample_id": ids})
        for c in base_features[variant]:
            X[c] = base[c].to_numpy(float)
        if blocks:
            for c in columns_for_blocks(analytic_cols, blocks):
                X[c] = an[c].to_numpy(float)
        X = X[cols].copy()
        assert not X.isna().any().any()
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        best_iter = None
        for itr, iva in sgkf.split(X, y, groups):
            if len(set(y[itr])) == 2 and len(set(y[iva])) == 2:
                mv = make_catboost(seed=SEED, iterations=300, early_stopping_rounds=40)
                mv.fit(X.iloc[itr], y[itr], eval_set=(X.iloc[iva], y[iva]), verbose=False)
                bi = int(mv.get_best_iteration() or 0)
                best_iter = max(20, min(bi if bi > 0 else 150, 300))
                break
        best_iter = best_iter or 150
        cb = make_catboost(seed=SEED, iterations=int(best_iter))
        cb.fit(X, y, verbose=False)
        cb_path = OUT / f"catboost_{exp}_final.cbm"
        cb.save_model(str(cb_path))
        rf = make_random_forest(seed=SEED)
        rf.fit(X, y)
        rf_path = OUT / f"random_forest_{exp}_final.joblib"
        joblib.dump(rf, rf_path)
        metadata["final_models"][exp] = {
            "variant": variant, "analytic_blocks": blocks, "n_features": len(cols),
            "feature_columns": cols,
            "catboost": {"file": str(cb_path.relative_to(ROOT)).replace("\\", "/"),
                         "iterations": int(best_iter),
                         "params": {**CONSERVATIVE_CATBOOST_PARAMS, "iterations": int(best_iter), "random_seed": SEED}},
            "random_forest": {"file": str(rf_path.relative_to(ROOT)).replace("\\", "/"),
                              "params": {"n_estimators": 400, "max_depth": 4, "min_samples_leaf": 2,
                                         "class_weight": "balanced_subsample", "random_state": SEED, "n_jobs": 1}},
        }
        print(exp, "catboost iters", best_iter, "saved", flush=True)
    (OUT / "m1_clean_419_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
