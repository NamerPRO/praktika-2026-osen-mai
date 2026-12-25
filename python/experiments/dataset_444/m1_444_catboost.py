"""Train E1-E6 CatBoost experiments: M1 fingerprint + analytic G1/G2/G3/Q/F.

E1  C2
E2  C2 + G1
E3  C2 + G2
E4  C2 + G1 + G2
E5  C2 + G1 + G2 + G3 + Q
E6  D  + G1 + G2 + G3
Extra (saved as F_i aggregation sensitivity):
E5_F C2 + G1 + G2 + G3 + Q + F0..F3/aggregation
E6_F D  + G1 + G2 + G3 + F0..F3/aggregation

All experiments use the same conservative CatBoost settings, identical outer
grouped CV folds (StratifiedGroupKFold by scenario_class), inner grouped CV
for early stopping/threshold/Platt calibration; outer test is never used for
tuning.  Final prototype models are refit on all 160 real windows.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/m1_444_experiments.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.model_selection import StratifiedGroupKFold  # noqa: E402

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
from ingestion import DATASETS_DIR, FIGURES_DIR, MODELS_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from models import (  # noqa: E402
    CONSERVATIVE_CATBOOST_PARAMS,
    fit_catboost_grouped_early_stopping,
    make_catboost,
)

K = 8
SEED = 42
N_SPLITS = 5
N_BOOT = 1000
DATA_M1 = DATASETS_DIR / "m1_444"
ANALYTIC = DATA_M1 / "dataset_444_analytic_features.csv"
TABLES = ensure_dir(TABLES_DIR / "m1_444")
FIGS = ensure_dir(FIGURES_DIR / "m1_444")
MODELS_OUT = ensure_dir(MODELS_DIR / "m1_444_models")

METRIC_NAMES = [
    "TPR", "FPR", "Precision", "Recall", "F1",
    "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier",
]

# Experiment definitions: name -> (base variant, analytic blocks)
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


class ModelSpec:
    def __init__(self, name: str, overrides: dict | None = None):
        self.name = name
        self.kind = "catboost"
        self.overrides = overrides or {}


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
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    inner_probs = np.zeros(len(y_train), dtype=float)
    for j, (itr, iva) in enumerate(sgkf.split(X_train, y_train, groups_train)):
        model = make_catboost(
            seed=seed + j,
            iterations=int(max(20, inner_best_iteration)),
            **dict(spec.overrides),
        )
        model.fit(X_train.iloc[itr], y_train[itr], verbose=False)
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
        if ba > best_ba + 1e-12 or (abs(ba - best_ba) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_ba - 0.5)):
            best_ba, best_thr_ba = ba, float(thr)
        if f1 > best_f1 + 1e-12 or (abs(f1 - best_f1) <= 1e-12 and abs(thr - 0.5) < abs(best_thr_f1 - 0.5)):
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
        p_test, info = fit_catboost_grouped_early_stopping(
            X.iloc[tr], y[tr], groups[tr], X.iloc[te],
            seed=SEED, fold=fold, params_overrides=dict(spec.overrides),
        )
        best_iter = int(info.best_iteration)
        prob_raw[te] = p_test
        fold_ids[te] = fold
        _, thr_ba, thr_f1, cal = fit_inner_oof_and_derived(
            X.iloc[tr], y[tr], groups[tr], spec,
            inner_best_iteration=best_iter, seed=1000 + fold * 10,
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
        "prob_raw": prob_raw, "prob_cal": prob_cal,
        "pred_raw_05": pred_raw_05, "pred_inner_threshold": pred_inner,
        "pred_cal_05": pred_cal_05, "fold_ids": fold_ids,
        "thresholds": thresholds, "thresholds_f1": thresholds_f1,
        "best_iterations": best_iters,
    }


def metrics_and_ci(y, prob, pred, groups, *, seed=2026, n_boot=N_BOOT):
    def fn(idx):
        m = binary_metrics_from_pred(y[idx], pred[idx], prob[idx])
        return {k: float(m[k]) for k in METRIC_NAMES if k in m}
    return bootstrap_custom_ci(y, groups, fn, n_boot=n_boot, seed=seed)


def main() -> None:
    t_start = time.perf_counter()
    service = pd.read_csv(DATA_M1 / "dataset_444_service_fields.csv")
    C2 = pd.read_csv(DATA_M1 / "dataset_444_C2_bdmask.csv")
    D = pd.read_csv(DATA_M1 / "dataset_444_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(ANALYTIC)
    assert len(service) == len(C2) == len(D) == len(an) == 444
    ids = service["sample_id"].tolist()
    assert C2["sample_id"].tolist() == ids
    assert D["sample_id"].tolist() == ids
    an = an.set_index("sample_id").reindex(ids).reset_index()
    assert an["sample_id"].tolist() == ids
    assert not an.isna().any().any()
    y = C2["label"].to_numpy(int)
    groups = C2["group_key"].to_numpy(str)
    assert y.sum() == 214

    base_features = {
        "C2": feature_column_names_v2(K, "C2"),
        "D": feature_column_names_v2(K, "D"),
    }
    analytic_cols = [c for c in an.columns if c in ANALYTIC_FEATURE_COLUMNS]
    assert len(analytic_cols) == len(ANALYTIC_FEATURE_COLUMNS)

    data_frames = {}
    for exp_name, (variant, blocks) in EXPERIMENTS.items():
        cols = list(base_features[variant])
        if blocks:
            cols += columns_for_blocks(analytic_cols, blocks)
        assert len(cols) == len(set(cols))
        base_df = C2 if variant == "C2" else D
        merged = pd.DataFrame({"sample_id": ids})
        for c in base_features[variant]:
            merged[c] = base_df[c].to_numpy()
        if blocks:
            for c in columns_for_blocks(analytic_cols, blocks):
                merged[c] = an[c].to_numpy()
        assert not merged[cols].isna().any().any()
        data_frames[exp_name] = (merged[cols], cols)

    outer = StratifiedGroupKFold(n_splits=N_SPLITS, shuffle=True, random_state=SEED)
    folds = list(outer.split(C2, y, groups))
    fold_rows = []
    for fold, (tr, te) in enumerate(folds):
        assert set(groups[tr]).isdisjoint(set(groups[te]))
        assert len(set(y[tr])) == 2 and len(set(y[te])) == 2
        for i in tr:
            fold_rows.append({"sample_id": ids[i], "fold": fold, "split": "train"})
        for i in te:
            fold_rows.append({"sample_id": ids[i], "fold": fold, "split": "test"})
    pd.DataFrame(fold_rows).to_csv(TABLES / "m1_444_outer_folds.csv", index=False)

    results = {}
    metric_rows = []
    threshold_rows = []
    pred_rows = []
    feature_rows = []
    for exp_name, (variant, blocks) in EXPERIMENTS.items():
        X, cols = data_frames[exp_name]
        feature_rows.append(
            {
                "experiment": exp_name,
                "base_variant": variant,
                "analytic_blocks": "+".join(blocks) if blocks else "",
                "n_features": len(cols),
                "n_base_features": len(base_features[variant]),
                "n_analytic_features": len(cols) - len(base_features[variant]),
                "feature_columns": ";".join(cols),
            }
        )
        print(f"\n=== {exp_name}: {variant} + [{'+'.join(blocks) if blocks else 'none'}] ({len(cols)} features) ===")
        t0 = time.perf_counter()
        spec = ModelSpec(exp_name)
        res = nested_model_evaluation(X, y, groups, folds, spec)
        results[exp_name] = res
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
                        "experiment": exp_name,
                        "variant": variant,
                        "analytic_blocks": "+".join(blocks) if blocks else "",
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
                    "experiment": exp_name,
                    "fold": fold,
                    "best_iteration": res["best_iterations"][fold],
                    "inner_threshold_balanced_accuracy": res["thresholds"][fold],
                    "inner_threshold_f1": res["thresholds_f1"][fold],
                }
            )
        for i, sid in enumerate(ids):
            pred_rows.append(
                {
                    "sample_id": sid,
                    "label": int(y[i]),
                    "fold": int(res["fold_ids"][i]),
                    "experiment": exp_name,
                    "prob_raw": float(res["prob_raw"][i]),
                    "prob_calibrated": float(res["prob_cal"][i]),
                    "pred_raw_05": int(res["pred_raw_05"][i]),
                    "pred_inner_threshold": int(res["pred_inner_threshold"][i]),
                    "pred_calibrated_05": int(res["pred_cal_05"][i]),
                }
            )
        print(f"  done in {time.perf_counter() - t0:.1f}s")

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(TABLES / "m1_444_metrics_long.csv", index=False)
    wide = metrics_df.pivot_table(
        index=["experiment", "variant", "analytic_blocks", "protocol"], columns="metric", values="estimate"
    ).reset_index()
    ci_wide = metrics_df.pivot_table(
        index=["experiment", "variant", "analytic_blocks", "protocol"], columns="metric", values=["ci_low", "ci_high"]
    )
    ci_wide.columns = [f"{metric}_{value_col}" for value_col, metric in ci_wide.columns]
    ci_wide = ci_wide.reset_index()
    wide = wide.merge(ci_wide, on=["experiment", "variant", "analytic_blocks", "protocol"], how="left")
    order = list(EXPERIMENTS.keys())
    wide["exp_order"] = wide["experiment"].map({k: i for i, k in enumerate(order)})
    wide = wide.sort_values(["exp_order", "protocol"]).drop(columns="exp_order")
    wide.to_csv(TABLES / "m1_444_metrics_wide.csv", index=False)
    pd.DataFrame(threshold_rows).to_csv(TABLES / "m1_444_inner_thresholds.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "m1_444_oof_predictions.csv", index=False)
    pd.DataFrame(feature_rows).to_csv(TABLES / "m1_444_feature_sets.csv", index=False)

    # Counts table
    preds_df = pd.DataFrame(pred_rows)
    count_rows = []
    for exp_name, g in preds_df.groupby("experiment"):
        for protocol, col in [
            ("raw_05", "pred_raw_05"),
            ("inner_threshold", "pred_inner_threshold"),
            ("calibrated_05", "pred_calibrated_05"),
        ]:
            yt = g["label"].to_numpy(int)
            yp = g[col].to_numpy(int)
            count_rows.append(
                {
                    "experiment": exp_name,
                    "protocol": protocol,
                    "TP": int(((yt == 1) & (yp == 1)).sum()),
                    "FP": int(((yt == 0) & (yp == 1)).sum()),
                    "TN": int(((yt == 0) & (yp == 0)).sum()),
                    "FN": int(((yt == 1) & (yp == 0)).sum()),
                }
            )
    count_df = pd.DataFrame(count_rows)
    count_df.to_csv(TABLES / "m1_444_confusion_counts.csv", index=False)

    # Calibration summary
    cal_rows = []
    for exp_name in EXPERIMENTS:
        res = results[exp_name]
        for label_name, prob in [("raw", res["prob_raw"]), ("platt_nested", res["prob_cal"])]:
            ece, _ = expected_calibration_error(y, prob, n_bins=5, strategy="quantile")
            slope, intercept = calibration_slope_intercept(y, prob)
            cal_rows.append(
                {
                    "experiment": exp_name,
                    "probability_type": label_name,
                    "ECE": float(ece),
                    "Brier": float(np.mean((prob - y) ** 2)),
                    "calibration_slope": slope,
                    "calibration_intercept": intercept,
                    "mean_prob": float(np.mean(prob)),
                    "base_rate": float(np.mean(y)),
                }
            )
    pd.DataFrame(cal_rows).to_csv(TABLES / "m1_444_calibration_summary.csv", index=False)

    # Plot comparison
    try:
        default_exps = ["E1_C2", "E2_C2_G1", "E3_C2_G2", "E4_C2_G1_G2", "E5_C2_G1_G2_G3_Q", "E6_D_G1_G2_G3"]
        metrics_plot = ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
        fig, axes = plt.subplots(1, 2, figsize=(16, 5), sharey=True)
        for ax, protocol in zip(axes, ["raw_05", "calibrated_05"]):
            sub = wide[(wide["experiment"].isin(default_exps)) & (wide["protocol"] == protocol)].set_index("experiment").reindex(default_exps)
            xs = np.arange(len(metrics_plot))
            width = 0.8 / len(default_exps)
            colors = plt.cm.tab10(np.linspace(0, 1, len(default_exps)))
            for j, exp_name in enumerate(default_exps):
                vals = [float(sub.loc[exp_name, c]) for c in metrics_plot]
                ax.bar(xs + (j - (len(default_exps) - 1) / 2) * width, vals, width=width, label=exp_name, color=colors[j])
            ax.set_xticks(xs)
            ax.set_xticklabels(metrics_plot, rotation=20, ha="right")
            ax.set_ylim(0, 1.05)
            ax.set_title(f"M1 + analytic features — {protocol} (OOF, n=160)")
            ax.grid(axis="y", alpha=0.25)
        axes[0].set_ylabel("metric value")
        axes[0].legend(fontsize=7, ncol=2)
        plt.tight_layout()
        plt.savefig(FIGS / "m1_444_experiment_comparison.png", dpi=140)
        plt.close()
    except Exception as exc:
        print("plot warning:", exc)

    # Final models on all 160 for each experiment
    final_info = {}
    for exp_name, (variant, blocks) in EXPERIMENTS.items():
        X, cols = data_frames[exp_name]
        spec = ModelSpec(exp_name)
        sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
        best_iter = None
        for itr, iva in sgkf.split(X, y, groups):
            if len(set(y[itr])) == 2 and len(set(y[iva])) == 2:
                m_val = make_catboost(seed=SEED, iterations=300, early_stopping_rounds=40, **dict(spec.overrides))
                m_val.fit(X.iloc[itr], y[itr], eval_set=(X.iloc[iva], y[iva]), verbose=False)
                bi = int(m_val.get_best_iteration() or 0)
                best_iter = max(20, min(bi if bi > 0 else 150, 300))
                break
        if best_iter is None:
            best_iter = 150
        final_model = make_catboost(seed=SEED, iterations=int(best_iter), **dict(spec.overrides))
        final_model.fit(X, y, verbose=False)
        model_path = MODELS_OUT / f"catboost_{exp_name}_final.cbm"
        final_model.save_model(str(model_path))
        params = dict(CONSERVATIVE_CATBOOST_PARAMS)
        params["random_seed"] = SEED
        params["iterations"] = int(best_iter)
        final_info[exp_name] = {
            "variant": variant,
            "analytic_blocks": blocks,
            "n_features": len(cols),
            "feature_columns": cols,
            "file": str(model_path.relative_to(ROOT)).replace("\\", "/"),
            "params": params,
            "best_iteration_inner_early_stopping": int(best_iter),
            "n_train": 444,
            "n_leak": 214,
        }
        imp = pd.DataFrame({"feature": cols, "importance": final_model.get_feature_importance()})
        imp.sort_values("importance", ascending=False).to_csv(
            TABLES / f"m1_444_feature_importance_{exp_name}.csv", index=False
        )

    metadata = {
        "note": "E1-E6 experiments (plus F_i aggregation sensitivity) on M1 fingerprint + analytic G1/G2/G3/Q/F features; OOF metrics from nested grouped CV; final models refit on all 160 windows.",
        "experiments": {
            name: {
                "base_variant": variant,
                "analytic_blocks": blocks,
                "n_features": int(len(data_frames[name][1])),
            }
            for name, (variant, blocks) in EXPERIMENTS.items()
        },
        "final_models": final_info,
        "n_train_samples": 444,
        "n_leak": 214,
        "outer_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=42), groups=group_key(scenario_class)",
        "inner_cv": "StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=1000+fold*10) inside outer train",
        "threshold_policy": "raw 0.5 reference; inner_threshold from inner group-OOF only; calibrated_05 Platt on inner group-OOF only; outer test never used",
        "conservative_catboost_params": CONSERVATIVE_CATBOOST_PARAMS,
    }
    (MODELS_OUT / "m1_444_experiments_metadata.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2, default=str), encoding="utf-8"
    )
    summary = {
        "n_experiments": len(EXPERIMENTS),
        "experiments": list(EXPERIMENTS),
        "n_features": {k: int(len(data_frames[k][1])) for k in EXPERIMENTS},
        "runtime_s": float(time.perf_counter() - t_start),
    }
    (TABLES / "m1_444_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"\nDone in {time.perf_counter() - t_start:.1f}s")


if __name__ == "__main__":
    main()
