"""Train/evaluate all-feature CatBoost and RF on the 2026-12-20 collection (228 scenarios).

Protocols (same outer folds for both models):
  family    - StratifiedGroupKFold(5) by family_id = scenario_class
  mechanism - StratifiedGroupKFold(5) by mechanism_id = combination
  loso      - leave-one-analysis_source-out across old_catalog / metaspace_pkg /
              nativemem_pkg / newtests_pkg

Does NOT use controlling-stake / col_controlling_stake_*.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import binary_metrics, bootstrap_metric_ci  # noqa: E402
from models import (  # noqa: E402
    CONSERVATIVE_CATBOOST_PARAMS,
    fit_catboost_grouped_early_stopping,
    make_catboost,
    make_random_forest,
)

SEED = 42
DATA = ROOT / "data" / "new_collection_20261220"
MODELS = ROOT / "models" / "new_collection_20261220"
TABLES = ROOT / "reports" / "tables" / "new_collection_20261220"
N_BOOT = 1000


def make_rf_pipeline(seed: int) -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("rf", make_random_forest(seed=seed)),
    ])


def make_folds(meta: pd.DataFrame, y: np.ndarray, protocol: str):
    n = len(meta)
    if protocol == "family":
        groups = meta["family_id"].to_numpy(str)
        folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(np.arange(n), y, groups))
        desc = "StratifiedGroupKFold(5) by family_id=scenario_class"
    elif protocol == "mechanism":
        groups = meta["mechanism_id"].to_numpy(str)
        folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED).split(np.arange(n), y, groups))
        desc = "StratifiedGroupKFold(5) by mechanism_id=combination"
    elif protocol == "loso":
        sources = ["old_catalog", "metaspace_pkg", "nativemem_pkg", "newtests_pkg"]
        folds = []
        for s in sources:
            mask = meta["analysis_source"].to_numpy(str) == s
            folds.append((np.where(~mask)[0], np.where(mask)[0]))
        desc = "leave-one-analysis_source-out: " + ", ".join(sources)
        groups = meta["mechanism_id"].to_numpy(str)
    else:
        raise ValueError(protocol)
    for fold, (tr, te) in enumerate(folds):
        assert len(set(y[tr])) == 2, (protocol, fold, "train lacks class")
        # held-out test may contain only one class for a single source in general; assert only train
        assert len(tr) + len(te) == n
    return folds, desc


def evaluate_protocol(name: str, meta: pd.DataFrame, X: pd.DataFrame, y: np.ndarray, desc: str):
    folds, fold_desc = make_folds(meta, y, name)
    groups_inner = meta["mechanism_id"].to_numpy(str)
    n = len(y)
    rows = []
    pred_rows = []
    fold_rows = []
    thresholds = {}
    for model_name in ["catboost", "random_forest"]:
        t0 = time.perf_counter()
        prob = np.full(n, np.nan)
        fold_id = np.full(n, -1, dtype=int)
        for fold, (tr, te) in enumerate(folds):
            if model_name == "catboost":
                p, info = fit_catboost_grouped_early_stopping(
                    X.iloc[tr], y[tr], groups_inner[tr], X.iloc[te],
                    seed=SEED, fold=fold,
                )
                thresholds[f"{model_name}_fold{fold}_best_iter"] = int(info.best_iteration)
            else:
                m = make_rf_pipeline(seed=SEED + fold)
                m.fit(X.iloc[tr], y[tr])
                p = m.predict_proba(X.iloc[te])[:, 1]
                thresholds[f"{model_name}_fold{fold}_rf_estimators"] = 400
            prob[te] = p
            fold_id[te] = fold
            for i in tr:
                fold_rows.append({"protocol": name, "model": model_name, "fold": fold,
                                  "split": "train", "sample_id": meta.iloc[i]["sample_id"]})
            for i in te:
                fold_rows.append({"protocol": name, "model": model_name, "fold": fold,
                                  "split": "test", "sample_id": meta.iloc[i]["sample_id"]})
        pred = (prob >= 0.5).astype(int)
        m = binary_metrics(y, prob, 0.5)
        ci = bootstrap_metric_ci(y, prob, meta["mechanism_id"].to_numpy(str), threshold=0.5,
                                 metrics=["F1", "TPR", "FPR", "Precision", "Recall", "PR_AUC", "ROC_AUC", "BalancedAccuracy"],
                                 n_boot=N_BOOT, seed=2026)
        row = {
            "protocol": name,
            "model": model_name,
            "n": int(n),
            "n_pos": int(y.sum()),
            "threshold": 0.5,
            "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
            "TPR": m["TPR"], "FPR": m["FPR"], "Precision": m["Precision"], "Recall": m["Recall"],
            "F1": m["F1"], "BalancedAccuracy": m["BalancedAccuracy"],
            "PR_AUC": m["PR_AUC"], "ROC_AUC": m["ROC_AUC"], "Brier": m["Brier"],
            "F1_ci_low": ci["F1"]["ci_low"], "F1_ci_high": ci["F1"]["ci_high"],
            "PR_AUC_ci_low": ci["PR_AUC"]["ci_low"], "PR_AUC_ci_high": ci["PR_AUC"]["ci_high"],
            "ROC_AUC_ci_low": ci["ROC_AUC"]["ci_low"], "ROC_AUC_ci_high": ci["ROC_AUC"]["ci_high"],
            "TPR_ci_low": ci["TPR"]["ci_low"], "TPR_ci_high": ci["TPR"]["ci_high"],
            "FPR_ci_low": ci["FPR"]["ci_low"], "FPR_ci_high": ci["FPR"]["ci_high"],
            "elapsed_sec": round(time.perf_counter() - t0, 2),
            "fold_description": fold_desc,
        }
        rows.append(row)
        for i in range(n):
            pred_rows.append({
                "protocol": name, "model": model_name, "sample_id": meta.iloc[i]["sample_id"],
                "label": int(y[i]), "fold": int(fold_id[i]), "prob_raw": float(prob[i]),
                "pred_raw_05": int(pred[i]),
                "analysis_source": meta.iloc[i]["analysis_source"],
                "source_group": meta.iloc[i]["source_group"],
                "family_id": meta.iloc[i]["family_id"],
                "mechanism_id": meta.iloc[i]["mechanism_id"],
                "scenario_type": meta.iloc[i]["scenario_type"],
                "scenario_class": meta.iloc[i]["scenario_class"],
            })
        if name == "loso":
            for src in ["old_catalog", "metaspace_pkg", "nativemem_pkg", "newtests_pkg"]:
                mask = meta["analysis_source"].to_numpy(str) == src
                mm = binary_metrics(y[mask], prob[mask], 0.5)
                src_row = {
                    "model": model_name, "held_out_source": src, "n": int(mask.sum()),
                    "n_pos": int(y[mask].sum()), "n_neg": int((y[mask] == 0).sum()),
                    "TP": int(mm["TP"]), "FP": int(mm["FP"]), "TN": int(mm["TN"]), "FN": int(mm["FN"]),
                    "TPR": mm["TPR"], "FPR": mm["FPR"], "Precision": mm["Precision"],
                    "Recall": mm["Recall"], "F1": mm["F1"], "PR_AUC": mm["PR_AUC"],
                    "ROC_AUC": mm["ROC_AUC"], "Brier": mm["Brier"],
                }
                rows.append({"protocol": "loso_by_source", "model": model_name,
                             "held_out_source": src, "n": src_row["n"], "n_pos": src_row["n_pos"],
                             "TPR": src_row["TPR"], "FPR": src_row["FPR"], "Precision": src_row["Precision"],
                             "Recall": src_row["Recall"], "F1": src_row["F1"], "PR_AUC": src_row["PR_AUC"],
                             "ROC_AUC": src_row["ROC_AUC"], "Brier": src_row["Brier"],
                             "TP": src_row["TP"], "FP": src_row["FP"], "TN": src_row["TN"], "FN": src_row["FN"]})
        print(f"DONE {name} {model_name} F1={m['F1']:.4f} PR_AUC={m['PR_AUC']:.4f} ROC_AUC={m['ROC_AUC']:.4f} elapsed={row['elapsed_sec']}s", flush=True)
    return rows, pred_rows, fold_rows, thresholds


def train_final_models(X: pd.DataFrame, y: np.ndarray, meta: pd.DataFrame, feature_cols: list[str], release: str):
    groups = meta["mechanism_id"].to_numpy(str)
    # Inner group CV to choose a conservative iteration count.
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
    cb_path = MODELS / "catboost_all_features_final.cbm"
    cb.save_model(str(cb_path))
    rf = make_rf_pipeline(seed=SEED)
    rf.fit(X, y)
    rf_path = MODELS / "random_forest_all_features_final.joblib"
    joblib.dump(rf, rf_path)
    # Full-data in-sample sanity predictions (not a performance estimate).
    cb_train = cb.predict_proba(X)[:, 1]
    rf_train = rf.predict_proba(X)[:, 1]
    metadata = {
        "release": release,
        "dataset": "new_collection_20261220",
        "n_rows": int(len(X)), "n_features": int(len(feature_cols)),
        "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "feature_columns": feature_cols,
        "catboost": {
            "file": str(cb_path.relative_to(ROOT)).replace("\\", "/"),
            "iterations": int(best_iter),
            "params": {**CONSERVATIVE_CATBOOST_PARAMS, "iterations": int(best_iter), "random_seed": SEED},
        },
        "random_forest": {
            "file": str(rf_path.relative_to(ROOT)).replace("\\", "/"),
            "pipeline": "SimpleImputer(strategy=median, keep_empty_features=True) + RandomForestClassifier",
            "params": {"n_estimators": 400, "max_depth": 4, "min_samples_leaf": 2,
                       "class_weight": "balanced_subsample", "random_state": SEED, "n_jobs": 1},
        },
        "in_sample_sanity_only": {
            "catboost_accuracy": float(((cb_train >= 0.5).astype(int) == y).mean()),
            "rf_accuracy": float(((rf_train >= 0.5).astype(int) == y).mean()),
        },
        "note": "In-sample sanity only; use OOF tables in reports/tables/new_collection_20261220.",
    }
    (MODELS / "model_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (MODELS / "feature_columns.json").write_text(json.dumps(feature_cols, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def main():
    global MODELS, TABLES
    ap = argparse.ArgumentParser()
    ap.add_argument("--release", default="new_collection_20261220")
    ap.add_argument("--exclude", default="", help="comma-separated feature names to exclude from training")
    args = ap.parse_args()
    MODELS = ROOT / "models" / args.release
    TABLES = ROOT / "reports" / "tables" / args.release
    MODELS.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)

    t_start = time.perf_counter()
    meta = pd.read_csv(DATA / "dataset_228_service_fields.csv")
    df = pd.read_csv(DATA / "dataset_228_all_features.csv")
    fc_info = json.loads((DATA / "feature_columns.json").read_text(encoding="utf-8"))
    all_features = list(fc_info["all_features"])
    exclude_set = {x.strip() for x in args.exclude.split(",") if x.strip()}
    unknown_exclude = sorted(exclude_set - set(all_features))
    assert not unknown_exclude, unknown_exclude
    # Drop only columns that are entirely NaN (unavailable channels), keep every informative feature.
    dropped_all_nan = [c for c in all_features if df[c].isna().all()]
    feature_cols = [c for c in all_features if c not in set(dropped_all_nan) and c not in exclude_set]
    assert not (set(feature_cols) & set(meta.columns))
    X = df[feature_cols].copy()
    y = meta["label"].to_numpy(int)
    print(f"release={args.release} rows={len(meta)} features_all={len(all_features)} dropped_all_nan={len(dropped_all_nan)} excluded={sorted(exclude_set)} active={len(feature_cols)}", flush=True)
    print("dropped_all_nan:", dropped_all_nan, flush=True)

    all_rows, all_preds, all_folds = [], [], []
    threshold_info = {}
    for protocol in ["family", "mechanism", "loso"]:
        folds, desc = make_folds(meta, y, protocol)
        rows, preds, fold_rows, th = evaluate_protocol(protocol, meta, X, y, desc)
        all_rows.extend(rows)
        all_preds.extend(preds)
        all_folds.extend(fold_rows)
        threshold_info[protocol] = th
    metrics_df = pd.DataFrame(all_rows)
    metrics_df.to_csv(TABLES / "metrics_all_protocols.csv", index=False)
    pd.DataFrame(all_preds).to_csv(TABLES / "oof_predictions.csv", index=False)
    pd.DataFrame(all_folds).to_csv(TABLES / "outer_folds.csv", index=False)
    # Split main metrics and loso_by_source for easy reading.
    main_df = metrics_df[metrics_df["protocol"].isin(["family", "mechanism", "loso"])].copy()
    main_df.to_csv(TABLES / "metrics_main.csv", index=False)
    loso_df = metrics_df[metrics_df["protocol"] == "loso_by_source"].copy()
    loso_df.to_csv(TABLES / "metrics_loso_by_source.csv", index=False)
    dataset_summary = {
        "release": args.release,
        "n_rows": int(len(meta)),
        "n_features_all": len(all_features),
        "n_features_active": len(feature_cols),
        "excluded_features": sorted(exclude_set),
        "n_features_excluded": len(exclude_set),
        "dropped_all_nan": dropped_all_nan,
        "source_group_counts": meta["source_group"].value_counts().to_dict(),
        "analysis_source_counts": meta["analysis_source"].value_counts().to_dict(),
        "scenario_type_counts": meta["scenario_type"].value_counts().to_dict(),
        "label_counts": meta["label"].value_counts().to_dict(),
        "family_count": int(meta["family_id"].nunique()),
        "mechanism_count": int(meta["mechanism_id"].nunique()),
        "nan_fraction_active": float(X.isna().to_numpy().mean()),
    }
    (TABLES / "training_summary.json").write_text(json.dumps(dataset_summary, ensure_ascii=False, indent=2), encoding="utf-8")
    meta_final = train_final_models(X, y, meta, feature_cols, args.release)
    (MODELS / "training_artifacts_summary.json").write_text(json.dumps({
        "dataset_summary": dataset_summary,
        "threshold_info": threshold_info,
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("ALL DONE elapsed", round(time.perf_counter() - t_start, 1), "s", flush=True)


if __name__ == "__main__":
    main()
