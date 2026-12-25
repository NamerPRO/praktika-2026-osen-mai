"""Evaluate CatBoost and Random Forest E1-E6 models on held-out control tests.

Models were trained only on the current 160 real windows; the 100 independent
control tests are a completely held-out external check.  Both raw 0.5 and the
pre-registered median inner threshold from training folds are reported.

Run after control_tests_prepare_dataset.py and m1_analytic*_experiments.py:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/control_tests_evaluate.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import joblib
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from catboost import CatBoostClassifier  # noqa: E402
from sklearn.metrics import precision_recall_curve, roc_curve  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import binary_metrics_from_pred, bootstrap_custom_ci  # noqa: E402
from ingestion import FIGURES_DIR, TABLES_DIR, ensure_dir  # noqa: E402

CONTROL_DIR = ROOT / "data" / "control_test"
META_CB = ROOT / "models" / "m1_analytic" / "m1_analytic_experiments_metadata.json"
META_RF = ROOT / "models" / "m1_analytic" / "m1_analytic_rf_metadata.json"
OUT_TABLES = ensure_dir(TABLES_DIR / "control_test")
OUT_FIGS = ensure_dir(FIGURES_DIR / "control_test")
METRIC_NAMES = ["TPR", "FPR", "Precision", "Recall", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]
DEFAULT_EXPS = ["E1_C2", "E2_C2_G1", "E3_C2_G2", "E4_C2_G1_G2", "E5_C2_G1_G2_G3_Q", "E6_D_G1_G2_G3"]


def main() -> None:
    meta_cb = json.loads(META_CB.read_text(encoding="utf-8"))
    meta_rf = json.loads(META_RF.read_text(encoding="utf-8"))
    control_service = pd.read_csv(CONTROL_DIR / "control_dataset_service_fields.csv")
    C2 = pd.read_csv(CONTROL_DIR / "control_dataset_C2_bdmask.csv")
    D = pd.read_csv(CONTROL_DIR / "control_dataset_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(CONTROL_DIR / "control_analytic_features.csv")
    ids = control_service["sample_id"].tolist()
    assert C2["sample_id"].tolist() == ids == D["sample_id"].tolist()
    an = an.set_index("sample_id").reindex(ids).reset_index()
    y = control_service["label"].to_numpy(int)
    assert len(ids) == 100 and int(y.sum()) == 50
    th_cb = pd.read_csv(TABLES_DIR / "m1_analytic" / "m1_analytic_inner_thresholds.csv")
    th_rf = pd.read_csv(TABLES_DIR / "m1_analytic" / "m1_analytic_rf_inner_thresholds.csv")

    specs = []
    for exp_name, info in meta_cb["final_models"].items():
        specs.append((exp_name, "catboost", info, th_cb))
    for exp_name, info in meta_rf["final_models"].items():
        specs.append((exp_name, "random_forest", info, th_rf))

    predictions = {}
    metric_rows = []
    ci_rows = []
    pred_rows = []
    for exp_name, family, info, th_df in specs:
        cols = info["feature_columns"]
        variant = info["variant"]
        base = C2 if variant == "C2" else D
        missing = [c for c in cols if c not in base.columns and c not in an.columns]
        if missing:
            raise KeyError(f"{exp_name} ({family}): missing features {missing[:5]}")
        X = pd.DataFrame(index=range(len(ids)))
        for c in cols:
            X[c] = base[c].to_numpy(float) if c in base.columns else an[c].to_numpy(float)
        assert not X.isna().any().any()
        if family == "catboost":
            model = CatBoostClassifier()
            model.load_model(str(ROOT / info["file"]))
            prob = model.predict_proba(X)[:, 1]
        else:
            model = joblib.load(ROOT / info["file"])
            prob = model.predict_proba(X)[:, 1]
        key = (exp_name, family)
        predictions[key] = prob
        med_thr = float(th_df.loc[th_df["experiment"] == exp_name, "inner_threshold_balanced_accuracy"].median())
        protocol_defs = [
            ("raw_05", 0.5, (prob >= 0.5).astype(int)),
            ("inner_median_threshold", med_thr, (prob >= med_thr).astype(int)),
        ]
        for protocol, thr, pred in protocol_defs:
            m = binary_metrics_from_pred(y, pred, prob)

            def fn(idx, pred_=pred, prob_=prob):
                mm = binary_metrics_from_pred(y[idx], pred_[idx], prob_[idx])
                return {k: float(mm[k]) for k in METRIC_NAMES if k in mm}

            ci = bootstrap_custom_ci(y, ids, fn, n_boot=500, seed=4040)
            row = {
                "experiment": exp_name,
                "model_family": family,
                "variant": variant,
                "analytic_blocks": "+".join(info["analytic_blocks"]),
                "n_features": len(cols),
                "protocol": protocol,
                "threshold": float(thr),
                "n": int(len(y)),
                "n_pos": int(y.sum()),
                "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
            }
            row.update({k: float(m[k]) for k in METRIC_NAMES})
            metric_rows.append(row)
            for mname in ["TPR", "FPR", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]:
                ci_rows.append(
                    {
                        "experiment": exp_name, "model_family": family,
                        "protocol": protocol, "metric": mname,
                        "estimate": ci[mname]["estimate"],
                        "ci_low": ci[mname]["ci_low"],
                        "ci_high": ci[mname]["ci_high"],
                    }
                )
            if protocol == "raw_05":
                for i, sid in enumerate(ids):
                    pred_rows.append(
                        {
                            "experiment": exp_name,
                            "model_family": family,
                            "sample_id": sid,
                            "label": int(y[i]),
                            "family": control_service.iloc[i]["family"],
                            "scenario_class": control_service.iloc[i]["scenario_class"],
                            "label_name": control_service.iloc[i]["label_name"],
                            "prob_raw": float(prob[i]),
                            "pred_raw_05": int(pred[i]),
                            "pred_inner_median": int(prob[i] >= med_thr),
                        }
                    )
        last2 = metric_rows[-2]
        last1 = metric_rows[-1]
        print(
            f"{family:13s} {exp_name:24s} raw05: TPR={last2['TPR']:.3f} FPR={last2['FPR']:.3f} "
            f"F1={last2['F1']:.3f} BA={last2['BalancedAccuracy']:.3f} "
            f"PR-AUC={last2['PR_AUC']:.3f} ROC-AUC={last2['ROC_AUC']:.3f} | "
            f"thr{med_thr:.3f}: TPR={last1['TPR']:.3f} FPR={last1['FPR']:.3f} "
            f"F1={last1['F1']:.3f} BA={last1['BalancedAccuracy']:.3f}",
            flush=True,
        )

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(OUT_TABLES / "control_eval_metrics.csv", index=False)
    pd.DataFrame(ci_rows).to_csv(OUT_TABLES / "control_eval_metrics_ci.csv", index=False)
    preds_df = pd.DataFrame(pred_rows)
    preds_df.to_csv(OUT_TABLES / "control_eval_predictions.csv", index=False)

    fam_rows = []
    for (family, exp_name), g in preds_df.groupby(["model_family", "experiment"]):
        for fam, gf in g.groupby("family"):
            m = binary_metrics_from_pred(gf["label"], gf["pred_raw_05"], gf["prob_raw"])
            fam_rows.append(
                {
                    "model_family": family,
                    "experiment": exp_name,
                    "family": fam,
                    "n": len(gf),
                    "n_benign": int((gf["label"] == 0).sum()),
                    "n_leak": int((gf["label"] == 1).sum()),
                    "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
                    "TPR": m["TPR"], "FPR": m["FPR"], "Precision": m["Precision"],
                    "F1": m["F1"], "BalancedAccuracy": m["BalancedAccuracy"],
                    "PR_AUC": m["PR_AUC"], "ROC_AUC": m["ROC_AUC"],
                }
            )
    pd.DataFrame(fam_rows).to_csv(OUT_TABLES / "control_eval_by_family.csv", index=False)

    status_summary = {}
    for block in ["g1", "g2", "g3"]:
        for suffix in ["status_valid", "status_degraded", "status_ok", "status_missing"]:
            col = f"{block}_{suffix}"
            if col in an.columns:
                status_summary[col] = int(an[col].sum())
    for st in [
        "FLAT_WITHIN_NOISE", "DIRECTION_UNRESOLVED", "GROWTH_RULED_OUT",
        "GROWTH_CONFIRMED", "INSUFFICIENT_FOR_INFERENCE",
    ]:
        col = f"q_ciState_{st}"
        if col in an.columns:
            status_summary[col] = int(an[col].sum())
    (OUT_TABLES / "control_analytic_status_summary.json").write_text(
        json.dumps(status_summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # plots: CatBoost + RF comparison bars for E1-E6 raw 0.5
    cols = ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    fig, axes = plt.subplots(1, 2, figsize=(17, 4.8), sharey=True)
    for ax, family in zip(axes, ["catboost", "random_forest"]):
        sub = metrics_df[
            (metrics_df["model_family"] == family)
            & (metrics_df["experiment"].isin(DEFAULT_EXPS))
            & (metrics_df["protocol"] == "raw_05")
        ].set_index("experiment").reindex(DEFAULT_EXPS)
        xs = np.arange(len(cols))
        width = 0.8 / len(DEFAULT_EXPS)
        colors = plt.cm.tab10(np.linspace(0, 1, len(DEFAULT_EXPS)))
        for j, name in enumerate(DEFAULT_EXPS):
            ax.bar(xs + (j - (len(DEFAULT_EXPS) - 1) / 2) * width,
                   [float(sub.loc[name, c]) for c in cols], width=width, label=name, color=colors[j])
        ax.set_xticks(xs); ax.set_xticklabels(cols, rotation=20, ha="right")
        ax.set_ylim(0, 1.05)
        ax.set_title(f"Held-out independent control tests (n=100): {family}, E1-E6, raw 0.5")
        ax.legend(fontsize=7, ncol=2); ax.grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(OUT_FIGS / "control_eval_experiment_comparison.png", dpi=140)
    plt.close()

    fig, axes = plt.subplots(2, 2, figsize=(13, 10))
    for row_i, family in enumerate(["catboost", "random_forest"]):
        for j, name in enumerate(DEFAULT_EXPS):
            prob = predictions[(name, family)]
            prec, rec, _ = precision_recall_curve(y, prob)
            m = binary_metrics_from_pred(y, (prob >= 0.5).astype(int), prob)
            axes[row_i, 0].plot(rec, prec, lw=1.5, label=f"{name} (AP={m['PR_AUC']:.3f})")
            fpr, tpr, _ = roc_curve(y, prob)
            axes[row_i, 1].plot(fpr, tpr, lw=1.5, label=f"{name} (AUC={m['ROC_AUC']:.3f})")
        axes[row_i, 0].axhline(y.mean(), color="gray", ls="--", lw=1)
        axes[row_i, 0].set_xlabel("Recall"); axes[row_i, 0].set_ylabel("Precision")
        axes[row_i, 0].set_title(f"{family}: control PR (held-out)")
        axes[row_i, 0].legend(fontsize=7); axes[row_i, 0].grid(alpha=0.25)
        axes[row_i, 1].plot([0, 1], [0, 1], color="gray", ls="--", lw=1)
        axes[row_i, 1].set_xlabel("FPR"); axes[row_i, 1].set_ylabel("TPR")
        axes[row_i, 1].set_title(f"{family}: control ROC (held-out)")
        axes[row_i, 1].legend(fontsize=7); axes[row_i, 1].grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(OUT_FIGS / "control_eval_pr_roc.png", dpi=140)
    plt.close()

    summary = {
        "n_control_tests": int(len(ids)),
        "n_benign": int((y == 0).sum()),
        "n_leak": int((y == 1).sum()),
        "experiments": DEFAULT_EXPS,
        "model_families": ["catboost", "random_forest"],
        "raw_05": metrics_df[metrics_df["protocol"] == "raw_05"].to_dict(orient="records"),
        "inner_median_threshold": metrics_df[metrics_df["protocol"] == "inner_median_threshold"].to_dict(orient="records"),
        "analytic_status_summary": status_summary,
    }
    (OUT_TABLES / "control_eval_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print("Saved", OUT_TABLES)


if __name__ == "__main__":
    main()
