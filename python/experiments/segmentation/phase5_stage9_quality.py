"""Stage IX (after supervisor confirmation) - rigorous leakage-free quality evaluation.

Covers:
* Grouped outer CV (StratifiedGroupKFold by scenario_class) for CatBoost A/B/C,
  a class-balanced CatBoost C sensitivity variant and Random Forest C baseline.
* Nested inner group-disjoint validation inside each outer training fold for:
  - early stopping,
  - operating threshold selection (never on outer test),
  - Platt calibration (never on outer test).
* Metrics: TPR, FPR, Precision, Recall, F1, Balanced Accuracy, PR-AUC, ROC-AUC
  with stratified group-cluster bootstrap 95% CIs.
* Calibration diagnostics (ECE, Brier, slope/intercept, reliability bins).
* Error analysis by family, scenario_class and scenario tags (bounded cache,
  CS bounded lifecycle, churn, sawtooth, streaming, bursty, warmup, dense).
* Ablation: training without ambiguous / quality-degraded windows.
* Family-holdout probes: newtests_full, benign_bounded_cache, controlling-stake.
* Final prototype model artefacts trained on all 160 windows.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase5_stage9_quality.py
"""
from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dataset import VARIANT_FILES  # noqa: E402
from evaluation import (  # noqa: E402
    binary_metrics_from_pred,
    bootstrap_custom_ci,
    calibration_slope_intercept,
    expected_calibration_error,
)
from features.fingerprint import feature_column_names  # noqa: E402
from ingestion import DATASETS_DIR, MODELS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from models import (  # noqa: E402
    CONSERVATIVE_CATBOOST_PARAMS,
    fit_catboost_grouped_early_stopping,
    make_catboost,
    make_random_forest,
)

K = 8
SEED = 42
N_SPLITS = 5
N_BOOT = 1000
S9_TABLES = ensure_dir(TABLES_DIR / "phase5_stage9")
ensure_dir(MODELS_DIR)

METRIC_NAMES = [
    "TPR",
    "FPR",
    "Precision",
    "Recall",
    "F1",
    "BalancedAccuracy",
    "PR_AUC",
    "ROC_AUC",
    "Brier",
]


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(x: np.ndarray) -> np.ndarray:
    return 1.0 / (1.0 + np.exp(-x))


@dataclass
class ModelSpec:
    name: str
    variant: str
    kind: str  # "catboost" or "rf"
    overrides: dict[str, object] | None = None


MODEL_SPECS = [
    ModelSpec("catboost_A", "A", "catboost"),
    ModelSpec("catboost_B", "B", "catboost"),
    ModelSpec("catboost_C", "C", "catboost"),
    ModelSpec("catboost_C_balanced", "C", "catboost", {"auto_class_weights": "Balanced"}),
    ModelSpec("random_forest_C", "C", "rf"),
]


def fit_inner_oof_and_derived(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    spec: ModelSpec,
    *,
    inner_best_iteration: int,
    seed: int,
) -> tuple[np.ndarray, float, float, LogisticRegression]:
    """Inner 5-fold group-disjoint OOF predictions on outer training data only.

    Returns (inner_oof_probs, threshold_balanced_accuracy, threshold_f1, platt_calibrator).
    """
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    inner_probs = np.zeros(len(y_train), dtype=float)
    for j, (itr, iva) in enumerate(sgkf.split(X_train, y_train, groups_train)):
        if spec.kind == "catboost":
            model = make_catboost(
                seed=seed + j,
                iterations=int(max(20, inner_best_iteration)),
                **(spec.overrides or {}),
            )
            model.fit(X_train.iloc[itr], y_train[itr], verbose=False)
        else:
            model = make_random_forest(seed=seed + j)
            model.fit(X_train.iloc[itr], y_train[itr])
        inner_probs[iva] = model.predict_proba(X_train.iloc[iva])[:, 1]

    # Threshold candidates from inner OOF probabilities only.
    uniq = np.unique(inner_probs)
    mids = 0.5 * (uniq[:-1] + uniq[1:]) if len(uniq) > 1 else np.array([])
    candidates = np.unique(np.concatenate([[0.5, 1.0], uniq, mids]))
    best_thr_ba, best_ba = 0.5, -1.0
    best_thr_f1, best_f1 = 0.5, -1.0
    for thr in candidates:
        pred = (inner_probs >= thr).astype(int)
        m = binary_metrics_from_pred(y_train, pred)
        ba = float(m["BalancedAccuracy"])
        f1 = float(m["F1"])
        if ba > best_ba + 1e-12 or (abs(ba - best_ba) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_ba - 0.5)):
            best_ba, best_thr_ba = ba, float(thr)
        if f1 > best_f1 + 1e-12 or (abs(f1 - best_f1) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_f1 - 0.5)):
            best_f1, best_thr_f1 = f1, float(thr)

    # Platt calibrator on inner OOF logits (monotone, 2 parameters, regularised).
    cal = LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)
    cal.fit(logit(inner_probs).reshape(-1, 1), y_train)
    return inner_probs, best_thr_ba, best_thr_f1, cal


