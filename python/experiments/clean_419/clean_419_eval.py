"""Corrected 444 evaluation: grouped by family, by mechanism, and Leave-One-Source-Out.

Protocols:
  family     - StratifiedGroupKFold(5) by corrected family_id
  mechanism  - StratifiedGroupKFold(5) by corrected mechanism component id
  loso       - Leave-One-Source-Out across balanced analysis_source:
               real_v10 / real_challenge / synthetic (both classes in each source)

Every model/protocol uses identical outer folds; inner group-disjoint CV is
used for CatBoost early stopping, inner_threshold and Platt calibration.
All OOF predictions per observation are saved.

Run examples:
  python corrected_444_eval.py --protocol family --model catboost
  python corrected_444_eval.py --protocol mechanism --model rf
  python corrected_444_eval.py --protocol loso --model catboost
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import (  # noqa: E402
    binary_metrics_from_pred,
    bootstrap_custom_ci,
    calibration_slope_intercept,
    expected_calibration_error,
)
from features.analytic import ANALYTIC_FEATURE_COLUMNS, columns_for_blocks  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import TABLES_DIR, ensure_dir  # noqa: E402
from models import (  # noqa: E402
    CONSERVATIVE_CATBOOST_PARAMS,
    fit_catboost_grouped_early_stopping,
    make_catboost,
    make_random_forest,
)

K = 8
SEED = 42
N_BOOT = 1000
DATA = ROOT / "data" / "clean_419"
TABLES = ensure_dir(TABLES_DIR / "clean_419")

METRIC_NAMES = ["TPR", "FPR", "Precision", "Recall", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]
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


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def inner_oof_and_derived(X_train, y_train, groups_train, *, model: str, seed: int, best_iter: int):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    inner_probs = np.zeros(len(y_train), dtype=float)
    splits = list(sgkf.split(X_train, y_train, groups_train))
    for j, (itr, iva) in enumerate(splits):
        if model == "catboost":
            m = make_catboost(seed=seed + j, iterations=int(max(20, best_iter)))
            m.fit(X_train.iloc[itr], y_train[itr], verbose=False)
        else:
            m = make_random_forest(seed=seed + j)
            m.fit(X_train.iloc[itr], y_train[itr])
        inner_probs[iva] = m.predict_proba(X_train.iloc[iva])[:, 1]
    uniq = np.unique(inner_probs)
    mids = 0.5 * (uniq[:-1] + uniq[1:]) if len(uniq) > 1 else np.array([])
    candidates = np.unique(np.concatenate([[0.5, 1.0], uniq, mids]))
    best_thr_ba, best_ba = 0.5, -1.0
    best_thr_f1, best_f1 = 0.5, -1.0
    for thr in candidates:
        pred = (inner_probs >= thr).astype(int)
        mm = binary_metrics_from_pred(y_train, pred)
        ba, f1 = float(mm["BalancedAccuracy"]), float(mm["F1"])
        if ba > best_ba + 1e-12 or (abs(ba - best_ba) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_ba - 0.5)):
            best_ba, best_thr_ba = ba, float(thr)
        if f1 > best_f1 + 1e-12 or (abs(f1 - best_f1) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_f1 - 0.5)):
            best_f1, best_thr_f1 = f1, float(thr)
    cal = LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)
    cal.fit(logit(inner_probs).reshape(-1, 1), y_train)
    return best_thr_ba, best_thr_f1, cal


def make_folds(service: pd.DataFrame, y: np.ndarray, protocol: str):
    n = len(service)
    if protocol == "family":
        groups = service["group_key_family"].to_numpy(str)
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        folds = list(sgkf.split(np.arange(n), y, groups))
        fold_group_values = [set(groups[te]) for _, te in folds]
        info = {"protocol": "family", "groups": "group_key_family", "n_groups": int(len(set(groups)))}
    elif protocol == "mechanism":
        groups = service["group_key_mechanism"].to_numpy(str)
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        folds = list(sgkf.split(np.arange(n), y, groups))
        fold_group_values = [set(groups[te]) for _, te in folds]
        info = {"protocol": "mechanism", "groups": "group_key_mechanism", "n_groups": int(len(set(groups)))}
    elif protocol == "loso":
        sources = ["real_v10", "real_challenge", "synthetic"]
        groups = service["group_key_mechanism"].to_numpy(str)
        folds = []
        for s in sources:
            mask = service["analysis_source"].to_numpy(str) == s
            tr = np.where(~mask)[0]
            te = np.where(mask)[0]
            folds.append((tr, te))
        fold_group_values = [set(service.iloc[te]["analysis_source"]) for _, te in folds]
        info = {"protocol": "loso", "held_out": sources}
    else:
        raise ValueError(protocol)
    fold_rows = []
    for fold, (tr, te) in enumerate(folds):
        assert set(groups[tr]).isdisjoint(set(groups[te])) if protocol != "loso" else True
        assert len(set(y[tr])) == 2 and len(set(y[te])) == 2, (protocol, fold)
        for i in tr:
            fold_rows.append({"sample_id": service.iloc[i]["sample_id"], "fold": fold, "split": "train", **{k: service.iloc[i][k] for k in ["provenance_source", "analysis_source", "family_id", "mechanism_id", "label"]}})
        for i in te:
            fold_rows.append({"sample_id": service.iloc[i]["sample_id"], "fold": fold, "split": "test", **{k: service.iloc[i][k] for k in ["provenance_source", "analysis_source", "family_id", "mechanism_id", "label"]}})
    return folds, pd.DataFrame(fold_rows), info


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--protocol", choices=["family", "mechanism", "loso"], required=True)
    ap.add_argument("--model", choices=["catboost", "rf"], required=True)
    ap.add_argument("--experiments", default="")
    args = ap.parse_args()
    model = "catboost" if args.model == "catboost" else "rf"
    exps = list(EXPERIMENTS) if not args.experiments else [x.strip() for x in args.experiments.split(",") if x.strip()]
    t_start = time.perf_counter()
    service = pd.read_csv(DATA / "dataset_419_service_fields.csv")
    C2 = pd.read_csv(DATA / "dataset_419_C2_bdmask.csv")
    D = pd.read_csv(DATA / "dataset_419_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(DATA / "dataset_419_analytic_features.csv")
    ids = service["sample_id"].tolist()
    assert len(ids) == 419 and C2["sample_id"].tolist() == ids == D["sample_id"].tolist() == an["sample_id"].tolist()
    y = service["label"].to_numpy(int)
    analytic_cols = [c for c in an.columns if c in ANALYTIC_FEATURE_COLUMNS]
    assert len(analytic_cols) == len(ANALYTIC_FEATURE_COLUMNS)
    base_features = {"C2": feature_column_names_v2(K, "C2"), "D": feature_column_names_v2(K, "D")}

    frames = {}
    for exp_name in exps:
        variant, blocks = EXPERIMENTS[exp_name]
        cols = list(base_features[variant])
        if blocks:
            cols += columns_for_blocks(analytic_cols, blocks)
        base_df = C2 if variant == "C2" else D
        data = {"sample_id": ids}
        for c in base_features[variant]:
            data[c] = base_df[c].to_numpy(float)
        if blocks:
            for c in columns_for_blocks(analytic_cols, blocks):
                data[c] = an[c].to_numpy(float)
        df = pd.DataFrame(data)
        assert not df[cols].isna().any().any()
        frames[exp_name] = (df[cols], cols)

    folds, fold_df, protocol_info = make_folds(service, y, args.protocol)
    fold_df.to_csv(TABLES / f"{args.protocol}_folds.csv", index=False)
    groups_for_inner = service["group_key_mechanism"].to_numpy(str) if args.protocol == "loso" else (
        service["group_key_family"].to_numpy(str) if args.protocol == "family" else service["group_key_mechanism"].to_numpy(str)
    )

    metric_rows, pred_rows, thr_rows, cal_rows = [], [], [], []
    for exp_name in exps:
        X, cols = frames[exp_name]
        t0 = time.perf_counter()
        n = len(y)
        prob_raw = np.full(n, np.nan)
        prob_cal = np.full(n, np.nan)
        fold_ids = np.full(n, -1, dtype=int)
        thresholds, thresholds_f1, best_iters = {}, {}, {}
        for fold, (tr, te) in enumerate(folds):
            if model == "catboost":
                p_test, info = fit_catboost_grouped_early_stopping(
                    X.iloc[tr], y[tr], groups_for_inner[tr], X.iloc[te],
                    seed=SEED, fold=fold,
                )
                best_iter = int(info.best_iteration)
            else:
                m = make_random_forest(seed=SEED + fold)
                m.fit(X.iloc[tr], y[tr])
                p_test = m.predict_proba(X.iloc[te])[:, 1]
                best_iter = 400
            prob_raw[te] = p_test
            fold_ids[te] = fold
            best_iters[fold] = best_iter
            thr_ba, thr_f1, cal = inner_oof_and_derived(
                X.iloc[tr], y[tr], groups_for_inner[tr], model=model,
                seed=1000 + fold * 10, best_iter=best_iter,
            )
            thresholds[fold], thresholds_f1[fold] = thr_ba, thr_f1
            prob_cal[te] = cal.predict_proba(logit(p_test).reshape(-1, 1))[:, 1]
        pred_raw_05 = (prob_raw >= 0.5).astype(int)
        pred_inner = np.zeros(n, dtype=int)
        for fold, (_, te) in enumerate(folds):
            pred_inner[te] = (prob_raw[te] >= thresholds[fold]).astype(int)
        pred_cal_05 = (prob_cal >= 0.5).astype(int)
        protocols = [
            ("raw_05", prob_raw, pred_raw_05),
            ("inner_threshold", prob_raw, pred_inner),
            ("calibrated_05", prob_cal, pred_cal_05),
        ]
        for protocol, prob, pred in protocols:
            m = binary_metrics_from_pred(y, pred, prob)
            row = {
                "protocol_grouping": args.protocol,
                "model_family": "catboost" if model == "catboost" else "random_forest",
                "experiment": exp_name, "protocol": protocol,
                "n": n, "n_pos": int(y.sum()),
                "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
            }
            row.update({k: float(m[k]) for k in METRIC_NAMES})
            metric_rows.append(row)
        # store predictions/protocols
        for i, sid in enumerate(ids):
            pred_rows.append({
                "sample_id": sid, "label": int(y[i]), "fold": int(fold_ids[i]),
                "experiment": exp_name,
                "model_family": "catboost" if model == "catboost" else "random_forest",
                "prob_raw": float(prob_raw[i]), "prob_calibrated": float(prob_cal[i]),
                "pred_raw_05": int(pred_raw_05[i]),
                "pred_inner_threshold": int(pred_inner[i]),
                "pred_calibrated_05": int(pred_cal_05[i]),
            })
        for fold in range(len(folds)):
            thr_rows.append({
                "protocol_grouping": args.protocol, "model_family": "catboost" if model == "catboost" else "random_forest",
                "experiment": exp_name, "fold": fold, "best_iteration": best_iters[fold],
                "inner_threshold_balanced_accuracy": thresholds[fold],
                "inner_threshold_f1": thresholds_f1[fold],
            })
        for lab, prob in [("raw", prob_raw), ("platt_nested", prob_cal)]:
            ece, _ = expected_calibration_error(y, prob, n_bins=5, strategy="quantile")
            slope, intercept = calibration_slope_intercept(y, prob)
            cal_rows.append({
                "protocol_grouping": args.protocol, "model_family": "catboost" if model == "catboost" else "random_forest",
                "experiment": exp_name, "probability_type": lab, "ECE": float(ece),
                "Brier": float(np.mean((prob - y) ** 2)),
                "calibration_slope": slope, "calibration_intercept": intercept,
                "mean_prob": float(np.mean(prob)), "base_rate": float(np.mean(y)),
            })
        last = metric_rows[-3:]
        print(f"[{args.protocol}/{model}] {exp_name} done {time.perf_counter()-t0:.1f}s | raw F1={last[0]['F1']:.3f} PR={last[0]['PR_AUC']:.3f} ROC={last[0]['ROC_AUC']:.3f}", flush=True)

    mdf = pd.DataFrame(metric_rows)
    preds_df = pd.DataFrame(pred_rows)
    # CI table separately computed on saved predictions
    ci_rows = []
    for exp_name in exps:
        sub = preds_df[preds_df["experiment"] == exp_name]
        for protocol, pcol, probcol in [
            ("raw_05", "pred_raw_05", "prob_raw"),
            ("inner_threshold", "pred_inner_threshold", "prob_raw"),
            ("calibrated_05", "pred_calibrated_05", "prob_calibrated"),
        ]:
            pred = sub[pcol].to_numpy(int)
            prob = sub[probcol].to_numpy(float)
            def fn(idx, pred_=pred, prob_=prob):
                mm = binary_metrics_from_pred(y[idx], pred_[idx], prob_[idx])
                return {k: float(mm[k]) for k in METRIC_NAMES if k in mm}
            ci = bootstrap_custom_ci(y, service["group_key_mechanism"].to_numpy(str), fn, n_boot=N_BOOT, seed=2026)
            for mname, stats in ci.items():
                ci_rows.append({
                    "protocol_grouping": args.protocol,
                    "model_family": "catboost" if model == "catboost" else "random_forest",
                    "experiment": exp_name, "protocol": protocol, "metric": mname,
                    "estimate": stats["estimate"], "ci_low": stats["ci_low"], "ci_high": stats["ci_high"],
                })
    prefix = f"clean_{args.protocol}_{model}"
    mdf.to_csv(TABLES / f"{prefix}_metrics.csv", index=False)
    pd.DataFrame(ci_rows).to_csv(TABLES / f"{prefix}_metrics_ci.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / f"{prefix}_oof_predictions.csv", index=False)
    pd.DataFrame(thr_rows).to_csv(TABLES / f"{prefix}_thresholds.csv", index=False)
    pd.DataFrame(cal_rows).to_csv(TABLES / f"{prefix}_calibration.csv", index=False)
    summary = {
        "protocol_grouping": args.protocol, "model": model, "experiments": exps,
        "protocol_info": protocol_info, "runtime_s": time.perf_counter() - t_start,
    }
    (TABLES / f"{prefix}_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[{args.protocol}/{model}] ALL DONE in {time.perf_counter()-t_start:.1f}s", flush=True)


if __name__ == "__main__":
    main()
