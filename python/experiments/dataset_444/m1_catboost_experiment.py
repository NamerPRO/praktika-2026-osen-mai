"""Stage VIII-IX-X on M1 segmentation: CatBoost training and leakage-free evaluation.

Trains conservative CatBoost models on M1 fingerprint variants A2, B2, C2 and D
(plus class-balanced sensitivity variants and a Random Forest baseline) using
identical outer grouped folds (`StratifiedGroupKFold` by scenario_class).
All early stopping, threshold selection and Platt calibration are performed
strictly inside outer training folds (inner group-disjoint CV); outer test
folds are never used for tuning.  Final prototype models are refit on all 160
real windows after CV.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/m1_catboost_experiment.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import (  # noqa: E402
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import (  # noqa: E402
    binary_metrics_from_pred,
    bootstrap_custom_ci,
    calibration_slope_intercept,
    expected_calibration_error,
)
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import DATASETS_DIR, FIGURES_DIR, MODELS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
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
DATA_DIR = DATASETS_DIR / "m1"
TABLES = ensure_dir(TABLES_DIR / "m1_catboost")
FIGS = ensure_dir(FIGURES_DIR / "m1_catboost")
MODELS_OUT = ensure_dir(MODELS_DIR / "m1")

# Chosen after inspecting all OOF variant results; balanced D is the best
# CatBoost variant (PR-AUC/ROC-AUC/F1) while Random Forest remains a baseline.
PRIMARY_MODEL = "catboost_D_balanced"


def model_file_name(spec: ModelSpec) -> str:
    if spec.kind == "rf":
        return f"random_forest_m1_{spec.variant}_final.joblib"
    balanced = "balanced" in spec.name
    variant = spec.variant
    return f"catboost_m1_{variant}" + ("_balanced" if balanced else "") + "_final.cbm"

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

VARIANT_FILES = {
    "A2": "dataset_m1_A2_b.csv",
    "B2": "dataset_m1_B2_bd.csv",
    "C2": "dataset_m1_C2_bdmask.csv",
    "D": "dataset_m1_D_b_d_hs_he_mask.csv",
}


class ModelSpec:
    def __init__(self, name: str, variant: str, kind: str, overrides: dict | None = None):
        self.name = name
        self.variant = variant
        self.kind = kind
        self.overrides = overrides or {}


MODEL_SPECS = [
    ModelSpec("catboost_A2", "A2", "catboost"),
    ModelSpec("catboost_B2", "B2", "catboost"),
    ModelSpec("catboost_C2", "C2", "catboost"),
    ModelSpec("catboost_D", "D", "catboost"),
    ModelSpec("catboost_C2_balanced", "C2", "catboost", {"auto_class_weights": "Balanced"}),
    ModelSpec("catboost_D_balanced", "D", "catboost", {"auto_class_weights": "Balanced"}),
    ModelSpec("random_forest_C2", "C2", "rf"),
    ModelSpec("random_forest_D", "D", "rf"),
]
SPEC_BY_NAME = {s.name: s for s in MODEL_SPECS}


def logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def fit_inner_oof_and_derived(
    X_train: pd.DataFrame,
    y_train: np.ndarray,
    groups_train: np.ndarray,
    spec: ModelSpec,
    *,
    inner_best_iteration: int,
    seed: int,
) -> tuple[np.ndarray, float, float, LogisticRegression]:
    """Inner 5-fold group-disjoint OOF on outer-train only.

    Returns (inner_oof_probs, threshold_BA, threshold_F1, Platt calibrator).
    """
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    inner_probs = np.zeros(len(y_train), dtype=float)
    for j, (itr, iva) in enumerate(sgkf.split(X_train, y_train, groups_train)):
        if spec.kind == "catboost":
            model = make_catboost(
                seed=seed + j,
                iterations=int(max(20, inner_best_iteration)),
                **dict(spec.overrides),
            )
            model.fit(X_train.iloc[itr], y_train[itr], verbose=False)
        else:
            model = make_random_forest(seed=seed + j)
            model.fit(X_train.iloc[itr], y_train[itr])
        inner_probs[iva] = model.predict_proba(X_train.iloc[iva])[:, 1]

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
        if ba > best_ba + 1e-12 or (
            abs(ba - best_ba) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_ba - 0.5)
        ):
            best_ba, best_thr_ba = ba, float(thr)
        if f1 > best_f1 + 1e-12 or (
            abs(f1 - best_f1) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_f1 - 0.5)
        ):
            best_f1, best_thr_f1 = f1, float(thr)

    cal = LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)
    cal.fit(logit(inner_probs).reshape(-1, 1), y_train)
    return inner_probs, best_thr_ba, best_thr_f1, cal


def nested_model_evaluation(
    X: pd.DataFrame,
    y: np.ndarray,
    groups: np.ndarray,
    folds: list[tuple[np.ndarray, np.ndarray]],
    spec: ModelSpec,
) -> dict:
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
                params_overrides=dict(spec.overrides),
            )
            best_iter = int(info.best_iteration)
        else:
            model = make_random_forest(seed=SEED + fold)
            model.fit(X.iloc[tr], y[tr])
            p_test = model.predict_proba(X.iloc[te])[:, 1]
            best_iter = 200
        prob_raw[te] = p_test
        fold_ids[te] = fold
        _, thr_ba, thr_f1, cal = fit_inner_oof_and_derived(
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
    for fold, (_, te) in enumerate(folds):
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


def make_plots(
    y: np.ndarray,
    results: dict,
    metrics_wide: pd.DataFrame,
    primary_spec: ModelSpec,
    rf_spec: ModelSpec | None,
    cal_bins: pd.DataFrame,
    family_df: pd.DataFrame,
) -> None:
    # 1. Variant comparison (raw 0.5 and inner threshold for default variants)
    default_names = ["catboost_A2", "catboost_B2", "catboost_C2", "catboost_D"]
    cols_show = ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    fig, axes = plt.subplots(1, 2, figsize=(15, 4.8), sharey=True)
    for ax, protocol in zip(axes, ["raw_05", "inner_threshold"]):
        sub = metrics_wide[(metrics_wide["model"].isin(default_names)) & (metrics_wide["protocol"] == protocol)]
        sub = sub.set_index("model").reindex(default_names)
        xs = np.arange(len(cols_show))
        width = 0.8 / len(default_names)
        colors = ["#4c78a8", "#f58518", "#54a24b", "#b279a2"]
        for j, name in enumerate(default_names):
            vals = [float(sub.loc[name, c]) for c in cols_show]
            ax.bar(xs + (j - (len(default_names) - 1) / 2) * width, vals, width=width, label=name, color=colors[j])
        ax.set_xticks(xs)
        ax.set_xticklabels(cols_show, rotation=20, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_title(f"M1 CatBoost variants — {protocol} (OOF, n=160)")
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("metric value")
    axes[0].legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(FIGS / "m1_variant_comparison.png", dpi=140)
    plt.close()

    # 2. PR and ROC curves for default variants (raw probabilities)
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    for name, color in zip(default_names, ["#4c78a8", "#f58518", "#54a24b", "#b279a2"]):
        prob = results[name]["prob_raw"]
        prec, rec, _ = precision_recall_curve(y, prob)
        ap = average_precision_score(y, prob)
        axes[0].plot(rec, prec, color=color, lw=1.8, label=f"{name} (AP={ap:.3f})")
        fpr, tpr, _ = roc_curve(y, prob)
        auc = roc_auc_score(y, prob)
        axes[1].plot(fpr, tpr, color=color, lw=1.8, label=f"{name} (AUC={auc:.3f})")
    axes[0].axhline(y.mean(), color="gray", ls="--", lw=1, label=f"prevalence={y.mean():.3f}")
    axes[0].set_xlabel("Recall")
    axes[0].set_ylabel("Precision")
    axes[0].set_title("M1 CatBoost OOF precision-recall (raw probabilities)")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.25)
    axes[1].plot([0, 1], [0, 1], color="gray", ls="--", lw=1)
    axes[1].set_xlabel("FPR")
    axes[1].set_ylabel("TPR")
    axes[1].set_title("M1 CatBoost OOF ROC (raw probabilities)")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(FIGS / "m1_pr_roc_curves.png", dpi=140)
    plt.close()

    # 3. Confusion matrices for primary protocols and RF baseline
    protocol_defs = [
        (f"{primary_spec.name} raw 0.5", results[primary_spec.name]["pred_raw_05"]),
        (f"{primary_spec.name} inner thr", results[primary_spec.name]["pred_inner_threshold"]),
        (f"{primary_spec.name} calibrated 0.5", results[primary_spec.name]["pred_cal_05"]),
    ]
    if rf_spec is not None:
        protocol_defs.append((f"{rf_spec.name} raw 0.5", results[rf_spec.name]["pred_raw_05"]))
    fig, axes = plt.subplots(1, len(protocol_defs), figsize=(4.2 * len(protocol_defs), 3.8))
    for ax, (title, pred) in zip(axes, protocol_defs):
        cm = confusion_matrix(y, pred, labels=[0, 1])
        im = ax.imshow(cm, cmap="Blues")
        for (i, j), val in np.ndenumerate(cm):
            ax.text(j, i, str(int(val)), ha="center", va="center",
                    color="white" if val > cm.max() / 2 else "black", fontsize=12)
        ax.set_xticks([0, 1])
        ax.set_xticklabels(["pred benign", "pred leak"])
        ax.set_yticks([0, 1])
        ax.set_yticklabels(["true benign", "true leak"])
        ax.set_title(title, fontsize=9)
    plt.tight_layout()
    plt.savefig(FIGS / "m1_confusion_matrices.png", dpi=140)
    plt.close()

    # 4. Calibration reliability curves for primary & RF raw vs Platt
    fig, ax = plt.subplots(figsize=(6.2, 5))
    for model_name, color in [(primary_spec.name, "#4c78a8")] + (
        [(rf_spec.name, "#54a24b")] if rf_spec is not None else []
    ):
        for ptype, ls, marker in [("raw", "--", "o"), ("platt_nested", "-", "s")]:
            b = cal_bins[(cal_bins["model"] == model_name) & (cal_bins["probability_type"] == ptype)]
            ax.plot(b["mean_predicted"], b["observed_positive_rate"], ls=ls, marker=marker,
                    color=color, label=f"{model_name} {ptype}", alpha=0.85)
    ax.plot([0, 1], [0, 1], color="gray", ls=":", lw=1, label="perfect calibration")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.set_xlabel("mean predicted probability")
    ax.set_ylabel("observed positive rate")
    ax.set_title("Calibration (OOF): raw vs nested Platt")
    ax.legend(fontsize=7)
    ax.grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(FIGS / "m1_calibration_curves.png", dpi=140)
    plt.close()

    # 5. Family error analysis: primary vs RF baseline (calibrated_05 protocol)
    if not family_df.empty:
        f_primary = family_df[
            (family_df["model"] == primary_spec.name) & (family_df["protocol"] == "calibrated_05")
        ]
        f_rf = (
            family_df[(family_df["model"] == rf_spec.name) & (family_df["protocol"] == "calibrated_05")]
            if rf_spec is not None
            else pd.DataFrame()
        )
        benign = f_primary[f_primary["n_benign"] > 0].sort_values("FPR", ascending=True)
        leak = f_primary[f_primary["n_leak"] > 0].sort_values("TPR", ascending=True)
        fig, axes = plt.subplots(1, 2, figsize=(14, 6.2))
        ys = np.arange(len(benign))
        axes[0].barh(ys - 0.18, benign["FPR"], height=0.36, color="#4c78a8", label=primary_spec.name)
        if not f_rf.empty:
            rf_b = f_rf.set_index("family").reindex(benign["family"])["FPR"].fillna(0).to_numpy()
            axes[0].barh(ys + 0.18, rf_b, height=0.36, color="#54a24b", label=rf_spec.name)
        axes[0].set_yticks(ys)
        axes[0].set_yticklabels([f"{f} (n={int(n)})" for f, n in zip(benign["family"], benign["n_benign"])], fontsize=8)
        axes[0].set_xlim(0, 1)
        axes[0].set_xlabel("FPR (false positive rate)")
        axes[0].set_title("Benign families FPR (calibrated 0.5)")
        axes[0].legend(fontsize=8)
        axes[0].grid(axis="x", alpha=0.25)
        ys2 = np.arange(len(leak))
        axes[1].barh(ys2 - 0.18, leak["TPR"], height=0.36, color="#4c78a8", label=primary_spec.name)
        if not f_rf.empty:
            rf_l = f_rf.set_index("family").reindex(leak["family"])["TPR"].fillna(0).to_numpy()
            axes[1].barh(ys2 + 0.18, rf_l, height=0.36, color="#54a24b", label=rf_spec.name)
        axes[1].set_yticks(ys2)
        axes[1].set_yticklabels([f"{f} (n={int(n)})" for f, n in zip(leak["family"], leak["n_leak"])], fontsize=8)
        axes[1].set_xlim(0, 1.05)
        axes[1].set_xlabel("TPR (recall)")
        axes[1].set_title("Leak families TPR (calibrated 0.5)")
        axes[1].legend(fontsize=8)
        axes[1].grid(axis="x", alpha=0.25)
        plt.tight_layout()
        plt.savefig(FIGS / "m1_family_error_analysis.png", dpi=140)
        plt.close()


def main() -> None:
    t_start = time.perf_counter()
    frames = {v: pd.read_csv(DATA_DIR / fname) for v, fname in VARIANT_FILES.items()}
    service = pd.read_csv(DATA_DIR / "dataset_m1_service_fields.csv")
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    base = frames["C2"]
    y = base["label"].to_numpy(int)
    groups = base["group_key"].to_numpy(str)
    sample_ids = base["sample_id"].tolist()
    n = len(base)
    assert n == 160 and service["sample_id"].tolist() == sample_ids
    assert y.sum() == 30
    # All variants identical row order and labels
    for v, df in frames.items():
        assert df["sample_id"].tolist() == sample_ids
        assert df["label"].to_numpy(int).tolist() == y.tolist()
    # Feature / service field disjointness
    for v, df in frames.items():
        fc = feature_column_names_v2(K, v)
        assert set(fc).issubset(df.columns)
        assert not (set(fc) & {"sample_id", "scenario_id", "run_id", "family", "label", "label_name",
                               "group_key", "scenario_class", "source_group", "data_quality"})
        assert not df[fc].isna().any().any()

    outer = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    folds = list(outer.split(base, y, groups))
    fold_rows = []
    for fold, (tr, te) in enumerate(folds):
        assert set(groups[tr]).isdisjoint(set(groups[te]))
        assert len(set(y[tr])) == 2 and len(set(y[te])) == 2
        print(
            f"fold {fold}: train={len(tr)} (leak={int(y[tr].sum())}), "
            f"test={len(te)} (leak={int(y[te].sum())}, groups={len(set(groups[te]))})"
        )
        for i in tr:
            fold_rows.append({"sample_id": sample_ids[i], "fold": fold, "split": "train"})
        for i in te:
            fold_rows.append({"sample_id": sample_ids[i], "fold": fold, "split": "test"})
    pd.DataFrame(fold_rows).to_csv(TABLES / "m1_outer_group_folds.csv", index=False)

    # Merge metadata for error analysis
    meta_cols = [
        "sample_id", "scenario_id", "run_id", "family", "scenario_class", "source_group",
        "label", "label_name", "n_points", "data_quality",
        "original_segment_count", "merge_count",
    ]
    meta = service[meta_cols].merge(
        manifest[
            [
                "sample_id", "source_batch", "ambiguity_flags", "quality_flags",
                "expected_growth_pattern", "profile", "combination", "description",
            ]
        ],
        on="sample_id",
        how="left",
    )
    meta = assign_tags(meta)

    results: dict[str, dict] = {}
    metric_rows: list[dict] = []
    threshold_rows: list[dict] = []
    pred_rows: list[dict] = []
    for spec in MODEL_SPECS:
        print(f"\n=== nested outer CV: {spec.name} ({spec.variant}, {spec.kind}) ===")
        t0 = time.perf_counter()
        X = frames[spec.variant][feature_column_names_v2(K, spec.variant)]
        res = nested_model_evaluation(X, y, groups, folds, spec)
        results[spec.name] = res
        protocols = [
            ("raw_05", res["prob_raw"], res["pred_raw_05"]),
            ("inner_threshold", res["prob_raw"], res["pred_inner_threshold"]),
            ("calibrated_05", res["prob_cal"], res["pred_cal_05"]),
        ]
        for protocol, prob, pred in protocols:
            ci = metrics_and_ci(y, prob, pred, groups)
            for mname, stats in ci.items():
                metric_rows.append(
                    {
                        "model": spec.name,
                        "variant": spec.variant,
                        "kind": spec.kind,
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
                    "kind": spec.kind,
                    "prob_raw": float(res["prob_raw"][i]),
                    "prob_calibrated": float(res["prob_cal"][i]),
                    "pred_raw_05": int(res["pred_raw_05"][i]),
                    "pred_inner_threshold": int(res["pred_inner_threshold"][i]),
                    "pred_calibrated_05": int(res["pred_cal_05"][i]),
                }
            )
        print(f"  done in {time.perf_counter() - t0:.1f}s")

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(TABLES / "m1_metrics_long.csv", index=False)
    wide = metrics_df.pivot_table(
        index=["model", "variant", "kind", "protocol"], columns="metric", values="estimate"
    ).reset_index()
    ci_wide = metrics_df.pivot_table(
        index=["model", "variant", "kind", "protocol"], columns="metric", values=["ci_low", "ci_high"]
    )
    ci_wide.columns = [f"{metric}_{value_col}" for value_col, metric in ci_wide.columns]
    ci_wide = ci_wide.reset_index()
    wide = wide.merge(ci_wide, on=["model", "variant", "kind", "protocol"], how="left")
    wide = wide.sort_values(["model", "protocol"])
    wide.to_csv(TABLES / "m1_metrics_wide.csv", index=False)
    thresholds_df = pd.DataFrame(threshold_rows)
    thresholds_df.to_csv(TABLES / "m1_inner_thresholds.csv", index=False)
    preds_df = pd.DataFrame(pred_rows)
    preds_df.to_csv(TABLES / "m1_oof_predictions.csv", index=False)
    count_rows = []
    for model_name, g in preds_df.groupby("model"):
        for protocol, col in [
            ("raw_05", "pred_raw_05"),
            ("inner_threshold", "pred_inner_threshold"),
            ("calibrated_05", "pred_calibrated_05"),
        ]:
            yt = g["label"].to_numpy(int)
            yp = g[col].to_numpy(int)
            count_rows.append(
                {
                    "model": model_name,
                    "variant": g["variant"].iloc[0],
                    "protocol": protocol,
                    "TP": int(((yt == 1) & (yp == 1)).sum()),
                    "FP": int(((yt == 0) & (yp == 1)).sum()),
                    "TN": int(((yt == 0) & (yp == 0)).sum()),
                    "FN": int(((yt == 1) & (yp == 0)).sum()),
                }
            )
    pd.DataFrame(count_rows).to_csv(TABLES / "m1_confusion_counts.csv", index=False)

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

            def cal_fn(idx: np.ndarray, prob_=prob) -> dict[str, float]:
                e, _ = expected_calibration_error(y[idx], prob_[idx], n_bins=5, strategy="quantile")
                return {
                    "ECE": float(e),
                    "Brier": float(np.mean((prob_[idx] - y[idx]) ** 2)),
                }

            ci = bootstrap_custom_ci(y, groups, cal_fn, n_boot=500, seed=3030)
            cal_rows.append(
                {
                    "model": spec.name,
                    "variant": spec.variant,
                    "probability_type": label,
                    "ECE": float(ece),
                    "ECE_ci_low": ci["ECE"]["ci_low"],
                    "ECE_ci_high": ci["ECE"]["ci_high"],
                    "Brier": float(np.mean((prob - y) ** 2)),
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
    cal_df.to_csv(TABLES / "m1_calibration_summary.csv", index=False)
    rel_df.to_csv(TABLES / "m1_reliability_bins.csv", index=False)

    # ------------------------------------------------------------------
    # Error analysis for all models/protocols
    # ------------------------------------------------------------------
    family_rows = []
    tag_rows = []
    prediction_error_rows = []
    protocol_defs = [
        ("raw_05", "pred_raw_05", "prob_raw"),
        ("inner_threshold", "pred_inner_threshold", "prob_raw"),
        ("calibrated_05", "pred_calibrated_05", "prob_calibrated"),
    ]
    for _, prow in preds_df.iterrows():
        mrow = meta[meta["sample_id"] == prow["sample_id"]]
        if mrow.empty:
            continue
        mr = mrow.iloc[0]
        for protocol, pred_col, prob_col in protocol_defs:
            y_pred = int(prow[pred_col])
            y_true = int(prow["label"])
            prob = float(prow[prob_col])
            if y_true == 1 and y_pred == 1:
                etype = "TP"
            elif y_true == 0 and y_pred == 1:
                etype = "FP"
            elif y_true == 1 and y_pred == 0:
                etype = "FN"
            else:
                etype = "TN"
            prediction_error_rows.append(
                {
                    "model": prow["model"],
                    "variant": prow["variant"],
                    "protocol": protocol,
                    "sample_id": prow["sample_id"],
                    "label": y_true,
                    "label_name": mr["label_name"],
                    "family": mr["family"],
                    "scenario_class": mr["scenario_class"],
                    "source_group": mr["source_group"],
                    "n_points": int(mr["n_points"]),
                    "original_segment_count": int(mr["original_segment_count"]),
                    "merge_count": int(mr["merge_count"]),
                    "data_quality": mr["data_quality"],
                    "ambiguity_flags": mr["ambiguity_flags"],
                    "prob_raw": float(prow["prob_raw"]),
                    "prob_used": prob,
                    "y_pred": y_pred,
                    "error_type": etype,
                }
            )
    pred_err_df = pd.DataFrame(prediction_error_rows)
    pred_err_df.to_csv(TABLES / "m1_error_analysis_predictions.csv", index=False)

    for model_name, g_model in pred_err_df.groupby("model"):
        for protocol, g_proto in g_model.groupby("protocol"):
            for fam, g in g_proto.groupby("family"):
                m = binary_metrics_from_pred(g["label"], g["y_pred"], g["prob_used"])
                family_rows.append(
                    {
                        "model": model_name,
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
                    }
                )
            for tag in [
                "tag_bounded_cache",
                "tag_cs_benign_bounded_lifecycle",
                "tag_churn",
                "tag_sawtooth",
                "tag_streaming",
                "tag_bursty",
                "tag_warmup",
                "tag_dense_bursts",
                "tag_unresolved_benign_growth",
            ]:
                tag_name = tag.replace("tag_", "")
                tag_ids = set(meta.loc[meta[tag], "sample_id"])
                g = g_proto[g_proto["sample_id"].isin(tag_ids)]
                if len(g) == 0:
                    continue
                m = binary_metrics_from_pred(g["label"], g["y_pred"], g["prob_used"])
                fp_ids = g.loc[(g.label == 0) & (g.y_pred == 1), "sample_id"].tolist()
                tag_rows.append(
                    {
                        "model": model_name,
                        "protocol": protocol,
                        "tag": tag_name,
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
                        "mean_prob_benign": float(g.loc[g.label == 0, "prob_used"].mean())
                        if (g.label == 0).any()
                        else float("nan"),
                        "mean_prob_leak": float(g.loc[g.label == 1, "prob_used"].mean())
                        if (g.label == 1).any()
                        else float("nan"),
                        "FP_sample_ids": ";".join(fp_ids),
                        "TP_sample_ids": ";".join(
                            g.loc[(g.label == 1) & (g.y_pred == 1), "sample_id"].tolist()
                        ),
                        "FN_sample_ids": ";".join(
                            g.loc[(g.label == 1) & (g.y_pred == 0), "sample_id"].tolist()
                        ),
                    }
                )
    family_df = pd.DataFrame(family_rows)
    tag_df = pd.DataFrame(tag_rows)
    family_df.to_csv(TABLES / "m1_family_error_analysis.csv", index=False)
    tag_df.to_csv(TABLES / "m1_tag_fp_analysis.csv", index=False)

    # ------------------------------------------------------------------
    # Ablation: exclude ambiguous / degraded windows from TRAINING only
    # ------------------------------------------------------------------
    abl_rows = []
    abl_pred_rows = []
    primary_spec = SPEC_BY_NAME[PRIMARY_MODEL]
    X_primary = frames[primary_spec.variant][feature_column_names_v2(K, primary_spec.variant)]
    amb_mask = meta["ambiguity_flags"].fillna("").astype(str).str.len().to_numpy() > 0
    sustained_mask = meta["ambiguity_flags"].fillna("").astype(str).str.contains(
        "AMB_OBSERVED_SUSTAINED_LINEAR_GROWTH"
    ).to_numpy()
    quality_mask = (meta["data_quality"] != "OK_M1").to_numpy()
    ablation_defs = [
        ("all_160_train_reference", np.zeros(n, dtype=bool)),
        ("exclude_any_ambiguous_from_train", amb_mask),
        ("exclude_sustained_linear_benign_from_train", sustained_mask),
        ("exclude_quality_not_OK_M1_from_train", quality_mask),
        ("exclude_ambiguous_and_quality_not_OK_from_train", amb_mask | quality_mask),
    ]
    for abl_name, exclude_mask in ablation_defs:
        if abl_name == "all_160_train_reference":
            oof = results[PRIMARY_MODEL]["prob_raw"]
        else:
            oof = np.full(n, np.nan)
            for fold, (tr, te) in enumerate(folds):
                tr_use = tr[~exclude_mask[tr]]
                proba, _ = fit_catboost_grouped_early_stopping(
                    X_primary.iloc[tr_use],
                    y[tr_use],
                    groups[tr_use],
                    X_primary.iloc[te],
                    seed=SEED,
                    fold=fold,
                    params_overrides=dict(primary_spec.overrides),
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
                    "model": PRIMARY_MODEL,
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
    abl_df.to_csv(TABLES / "m1_ablation_metrics.csv", index=False)
    pd.DataFrame(abl_pred_rows).to_csv(TABLES / "m1_ablation_predictions.csv", index=False)

    # ------------------------------------------------------------------
    # Family-holdout probes: primary CatBoost vs RF on same variant
    # ------------------------------------------------------------------
    probe_defs = [
        ("holdout_newtests_full", (base["source_group"] == "newtests_full").to_numpy()),
        ("holdout_benign_bounded_cache_family", (base["family"] == "benign_bounded_cache").to_numpy()),
        ("holdout_controlling_stake", (base["source_group"] == "controlling-stake").to_numpy()),
    ]
    probe_models = [primary_spec, ModelSpec(f"random_forest_{primary_spec.variant}", primary_spec.variant, "rf")]
    probe_metric_rows = []
    probe_pred_rows = []
    for probe_name, test_mask in probe_defs:
        tr = np.where(~test_mask)[0]
        te = np.where(test_mask)[0]
        for spec in probe_models:
            if spec.kind == "catboost":
                try:
                    proba, info = fit_catboost_grouped_early_stopping(
                        X_primary.iloc[tr],
                        y[tr],
                        groups[tr],
                        X_primary.iloc[te],
                        seed=SEED,
                        fold=0,
                        params_overrides=dict(spec.overrides),
                    )
                    best_iter = info.best_iteration
                except Exception:
                    model = make_catboost(seed=SEED, iterations=150)
                    model.fit(X_primary.iloc[tr], y[tr], verbose=False)
                    proba = model.predict_proba(X_primary.iloc[te])[:, 1]
                    best_iter = 150
            else:
                model = make_random_forest(seed=SEED)
                model.fit(X_primary.iloc[tr], y[tr])
                proba = model.predict_proba(X_primary.iloc[te])[:, 1]
                best_iter = 200
            pred = (proba >= 0.5).astype(int)
            m = binary_metrics_from_pred(y[te], pred, proba)
            probe_metric_rows.append(
                {
                    "probe": probe_name,
                    "model": spec.name,
                    "variant": spec.variant,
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
                }
            )
            for k, idx in enumerate(te):
                probe_pred_rows.append(
                    {
                        "probe": probe_name,
                        "model": spec.name,
                        "sample_id": sample_ids[idx],
                        "label": int(y[idx]),
                        "family": base["family"].iloc[idx],
                        "scenario_class": base["scenario_class"].iloc[idx],
                        "prob_raw": float(proba[k]),
                        "pred_05": int(pred[k]),
                    }
                )
    probe_df = pd.DataFrame(probe_metric_rows)
    probe_df.to_csv(TABLES / "m1_family_holdout.csv", index=False)
    pd.DataFrame(probe_pred_rows).to_csv(TABLES / "m1_family_holdout_predictions.csv", index=False)

    # ------------------------------------------------------------------
    # Final prototype models (all 160 real M1 windows) and metadata
    # ------------------------------------------------------------------
    final_info = {}
    final_models = {}
    final_spec_names = [
        "catboost_A2", "catboost_B2", "catboost_C2", "catboost_D",
        "catboost_C2_balanced", "catboost_D_balanced",
    ]
    for name in final_spec_names:
        spec = SPEC_BY_NAME[name]
        X = frames[spec.variant][feature_column_names_v2(K, spec.variant)]
        # inner group validation on all 160 to select best_iteration, then refit on all 160
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        best_best_iter = None
        # mirror early-stopping fit on the first valid inner split
        for itr, iva in sgkf.split(X, y, groups):
            if len(set(y[itr])) == 2 and len(set(y[iva])) == 2:
                m_val = make_catboost(seed=SEED, iterations=300, early_stopping_rounds=40, **dict(spec.overrides))
                m_val.fit(X.iloc[itr], y[itr], eval_set=(X.iloc[iva], y[iva]), verbose=False)
                bi = int(m_val.get_best_iteration() or 0)
                best_best_iter = max(20, min(bi if bi > 0 else 150, 300))
                break
        if best_best_iter is None:
            best_best_iter = 150
        final_params = dict(CONSERVATIVE_CATBOOST_PARAMS)
        final_params.update(spec.overrides)
        final_params["iterations"] = int(best_best_iter)
        final_params["random_seed"] = SEED
        final_model = make_catboost(seed=SEED, iterations=int(best_best_iter), **dict(spec.overrides))
        final_model.fit(X, y, verbose=False)
        model_path = MODELS_OUT / model_file_name(spec)
        final_model.save_model(str(model_path))
        final_models[name] = final_model
        fi = final_model.get_feature_importance()
        pd.DataFrame({"feature": list(X.columns), "importance": fi}).sort_values(
            "importance", ascending=False
        ).to_csv(TABLES / f"m1_feature_importance_{spec.variant}_{'balanced' if 'balanced' in name else 'standard'}.csv", index=False)
        final_info[name] = {
            "variant": spec.variant,
            "file": str(model_path.relative_to(ROOT)).replace("\\", "/"),
            "feature_columns": list(X.columns),
            "n_features": int(X.shape[1]),
            "params": final_params,
            "best_iteration_inner_early_stopping": int(best_best_iter),
            "n_train": int(n),
            "n_leak": int(y.sum()),
        }
    # RF baseline finals on C2 and D (optional baseline artefacts)
    for rf_name in ["random_forest_C2", "random_forest_D"]:
        spec = SPEC_BY_NAME[rf_name]
        X = frames[spec.variant][feature_column_names_v2(K, spec.variant)]
        rf_model = make_random_forest(seed=SEED)
        rf_model.fit(X, y)
        rf_path = MODELS_OUT / model_file_name(spec)
        joblib.dump(rf_model, rf_path)
        final_info[rf_name] = {
            "variant": spec.variant,
            "file": str(rf_path.relative_to(ROOT)).replace("\\", "/"),
            "feature_columns": list(X.columns),
            "n_features": int(X.shape[1]),
            "params": {"n_estimators": 400, "max_depth": 4, "min_samples_leaf": 2,
                       "class_weight": "balanced_subsample", "random_state": SEED},
            "n_train": int(n),
            "n_leak": int(y.sum()),
        }

    # Platt calibrator for the primary model fitted on inner OOF of all 160
    # (only for optional use; raw model is saved above).
    Xp = frames[primary_spec.variant][feature_column_names_v2(K, primary_spec.variant)]
    _, _, _, cal_all = fit_inner_oof_and_derived(
        Xp,
        y,
        groups,
        primary_spec,
        inner_best_iteration=int(final_info[PRIMARY_MODEL]["best_iteration_inner_early_stopping"]),
        seed=1000,
    )
    cal_path = MODELS_OUT / "platt_calibrator_m1_final.joblib"
    joblib.dump(cal_all, cal_path)

    metadata = {
        "note": (
            "Prototype CatBoost models trained on all 160 real windows after leakage-free "
            "grouped-CV evaluation on M1 segmentation. Use OOF metrics from "
            "reports/tables/m1_catboost/m1_metrics_wide.csv for unbiased estimates."
        ),
        "primary_model": PRIMARY_MODEL,
        "primary_variant": primary_spec.variant,
        "primary_model_file": final_info[PRIMARY_MODEL]["file"],
        "platt_calibrator_file": str(cal_path.relative_to(ROOT)).replace("\\", "/"),
        "segmentation": "M1 variance-aware Gaussian DP (sigma0=0.05 MiB, gamma=0.5, min_size=3), K=8",
        "conservative_catboost_params": CONSERVATIVE_CATBOOST_PARAMS,
        "final_models": final_info,
        "n_train_samples": int(n),
        "n_leak": int(y.sum()),
        "n_benign": int((y == 0).sum()),
        "outer_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42), groups=group_key(scenario_class), 65 groups",
        "inner_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=1000+fold*10) within outer train",
        "threshold_policy": "raw 0.5 reference; inner_threshold selected only on inner group-OOF of outer train; no outer-test threshold tuning",
        "calibration_policy": "Platt scaling fitted on inner group-OOF logits of outer train only; evaluated on outer test",
    }
    with open(MODELS_OUT / "m1_final_models_metadata.json", "w", encoding="utf-8") as fh:
        json.dump(metadata, fh, ensure_ascii=False, indent=2, default=str)

    # ------------------------------------------------------------------
    # Plots and summary
    # ------------------------------------------------------------------
    make_plots(
        y,
        results,
        wide,
        primary_spec,
        SPEC_BY_NAME.get("random_forest_C2"),
        rel_df,
        family_df,
    )

    summary = {
        "primary_model": PRIMARY_MODEL,
        "primary_model_file": final_info[PRIMARY_MODEL]["file"],
        "outer_cv": metadata["outer_cv"],
        "inner_cv": metadata["inner_cv"],
        "threshold_policy": metadata["threshold_policy"],
        "calibration_policy": metadata["calibration_policy"],
        "n_boot": N_BOOT,
        "models": [s.name for s in MODEL_SPECS],
        "n_windows": int(n),
        "n_leak": int(y.sum()),
        "runtime_s": float(time.perf_counter() - t_start),
    }
    with open(TABLES / "m1_catboost_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
    print(f"\nDone in {time.perf_counter() - t_start:.1f}s")
    print(f"Primary model file: {MODELS_OUT / model_file_name(primary_spec)}")


if __name__ == "__main__":
    main()