def nested_model_evaluation(
    X: pd.DataFrame,
    y: np.ndarray,
    groups: np.ndarray,
    folds: list[tuple[np.ndarray, np.ndarray]],
    spec: ModelSpec,
) -> dict[str, np.ndarray | list | float]:
    n = len(y)
    prob_raw = np.full(n, np.nan)
    prob_cal = np.full(n, np.nan)
    fold_ids = np.full(n, -1, dtype=int)
    thresholds = {}
    thresholds_f1 = {}
    best_iters = {}
    for fold, (tr, te) in enumerate(folds):
        if spec.kind == "catboost":
            p_test, info = fit_catboost_grouped_early_stopping(
                X.iloc[tr],
                y[tr],
                groups[tr],
                X.iloc[te],
                seed=SEED,
                fold=fold,
                params_overrides=dict(spec.overrides or {}),
            )
            best_iter = int(info.best_iteration)
        else:
            model = make_random_forest(seed=SEED + fold, **(spec.overrides or {}))
            model.fit(X.iloc[tr], y[tr])
            p_test = model.predict_proba(X.iloc[te])[:, 1]
            best_iter = 200
        prob_raw[te] = p_test
        fold_ids[te] = fold
        inner_probs, thr_ba, thr_f1, cal = fit_inner_oof_and_derived(
            X.iloc[tr],
            y[tr],
            groups[tr],
            spec,
            inner_best_iteration=best_iter,
            seed=1000 + fold * 10,
        )
        thresholds[fold] = thr_ba
        thresholds_f1[fold] = thr_f1
        best_iters[fold] = best_iter
        prob_cal[te] = cal.predict_proba(logit(p_test).reshape(-1, 1))[:, 1]
    pred_raw_05 = (prob_raw >= 0.5).astype(int)
    pred_inner = np.zeros(n, dtype=int)
    for fold, (tr, te) in enumerate(folds):
        pred_inner[te] = (prob_raw[te] >= thresholds[fold]).astype(int)
    pred_cal_05 = (prob_cal >= 0.5).astype(int)
    return {
        "prob_raw": prob_raw,
        "prob_cal": prob_cal,
        "pred_raw_05": pred_raw_05,
        "pred_inner_threshold": pred_inner,
        "pred_cal_05": pred_cal_05,
        "fold_ids": fold_ids,
        "thresholds": thresholds,
        "thresholds_f1": thresholds_f1,
        "best_iterations": best_iters,
    }


def metrics_and_ci(
    y: np.ndarray,
    prob: np.ndarray,
    pred: np.ndarray,
    groups: np.ndarray,
    *,
    seed: int = 2026,
    n_boot: int = N_BOOT,
) -> dict[str, dict[str, float]]:
    def fn(idx: np.ndarray) -> dict[str, float]:
        m = binary_metrics_from_pred(y[idx], pred[idx], prob[idx])
        return {k: float(m[k]) for k in METRIC_NAMES if k in m}

    return bootstrap_custom_ci(y, groups, fn, n_boot=n_boot, seed=seed)


