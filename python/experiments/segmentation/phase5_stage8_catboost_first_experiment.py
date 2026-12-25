"""Stage VIII (first CatBoost experiment, preliminary - NOT the final Stage IX evaluation).

Compares feature variants A (b), B (b+d), C (b+d+mask) with conservative
CatBoost settings on identical leakage-safe grouped splits (StratifiedGroupKFold
by scenario_class).  A Random Forest baseline is fitted on variant C.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase5_stage8_catboost_first_experiment.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from dataset import VARIANT_FILES  # noqa: E402
from evaluation import binary_metrics  # noqa: E402
from features.fingerprint import feature_column_names  # noqa: E402
from ingestion import DATASETS_DIR, FIGURES_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from models import (  # noqa: E402
    CONSERVATIVE_CATBOOST_PARAMS,
    fit_catboost_grouped_early_stopping,
    make_random_forest,
)

K = 8
TABLES = ensure_dir(TABLES_DIR / "phase5_stage8")
FIGS = ensure_dir(FIGURES_DIR / "phase5_stage8")
SEED = 42
N_SPLITS = 5


def main() -> None:
    frames = {
        v: pd.read_csv(DATASETS_DIR / f"{fname}.csv")
        for v, fname in VARIANT_FILES.items()
    }
    C = frames["C"]
    y = C["label"].to_numpy(int)
    groups = C["group_key"].to_numpy(str)
    sample_ids = C["sample_id"].tolist()

    outer = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    folds = list(outer.split(C, y, groups))
    fold_rows = []
    for fold, (tr, te) in enumerate(folds):
        for i in tr:
            fold_rows.append({"sample_id": sample_ids[i], "fold": fold, "split": "train"})
        for i in te:
            fold_rows.append({"sample_id": sample_ids[i], "fold": fold, "split": "test"})
    fold_df = pd.DataFrame(fold_rows)
    fold_df.to_csv(TABLES / "outer_group_folds.csv", index=False)
    print("Outer folds (StratifiedGroupKFold, groups=scenario_class):")
    for fold, (tr, te) in enumerate(folds):
        print(
            f"  fold {fold}: train={len(tr)} (leak={int(y[tr].sum())}), "
            f"test={len(te)} (leak={int(y[te].sum())}, groups={len(set(groups[te]))})"
        )

    pred_rows = []
    metric_rows = []
    fit_rows = []
    t_all = time.perf_counter()
    for variant in ("A", "B", "C"):
        df = frames[variant]
        feat_cols = feature_column_names(K, variant)
        X = df[feat_cols]
        oof = np.full(len(df), np.nan)
        for fold, (tr, te) in enumerate(folds):
            t0 = time.perf_counter()
            proba, info = fit_catboost_grouped_early_stopping(
                X.iloc[tr], y[tr], groups[tr], X.iloc[te],
                seed=SEED, fold=fold,
            )
            oof[te] = proba
            fit_rows.append(
                {
                    "model": f"catboost_{variant}",
                    "variant": variant,
                    "fold": fold,
                    "best_iteration": info.best_iteration,
                    "n_inner_train": info.n_inner_train,
                    "n_inner_val": info.n_inner_val,
                    "n_outer_train": len(tr),
                    "n_outer_test": len(te),
                    "fold_test_leak": int(y[te].sum()),
                    "runtime_s": time.perf_counter() - t0,
                }
            )
        m = binary_metrics(y, oof, threshold=0.5)
        m.update({"model": f"catboost_{variant}", "variant": variant})
        metric_rows.append(m)
        for sid, yt, yp in zip(sample_ids, y, oof):
            pred_rows.append(
                {
                    "sample_id": sid,
                    "label": int(yt),
                    "model": f"catboost_{variant}",
                    "variant": variant,
                    "y_prob": float(yp),
                    "y_pred_05": int(yp >= 0.5),
                }
            )
        print(f"CatBoost variant {variant}: " + ", ".join(
            f"{k}={m[k]:.3f}" for k in ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
        ))

    # Simple Random Forest baseline on variant C (and optionally A/B) with same outer folds
    for variant in ("C",):
        df = frames[variant]
        feat_cols = feature_column_names(K, variant)
        X = df[feat_cols]
        oof = np.full(len(df), np.nan)
        for fold, (tr, te) in enumerate(folds):
            t0 = time.perf_counter()
            model = make_random_forest(seed=SEED + fold)
            model.fit(X.iloc[tr], y[tr])
            oof[te] = model.predict_proba(X.iloc[te])[:, 1]
            fit_rows.append(
                {
                    "model": f"random_forest_{variant}",
                    "variant": variant,
                    "fold": fold,
                    "best_iteration": np.nan,
                    "n_inner_train": np.nan,
                    "n_inner_val": np.nan,
                    "n_outer_train": len(tr),
                    "n_outer_test": len(te),
                    "fold_test_leak": int(y[te].sum()),
                    "runtime_s": time.perf_counter() - t0,
                }
            )
        m = binary_metrics(y, oof, threshold=0.5)
        m.update({"model": f"random_forest_{variant}", "variant": variant})
        metric_rows.append(m)
        for sid, yt, yp in zip(sample_ids, y, oof):
            pred_rows.append(
                {
                    "sample_id": sid,
                    "label": int(yt),
                    "model": f"random_forest_{variant}",
                    "variant": variant,
                    "y_prob": float(yp),
                    "y_pred_05": int(yp >= 0.5),
                }
            )
        print(f"RandomForest variant {variant}: " + ", ".join(
            f"{k}={m[k]:.3f}" for k in ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
        ))

    metrics_df = pd.DataFrame(metric_rows)
    preds_df = pd.DataFrame(pred_rows)
    fits_df = pd.DataFrame(fit_rows)
    metrics_df.to_csv(TABLES / "stage8_metrics.csv", index=False)
    preds_df.to_csv(TABLES / "stage8_oof_predictions.csv", index=False)
    fits_df.to_csv(TABLES / "stage8_fold_fits.csv", index=False)

    key_cols = ["model", "TP", "FP", "TN", "FN", "TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]
    print("\nPreliminary Stage VIII metrics (OOF, threshold 0.5, never tuned on test):")
    print(metrics_df[key_cols].to_string(index=False))

    summary = {
        "note": "Stage VIII preliminary first experiment; full Stage IX quality validation is separate and requires supervisor confirmation.",
        "catboost_params": CONSERVATIVE_CATBOOST_PARAMS,
        "outer_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42), groups=group_key(scenario_class)",
        "threshold": 0.5,
        "metrics": metrics_df[key_cols].to_dict(orient="records"),
    }
    with open(TABLES / "stage8_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)

    # figure comparison
    plot_df = metrics_df.set_index("model")
    metric_cols = ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    fig, ax = plt.subplots(figsize=(10, 4.2))
    n_models = len(plot_df)
    width = 0.8 / n_models
    xs = np.arange(len(metric_cols))
    colors = ["#4c78a8", "#f58518", "#54a24b", "#b279a2"]
    for j, (model_name, row) in enumerate(plot_df.iterrows()):
        vals = [row[m] for m in metric_cols]
        ax.bar(xs + (j - (n_models - 1) / 2) * width, vals, width=width, label=model_name, color=colors[j % len(colors)])
    ax.set_xticks(xs)
    ax.set_xticklabels(metric_cols)
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("value (OOF, threshold 0.5)")
    ax.set_title("Stage VIII preliminary comparison: CatBoost A/B/C and RF baseline (grouped CV)")
    ax.legend(fontsize=7, ncol=2)
    ax.grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FIGS / "stage8_variant_comparison.png", dpi=120)
    plt.close()
    print(f"\nTotal time: {time.perf_counter() - t_all:.1f}s")


if __name__ == "__main__":
    main()
