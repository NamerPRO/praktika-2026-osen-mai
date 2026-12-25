"""Combine 444 CatBoost + RandomForest metrics and compute source-group breakdown.

Reads tables produced by m1_444_catboost.py and m1_444_rf.py and writes:
  reports/tables/m1_444/m1_444_all_metrics_wide.csv
  reports/tables/m1_444/m1_444_by_source_metrics.csv
  reports/tables/m1_444/m1_444_summary.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import binary_metrics_from_pred  # noqa: E402
from ingestion import TABLES_DIR  # noqa: E402

T = TABLES_DIR / "m1_444"
DATA = ROOT / "data" / "datasets" / "m1_444"
METRICS = ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]


def main() -> None:
    svc = pd.read_csv(DATA / "dataset_444_service_fields.csv")
    cb = pd.read_csv(T / "m1_444_metrics_wide.csv")
    rf = pd.read_csv(T / "m1_444_rf_metrics_wide.csv")
    cb.insert(0, "model_family", "catboost")
    rf.insert(0, "model_family", "random_forest")
    allm = pd.concat([cb, rf], ignore_index=True)
    allm.to_csv(T / "m1_444_all_metrics_wide.csv", index=False)

    pred_cb = pd.read_csv(T / "m1_444_oof_predictions.csv")
    pred_cb["model_family"] = "catboost"
    pred_rf = pd.read_csv(T / "m1_444_rf_oof_predictions.csv")
    pred_rf["model_family"] = "random_forest"
    preds = pd.concat([pred_cb, pred_rf], ignore_index=True)
    preds = preds.merge(
        svc[["sample_id", "source_group", "group_key", "scenario_class", "family"]],
        on="sample_id", how="left", suffixes=("", "_svc"),
    )
    assert preds["source_group"].notna().all()

    rows = []
    prot_defs = [
        ("raw_05", "pred_raw_05", "prob_raw"),
        ("inner_threshold", "pred_inner_threshold", "prob_raw"),
        ("calibrated_05", "pred_calibrated_05", "prob_calibrated"),
    ]
    for (family, exp), g_exp in preds.groupby(["model_family", "experiment"]):
        for src, g_src in g_exp.groupby("source_group"):
            for protocol, pred_col, prob_col in prot_defs:
                m = binary_metrics_from_pred(g_src["label"], g_src[pred_col], g_src[prob_col])
                rows.append(
                    {
                        "model_family": family,
                        "experiment": exp,
                        "source_group": src,
                        "protocol": protocol,
                        "n": len(g_src),
                        "n_leak": int((g_src["label"] == 1).sum()),
                        "n_benign": int((g_src["label"] == 0).sum()),
                        **{k: m[k] for k in ["TP", "FP", "TN", "FN"] + METRICS},
                    }
                )
    out = pd.DataFrame(rows)
    out.to_csv(T / "m1_444_by_source_metrics.csv", index=False)

    # per-family breakdown raw 0.5 for primary experiments
    fam_rows = []
    for (family, exp), g_exp in preds.groupby(["model_family", "experiment"]):
        for cls, g_cls in g_exp.groupby("scenario_class"):
            m = binary_metrics_from_pred(g_cls["label"], g_cls["pred_raw_05"], g_cls["prob_raw"])
            fam_rows.append(
                {
                    "model_family": family, "experiment": exp, "scenario_class": cls,
                    "source_group": g_cls["source_group"].iloc[0],
                    "n": len(g_cls), "n_leak": int((g_cls["label"] == 1).sum()),
                    **{k: m[k] for k in ["TP", "FP", "TN", "FN"] + METRICS},
                }
            )
    pd.DataFrame(fam_rows).to_csv(T / "m1_444_by_scenario_class_raw05.csv", index=False)

    summary = {
        "n_rows_eval": 444,
        "model_families": ["catboost", "random_forest"],
        "experiments": sorted(set(allm["experiment"])),
        "protocols": ["raw_05", "inner_threshold", "calibrated_05"],
        "by_source_n": svc.groupby("source_group")["label"].agg(n="size", n_leak="sum").to_dict(orient="index"),
        "metrics_wide_rows": len(allm),
    }
    (T / "m1_444_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
