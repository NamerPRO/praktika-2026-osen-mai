"""Ablation experiment: YoungGC M1 profile + G1 + available F_i features.

Models:
  - CatBoost with NaN native handling, conservative params, no feature weights.
  - RandomForest with fold-local SimpleImputer(median, keep_empty_features=True)
    + MissingIndicator(features='all') + RF (fixed missing-indicator schema).

Protocols (same folds for all models/feature sets):
  - family:    StratifiedGroupKFold(5) by family_id (scenario_class)
  - mechanism: StratifiedGroupKFold(5) by mechanism_id (combination)
  - loso:      leave-one-analysis_source-out (4 sources)

Metrics (raw threshold 0.5):
  F1, PR-AUC, ROC-AUC, TPR/Recall, FPR, Precision, BalancedAccuracy, Brier,
  with 95% cluster bootstrap CI by mechanism_id (1000 resamples).
  LOSO additional table by held-out source.

Does NOT use controlling_stake.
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
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline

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
N_BOOT = 1000
DATA_DIR = ROOT / "data" / "new_collection_20261220"
FEAT_DIR = ROOT / "data" / "new_collection_20261220_ablation_ygc_g1_f"
OUT_TABLES = ROOT / "reports" / "tables" / "younggc_g1_f_ablation_20261221"
OUT_MODELS = ROOT / "models" / "younggc_g1_f_ablation_20261221"
OUT_TABLES.mkdir(parents=True, exist_ok=True)
OUT_MODELS.mkdir(parents=True, exist_ok=True)

METRIC_NAMES = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "BalancedAccuracy", "Brier"]


def make_rf_pipeline(seed: int) -> Pipeline:
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([
        ("prep", prep),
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
        assert len(tr) + len(te) == n
    return folds, desc


def build_sets(blocks: dict):
    G1 = blocks["G1"]
    YG = blocks["YG_M1"]
    F1 = blocks["F1"]
    F3_MAIN = "f3_positive_oldgen_delta_over_window_share_xmx"
    F3_PERYGC = "f3_positive_oldgen_delta_per_ygc_share_xmx"
    F5 = ["f5_object_age_p95_log1p", "f5_object_age_median_log1p"]
    F5_UPTIME = ["f5_object_age_p95_over_jvm_uptime"]
    F6 = blocks["F6"]
    core = G1 + YG
    sets = {
        "G1_only": G1,
        "YG_M1_only": YG,
        "G1+YG_M1": core,
        "core+F1": core + F1,
        "core+F1_last": core + [F1[0]],
        "core+F1_last+median": core + [F1[0], F1[1]],
        "core+F3_window": core + [F3_MAIN],
        "core+F3_per_ygc": core + [F3_PERYGC],
        "core+F5": core + F5,
        "core+F5_uptime": core + F5_UPTIME,
        "core+F6": core + F6,
        "G1+YG_M1+F_all": core + F1 + [F3_MAIN] + F5 + F6,
    }
    return sets


def eval_one(feature_set: str, cols: list[str], protocol: str, folds, meta: pd.DataFrame, X: pd.DataFrame, y: np.ndarray):
    n = len(y)
    groups_inner = meta["mechanism_id"].to_numpy(str)
    groups_ci = meta["mechanism_id"].to_numpy(str)
    n_clusters = int(len(pd.unique(groups_ci)))
    out_rows = []
    pred_rows = []
    fold_best_rows = []
    for model_name in ["catboost", "random_forest"]:
        t0 = time.perf_counter()
        prob = np.full(n, np.nan)
        fold_ids = np.full(n, -1, dtype=int)
        best_iters = []
        for fold, (tr, te) in enumerate(folds):
            if model_name == "catboost":
                p, info = fit_catboost_grouped_early_stopping(
                    X.iloc[tr], y[tr], groups_inner[tr], X.iloc[te],
                    seed=SEED, fold=fold,
                )
                best_iters.append(int(info.best_iteration))
                fold_best_rows.append({
                    "feature_set": feature_set, "protocol": protocol, "model": model_name,
                    "fold": int(fold), "best_iteration": int(info.best_iteration),
                })
            else:
                m = make_rf_pipeline(seed=SEED + fold)
                m.fit(X.iloc[tr], y[tr])
                p = m.predict_proba(X.iloc[te])[:, 1]
            prob[te] = p
            fold_ids[te] = fold
        pred = (prob >= 0.5).astype(int)
        m = binary_metrics(y, prob, 0.5)
        ci = bootstrap_metric_ci(
            y, prob, groups_ci, threshold=0.5,
            metrics=METRIC_NAMES, n_boot=N_BOOT, seed=2026,
        )
        row = {
            "feature_set": feature_set, "protocol": protocol, "model": model_name,
            "n": int(n), "n_pos": int(y.sum()), "n_clusters_mech": n_clusters,
            "threshold": 0.5,
            "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
        }
        for k in METRIC_NAMES:
            row[k] = float(m[k])
            row[f"{k}_ci_low"] = float(ci[k]["ci_low"])
            row[f"{k}_ci_high"] = float(ci[k]["ci_high"])
        row["elapsed_sec"] = round(time.perf_counter() - t0, 2)
        if model_name == "catboost":
            row["mean_best_iteration"] = float(np.mean(best_iters)) if best_iters else float("nan")
        out_rows.append(row)
        for i in range(n):
            pred_rows.append({
                "feature_set": feature_set, "protocol": protocol, "model": model_name,
                "sample_id": meta.iloc[i]["sample_id"], "label": int(y[i]),
                "fold": int(fold_ids[i]), "prob_raw": float(prob[i]), "pred_raw_05": int(pred[i]),
                "scenario_type": meta.iloc[i]["scenario_type"],
                "scenario_class": meta.iloc[i]["scenario_class"],
                "analysis_source": meta.iloc[i]["analysis_source"],
                "source_group": meta.iloc[i]["source_group"],
                "family_id": meta.iloc[i]["family_id"],
                "mechanism_id": meta.iloc[i]["mechanism_id"],
            })
        if protocol == "loso":
            for src in ["old_catalog", "metaspace_pkg", "nativemem_pkg", "newtests_pkg"]:
                mask = meta["analysis_source"].to_numpy(str) == src
                mm = binary_metrics(y[mask], prob[mask], 0.5)
                out_rows.append({
                    "feature_set": feature_set, "protocol": "loso_by_source", "model": model_name,
                    "held_out_source": src, "n": int(mask.sum()),
                    "n_pos": int(y[mask].sum()), "n_neg": int((y[mask] == 0).sum()),
                    "n_clusters_mech": int(len(pd.unique(groups_ci[mask]))),
                    "TP": int(mm["TP"]), "FP": int(mm["FP"]), "TN": int(mm["TN"]), "FN": int(mm["FN"]),
                    **{k: float(mm[k]) for k in METRIC_NAMES},
                })
    return out_rows, pred_rows, fold_best_rows


def train_final_models(X: pd.DataFrame, y: np.ndarray, meta: pd.DataFrame, cols: list[str], set_name: str, best_iter: int):
    cb_path = OUT_MODELS / "catboost_G1_YG_M1_F_all_final.cbm"
    rf_path = OUT_MODELS / "random_forest_G1_YG_M1_F_all_final.joblib"
    cb_params = dict(CONSERVATIVE_CATBOOST_PARAMS)
    cb_params.update({"iterations": int(best_iter), "random_seed": SEED})
    cb = make_catboost(seed=SEED, iterations=int(best_iter))
    cb.fit(X, y, verbose=False)
    cb.save_model(str(cb_path))
    rf = make_rf_pipeline(seed=SEED)
    rf.fit(X, y)
    joblib.dump(rf, rf_path)
    metadata = {
        "experiment": "younggc_g1_f_ablation_20261221",
        "feature_set": set_name,
        "dataset": "new_collection_20261220 (228 rows) + ablation features",
        "n_rows": int(len(X)), "n_features": int(len(cols)),
        "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "feature_columns": cols,
        "catboost": {
            "file": str(cb_path.relative_to(ROOT)).replace("\\", "/"),
            "iterations": int(best_iter), "params": cb_params,
            "feature_weights": "not used",
        },
        "random_forest": {
            "file": str(rf_path.relative_to(ROOT)).replace("\\", "/"),
            "pipeline": "FeatureUnion[SimpleImputer(strategy=median, keep_empty_features=True), MissingIndicator(features='all')] + RandomForestClassifier",
            "params": {"n_estimators": 400, "max_depth": 4, "min_samples_leaf": 2,
                       "class_weight": "balanced_subsample", "random_state": SEED, "n_jobs": 1},
        },
        "note": "Final models fit on all 228 rows; OOF metrics are in reports/tables/younggc_g1_f_ablation_20261221.",
    }
    (OUT_MODELS / "model_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT_MODELS / "feature_columns.json").write_text(json.dumps(cols, ensure_ascii=False, indent=2), encoding="utf-8")
    return metadata


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sets", default="", help="comma-separated subset of feature sets (for testing)")
    ap.add_argument("--protocols", default="family,mechanism,loso")
    ap.add_argument("--no-final", action="store_true")
    args = ap.parse_args()
    t_start = time.perf_counter()
    meta = pd.read_csv(DATA_DIR / "dataset_228_service_fields.csv")
    df = pd.read_csv(FEAT_DIR / "dataset_ablation_features.csv")
    info = json.loads((FEAT_DIR / "feature_columns.json").read_text(encoding="utf-8"))
    assert len(meta) == len(df) == 228
    assert meta["sample_id"].tolist() == df["sample_id"].tolist() or set(meta["sample_id"]) == set(df["sample_id"])
    # Align df to meta order
    df = df.set_index("sample_id").loc[meta["sample_id"]].reset_index()
    y = meta["label"].to_numpy(int)
    all_sets = build_sets(info["blocks"])
    # sanity: all requested columns exist
    for s, cols in all_sets.items():
        missing = [c for c in cols if c not in df.columns]
        assert not missing, (s, missing)
    if args.sets:
        wanted = [x.strip() for x in args.sets.split(",") if x.strip()]
        all_sets = {k: v for k, v in all_sets.items() if k in wanted}
    protocols = [x.strip() for x in args.protocols.split(",") if x.strip()]
    print("sets:", list(all_sets.keys()), "protocols:", protocols, flush=True)
    set_info = {
        s: {"n_features": len(cols), "columns": cols,
            "nan_fraction": float(df[cols].isna().to_numpy().mean()),
            "any_nan_rows": int(df[cols].isna().any(axis=1).sum())}
        for s, cols in all_sets.items()
    }
    (OUT_TABLES / "feature_sets.json").write_text(json.dumps(set_info, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics_rows, pred_rows, fold_best_rows = [], [], []
    folds_by_protocol = {}
    for protocol in protocols:
        folds, desc = make_folds(meta, y, protocol)
        folds_by_protocol[protocol] = {"description": desc, "n_folds": len(folds)}
        # save outer folds (once)
        fold_rows = []
        for fold, (tr, te) in enumerate(folds):
            for i in tr:
                fold_rows.append({"protocol": protocol, "fold": fold, "split": "train", "sample_id": meta.iloc[i]["sample_id"]})
            for i in te:
                fold_rows.append({"protocol": protocol, "fold": fold, "split": "test", "sample_id": meta.iloc[i]["sample_id"]})
        pd.DataFrame(fold_rows).to_csv(OUT_TABLES / f"outer_folds_{protocol}.csv", index=False)

    for si, (set_name, cols) in enumerate(all_sets.items(), 1):
        X = df[cols].copy()
        print(f"\n=== [{si}/{len(all_sets)}] {set_name}: {len(cols)} features ===", flush=True)
        for protocol in protocols:
            folds, desc = make_folds(meta, y, protocol)
            t0 = time.perf_counter()
            rows, preds, best = eval_one(set_name, cols, protocol, folds, meta, X, y)
            metrics_rows.extend(rows)
            pred_rows.extend(preds)
            fold_best_rows.extend(best)
            # incremental writes
            pd.DataFrame(metrics_rows).to_csv(OUT_TABLES / "metrics_all.csv", index=False)
            pd.DataFrame(pred_rows).to_csv(OUT_TABLES / "oof_predictions.csv", index=False)
            pd.DataFrame(fold_best_rows).to_csv(OUT_TABLES / "fold_best_iterations.csv", index=False)
            main = [r for r in rows if r.get("protocol") == protocol]
            for rr in main:
                print(f"  {protocol:9s} {rr['model']:12s} F1={rr['F1']:.3f} PR-AUC={rr['PR_AUC']:.3f} "
                      f"ROC-AUC={rr['ROC_AUC']:.3f} TPR={rr['TPR']:.3f} FPR={rr['FPR']:.3f} "
                      f"elapsed={time.perf_counter()-t0:.1f}s", flush=True)
        # compact main metrics for this set after all protocols
    mdf = pd.DataFrame(metrics_rows)
    mdf.to_csv(OUT_TABLES / "metrics_all.csv", index=False)
    main_df = mdf[mdf["protocol"].isin(protocols)].copy()
    main_df.to_csv(OUT_TABLES / "metrics_main.csv", index=False)
    loso_df = mdf[mdf["protocol"] == "loso_by_source"].copy()
    if len(loso_df):
        loso_df.to_csv(OUT_TABLES / "metrics_loso_by_source.csv", index=False)
    # ablation deltas vs G1+YG_M1 within same protocol/model
    if "G1+YG_M1" in all_sets:
        core = main_df[main_df["feature_set"] == "G1+YG_M1"].set_index(["protocol", "model"])
        d_rows = []
        for r in main_df.to_dict("records"):
            key = (r["protocol"], r["model"])
            if key in core.index:
                cr = core.loc[key]
                d = {"feature_set": r["feature_set"], "protocol": r["protocol"], "model": r["model"]}
                for k in METRIC_NAMES:
                    d[f"delta_{k}"] = float(r[k] - cr[k])
                d_rows.append(d)
        pd.DataFrame(d_rows).to_csv(OUT_TABLES / "ablation_deltas_vs_core.csv", index=False)
    summary = {
        "experiment": "younggc_g1_f_ablation_20261221",
        "n_rows": int(len(meta)), "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "feature_sets": set_info,
        "protocols": folds_by_protocol,
        "n_clusters_mechanism": int(meta["mechanism_id"].nunique()),
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
        "catboost": "conservative params, no feature_weights; NaN native",
        "random_forest": "FeatureUnion SimpleImputer(median, keep_empty_features=True)+MissingIndicator(features='all') inside train fold; RF 400 trees depth4 min_leaf2 class_weight=balanced_subsample",
    }
    (OUT_TABLES / "training_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    if not args.no_final and "G1+YG_M1+F_all" in all_sets:
        fb = pd.DataFrame(fold_best_rows)
        fb_full = fb[(fb["feature_set"] == "G1+YG_M1+F_all") & (fb["model"] == "catboost")]
        best_iter = int(round(float(fb_full["best_iteration"].median()))) if len(fb_full) else 150
        best_iter = max(20, min(best_iter, 300))
        cols = all_sets["G1+YG_M1+F_all"]
        train_final_models(df[cols].copy(), y, meta, cols, "G1+YG_M1+F_all", best_iter)
        print("final models saved; best_iter=", best_iter, flush=True)
    print("ALL DONE elapsed", round(time.perf_counter() - t_start, 1), "s", flush=True)


if __name__ == "__main__":
    main()
