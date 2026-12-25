"""Evaluate final clean-419 CatBoost/RF models on the 100 independent control tests.

Primary protocol: raw threshold 0.5 (fixed before seeing control predictions).
Secondary sensitivity: median inner Balanced-Accuracy threshold from clean mechanism CV.
Reported separately:
  - all 100 control scenarios;
  - Heap/Metaspace-only subset (expected_memory_domain has no native/offheap).
Metrics: TPR, FPR, Precision, F1, BalancedAccuracy, PR-AUC, ROC-AUC, Brier,
with 95% cluster-bootstrap CI by control family (token before '.' in scenario_class).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import binary_metrics_from_pred, bootstrap_custom_ci  # noqa: E402
from ingestion import TABLES_DIR, ensure_dir  # noqa: E402

CONTROL_DIR = ROOT / "data" / "control_test"
META_PATH = ROOT / "models" / "m1_clean_419" / "m1_clean_419_metadata.json"
OUT = ensure_dir(TABLES_DIR / "control_test")
METRIC_NAMES = ["TPR", "FPR", "Precision", "Recall", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]


def load_thresholds(model_family: str, protocol: str = "mechanism") -> dict[str, float]:
    p = TABLES_DIR / "clean_419" / f"clean_{protocol}_{model_family}_thresholds.csv"
    d = pd.read_csv(p)
    return d.groupby("experiment")["inner_threshold_balanced_accuracy"].median().to_dict()


def main() -> None:
    global CONTROL_DIR, OUT
    ap = argparse.ArgumentParser()
    ap.add_argument("--control-dir", default=str(CONTROL_DIR))
    ap.add_argument("--out-dir", default=str(OUT))
    args = ap.parse_args()
    CONTROL_DIR = Path(args.control_dir)
    OUT = ensure_dir(Path(args.out_dir))
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    svc = pd.read_csv(CONTROL_DIR / "control_dataset_service_fields.csv")
    C2 = pd.read_csv(CONTROL_DIR / "control_dataset_C2_bdmask.csv")
    D = pd.read_csv(CONTROL_DIR / "control_dataset_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(CONTROL_DIR / "control_analytic_features.csv")
    ids = svc["sample_id"].tolist()
    assert C2["sample_id"].tolist() == ids and D["sample_id"].tolist() == ids
    an = an.set_index("sample_id").reindex(ids).reset_index()
    y_all = svc["label"].to_numpy(int)
    md = svc["memory_domain"].fillna("").astype(str)
    scope_all = ~md.str.contains("native|offheap", case=False, regex=True)
    scopes = {"all_100": np.ones(len(ids), dtype=bool), "heap_metaspace_only": scope_all.to_numpy(bool)}
    groups = svc["family"].astype(str).to_numpy()

    th_cb = load_thresholds("catboost")
    th_rf = load_thresholds("rf")

    preds = []
    metric_rows, ci_rows = [], []
    for exp_name, info in meta["final_models"].items():
        cols = info["feature_columns"]
        variant = info["variant"]
        base = C2 if variant == "C2" else D
        missing = [c for c in cols if c not in base.columns and c not in an.columns]
        assert not missing, (exp_name, missing[:5])
        X = pd.DataFrame({c: (base[c].to_numpy(float) if c in base.columns else an[c].to_numpy(float)) for c in cols})
        assert not X.isna().any().any()
        for family, info_m, th in [
            ("catboost", info["catboost"], th_cb.get(exp_name, 0.5)),
            ("random_forest", info["random_forest"], th_rf.get(exp_name, 0.5)),
        ]:
            if family == "catboost":
                model = CatBoostClassifier()
                model.load_model(str(ROOT / info_m["file"]))
                prob = model.predict_proba(X)[:, 1]
            else:
                model = joblib.load(ROOT / info_m["file"])
                prob = model.predict_proba(X)[:, 1]
            for i, sid in enumerate(ids):
                preds.append({
                    "experiment": exp_name, "model_family": family, "sample_id": sid,
                    "label": int(svc.iloc[i]["label"]), "family": str(svc.iloc[i]["family"]),
                    "scenario_class": str(svc.iloc[i]["scenario_class"]),
                    "memory_domain": str(svc.iloc[i]["memory_domain"]),
                    "expected_growth_pattern": str(svc.iloc[i]["expected_growth_pattern"]),
                    "prob_raw": float(prob[i]),
                    "pred_raw_05": int(prob[i] >= 0.5),
                    "inner_threshold_median": float(th),
                    "pred_inner_median": int(prob[i] >= th),
                })
            for scope_name, mask in scopes.items():
                yy = y_all[mask]
                pp = prob[mask]
                gg = groups[mask]
                for protocol, pred in [("raw_05", (pp >= 0.5).astype(int)),
                                       ("inner_median_threshold", (pp >= th).astype(int))]:
                    m = binary_metrics_from_pred(yy, pred, pp)

                    def fn(idx, yy=yy, pred=pred, pp=pp):
                        mm = binary_metrics_from_pred(yy[idx], pred[idx], pp[idx])
                        return {k: float(mm[k]) for k in METRIC_NAMES if k in mm}

                    ci = bootstrap_custom_ci(yy, gg, fn, n_boot=1000, seed=2026)
                    row = {
                        "scope": scope_name, "n": int(len(yy)), "n_pos": int(yy.sum()),
                        "experiment": exp_name, "model_family": family,
                        "variant": variant, "n_features": len(cols),
                        "protocol": protocol, "threshold": 0.5 if protocol == "raw_05" else float(th),
                        "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
                    }
                    row.update({k: float(m[k]) for k in METRIC_NAMES})
                    metric_rows.append(row)
                    for mn in ["TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]:
                        ci_rows.append({
                            "scope": scope_name, "experiment": exp_name, "model_family": family,
                            "protocol": protocol, "metric": mn,
                            "estimate": ci[mn]["estimate"], "ci_low": ci[mn]["ci_low"], "ci_high": ci[mn]["ci_high"],
                        })
                    print(f"{scope_name:20s} {family:13s} {exp_name:24s} {protocol:22s} n={len(yy)} "
                          f"TPR={m['TPR']:.3f} FPR={m['FPR']:.3f} F1={m['F1']:.3f} PR={m['PR_AUC']:.3f} ROC={m['ROC_AUC']:.3f}", flush=True)

    preds_df = pd.DataFrame(preds)
    metrics_df = pd.DataFrame(metric_rows)
    preds_df.to_csv(OUT / "control_clean419_predictions.csv", index=False)
    metrics_df.to_csv(OUT / "control_clean419_metrics.csv", index=False)
    pd.DataFrame(ci_rows).to_csv(OUT / "control_clean419_metrics_ci.csv", index=False)

    # per control family (raw 0.5)
    fam_rows = []
    base = preds_df[preds_df["pred_raw_05"].notna()]
    for (exp_name, mod, fam), g in base.groupby(["experiment", "model_family", "family"]):
        m = binary_metrics_from_pred(g["label"], g["pred_raw_05"], g["prob_raw"])
        fam_rows.append({
            "experiment": exp_name, "model_family": mod, "family": fam,
            "n": len(g), "n_benign": int((g["label"] == 0).sum()), "n_leak": int((g["label"] == 1).sum()),
            "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
            "TPR": m["TPR"], "FPR": m["FPR"], "Precision": m["Precision"],
            "F1": m["F1"], "BalancedAccuracy": m["BalancedAccuracy"],
        })
    pd.DataFrame(fam_rows).to_csv(OUT / "control_clean419_by_family.csv", index=False)

    # errors raw 0.5
    err = base.copy()
    err["error"] = np.select(
        [(err["label"] == 1) & (err["pred_raw_05"] == 0), (err["label"] == 0) & (err["pred_raw_05"] == 1)],
        ["FN", "FP"], default="correct",
    )
    err.to_csv(OUT / "control_clean419_errors.csv", index=False)

    # domain / scope summary of prepared dataset
    scope_summary = {
        "n_prepared": int(len(svc)),
        "n_benign": int((svc["label"] == 0).sum()),
        "n_leak": int((svc["label"] == 1).sum()),
        "all_100_scope_counts": svc["memory_domain"].value_counts().to_dict(),
        "n_heap_metaspace_only": int(scope_all.sum()),
        "n_heap_metaspace_only_benign": int(((svc["label"] == 0) & scope_all).sum()),
        "n_heap_metaspace_only_leak": int(((svc["label"] == 1) & scope_all).sum()),
        "families": svc["family"].value_counts().to_dict(),
    }
    summary = {
        "n_control": int(len(svc)),
        "primary_protocol": "raw_05",
        "secondary_protocol": "inner_median_threshold (median clean mechanism-CV inner threshold)",
        "scope_summary": scope_summary,
        "metrics_raw_05": metrics_df[metrics_df["protocol"] == "raw_05"].to_dict(orient="records"),
    }
    (OUT / "control_clean419_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("Saved", OUT)


if __name__ == "__main__":
    main()
