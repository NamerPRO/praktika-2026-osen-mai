"""Extract features for the 50 controlling-stake controls and evaluate current models.

Data source (read-only):
  доказательство/runs/v10_batches/col_controlling_stake_20261221
Outputs:
  ml-research/data/controlling_stake_20261221/
  ml-research/reports/tables/controlling_stake_20261221_eval/

Frozen model threshold = 0.5. No training / threshold tuning / model selection on
the controlling-stake outcomes.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXP_DIR))

from evaluation.metrics import binary_metrics, bootstrap_metric_ci  # noqa: E402
from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from new_collection_20261220_features import (  # noqa: E402
    _bundle_features,
    _m1d_features,
    _meta_native_result_features,
    _nan,
)
from younggc_g1_f_ablation_features import (  # noqa: E402
    F1_COLS,
    F3_ALT_PER_YGC,
    F3_ALT_RATE,
    F3_MAIN,
    F4_COL,
    F5_ALT_UPTIME,
    F5_COLS,
    F6_COL,
    G1_SCORE_COLS,
    YG_COLS,
    f1_features,
    f3_features,
    f4_features,
    f5_features,
    f6_features,
    g1_missing_policy,
    yg_m1_features,
)

PROOF = ROOT.parent.parent / "proof"
BATCH_DIR = PROOF / "runs" / "v10_batches" / "col_controlling_stake_20261221"
DATA_OUT = ROOT / "data" / "controlling_stake_20261221"
TABLES_OUT = ROOT / "reports" / "tables" / "controlling_stake_20261221_eval"
MODELS = ROOT / "models"
THRESHOLD = 0.5
N_BOOT = 2000
SEED = 2026


def finite_or_nan(v):
    x = _nan(v)
    return float(x) if math.isfinite(x) else float("nan")


def build_feature_tables():
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    meta_rows = []
    legacy_rows = []
    ablation_rows = []
    feature_names_order = None

    run_dirs = sorted(p for p in BATCH_DIR.iterdir() if p.is_dir())
    assert len(run_dirs) == 50, len(run_dirs)

    for run_dir in run_dirs:
        bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
        sc = info.get("scenario") or {}
        sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or run_dir.name)
        stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or "")
        label = 1 if stype == "leak" else 0
        meta_rows.append(
            {
                "sample_id": sid,
                "folder": run_dir.name,
                "wave": BATCH_DIR.name,
                "scenario_id": sid,
                "scenario_type": stype,
                "scenario_class": str(sc.get("scenario_class") or bundle.get("scenarioClass") or ""),
                "combination": str(sc.get("combination") or ""),
                "leak_types": ";".join(sc.get("leak_types") or []),
                "expected_memory_domain": ";".join(sc.get("expected_memory_domain") or []),
                "expected_growth_pattern": str(sc.get("expected_growth_pattern") or ""),
                "label": label,
                "label_name": "leak" if label else "benign",
                "source_group": "controlling_stake",
                "analysis_source": "controlling_stake_20261221",
                "family_id": str(sc.get("scenario_class") or bundle.get("scenarioClass") or "unknown"),
                "mechanism_id": str(sc.get("combination") or sc.get("scenario_class") or "unknown"),
            }
        )

        # --- legacy all-feature table (same extraction code as new_collection_20261220) ---
        feats = {}
        m1d, nsegs = _m1d_features(bundle)
        feats.update(m1d)
        feats["m1d_segments_n"] = float(nsegs)
        an = extract_analytic_features(result)
        for c in ANALYTIC_FEATURE_COLUMNS:
            feats[c] = _nan(an.get(c))
        feats.update(_meta_native_result_features(result))
        feats.update(_bundle_features(bundle, result))
        if feature_names_order is None:
            feature_names_order = list(feats.keys())
        elif list(feats.keys()) != feature_names_order:
            raise RuntimeError(f"feature order mismatch at {sid}")
        legacy_rows.append({k: finite_or_nan(v) for k, v in feats.items()})

        # --- ablation feature table (masked G1 + YG_M1 + F_i) ---
        g1_cols = [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")]
        g1_row = {c: feats[c] for c in g1_cols}
        g1_over, avail = g1_missing_policy(g1_row, result)
        for c, v in g1_over.items():
            if c in g1_row:
                g1_row[c] = v
        ab = dict(g1_row)
        ab["g1_score_available"] = float(avail)
        yg, _ = yg_m1_features(bundle)
        ab.update(yg)
        ab.update(f1_features(bundle))
        ab.update(f3_features(bundle))
        ab.update(f5_features(bundle))
        ab.update(f6_features(bundle))
        ab.update(f4_features(bundle))
        ablation_rows.append({k: finite_or_nan(v) for k, v in ab.items()})

        if len(meta_rows) % 10 == 0:
            print(f"features {len(meta_rows)}/50 elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    meta = pd.DataFrame(meta_rows)
    legacy = pd.DataFrame(legacy_rows)
    ablation = pd.DataFrame(ablation_rows)

    ref_fc = json.loads((ROOT / "data" / "new_collection_20261220" / "feature_columns.json").read_text(encoding="utf-8"))
    assert list(legacy.columns) == list(ref_fc["all_features"]), (
        "legacy feature columns/order differ from training schema",
        set(legacy.columns) ^ set(ref_fc["all_features"]),
    )
    assert len(meta) == 50 and meta["sample_id"].is_unique
    assert meta["label"].value_counts().to_dict() == {0: 25, 1: 25}
    assert not (set(legacy.columns) & set(meta.columns))
    assert not (set(ablation.columns) & set(meta.columns))

    meta.to_csv(DATA_OUT / "dataset_50_service_fields.csv", index=False)
    legacy.to_csv(DATA_OUT / "dataset_50_all_features_raw.csv", index=False)
    ablation.to_csv(DATA_OUT / "dataset_50_ablation_features.csv", index=False)

    blocks = {
        "legacy_all": list(legacy.columns),
        "ablation_g1": [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")],
        "YG_M1": YG_COLS,
        "F1": F1_COLS,
        "F3": [F3_MAIN, F3_ALT_PER_YGC, F3_ALT_RATE],
        "F5": [*F5_COLS, F5_ALT_UPTIME],
        "F6": [F6_COL],
        "F4": [F4_COL, "f4_fullgc_events_n", "f4_fullgc_available"],
        "g1_service": ["g1_score_available"],
    }
    (DATA_OUT / "feature_columns.json").write_text(
        json.dumps(
            {
                "source_batch": str(BATCH_DIR),
                "n_rows": int(len(meta)),
                "legacy_all_features": list(legacy.columns),
                "ablation_features": list(ablation.columns),
                "blocks": blocks,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # diagnostics / sanity
    checks = {
        "n_rows": int(len(meta)),
        "n_leak": int(meta["label"].sum()),
        "n_benign": int((meta["label"] == 0).sum()),
        "n_legacy_features": int(legacy.shape[1]),
        "n_ablation_features": int(ablation.shape[1]),
        "legacy_nan_fraction": float(legacy.isna().to_numpy().mean()),
        "ablation_nan_fraction": float(ablation.isna().to_numpy().mean()),
        "g1_score_available": int((ablation["g1_score_available"] == 1).sum()),
        "g1_hMaxR_nan": int(ablation["g1_hMaxR"].isna().sum()),
        "g1_f1_nan": int(ablation["g1_f1"].isna().sum()),
        "ygc_nan_fraction": float(ablation[YG_COLS].isna().to_numpy().mean()),
        "f1_nan_fraction": float(ablation[F1_COLS].isna().to_numpy().mean()),
        "f3_main_nan": int(ablation[F3_MAIN].isna().sum()),
        "f3_pairs_valid_sum": float(ablation["f3_pairs_valid"].sum()),
        "f5_sufficient": int((ablation["f5_old_samples_sufficient"] == 1).sum()),
        "f4_available": int((ablation["f4_fullgc_available"] == 1).sum()),
        "f6_available": int((ablation["f6_alloc_rate_available"] == 1).sum()),
        "g1_status_distribution": meta["label"].astype(str).value_counts().to_dict(),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (DATA_OUT / "build_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2), flush=True)
    return meta, legacy, ablation


def predict_model(model_path: Path, model_kind: str, X: pd.DataFrame) -> np.ndarray:
    X = X.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    if model_kind == "catboost":
        m = CatBoostClassifier()
        m.load_model(str(model_path))
        return np.asarray(m.predict_proba(X)[:, 1], dtype=float)
    m = joblib.load(model_path)
    return np.asarray(m.predict_proba(X)[:, 1], dtype=float)


def evaluate_all(meta: pd.DataFrame, legacy: pd.DataFrame, ablation: pd.DataFrame):
    TABLES_OUT.mkdir(parents=True, exist_ok=True)
    y = meta["label"].to_numpy(int)
    sample_ids = meta["sample_id"].to_numpy(str)

    model_specs = []

    abc_meta = json.loads((MODELS / "younggc_abc_models_20261221" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid, spec in abc_meta["models"].items():
        model_specs.append(
            {
                "model_id": f"ABC_{mid}_{{algo}}",
                "family": "younggc_abc_20261221",
                "feature_set": mid,
                "feature_name": spec["feature_name"],
                "n_features": int(spec["n_features"]),
                "columns": spec["feature_columns"],
                "table": "ablation",
                "catboost_file": spec["catboost_file"],
                "random_forest_file": spec["random_forest_file"],
            }
        )

    for rel_dir, tag, display in [
        ("models/new_collection_20261220", "ALL8", "All-feature 853 (incl. M1 slopes)"),
        ("models/new_collection_20261220_no_m1b", "ALLNOB", "All-feature 845 (no M1 slopes)"),
    ]:
        mm = json.loads((ROOT / rel_dir / "model_metadata.json").read_text(encoding="utf-8"))
        model_specs.append(
            {
                "model_id": f"BASE_{tag}_{{algo}}",
                "family": "baseline_all_features",
                "feature_set": tag,
                "feature_name": display,
                "n_features": int(mm["n_features"]),
                "columns": mm["feature_columns"],
                "table": "legacy",
                "catboost_file": mm["catboost"]["file"],
                "random_forest_file": mm["random_forest"]["file"],
            }
        )

    metric_rows = []
    pred_rows = []
    scenario_cols = None
    for spec in model_specs:
        df_tbl = ablation if spec["table"] == "ablation" else legacy
        X = df_tbl[spec["columns"]].copy()
        for algo, kind in [("catboost", "catboost"), ("random_forest", "random_forest")]:
            mid = spec["model_id"].format(algo=algo)
            rel_path = spec[f"{kind}_file"]
            path = ROOT / rel_path
            assert path.exists(), path
            t0 = time.perf_counter()
            prob = predict_model(path, kind, X)
            metrics = binary_metrics(y, prob, THRESHOLD)
            ci = bootstrap_metric_ci(
                y,
                prob,
                sample_ids,
                threshold=THRESHOLD,
                metrics=["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "BalancedAccuracy", "Brier"],
                n_boot=N_BOOT,
                seed=SEED,
                sample_level=True,
            )
            row = {
                "model_id": mid,
                "family": spec["family"],
                "feature_set": spec["feature_set"],
                "feature_name": spec["feature_name"],
                "model_kind": algo,
                "n_features": spec["n_features"],
                "model_path": rel_path,
                "threshold": THRESHOLD,
                **metrics,
            }
            for metric_name, d in ci.items():
                row[f"{metric_name}_ci_low"] = d["ci_low"]
                row[f"{metric_name}_ci_high"] = d["ci_high"]
            row["elapsed_sec"] = round(time.perf_counter() - t0, 2)
            metric_rows.append(row)

            # per-scenario predictions
            sc_df = meta[
                [
                    "sample_id",
                    "scenario_id",
                    "scenario_type",
                    "scenario_class",
                    "combination",
                    "label",
                    "expected_memory_domain",
                ]
            ].copy()
            sc_df["model_id"] = mid
            sc_df["family"] = spec["family"]
            sc_df["feature_set"] = spec["feature_set"]
            sc_df["feature_name"] = spec["feature_name"]
            sc_df["model_kind"] = algo
            sc_df["prob"] = prob
            sc_df["pred"] = (prob >= THRESHOLD).astype(int)
            sc_df["correct"] = (sc_df["pred"] == sc_df["label"]).astype(int)
            if scenario_cols is None:
                scenario_cols = sc_df.columns.tolist()
            pred_rows.extend(sc_df.to_dict("records"))

    metrics_df = pd.DataFrame(metric_rows)
    preds_df = pd.DataFrame(pred_rows)
    metrics_df.to_csv(TABLES_OUT / "metrics_all_models.csv", index=False)
    preds_df.to_csv(TABLES_OUT / "predictions_per_scenario.csv", index=False)

    # rank summary
    summary = {
        "batch": BATCH_DIR.name,
        "n_scenarios": int(len(meta)),
        "n_leak": int((meta.label == 1).sum()),
        "n_benign": int((meta.label == 0).sum()),
        "threshold": THRESHOLD,
        "n_boot": N_BOOT,
        "ci_seed": SEED,
        "models_evaluated": int(len(metrics_df)),
        "note": "controlling_stake used only for this post-hoc evaluation; no model training/tuning/threshold selection performed.",
    }
    (TABLES_OUT / "evaluation_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return metrics_df, preds_df


def main():
    meta, legacy, ablation = build_feature_tables()
    metrics_df, preds_df = evaluate_all(meta, legacy, ablation)
    show = [
        "model_id",
        "feature_name",
        "model_kind",
        "n_features",
        "TP",
        "FP",
        "TN",
        "FN",
        "F1",
        "PR_AUC",
        "ROC_AUC",
        "TPR",
        "FPR",
        "Precision",
        "Recall",
        "Brier",
    ]
    print(metrics_df[show].to_string(index=False))
    print("saved", TABLES_OUT)


if __name__ == "__main__":
    main()
