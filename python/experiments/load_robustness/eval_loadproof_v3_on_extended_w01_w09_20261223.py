# -*- coding: utf-8 -*-
"""Evaluate frozen LOADPROOF V3 (CatBoost, RandomForest) on extended w01-w09
as independent external test scenarios.

- Reads ONLY completed extended waves col_absth_ext_20261223_w01..w09 (117 scenarios).
- Uses the same 336 selected features and the frozen models from CANDIDATE_FINAL_MODEL_1.
- Fixed threshold 0.5, no training, no calibration, no test-driven changes.
- Writes tables/features/predictions/report under ml-research/data and ml-research/reports.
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

WAVES = [f"col_absth_ext_20261223_w{i:02d}" for i in range(1, 10)]
BATCH_ROOT = PROOF / "runs" / "v10_batches"
MANIFEST = PROOF / "a_bullet_load_matched_extended_20261223" / "manifest.json"
WAVES_JSON = PROOF / "runs" / "collection_absth_ext_20261223" / "waves.json"
OUT = ROOT / "data" / "loadproof_v3_extended_w01_w09_20261223"
TABLES = ROOT / "reports" / "tables" / "loadproof_v3_on_extended_w01_w09_20261223"
REPORT = ROOT / "reports" / "20261223-LOADPROOF-V3-EXTENDED-W01-W09-EVAL.md"
OUT.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)
THRESHOLD = 0.5
SEED = 42
N_BOOT = 2000


def fmt(v, nd=3):
    try:
        x = float(v)
        return f"{x:.{nd}f}" if math.isfinite(x) else ""
    except Exception:
        return ""


def add_slice_row(rows, model_id, slice_type, slice_name, y, p, with_ci=False):
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    bm = binary_metrics(y, p, THRESHOLD)
    pred = (p >= THRESHOLD).astype(int)
    row = {
        "model_id": model_id,
        "slice_type": slice_type,
        "slice": slice_name,
        "n": int(len(y)),
        "n_leak": int(y.sum()),
        "n_nonleak": int((y == 0).sum()),
        "pred_positive": int(pred.sum()),
        "pred_positive_rate": float(pred.mean()) if len(pred) else float("nan"),
        "mean_prob": float(np.mean(p)) if len(p) else float("nan"),
        "median_prob": float(np.median(p)) if len(p) else float("nan"),
        "min_prob": float(np.min(p)) if len(p) else float("nan"),
        "max_prob": float(np.max(p)) if len(p) else float("nan"),
        "threshold": THRESHOLD,
        **bm,
    }
    if with_ci:
        ci = fast_bootstrap_ci(y, p, n_boot=N_BOOT, seed=2026)
        for k in CI_METRICS:
            lo, hi = ci[k]
            row[f"{k}_ci_low"] = lo
            row[f"{k}_ci_high"] = hi
    rows.append(row)
    return row


def main():
    t0 = time.perf_counter()
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    specs = {str(s["scenario_id"]): s for s in manifest["scenarios"]}
    waves_doc = json.loads(WAVES_JSON.read_text(encoding="utf-8"))
    wave_specs = {w["name"]: list(w["scenario_ids"]) for w in waves_doc["waves"] if w["name"] in WAVES}
    expected_ids = []
    for w in WAVES:
        expected_ids.extend(wave_specs[w])
    assert len(expected_ids) == 117 and len(set(expected_ids)) == 117, (len(expected_ids), len(set(expected_ids)))

    records = []
    missing = []
    invalid = []
    for wave in WAVES:
        wdir = BATCH_ROOT / wave
        assert wdir.is_dir(), wdir
        expected_set = set(wave_specs[wave])
        seen = set()
        for run_dir in sorted([p for p in wdir.iterdir() if p.is_dir()]):
            bp, rp, ip = run_dir / "bundle.json", run_dir / "result.json", run_dir / "info.json"
            if not (bp.exists() and rp.exists() and ip.exists()):
                continue
            info = json.loads(ip.read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or "")
            if sid not in expected_set:
                raise RuntimeError(f"unexpected scenario in {wave}: {sid} ({run_dir.name})")
            if sid in seen:
                raise RuntimeError(f"duplicate {sid} in {wave}")
            seen.add(sid)
            ok, reasons, vm = plm.validate_one(run_dir)
            if not ok:
                invalid.append({"scenario_id": sid, "wave": wave, "reasons": reasons})
            bundle = json.loads(bp.read_text(encoding="utf-8"))
            result = json.loads(rp.read_text(encoding="utf-8"))
            spec = specs[sid]
            feats = plm.compute_features_for_spec(spec, run_dir)
            records.append({
                "sample_id": sid, "scenario_id": sid, "run_dir": str(run_dir),
                "wave": wave, "wave_num": int(wave[-2:]),
                "class": spec.get("class"), "fqcn": spec.get("fqcn"),
                "group": spec.get("group"),
                "label": int(spec["label"]), "label_name": spec.get("label_name"),
                "scenario_type": spec.get("scenario_type"),
                "domain": spec.get("domain"),
                "expected_memory_domain": spec.get("expected_memory_domain"),
                "load_band": spec.get("load_band"),
                "variant": spec.get("variant"),
                "scenario_class": spec.get("scenario_class"),
                "profile": spec.get("profile"),
                "peak_heap_mib": vm.get("peak_heap_mib"),
                "duration_sec": vm.get("durationSec"),
                "request_errors": vm.get("request_errors"),
                "oom": vm.get("oom"),
                "safety_stop": vm.get("safety_stop"),
                "globalStatus": (result.get("dataQuality") or {}).get("globalStatus"),
                "g1_status": ((result.get("channels") or {}).get("G1") or {}).get("status"),
                "g1_series": ((result.get("channels") or {}).get("G1") or {}).get("seriesType"),
                "collectionErrors": bundle.get("collectionErrors") or [],
                "features": feats,
            })
        miss = sorted(expected_set - seen)
        missing.extend(miss)
    print(f"discovered {len(records)} runs; missing={len(missing)} invalid={len(invalid)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    assert len(records) == 117, len(records)
    assert not missing, missing[:10]
    assert not invalid, invalid[:10]

    # Selected features and frozen models.
    sel_doc = json.loads((PACKAGE / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    assert len(selected) == 336
    meta = json.loads((PACKAGE / "models" / "loadproof_v3_20261223" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid, md in meta.items():
        assert md["feature_columns"] == selected, mid
    models = {}
    for mid, md in meta.items():
        mp = PACKAGE / md["model_path"]
        if md["model_kind"] == "catboost":
            m = CatBoostClassifier()
            m.load_model(str(mp))
        else:
            m = joblib.load(mp)
        models[mid] = m
        print("loaded", mid, "from", mp, flush=True)

    svc_cols = [k for k in records[0].keys() if k != "features"]
    svc = pd.DataFrame([{k: r[k] for k in svc_cols} for r in records])
    svc["sample_id"] = svc["sample_id"].astype(str)
    assert svc["sample_id"].is_unique
    X = pd.DataFrame([{c: r["features"].get(c, np.nan) for c in selected} | {"sample_id": r["sample_id"]} for r in records])
    for c in selected:
        X[c] = pd.to_numeric(X[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    X = X.set_index("sample_id").loc[svc["sample_id"]].reset_index()
    assert list(X.columns) == ["sample_id"] + selected
    print("feature NaN fraction overall:", float(X[selected].isna().to_numpy().mean()), "rows with NaN:", int(X[selected].isna().any(axis=1).sum()), flush=True)
    print("NaN by selected col (non-zero):", X[selected].isna().sum()[lambda s: s > 0].to_dict(), flush=True)

    X.to_csv(OUT / "features_extended_w01_w09.csv.gz", index=False, compression="gzip")
    svc.to_csv(OUT / "service_fields_extended_w01_w09.csv", index=False)

    y_all = svc["label"].astype(int).to_numpy()
    pred_rows = []
    overall_rows, group_rows = [], []
    for mid, md in meta.items():
        model = models[mid]
        Xsel = X[selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        prob = np.asarray(model.predict_proba(Xsel)[:, 1], dtype=float)
        assert len(prob) == len(y_all) and np.all(np.isfinite(prob))
        add_slice_row(overall_rows, mid, "overall", "all_w01_w09", y_all, prob, with_ci=True)
        for stype, col in [("group", "group"), ("domain", "domain"), ("scenario_type", "scenario_type"),
                           ("load_band", "load_band"), ("wave", "wave"), ("scenario_class", "scenario_class")]:
            for val in sorted(svc[col].astype(str).unique()):
                mask = (svc[col].astype(str).to_numpy() == val)
                add_slice_row(group_rows, mid, stype, val, y_all[mask], prob[mask], with_ci=False)
        # status subsets (INSUFFICIENT_DATA G1)
        for st in sorted(svc["globalStatus"].astype(str).unique()):
            mask = (svc["globalStatus"].astype(str).to_numpy() == st)
            add_slice_row(group_rows, mid, "globalStatus", st, y_all[mask], prob[mask], with_ci=False)
        for i in range(len(svc)):
            pred_rows.append({
                "model_id": mid, "model_kind": md["model_kind"],
                "sample_id": svc.loc[i, "sample_id"], "wave": svc.loc[i, "wave"],
                "group": svc.loc[i, "group"], "label": int(y_all[i]),
                "label_name": svc.loc[i, "label_name"], "scenario_type": svc.loc[i, "scenario_type"],
                "domain": svc.loc[i, "domain"], "load_band": svc.loc[i, "load_band"],
                "variant": svc.loc[i, "variant"], "scenario_class": svc.loc[i, "scenario_class"],
                "prob": float(prob[i]), "pred": int(prob[i] >= THRESHOLD),
                "correct": int((prob[i] >= THRESHOLD) == int(y_all[i])),
                "globalStatus": svc.loc[i, "globalStatus"], "g1_status": svc.loc[i, "g1_status"],
            })

    overall = pd.DataFrame(overall_rows)
    groups = pd.DataFrame(group_rows)
    preds = pd.DataFrame(pred_rows)
    overall.to_csv(TABLES / "metrics_overall.csv", index=False)
    groups.to_csv(TABLES / "metrics_by_slice.csv", index=False)
    preds.to_csv(TABLES / "predictions_extended_w01_w09.csv", index=False)

    # sanity: all selected feature columns missing 0
    missing_sel = [c for c in selected if c not in records[0]["features"]]
    assert not missing_sel, missing_sel[:5]

    summary = {
        "experiment": "loadproof_v3_extended_w01_w09_20261223",
        "n_eval": 117, "waves": WAVES,
        "n_leak": int(y_all.sum()), "n_nonleak": int((y_all == 0).sum()),
        "label_name_counts": svc["label_name"].value_counts().to_dict(),
        "scenario_type_counts": svc["scenario_type"].value_counts().to_dict(),
        "group_counts": svc["group"].value_counts().to_dict(),
        "domain_counts": svc["domain"].value_counts().to_dict(),
        "load_band_counts": svc["load_band"].value_counts().to_dict(),
        "globalStatus_counts": svc["globalStatus"].astype(str).value_counts().to_dict(),
        "g1_status_counts": svc["g1_status"].astype(str).value_counts().to_dict(),
        "train_overlap": sorted(set(svc["sample_id"]) & set(
            rid for md in meta.values() for rid in md.get("train_row_ids", [])
        )),
        "threshold": THRESHOLD,
        "models": list(meta.keys()),
        "selected_features": len(selected),
        "feature_nan_fraction_overall": float(X[selected].isna().to_numpy().mean()),
        "rows_with_any_nan_selected": int(X[selected].isna().any(axis=1).sum()),
        "nan_features": X[selected].isna().sum()[lambda s: s > 0].to_dict(),
        "collection_validation": {"n_expected": 117, "n_discovered": len(records), "missing": missing, "invalid": invalid},
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("summary saved", TABLES / "summary.json", flush=True)
    print(overall[["model_id", "n", "n_leak", "F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False), flush=True)
    print("\nBY GROUP:")
    print(groups[groups.slice_type == "group"][["model_id", "slice", "n", "n_leak", "pred_positive", "pred_positive_rate", "mean_prob", "F1", "ROC_AUC", "TPR", "FPR", "Precision", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False), flush=True)
    print("\nBY SCENARIO TYPE:")
    print(groups[groups.slice_type == "scenario_type"][["model_id", "slice", "n", "n_leak", "pred_positive", "pred_positive_rate", "mean_prob", "F1", "ROC_AUC", "TPR", "FPR", "Precision", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False), flush=True)
    print("DONE", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
