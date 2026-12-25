# -*- coding: utf-8 -*-
"""Evaluate all released models on the new 90-scenario ABSTH adversarial corpus.

Reads (read-only):
  ml-research/data/absth_controlling_stake_20261221/dataset_service_fields.csv
  ml-research/data/absth_controlling_stake_20261221/dataset_all_features.csv       (G1 B0_new_nan, YG_M1, F_i)
  ml-research/data/absth_controlling_stake_20261221/dataset_legacy_raw_features.csv (raw legacy 862 for all-feature baselines)
Models:
  - 22 ABC final models (A1..C3 x CatBoost/RF)
  - 4 all-feature baselines (ALL-853, ALL-845 x CatBoost/RF)
Threshold fixed 0.5; no training/tuning on this corpus.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from evaluation.metrics import binary_metrics, bootstrap_metric_ci  # noqa: E402

DATA = ROOT / "data" / "absth_controlling_stake_20261221"
TABLES = ROOT / "reports" / "tables" / "absth_controlling_stake_20261222_models_eval"
TABLES.mkdir(parents=True, exist_ok=True)
MODELS = ROOT / "models"
THRESHOLD = 0.5
N_BOOT = 2000
SEED = 2026
DOMAINS = ["heap", "metaspace", "native"]
ABC_ORDER = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]


def load_bundle_predictor(kind: str, path: Path):
    if kind == "catboost":
        m = CatBoostClassifier()
        m.load_model(str(path))
        return lambda X: np.asarray(m.predict_proba(X)[:, 1], dtype=float)
    m = joblib.load(path)
    return lambda X: np.asarray(m.predict_proba(X)[:, 1], dtype=float)


def model_specs():
    specs = []
    abc_meta = json.loads((MODELS / "younggc_abc_models_20261221" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid in ABC_ORDER:
        spec = abc_meta["models"][mid]
        specs.append({
            "model_group": f"ABC_{mid}",
            "family": "younggc_abc_20261221",
            "feature_set": mid,
            "feature_name": spec["feature_name"],
            "n_features": int(spec["n_features"]),
            "columns": spec["feature_columns"],
            "table": "ablation",
            "catboost_file": spec["catboost_file"],
            "random_forest_file": spec["random_forest_file"],
        })
    for rel_dir, tag, display in [
        ("models/new_collection_20261220", "ALL853", "All-feature 853 (incl. M1 slopes)"),
        ("models/new_collection_20261220_no_m1b", "ALL845", "All-feature 845 (no M1 slopes)"),
    ]:
        mm = json.loads((ROOT / rel_dir / "model_metadata.json").read_text(encoding="utf-8"))
        specs.append({
            "model_group": f"BASE_{tag}",
            "family": "baseline_all_features",
            "feature_set": tag,
            "feature_name": display,
            "n_features": int(mm["n_features"]),
            "columns": mm["feature_columns"],
            "table": "legacy_raw",
            "catboost_file": mm["catboost"]["file"],
            "random_forest_file": mm["random_forest"]["file"],
        })
    return specs


def main():
    t0 = time.perf_counter()
    svc = pd.read_csv(DATA / "dataset_service_fields.csv")
    assert len(svc) == 90 and svc["sample_id"].is_unique
    y = svc["label"].to_numpy(int)
    ids = svc["sample_id"].tolist()
    allf = pd.read_csv(DATA / "dataset_all_features.csv").set_index("sample_id").loc[ids]
    raw = pd.read_csv(DATA / "dataset_legacy_raw_features.csv").set_index("sample_id").loc[ids]
    assert set(y) == {0, 1} and int(y.sum()) == 45

    metric_rows, domain_rows, pred_rows = [], [], []
    for spec in model_specs():
        df = allf if spec["table"] == "ablation" else raw
        missing = [c for c in spec["columns"] if c not in df.columns]
        assert not missing, (spec["model_group"], missing[:5])
        X = df[spec["columns"]].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        for kind, algo in [("catboost", "catboost"), ("random_forest", "random_forest")]:
            path = ROOT / spec[f"{kind}_file"]
            assert path.exists(), path
            pred_fn = load_bundle_predictor(kind, path)
            t1 = time.perf_counter()
            prob = pred_fn(X)
            metrics = binary_metrics(y, prob, THRESHOLD)
            ci = bootstrap_metric_ci(
                y, prob, ids, threshold=THRESHOLD,
                metrics=["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "BalancedAccuracy", "Brier"],
                n_boot=N_BOOT, seed=SEED, sample_level=True,
            )
            mid = f"{spec['model_group']}_{algo}"
            row = {
                "model_id": mid,
                "family": spec["family"],
                "feature_set": spec["feature_set"],
                "feature_name": spec["feature_name"],
                "model_kind": algo,
                "n_features": spec["n_features"],
                "model_path": spec[f"{kind}_file"],
                "threshold": THRESHOLD,
                **metrics,
            }
            for metric_name, d in ci.items():
                row[f"{metric_name}_ci_low"] = d["ci_low"]
                row[f"{metric_name}_ci_high"] = d["ci_high"]
            row["elapsed_sec"] = round(time.perf_counter() - t1, 2)
            metric_rows.append(row)

            pr = svc[["sample_id", "scenario_id", "scenario_type", "expected_memory_domain", "label"]].copy()
            pr["model_id"] = mid
            pr["family"] = spec["family"]
            pr["feature_set"] = spec["feature_set"]
            pr["feature_name"] = spec["feature_name"]
            pr["model_kind"] = algo
            pr["prob"] = prob
            pr["pred"] = (prob >= THRESHOLD).astype(int)
            pr["correct"] = (pr["pred"] == pr["label"]).astype(int)
            pred_rows.extend(pr.to_dict("records"))

            for domain in DOMAINS:
                mask = svc["expected_memory_domain"].astype(str).to_numpy() == domain
                dm = binary_metrics(y[mask], prob[mask], THRESHOLD)
                dci = bootstrap_metric_ci(
                    y[mask], prob[mask], svc.loc[mask, "sample_id"].astype(str).to_numpy(),
                    threshold=THRESHOLD,
                    metrics=["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "BalancedAccuracy", "Brier"],
                    n_boot=N_BOOT, seed=SEED, sample_level=True,
                )
                dr = {
                    "model_id": mid,
                    "model_kind": algo,
                    "feature_set": spec["feature_set"],
                    "feature_name": spec["feature_name"],
                    "domain": domain,
                    "n": int(mask.sum()),
                    **dm,
                }
                for metric_name, d in dci.items():
                    dr[f"{metric_name}_ci_low"] = d["ci_low"]
                    dr[f"{metric_name}_ci_high"] = d["ci_high"]
                domain_rows.append(dr)
        print(f"done {spec['model_group']} ({spec['feature_name']}) elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    metrics_df = pd.DataFrame(metric_rows)
    domain_df = pd.DataFrame(domain_rows)
    preds_df = pd.DataFrame(pred_rows)
    metrics_df.to_csv(TABLES / "metrics_all_models.csv", index=False)
    domain_df.to_csv(TABLES / "metrics_by_domain.csv", index=False)
    preds_df.to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    # Univariate association checks (for interpretation of load/allocation shortcuts)
    uni = {}
    candidates = [
        "f6_alloc_rate_over_xmx_per_s",
        "alloc_rate_late_med",
        "alloc_rate_mean",
        "load_rps_late_med",
        "load_rps_mean",
        "ygc_h_window_end_frac",
        "f1_oldgen_occupancy_last",
        "f3_positive_oldgen_delta_over_window_share_xmx",
        "f5_object_age_p95_log1p",
    ]
    # locate matching columns in ablation/legacy feature tables
    for c in candidates:
        for label, df in [("ablation", allf), ("legacy_raw", raw)]:
            if c in df.columns:
                vals = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
                if np.isfinite(vals).sum() >= 10 and len(np.unique(vals[np.isfinite(vals)])) > 1:
                    med = np.nanmedian(vals)
                    x = np.where(np.isfinite(vals), vals, med)
                    uni[f"{label}:{c}"] = {
                        "overall_auc_leak_vs_benign": float(roc_auc_score(y, x)),
                        "domains": {
                            d: float(roc_auc_score(y[svc.expected_memory_domain.astype(str).to_numpy() == d],
                                                   x[svc.expected_memory_domain.astype(str).to_numpy() == d]))
                            for d in DOMAINS
                        },
                        "median_benign": float(np.nanmedian(vals[y == 0])),
                        "median_leak": float(np.nanmedian(vals[y == 1])),
                    }
                break

    summary = {
        "corpus": "absth_controlling_stake_20261221",
        "n_scenarios": int(len(svc)),
        "n_leak": int(y.sum()),
        "n_benign": int((y == 0).sum()),
        "models_evaluated": int(len(metrics_df)),
        "threshold": THRESHOLD,
        "n_boot": N_BOOT,
        "ci_seed": SEED,
        "table_used": {"ABC": "dataset_all_features.csv (G1 masked B0_new_nan + YG_M1 + F_i)", "baseline_all_features": "dataset_legacy_raw_features.csv (raw legacy)"},
        "elapsed_sec": round(time.perf_counter() - t0, 1),
        "univariate_checks": uni,
        "note": "External stress-control evaluation only; no model training/tuning on this corpus.",
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    cols = ["model_id", "feature_name", "model_kind", "n_features", "TP", "FP", "TN", "FN", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
    print(metrics_df[cols].to_string(index=False))
    print("\nUNIVARIATE CHECKS")
    print(json.dumps(uni, ensure_ascii=False, indent=2))
    print("saved", TABLES)


if __name__ == "__main__":
    main()