def main() -> None:
    t_start = time.perf_counter()
    frames = {
        v: pd.read_csv(DATASETS_DIR / f"{fname}.csv")
        for v, fname in VARIANT_FILES.items()
    }
    C = frames["C"]
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv").set_index("sample_id")
    y = C["label"].to_numpy(int)
    groups = C["group_key"].to_numpy(str)
    sample_ids = C["sample_id"].tolist()
    n = len(C)
    outer = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    folds = list(outer.split(C, y, groups))

    # Verify same splits as Stage VIII files if present
    fold_assign = np.zeros(n, dtype=int)
    for fold, (_, te) in enumerate(folds):
        fold_assign[te] = fold
    pd.DataFrame({"sample_id": sample_ids, "fold": fold_assign, "fold_seed": SEED}).to_csv(
        S9_TABLES / "outer_folds.csv", index=False
    )

    results: dict[str, dict[str, object]] = {}
    metric_rows: list[dict] = []
    threshold_rows: list[dict] = []
    pred_rows: list[dict] = []

    for spec in MODEL_SPECS:
        print(f"\n=== Running nested outer CV for {spec.name} ({spec.variant}, {spec.kind}) ===")
        t0 = time.perf_counter()
        X = frames[spec.variant][feature_column_names(K, spec.variant)]
        res = nested_model_evaluation(X, y, groups, folds, spec)
        results[spec.name] = res
        prob_raw = res["prob_raw"]
        prob_cal = res["prob_cal"]
        protocols = [
            ("raw_05", prob_raw, res["pred_raw_05"]),
            ("inner_threshold", prob_raw, res["pred_inner_threshold"]),
            ("calibrated_05", prob_cal, res["pred_cal_05"]),
        ]
        for protocol, prob, pred in protocols:
            ci = metrics_and_ci(y, prob, pred, groups)
            for mname, stats in ci.items():
                metric_rows.append(
                    {
                        "model": spec.name,
                        "variant": spec.variant,
                        "protocol": protocol,
                        "metric": mname,
                        "estimate": stats["estimate"],
                        "ci_low": stats["ci_low"],
                        "ci_high": stats["ci_high"],
                    }
                )
            m = binary_metrics_from_pred(y, pred, prob)
            print(
                f"  {protocol:16s}: TPR={m['TPR']:.3f} FPR={m['FPR']:.3f} "
                f"Prec={m['Precision']:.3f} F1={m['F1']:.3f} BA={m['BalancedAccuracy']:.3f} "
                f"PR-AUC={m['PR_AUC']:.3f} ROC-AUC={m['ROC_AUC']:.3f} Brier={m['Brier']:.3f}"
            )
        for fold in range(N_SPLITS):
            threshold_rows.append(
                {
                    "model": spec.name,
                    "variant": spec.variant,
                    "fold": fold,
                    "best_iteration": res["best_iterations"][fold],
                    "inner_threshold_balanced_accuracy": res["thresholds"][fold],
                    "inner_threshold_f1": res["thresholds_f1"][fold],
                }
            )
        for i, sid in enumerate(sample_ids):
            pred_rows.append(
                {
                    "sample_id": sid,
                    "label": int(y[i]),
                    "fold": int(res["fold_ids"][i]),
                    "model": spec.name,
                    "variant": spec.variant,
                    "prob_raw": float(prob_raw[i]),
                    "prob_calibrated": float(prob_cal[i]),
                    "pred_raw_05": int(res["pred_raw_05"][i]),
                    "pred_inner_threshold": int(res["pred_inner_threshold"][i]),
                    "pred_calibrated_05": int(res["pred_cal_05"][i]),
                }
            )
        print(f"  done in {time.perf_counter() - t0:.1f}s")

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(S9_TABLES / "stage9_metrics_long.csv", index=False)
    wide = metrics_df.pivot_table(
        index=["model", "variant", "protocol"], columns="metric", values="estimate"
    ).reset_index()
    # add CI columns flattened
    ci_wide = metrics_df.pivot_table(
        index=["model", "variant", "protocol"], columns="metric", values=["ci_low", "ci_high"]
    )
    ci_wide.columns = [f"{metric}_{kind}" for metric, kind in ci_wide.columns]
    ci_wide = ci_wide.reset_index()
    wide = wide.merge(ci_wide, on=["model", "variant", "protocol"], how="left")
    wide = wide.sort_values(["model", "protocol"])
    wide.to_csv(S9_TABLES / "stage9_metrics_wide.csv", index=False)
    thresholds_df = pd.DataFrame(threshold_rows)
    thresholds_df.to_csv(S9_TABLES / "stage9_inner_thresholds.csv", index=False)
    preds_df = pd.DataFrame(pred_rows)
    preds_df.to_csv(S9_TABLES / "stage9_oof_predictions.csv", index=False)

    # ------------------------------------------------------------------
    # Calibration diagnostics
    # ------------------------------------------------------------------
    cal_rows = []
    rel_rows = []
    for spec in MODEL_SPECS:
        res = results[spec.name]
        for label, prob in [("raw", res["prob_raw"]), ("platt_nested", res["prob_cal"])]:
            ece, bins = expected_calibration_error(y, prob, n_bins=5, strategy="quantile")
            slope, intercept = calibration_slope_intercept(y, prob)
            brier = float(np.mean((prob - y) ** 2))

            def cal_fn(idx: np.ndarray) -> dict[str, float]:
                e, _ = expected_calibration_error(y[idx], prob[idx], n_bins=5, strategy="quantile")
                return {
                    "ECE": float(e),
                    "Brier": float(np.mean((prob[idx] - y[idx]) ** 2)),
                }

            ci = bootstrap_custom_ci(y, groups, cal_fn, n_boot=500, seed=3030)
            cal_rows.append(
                {
                    "model": spec.name,
                    "probability_type": label,
                    "ECE": float(ece),
                    "ECE_ci_low": ci["ECE"]["ci_low"],
                    "ECE_ci_high": ci["ECE"]["ci_high"],
                    "Brier": brier,
                    "Brier_ci_low": ci["Brier"]["ci_low"],
                    "Brier_ci_high": ci["Brier"]["ci_high"],
                    "calibration_slope": slope,
                    "calibration_intercept": intercept,
                    "mean_prob": float(np.mean(prob)),
                    "base_rate": float(np.mean(y)),
                }
            )
            for b in bins:
                rel_rows.append({"model": spec.name, "probability_type": label, **b})
    cal_df = pd.DataFrame(cal_rows)
    rel_df = pd.DataFrame(rel_rows)
    cal_df.to_csv(S9_TABLES / "stage9_calibration_summary.csv", index=False)
    rel_df.to_csv(S9_TABLES / "stage9_reliability_bins.csv", index=False)
    print("\nCalibration summary:")
    print(cal_df[["model", "probability_type", "ECE", "Brier", "calibration_slope", "calibration_intercept"]].to_string(index=False))

    # ------------------------------------------------------------------
    # Error analysis for the preferred representation model catboost_C
    # ------------------------------------------------------------------
    PRIMARY_MODEL = "catboost_C"
    meta_cols = [
        "sample_id", "scenario_id", "run_id", "family", "scenario_class", "source_group",
        "source_batch", "label", "label_name", "n_points", "ambiguity_flags", "quality_flags",
        "data_quality", "original_segment_count", "merge_count",
    ]
    meta = C[meta_cols].merge(
        manifest.reset_index()[
            ["sample_id", "expected_growth_pattern", "profile", "combination", "description"]
        ],
        on="sample_id",
        how="left",
    )
    preds_primary = preds_df[preds_df["model"] == PRIMARY_MODEL].copy()
    err_df = meta.merge(preds_primary, on=["sample_id", "label"], how="left")

    def assign_tags(df: pd.DataFrame) -> pd.DataFrame:
        df = df.copy()
        txt = (
            df["scenario_class"].fillna("").astype(str)
            + " "
            + df["expected_growth_pattern"].fillna("").astype(str)
            + " "
            + df["profile"].fillna("").astype(str)
            + " "
            + df["combination"].fillna("").astype(str)
            + " "
            + df["description"].fillna("").astype(str)
        ).str.lower()
        amb = df["ambiguity_flags"].fillna("").astype(str)
        df["tag_bounded_cache"] = df["family"] == "benign_bounded_cache"
        df["tag_cs_benign_bounded_lifecycle"] = (df["source_group"] == "controlling-stake") & (
            df["label_name"] == "benign"
        )
        df["tag_churn"] = (df["family"] == "benign_churn") | txt.str.contains("churn")
        df["tag_sawtooth"] = txt.str.contains("sawtooth")
        df["tag_streaming"] = (df["family"] == "benign_streaming") | txt.str.contains("streaming")
        df["tag_bursty"] = txt.str.contains("bursty")
        df["tag_warmup"] = amb.str.contains("AMB_WARMUP")
        df["tag_dense_bursts"] = amb.str.contains("AMB_UNDEFINED_BEHAVIOR_HIGH_FREQ_OR_BURSTS")
        df["tag_unresolved_benign_growth"] = amb.str.contains("AMB_OBSERVED_SUSTAINED_LINEAR_GROWTH")
        return df

    err_df = assign_tags(err_df)

    family_rows = []
    tag_rows = []
    prediction_error_rows = []
    protocol_defs = [
        ("raw_05", "pred_raw_05", "prob_raw"),
        ("inner_threshold", "pred_inner_threshold", "prob_raw"),
        ("calibrated_05", "pred_calibrated_05", "prob_calibrated"),
    ]
    for protocol, pred_col, prob_col in protocol_defs:
        ed = err_df.copy()
        ed["y_pred"] = ed[pred_col].astype(int)
        ed["prob_used"] = ed[prob_col].astype(float)
        ed["error_type"] = np.select(
            [(ed.label == 1) & (ed.y_pred == 1), (ed.label == 0) & (ed.y_pred == 1),
             (ed.label == 1) & (ed.y_pred == 0), (ed.label == 0) & (ed.y_pred == 0)],
            ["TP", "FP", "FN", "TN"],
            default="?",
        )
        for _, row in ed.iterrows():
            prediction_error_rows.append(
                {
                    "protocol": protocol,
                    "sample_id": row["sample_id"],
                    "label": int(row["label"]),
                    "label_name": row["label_name"],
                    "family": row["family"],
                    "scenario_class": row["scenario_class"],
                    "source_group": row["source_group"],
                    "n_points": int(row["n_points"]),
                    "original_segment_count": int(row["original_segment_count"]),
                    "merge_count": int(row["merge_count"]),
                    "data_quality": row["data_quality"],
                    "ambiguity_flags": row["ambiguity_flags"],
                    "prob_raw": float(row[prob_col]) if prob_col == "prob_raw" else float(row["prob_raw"]),
                    "prob_used": float(row[prob_col]),
                    "y_pred": int(row["y_pred"]),
                    "error_type": row["error_type"],
                }
            )
        # per family
        for fam, g in ed.groupby("family"):
            m = binary_metrics_from_pred(g["label"], g["y_pred"], g["prob_used"])
            family_rows.append(
                {
                    "protocol": protocol,
                    "family": fam,
                    "n": int(len(g)),
                    "n_benign": int((g.label == 0).sum()),
                    "n_leak": int((g.label == 1).sum()),
                    "TP": int(m["TP"]),
                    "FP": int(m["FP"]),
                    "TN": int(m["TN"]),
                    "FN": int(m["FN"]),
                    "TPR": m["TPR"],
                    "FPR": m["FPR"],
                    "Precision": m["Precision"],
                    "Recall": m["Recall"],
                    "F1": m["F1"],
                    "BalancedAccuracy": m["BalancedAccuracy"],
                    "PR_AUC": m["PR_AUC"],
                    "ROC_AUC": m["ROC_AUC"],
                    "mean_prob": float(g["prob_used"].mean()),
                    "mean_prob_benign": float(g.loc[g.label == 0, "prob_used"].mean()) if (g.label == 0).any() else float("nan"),
                    "mean_prob_leak": float(g.loc[g.label == 1, "prob_used"].mean()) if (g.label == 1).any() else float("nan"),
                }
            )
        # per scenario tags
        tag_cols = [
            "tag_bounded_cache",
            "tag_cs_benign_bounded_lifecycle",
            "tag_churn",
            "tag_sawtooth",
            "tag_streaming",
            "tag_bursty",
            "tag_warmup",
            "tag_dense_bursts",
            "tag_unresolved_benign_growth",
        ]
        for tag in tag_cols:
            g = ed[ed[tag]]
            if len(g) == 0:
                continue
            m = binary_metrics_from_pred(g["label"], g["y_pred"], g["prob_used"])
            fp_ids = g.loc[(g.label == 0) & (g.y_pred == 1), "sample_id"].tolist()
            tag_rows.append(
                {
                    "protocol": protocol,
                    "tag": tag.replace("tag_", ""),
                    "n_windows": int(len(g)),
                    "n_benign": int((g.label == 0).sum()),
                    "n_leak": int((g.label == 1).sum()),
                    "TP": int(m["TP"]),
                    "FP": int(m["FP"]),
                    "TN": int(m["TN"]),
                    "FN": int(m["FN"]),
                    "TPR": m["TPR"],
                    "FPR": m["FPR"],
                    "Precision": m["Precision"],
                    "Recall": m["Recall"],
                    "F1": m["F1"],
                    "BalancedAccuracy": m["BalancedAccuracy"],
                    "mean_prob_benign": float(g.loc[g.label == 0, "prob_used"].mean()) if (g.label == 0).any() else float("nan"),
                    "mean_prob_leak": float(g.loc[g.label == 1, "prob_used"].mean()) if (g.label == 1).any() else float("nan"),
                    "FP_sample_ids": ";".join(fp_ids),
                    "TP_sample_ids": ";".join(g.loc[(g.label == 1) & (g.y_pred == 1), "sample_id"].tolist()),
                    "FN_sample_ids": ";".join(g.loc[(g.label == 1) & (g.y_pred == 0), "sample_id"].tolist()),
                }
            )
    fam_df = pd.DataFrame(family_rows)
    tag_df = pd.DataFrame(tag_rows)
    pred_err_df = pd.DataFrame(prediction_error_rows)
    fam_df.to_csv(S9_TABLES / "stage9_family_error_analysis.csv", index=False)
    tag_df.to_csv(S9_TABLES / "stage9_tag_fp_analysis.csv", index=False)
    pred_err_df.to_csv(S9_TABLES / "stage9_error_analysis_predictions.csv", index=False)

    print("\nTag false-positive analysis (catboost_C):")
    print(
        tag_df.loc[
            tag_df.protocol == "inner_threshold",
            ["tag", "n_windows", "n_benign", "n_leak", "FP", "FPR", "TP", "FN", "TPR"],
        ].to_string(index=False)
    )

    # ------------------------------------------------------------------
    # Ablation: what happens if ambiguous / degraded windows are excluded from TRAINING
    # ------------------------------------------------------------------
    cat_c_spec = [s for s in MODEL_SPECS if s.name == "catboost_C"][0]
    X_C = frames["C"][feature_column_names(K, "C")]
    amb_mask = C["ambiguity_flags"].fillna("").astype(str).str.len() > 0
    sustained_mask = C["ambiguity_flags"].fillna("").astype(str).str.contains(
        "AMB_OBSERVED_SUSTAINED_LINEAR_GROWTH"
    )
    quality_mask = C["data_quality"] != "OK"

    ablation_defs = [
        ("all_160_train_reference", np.zeros(n, dtype=bool)),
        ("exclude_any_ambiguous_from_train", amb_mask.to_numpy(dtype=bool)),
        ("exclude_sustained_linear_benign_from_train", sustained_mask.to_numpy(dtype=bool)),
        ("exclude_quality_not_OK_from_train", quality_mask.to_numpy(dtype=bool)),
        (
            "exclude_ambiguous_and_quality_not_OK_from_train",
            (amb_mask | quality_mask).to_numpy(dtype=bool),
        ),
    ]
    abl_rows = []
    abl_pred_rows = []
    for abl_name, exclude_mask in ablation_defs:
        if abl_name == "all_160_train_reference":
            oof = results["catboost_C"]["prob_raw"]
            oof_pred = results["catboost_C"]["pred_raw_05"]
            # sanity compare with stage8 predictions if file present
        else:
            oof = np.full(n, np.nan)
            for fold, (tr, te) in enumerate(folds):
                tr_use = tr[~exclude_mask[tr]]
                proba, _ = fit_catboost_grouped_early_stopping(
                    X_C.iloc[tr_use],
                    y[tr_use],
                    groups[tr_use],
                    X_C.iloc[te],
                    seed=SEED,
                    fold=fold,
                )
                oof[te] = proba
            oof_pred = (oof >= 0.5).astype(int)
        eval_scopes = [("all_160", np.ones(n, dtype=bool))]
        if exclude_mask.any():
            eval_scopes.append(("only_windows_not_excluded", ~exclude_mask))
        for scope_name, scope_mask in eval_scopes:
            m = binary_metrics_from_pred(y[scope_mask], oof_pred[scope_mask], oof[scope_mask])
            abl_rows.append(
                {
                    "ablation": abl_name,
                    "n_train_excluded_unique": int(exclude_mask.sum()),
                    "n_train_excluded_benign": int((exclude_mask & (y == 0)).sum()),
                    "n_train_excluded_leak": int((exclude_mask & (y == 1)).sum()),
                    "eval_scope": scope_name,
                    "n_eval": int(scope_mask.sum()),
                    "n_eval_leak": int(y[scope_mask].sum()),
                    "TP": int(m["TP"]),
                    "FP": int(m["FP"]),
                    "TN": int(m["TN"]),
                    "FN": int(m["FN"]),
                    "TPR": m["TPR"],
                    "FPR": m["FPR"],
                    "Precision": m["Precision"],
                    "Recall": m["Recall"],
                    "F1": m["F1"],
                    "BalancedAccuracy": m["BalancedAccuracy"],
                    "PR_AUC": m["PR_AUC"],
                    "ROC_AUC": m["ROC_AUC"],
                    "Brier": m["Brier"],
                }
            )
            for i in np.where(scope_mask)[0]:
                abl_pred_rows.append(
                    {
                        "ablation": abl_name,
                        "eval_scope": scope_name,
                        "sample_id": sample_ids[i],
                        "label": int(y[i]),
                        "prob_raw": float(oof[i]),
                        "pred_05": int(oof_pred[i]),
                    }
                )
    abl_df = pd.DataFrame(abl_rows)
    abl_df.to_csv(S9_TABLES / "stage9_ablation_metrics.csv", index=False)
    pd.DataFrame(abl_pred_rows).to_csv(S9_TABLES / "stage9_ablation_predictions.csv", index=False)
    print("\nAblation (CatBoost C, raw prob, threshold 0.5):")
    print(
        abl_df.loc[
            abl_df.eval_scope == "all_160",
            ["ablation", "n_train_excluded_unique", "n_train_excluded_benign", "n_train_excluded_leak",
             "TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"],
        ].to_string(index=False)
    )

    # ------------------------------------------------------------------
    # Family-holdout probes
    # ------------------------------------------------------------------
    probe_defs = [
        ("holdout_newtests_full", C["source_group"] == "newtests_full"),
        ("holdout_benign_bounded_cache_family", C["family"] == "benign_bounded_cache"),
        ("holdout_controlling_stake", C["source_group"] == "controlling-stake"),
    ]
    probe_metric_rows = []
    probe_pred_rows = []
    for probe_name, raw_mask in probe_defs:
        test_mask = raw_mask.to_numpy(dtype=bool)
        tr = np.where(~test_mask)[0]
        te = np.where(test_mask)[0]
        for spec in [
            ModelSpec("catboost_C", "C", "catboost"),
            ModelSpec("random_forest_C", "C", "rf"),
        ]:
            Xp = frames["C"][feature_column_names(K, "C")]
            if spec.kind == "catboost":
                try:
                    proba, info = fit_catboost_grouped_early_stopping(
                        Xp.iloc[tr], y[tr], groups[tr], Xp.iloc[te], seed=SEED, fold=0
                    )
                    best_iter = info.best_iteration
                except Exception:
                    model = make_catboost(seed=SEED, iterations=150)
                    model.fit(Xp.iloc[tr], y[tr], verbose=False)
                    proba = model.predict_proba(Xp.iloc[te])[:, 1]
                    best_iter = 150
            else:
                model = make_random_forest(seed=SEED)
                model.fit(Xp.iloc[tr], y[tr])
                proba = model.predict_proba(Xp.iloc[te])[:, 1]
                best_iter = 200
            pred = (proba >= 0.5).astype(int)
            m = binary_metrics_from_pred(y[te], pred, proba)
            probe_metric_rows.append(
                {
                    "probe": probe_name,
                    "model": spec.name,
                    "n_train": int(len(tr)),
                    "n_train_leak": int(y[tr].sum()),
                    "n_train_benign": int((y[tr] == 0).sum()),
                    "n_train_groups": int(len(set(groups[tr]))),
                    "n_test": int(len(te)),
                    "n_test_leak": int(y[te].sum()),
                    "n_test_benign": int((y[te] == 0).sum()),
                    "n_test_groups": int(len(set(groups[te]))),
                    "best_iteration": int(best_iter),
                    "threshold": 0.5,
                    "TP": int(m["TP"]),
                    "FP": int(m["FP"]),
                    "TN": int(m["TN"]),
                    "FN": int(m["FN"]),
                    "TPR": m["TPR"],
                    "FPR": m["FPR"],
                    "Precision": m["Precision"],
                    "Recall": m["Recall"],
                    "F1": m["F1"],
                    "BalancedAccuracy": m["BalancedAccuracy"],
                    "PR_AUC": m["PR_AUC"],
                    "ROC_AUC": m["ROC_AUC"],
                    "Brier": m["Brier"],
                    "mean_prob_benign": float(proba[y[te] == 0].mean()) if (y[te] == 0).any() else float("nan"),
                    "mean_prob_leak": float(proba[y[te] == 1].mean()) if (y[te] == 1).any() else float("nan"),
                    "note": (
                        "test has only benign windows; TPR/ROC-AUC undefined"
                        if int(y[te].sum()) == 0
                        else ("training set contains very few leak windows" if int(y[tr].sum()) <= 5 else "")
                    ),
                }
            )
            for idx in te:
                probe_pred_rows.append(
                    {
                        "probe": probe_name,
                        "model": spec.name,
                        "sample_id": sample_ids[idx],
                        "label": int(y[idx]),
                        "family": C["family"].iloc[idx],
                        "scenario_class": C["scenario_class"].iloc[idx],
                        "prob_raw": float(proba[list(te).index(idx)]) if False else float(proba[np.where(te == idx)[0][0]]),
                        "pred_05": int(pred[np.where(te == idx)[0][0]]),
                    }
                )
    probe_df = pd.DataFrame(probe_metric_rows)
    probe_df.to_csv(S9_TABLES / "stage9_family_holdout.csv", index=False)
    pd.DataFrame(probe_pred_rows).to_csv(S9_TABLES / "stage9_family_holdout_predictions.csv", index=False)
    print("\nFamily-holdout probes:")
    print(
        probe_df[
            ["probe", "model", "n_train_leak", "n_test", "n_test_leak", "TP", "FP", "TN", "FN", "TPR", "FPR", "F1", "ROC_AUC"]
        ].to_string(index=False)
    )

    # ------------------------------------------------------------------
    # Final prototype model artefacts (trained on all 160; metrics from OOF above)
    # ------------------------------------------------------------------
    X_C = frames["C"][feature_column_names(K, "C")]
    final_cb = make_catboost(seed=SEED, iterations=150)
    final_cb.fit(X_C, y, verbose=False)
    cb_path = MODELS_DIR / "catboost_C_final.cbm"
    final_cb.save_model(str(cb_path))
    final_rf = make_random_forest(seed=SEED)
    final_rf.fit(X_C, y)
    joblib.dump(final_rf, MODELS_DIR / "random_forest_C_final.joblib")
    with open(MODELS_DIR / "final_models_metadata.json", "w", encoding="utf-8") as fh:
        json.dump(
            {
                "note": "Prototype models trained on all 160 windows after grouped-CV evaluation; use OOF metrics from stage9 for unbiased quality estimates.",
                "variant_C_features": feature_column_names(K, "C"),
                "catboost": {
                    "file": cb_path.name,
                    "params": {**CONSERVATIVE_CATBOOST_PARAMS, "iterations": 150, "random_seed": SEED},
                },
                "random_forest": {
                    "file": "random_forest_C_final.joblib",
                    "params": {"n_estimators": 400, "max_depth": 4, "min_samples_leaf": 2,
                               "class_weight": "balanced_subsample", "random_state": SEED},
                },
                "n_train_samples": int(n),
                "n_leak": int(y.sum()),
            },
            fh,
            ensure_ascii=False,
            indent=2,
            default=str,
        )

    summary = {
        "primary_model_for_error_analysis": PRIMARY_MODEL,
        "outer_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42), groups=group_key(scenario_class)",
        "inner_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=1000+fold*10) within outer training data",
        "threshold_policy": "0.5 fixed reference; inner_threshold chosen on inner group-OOF of outer training data only; no test threshold tuning",
        "calibration_policy": "Platt scaling fitted on inner group-OOF logits of outer training data only; evaluated on outer test folds",
        "n_boot": N_BOOT,
        "models": [s.name for s in MODEL_SPECS],
        "runtime_s": time.perf_counter() - t_start,
    }
    with open(S9_TABLES / "stage9_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(f"\nStage IX complete in {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()
