# -*- coding: utf-8 -*-
"""Evaluate frozen LOADPROOF V3 on the 50-scenario controlling-stake corpus.

Two available collections of the same Java package apps.controlling_stake:
  1. col_controlling_stake_20261221 (schemaVersion=2, same collector family as training) - primary.
  2. controlling-stake (legacy 2026-12-16 bundle format, schemaVersion missing, many old fields absent) - historical sensitivity.

Fixed models and 336 features from CANDIDATE_FINAL_MODEL_1; threshold 0.5; no training/calibration.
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
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "доказательство"
PACKAGE = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from evaluation.metrics import binary_metrics  # noqa: E402
from load_correction_experiment_20261222 import fast_bootstrap_ci, CI_METRICS  # noqa: E402
import process_loadmatched_20261222 as plm  # noqa: E402

MANIFEST = PROOF / "controlling-stake" / "manifest.json"
OUT_BASE = ROOT / "data" / "loadproof_v3_controlling_stake_20261223"
TABLES_BASE = ROOT / "reports" / "tables" / "loadproof_v3_on_controlling_stake_20261223"
REPORT = ROOT / "reports" / "20261223-LOADPROOF-V3-CONTROLLING-STAKE-EVAL.md"
THRESHOLD = 0.5
N_BOOT = 2000
BATCHES = {
    "new_schema2_20261221": "col_controlling_stake_20261221",
    "legacy_20261216": "controlling-stake",
}


def fmt(v, nd=3):
    try:
        x = float(v)
        return f"{x:.{nd}f}" if math.isfinite(x) else ""
    except Exception:
        return ""


def eval_row(model_id, batch_key, slice_type, slice_name, y, p, with_ci=False):
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    bm = binary_metrics(y, p, THRESHOLD)
    pred = (p >= THRESHOLD).astype(int)
    row = {
        "model_id": model_id, "batch": batch_key, "slice_type": slice_type, "slice": slice_name,
        "n": int(len(y)), "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "pred_positive": int(pred.sum()), "pred_positive_rate": float(pred.mean()) if len(pred) else float("nan"),
        "mean_prob": float(np.mean(p)) if len(p) else float("nan"),
        "median_prob": float(np.median(p)) if len(p) else float("nan"),
        "threshold": THRESHOLD, **bm,
    }
    if with_ci:
        ci = fast_bootstrap_ci(y, p, n_boot=N_BOOT, seed=2026)
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    return row


def main():
    t0 = time.perf_counter()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    specs = {str(x["scenario_id"]): x for x in manifest}
    assert len(specs) == 50 and sum(1 for x in specs.values() if x["type"] == "leak") == 25
    sel_doc = json.loads((PACKAGE / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    meta = json.loads((PACKAGE / "models" / "loadproof_v3_20261223" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid, md in meta.items():
        assert md["feature_columns"] == selected
    models = {}
    for mid, md in meta.items():
        mp = PACKAGE / md["model_path"]
        if md["model_kind"] == "catboost":
            m = CatBoostClassifier(); m.load_model(str(mp))
        else:
            m = joblib.load(mp)
        models[mid] = m
        print("loaded", mid, flush=True)

    all_overall, all_groups, all_preds = [], [], []
    batch_summaries = {}
    for bkey, bname in BATCHES.items():
        wdir = PROOF / "runs" / "v10_batches" / bname
        assert wdir.is_dir(), wdir
        out = OUT_BASE / bkey; out.mkdir(parents=True, exist_ok=True)
        tables = TABLES_BASE / bkey; tables.mkdir(parents=True, exist_ok=True)
        records = []
        seen = set()
        for run_dir in sorted([p for p in wdir.iterdir() if p.is_dir()]):
            bp, rp, ip = run_dir / "bundle.json", run_dir / "result.json", run_dir / "info.json"
            if not (bp.exists() and rp.exists() and ip.exists()):
                continue
            info = json.loads(ip.read_text(encoding="utf-8")); sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or "")
            assert sid in specs and sid not in seen, (sid, seen)
            seen.add(sid)
            spec = specs[sid]
            bundle = json.loads(bp.read_text(encoding="utf-8"))
            result = json.loads(rp.read_text(encoding="utf-8"))
            feats = plm.compute_features_for_spec(spec, run_dir)
            ok, reasons, vm = plm.validate_one(run_dir)
            records.append({
                "sample_id": sid, "scenario_id": sid, "run_dir": str(run_dir),
                "batch": bname, "wave": None,
                "scenario_type": spec["type"],
                "label": 1 if spec["type"] == "leak" else 0,
                "label_name": spec["type"],
                "group": spec["scenario_class"],
                "scenario_class": spec["scenario_class"],
                "variant": spec.get("mechanism"),
                "fitted": bool(spec.get("fitted")),
                "domain": ";".join(bundle.get("expectedMemoryDomain") or []),
                "schemaVersion": bundle.get("schemaVersion"),
                "globalStatus": (result.get("dataQuality") or {}).get("globalStatus"),
                "g1_status": ((result.get("channels") or {}).get("G1") or {}).get("status"),
                "g1_series": ((result.get("channels") or {}).get("G1") or {}).get("seriesType"),
                "bundle_valid": bool(ok), "invalid_reasons": ";".join(reasons),
                "duration_sec": vm.get("durationSec"), "peak_heap_mib": vm.get("peak_heap_mib"),
                "request_errors": vm.get("request_errors"), "oom": vm.get("oom"), "safety_stop": vm.get("safety_stop"),
                "features": feats,
            })
        assert len(records) == 50 and seen == set(specs), (len(records), len(seen))
        svc_cols = [k for k in records[0].keys() if k != "features"]
        svc = pd.DataFrame([{k: r[k] for k in svc_cols} for r in records])
        X = pd.DataFrame([{c: r["features"].get(c, np.nan) for c in selected} | {"sample_id": r["sample_id"]} for r in records])
        for c in selected:
            X[c] = pd.to_numeric(X[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        X = X.set_index("sample_id").loc[svc["sample_id"]].reset_index()
        assert list(X.columns) == ["sample_id"] + selected
        nan_by_col = X[selected].isna().sum()[lambda s: s > 0]
        print(f"[{bkey}] n={len(records)} valid={svc.bundle_valid.sum()}/50 schema={svc.schemaVersion.astype(str).unique().tolist()} g1={svc.g1_status.value_counts().to_dict()} selected_nan_rows={int(X[selected].isna().any(axis=1).sum())} nan_cols={len(nan_by_col)} nan_frac={float(X[selected].isna().to_numpy().mean()):.4f}", flush=True)
        print("  nan columns top:", nan_by_col.sort_values(ascending=False).head(15).to_dict(), flush=True)
        X.to_csv(out / "features_controlling_stake.csv.gz", index=False, compression="gzip")
        svc.to_csv(out / "service_fields_controlling_stake.csv", index=False)

        y_all = svc["label"].astype(int).to_numpy()
        overall_rows, group_rows, pred_rows = [], [], []
        for mid, md in meta.items():
            prob = np.asarray(models[mid].predict_proba(X[selected])[:, 1], dtype=float)
            assert len(prob) == len(y_all) and np.all(np.isfinite(prob))
            overall_rows.append(eval_row(mid, bkey, "overall", "all_50", y_all, prob, with_ci=True))
            for stype, col in [("type", "scenario_type"), ("fitted", "fitted"), ("domain", "domain"), ("g1_status", "g1_status")]:
                vals = svc[col].astype(str).unique()
                for val in sorted(vals):
                    mask = svc[col].astype(str).to_numpy() == val
                    group_rows.append(eval_row(mid, bkey, stype, val, y_all[mask], prob[mask]))
            # by mechanism / scenario_class individually (each n=1) omitted; by leak/benign subsets already type
            for i in range(len(svc)):
                pred_rows.append({
                    "model_id": mid, "model_kind": md["model_kind"], "batch": bkey,
                    "sample_id": svc.loc[i, "sample_id"], "scenario_type": svc.loc[i, "scenario_type"],
                    "label": int(y_all[i]), "scenario_class": svc.loc[i, "scenario_class"],
                    "variant": svc.loc[i, "variant"], "fitted": bool(svc.loc[i, "fitted"]),
                    "prob": float(prob[i]), "pred": int(prob[i] >= THRESHOLD),
                    "correct": int((prob[i] >= THRESHOLD) == int(y_all[i])),
                    "g1_status": svc.loc[i, "g1_status"], "schemaVersion": svc.loc[i, "schemaVersion"],
                })
        overall = pd.DataFrame(overall_rows); groups = pd.DataFrame(group_rows); preds = pd.DataFrame(pred_rows)
        overall.to_csv(tables / "metrics_overall.csv", index=False)
        groups.to_csv(tables / "metrics_by_slice.csv", index=False)
        preds.to_csv(tables / "predictions_controlling_stake.csv", index=False)
        all_overall.append(overall); all_groups.append(groups); all_preds.append(preds)
        batch_summaries[bkey] = {
            "batch": bname, "n": len(records),
            "n_leak": int(y_all.sum()), "n_benign": int((y_all == 0).sum()),
            "schemaVersion_counts": svc["schemaVersion"].astype(str).value_counts().to_dict(),
            "bundle_valid_counts": svc["bundle_valid"].astype(str).value_counts().to_dict(),
            "invalid_reasons": svc.loc[~svc["bundle_valid"], ["sample_id", "invalid_reasons"]].to_dict("records"),
            "globalStatus_counts": svc["globalStatus"].astype(str).value_counts().to_dict(),
            "g1_status_counts": svc["g1_status"].astype(str).value_counts().to_dict(),
            "fitted_counts": svc["fitted"].astype(str).value_counts().to_dict(),
            "feature_nan_fraction_overall": float(X[selected].isna().to_numpy().mean()),
            "rows_with_any_nan_selected": int(X[selected].isna().any(axis=1).sum()),
            "nan_features_n": int(len(nan_by_col)),
            "nan_features_top": nan_by_col.sort_values(ascending=False).head(25).to_dict(),
        }
        print(overall[["model_id", "n", "n_leak", "F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False), flush=True)
        print(" tied-ish / type slices:\n", groups[groups.slice_type == "type"][["model_id", "slice", "n", "pred_positive", "mean_prob", "TPR", "FPR", "Precision", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False), flush=True)

    overall_all = pd.concat(all_overall, ignore_index=True)
    groups_all = pd.concat(all_groups, ignore_index=True)
    preds_all = pd.concat(all_preds, ignore_index=True)
    overall_all.to_csv(TABLES_BASE / "metrics_overall_all_batches.csv", index=False)
    groups_all.to_csv(TABLES_BASE / "metrics_by_slice_all_batches.csv", index=False)
    preds_all.to_csv(TABLES_BASE / "predictions_all_batches.csv", index=False)
    summary = {
        "experiment": "loadproof_v3_on_controlling_stake_20261223",
        "package": "CANDIDATE_FINAL_MODEL_1", "models": list(meta.keys()),
        "selected_features": len(selected), "threshold": THRESHOLD,
        "batches": batch_summaries, "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (TABLES_BASE / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("DONE", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
