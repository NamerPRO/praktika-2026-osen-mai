# -*- coding: utf-8 -*-
"""Validate load-matched 150 corpus and build unified features for it.

Safety gates:
  - requires exactly 150 valid bundles matching manifest scenario_ids;
  - validation checks schemaVersion=2, duration 1500-2500s, no collectionErrors,
    request_errors=0, no OOM/safety_stop, non-empty base telemetry;
  - refuses to build features/training tables if any scenario invalid/missing.

Outputs under ml-research/data/loadmatched150_unified_20261222/:
  collection_validation.json, unified_features_loadmatched150.csv,
  service_fields_loadmatched150.csv, lif_loadmatched150.csv, load_balance_checks.json,
  build_checks.json.
Uses the pre-registered 45 test / 105 train split (seed 20261222).
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
MANIFEST = PROOF / "a_bullet_load_matched_train_20261222" / "manifest.json"
LM_SPLIT = ROOT / "data" / "loadmatched150_split_20261222"
OUT = ROOT / "data" / "loadmatched150_unified_20261222"
OUT.mkdir(parents=True, exist_ok=True)
U = ROOT / "data" / "unified_features_20261222"
EXP = ROOT / "experiments"

sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXP))
import new_collection_20261220_features as nf  # noqa: E402
import younggc_g1_f_ablation_features as yf  # noqa: E402
from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from build_lif_features_20261222 import compute_lif, LIF_ALL, LIF_MAIN, LIF_FLAGS, LIF_DIAG  # noqa: E402
from compute_work_descriptors_20261222 import _bundle_descriptor  # noqa: E402


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def discover_runs():
    runs = {}
    duplicates = {}
    candidates = []
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir():
            continue
        if not (d.name.startswith("col_absth_loadmatched_20261222_w") or
                d.name.startswith("col_absth_loadmatched_20261222_rerun")):
            continue
        if any(k in d.name for k in ("pilot", "smoke", "backup")):
            continue
        for p in sorted(d.iterdir()):
            if p.is_dir() and (p / "bundle.json").exists():
                candidates.append((d.name, p))
    for wave, p in candidates:
        try:
            info = json.loads((p / "info.json").read_text(encoding="utf-8"))
            sid = str((info.get("scenario") or {}).get("scenario_id") or "")
        except Exception:
            sid = ""
        if not sid:
            try:
                b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
                sid = str(b.get("scenarioId") or "")
            except Exception:
                sid = p.name
        item = {"sample_id": sid, "wave": wave, "run_dir": p}
        if sid in runs:
            duplicates.setdefault(sid, [runs[sid]]).append(item)
        else:
            runs[sid] = item
    return runs, duplicates


def validate_one(run_dir):
    reasons = []
    metrics = {}
    bun_p, res_p, info_p = run_dir / "bundle.json", run_dir / "result.json", run_dir / "info.json"
    if not (bun_p.exists() and res_p.exists() and info_p.exists()):
        return False, ["missing_bundle_result_info"], metrics
    try:
        bundle = json.loads(bun_p.read_text(encoding="utf-8"))
        result = json.loads(res_p.read_text(encoding="utf-8"))
        info = json.loads(info_p.read_text(encoding="utf-8"))
    except Exception as e:
        return False, [f"parse_error:{type(e).__name__}"], metrics
    schema = bundle.get("schemaVersion")
    if schema != 2:
        reasons.append(f"schemaVersion={schema}")
    rec = bundle.get("recording") or {}
    dur = _f(rec.get("durationSec"))
    metrics["durationSec"] = dur
    if dur is None or not (1500.0 <= dur <= 2500.0):
        reasons.append(f"duration={dur}")
    coll = list((bundle.get("collectionErrors") or []))
    if coll:
        reasons.append("collectionErrors")
    st = [x for x in (bundle.get("stateStats") or []) if isinstance(x, dict)]
    req_vals = [int(x.get("request_errors") or 0) for x in st if x.get("request_errors") is not None]
    req_errors = max(req_vals) if req_vals else None
    monitor = {}
    mp = run_dir / "monitor.json"
    if mp.exists():
        try:
            monitor = json.loads(mp.read_text(encoding="utf-8"))
        except Exception:
            monitor = {}
    mon_re = monitor.get("max_request_errors")
    if req_errors is None and mon_re is None:
        reasons.append("request_errors_missing")
    else:
        req_errors = max([x for x in [req_errors, mon_re] if x is not None])
        if req_errors != 0:
            reasons.append(f"request_errors={req_errors}")
    metrics["request_errors"] = req_errors
    oom = any((x.get("out_of_memory") or x.get("scenario_state") == "OOM") for x in st)
    safety = bool(monitor.get("safety_stop_observed")) or any(
        (x.get("safety_stop") or x.get("scenario_state") == "STOPPED_SAFETY") for x in st)
    if oom:
        reasons.append("oom")
    if safety:
        reasons.append("safety_stop")
    metrics["oom"] = int(oom)
    metrics["safety_stop"] = int(safety)
    for key in ["heap", "allocRate", "gcCollections"]:
        if not (bundle.get(key) or []):
            reasons.append(f"empty_{key}")
    heap = [h for h in (bundle.get("heap") or []) if isinstance(h, dict)]
    peaks = [_f(h.get("heapUsedMiB")) for h in heap]
    peaks = [p for p in peaks if p is not None]
    metrics["peak_heap_mib"] = max(peaks) if peaks else None
    metrics["n_gc_new"] = int(sum(1 for x in (bundle.get("gcCollections") or [])
                                  if isinstance(x, dict) and "new" in str(x.get("name") or "").lower()))
    metrics["schemaVersion"] = schema
    metrics["scenario_id"] = str(((info.get("scenario") or {}).get("scenario_id")) or bundle.get("scenarioId") or "")
    metrics["domain"] = str(((info.get("scenario") or {}).get("expected_memory_domain") or [""])[0] if isinstance(((info.get("scenario") or {}).get("expected_memory_domain")), list) else ((info.get("scenario") or {}).get("expected_memory_domain") or ""))
    metrics["scenario_type"] = str(((info.get("scenario") or {}).get("scenario_type")) or bundle.get("scenarioType") or "")
    return len(reasons) == 0, reasons, metrics


def validate_all():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]
    expected = [str(x["scenario_id"]) for x in scenarios]
    runs, duplicates = discover_runs()
    rows = []
    missing = []
    for spec in scenarios:
        sid = str(spec["scenario_id"])
        if sid not in runs:
            missing.append(sid)
            rows.append({"sample_id": sid, "class": spec["class"], "valid": 0,
                         "invalid_reasons": "missing_bundle", "wave": None})
            continue
        item = runs[sid]
        ok, reasons, metrics = validate_one(item["run_dir"])
        # if duplicate runs, try any valid one
        if not ok and sid in duplicates:
            for alt in duplicates[sid]:
                ok2, reasons2, metrics2 = validate_one(alt["run_dir"])
                if ok2:
                    ok, reasons, metrics, item = ok2, reasons2, metrics2, alt
                    break
        rows.append({"sample_id": sid, "class": spec["class"], "wave": item["wave"],
                     "run_dir": str(item["run_dir"]), "valid": int(ok),
                     "invalid_reasons": ";".join(reasons), **metrics})
    df = pd.DataFrame(rows)
    res = {
        "n_expected": len(expected),
        "n_found": int(df["valid"].notna().sum() - (df["invalid_reasons"] == "missing_bundle").sum()),
        "n_valid": int((df["valid"] == 1).sum()),
        "n_invalid": int((df["valid"] != 1).sum()),
        "missing_ids": missing,
        "invalid": df[df["valid"] != 1][["sample_id", "invalid_reasons"]].to_dict("records"),
        "schemaVersion_counts": df.get("schemaVersion", pd.Series(dtype=object)).astype(str).value_counts(dropna=False).to_dict(),
        "duration_min": float(pd.to_numeric(df.get("durationSec"), errors="coerce").min()) if "durationSec" in df else None,
        "duration_max": float(pd.to_numeric(df.get("durationSec"), errors="coerce").max()) if "durationSec" in df else None,
        "request_errors_nonzero": int((pd.to_numeric(df.get("request_errors"), errors="coerce").fillna(0) != 0).sum()),
        "oom_count": int(pd.to_numeric(df.get("oom"), errors="coerce").fillna(0).sum()),
        "safety_stop_count": int(pd.to_numeric(df.get("safety_stop"), errors="coerce").fillna(0).sum()),
        "peak_heap_mib_max": float(pd.to_numeric(df.get("peak_heap_mib"), errors="coerce").max()),
        "ngc_new_min": float(pd.to_numeric(df.get("n_gc_new"), errors="coerce").min()),
        "duplicate_ids": list(duplicates.keys()),
        "validity_note": "G1 status INSUFFICIENT/OLD_GEN/DEGENERATE is valid and never invalidates a run.",
    }
    return df, res


def compute_features_for_spec(spec, run_dir):
    bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
    result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
    info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
    sc = info.get("scenario") or {}
    sid = str(sc.get("scenario_id") or spec["scenario_id"])
    assert sid == str(spec["scenario_id"]), (sid, spec["scenario_id"])
    feats = {}
    m1d, nsegs = nf._m1d_features(bundle)
    feats.update(m1d)
    feats["m1d_segments_n"] = float(nsegs)
    an = extract_analytic_features(result)
    for c in ANALYTIC_FEATURE_COLUMNS:
        feats[c] = nf._nan(an.get(c))
    feats.update(nf._meta_native_result_features(result))
    feats.update(nf._bundle_features(bundle, result))
    g1_cols = [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")]
    g1_row = {c: feats.get(c, float("nan")) for c in g1_cols}
    g1_over, g1_avail = yf.g1_missing_policy(g1_row, result)
    for c, v in g1_over.items():
        if c in feats or c == "g1_score_available":
            feats[c] = v
    feats["g1_score_available"] = 1.0 if g1_avail else 0.0
    yg, _ = yf.yg_m1_features(bundle)
    feats.update(yg)
    feats.update(yf.f1_features(bundle))
    feats.update(yf.f3_features(bundle))
    feats["f3_positive_oldgen_delta_proxy_used"] = 1.0 if _f(feats.get(yf.F3_MAIN)) is not None else 0.0
    feats.update(yf.f4_features(bundle))
    feats.update(yf.f5_features(bundle))
    feats.update(yf.f6_features(bundle))
    lif = compute_lif(bundle)
    for c in LIF_ALL:
        feats[c] = lif.get(c, float("nan"))
    return feats


def build_features():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]
    runs, duplicates = discover_runs()
    assert len(runs) >= 150, f"only {len(runs)} runs discovered"
    common = json.loads((U / "common_features.json").read_text(encoding="utf-8"))
    lif_cols_all = list(LIF_MAIN) + list(LIF_FLAGS) + list(LIF_DIAG)
    split = pd.read_csv(LM_SPLIT / "split_manifest_150.csv")
    split_map = split.set_index("scenario_id")["split"].to_dict()
    rows, services, lif_rows, work_rows = [], [], [], []
    t0 = time.perf_counter()
    for i, spec in enumerate(scenarios, 1):
        sid = str(spec["scenario_id"])
        run_dir = runs[sid]["run_dir"]
        feats = compute_features_for_spec(spec, run_dir)
        # select only common + LIF (with exact column order); assert all present
        missing = [c for c in common if c not in feats]
        assert not missing, (sid, missing[:5])
        row = {"sample_id": sid}
        for c in common:
            v = feats[c]
            try:
                x = float(v)
                row[c] = x if math.isfinite(x) else float("nan")
            except (TypeError, ValueError):
                row[c] = float("nan")
        for c in lif_cols_all:
            v = feats.get(c, float("nan"))
            try:
                x = float(v)
                row[c] = x if math.isfinite(x) else float("nan")
            except (TypeError, ValueError):
                row[c] = float("nan")
        rows.append(row)
        lif_rows.append({"sample_id": sid, **{c: row[c] for c in lif_cols_all}})
        # workload descriptors from bundle (for potential load-correction methods later)
        bun_work = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        wd = _bundle_descriptor(bun_work)
        work_rows.append({"sample_id": sid, **wd})
        stype = str(spec.get("scenario_type") or "")
        rows_svc = {
            "sample_id": sid, "folder": run_dir.name, "wave": runs[sid]["wave"],
            "scenario_id": sid, "scenario_type": stype,
            "scenario_class": str(spec.get("scenario_class") or ""),
            "combination": str(spec.get("mechanism") or ""),
            "expected_memory_domain": str(spec.get("domain") or spec.get("expected_memory_domain") or ""),
            "expected_growth_pattern": str(spec.get("profile") or ""),
            "label": 1 if str(spec.get("label")) == "leak" else 0,
            "label_name": str(spec.get("label")),
            "load_band": str(spec.get("load_band") or ""),
            "target_alloc_mibps": float(spec.get("target_alloc_mibps") or 0.0),
            "source_group": f"lm150_{spec.get('domain')}_{spec.get('label')}",
            "analysis_source": "loadmatched_150",
            "family_id": str(spec.get("scenario_class") or f"lm_{spec.get('domain')}_{spec.get('label')}"),
            "mechanism_id": str(spec.get("mechanism") or spec.get("variant") or ""),
            "variant": str(spec.get("variant") or ""),
            "profile": str(spec.get("profile") or ""),
            "split": split_map.get(sid, "UNASSIGNED"),
        }
        services.append(rows_svc)
        if i % 25 == 0:
            print(f"extracted {i}/150 elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    feat_df = pd.DataFrame(rows)
    svc_df = pd.DataFrame(services)
    lif_df = pd.DataFrame(lif_rows)
    work_df = pd.DataFrame(work_rows)
    assert len(feat_df) == 150 and feat_df["sample_id"].is_unique
    assert len(work_df) == 150 and work_df["sample_id"].is_unique
    work_df = work_df.merge(svc_df[["sample_id", "label", "expected_memory_domain", "load_band", "split"]],
                            on="sample_id", how="left", validate="one_to_one")
    assert set(svc_df["sample_id"]) == set(feat_df["sample_id"])
    assert svc_df["split"].isin(["train", "test"]).all()
    assert svc_df["split"].value_counts().to_dict() == {"train": 105, "test": 45}
    assert not (set(feat_df.columns) & set(svc_df.columns) - {"sample_id"})
    feat_df.to_csv(OUT / "unified_features_loadmatched150.csv", index=False)
    svc_df.to_csv(OUT / "service_fields_loadmatched150.csv", index=False)
    lif_df.to_csv(OUT / "lif_loadmatched150.csv", index=False)
    work_df.to_csv(OUT / "work_descriptors_loadmatched150.csv", index=False)

    # Load-balance checks (after feature extraction; data are already collected)
    y = svc_df["label"].astype(int).to_numpy()
    checks = {}
    for col in ["f6_alloc_rate_over_xmx_per_s", "alloc_rate_late_med", "load_rps_late_med"]:
        x = pd.to_numeric(feat_df[col], errors="coerce").to_numpy(float)
        ok = np.isfinite(x)
        med_b = float(np.median(x[ok & (y == 0)])) if (ok & (y == 0)).any() else float("nan")
        med_l = float(np.median(x[ok & (y == 1)])) if (ok & (y == 1)).any() else float("nan")
        auc = float(roc_auc_score(y[ok], x[ok])) if ok.sum() > 4 and len(set(y[ok])) == 2 else float("nan")
        checks[col] = {"benign_median": med_b, "leak_median": med_l, "auc": auc,
                       "min": float(x[ok].min()), "max": float(x[ok].max())}
    # per-domain AUC
    by_domain = {}
    for dom in ["heap", "metaspace", "native"]:
        mask = svc_df["expected_memory_domain"].astype(str).to_numpy() == dom
        yv = y[mask]
        by_domain[dom] = {}
        for col in ["f6_alloc_rate_over_xmx_per_s", "alloc_rate_late_med", "load_rps_late_med"]:
            xv = pd.to_numeric(feat_df[col], errors="coerce").to_numpy(float)[mask]
            ok = np.isfinite(xv)
            by_domain[dom][col] = {
                "auc": float(roc_auc_score(yv[ok], xv[ok])) if ok.sum() > 4 and len(set(yv[ok])) == 2 else float("nan"),
                "benign_median": float(np.median(xv[ok & (yv == 0)])) if (ok & (yv == 0)).any() else float("nan"),
                "leak_median": float(np.median(xv[ok & (yv == 1)])) if (ok & (yv == 1)).any() else float("nan"),
            }
    # within load_band medians
    by_band = {}
    for band in ["low", "medium", "high"]:
        mask = svc_df["load_band"].astype(str).to_numpy() == band
        by_band[band] = {"n": int(mask.sum()),
                         "benign": int((y[mask] == 0).sum()), "leak": int((y[mask] == 1).sum()),
                         "F6_benign_median": float(pd.to_numeric(feat_df.loc[mask, "f6_alloc_rate_over_xmx_per_s"], errors="coerce")[y[mask] == 0].median()),
                         "F6_leak_median": float(pd.to_numeric(feat_df.loc[mask, "f6_alloc_rate_over_xmx_per_s"], errors="coerce")[y[mask] == 1].median())}
    balance = {
        "overall": checks, "by_domain": by_domain, "by_band": by_band,
        "note": "AUC ~0.5 expected for load-matched corpus; |AUC-0.5| > 0.15 flagged for review.",
        "flagged": [c for c, v in checks.items() if abs(v["auc"] - 0.5) > 0.15],
    }
    (OUT / "load_balance_checks.json").write_text(json.dumps(balance, ensure_ascii=False, indent=2), encoding="utf-8")
    build_checks = {
        "n_rows": 150, "n_columns": int(feat_df.shape[1] - 1),
        "n_common_features": len(common), "n_lif_features": len(lif_cols_all),
        "split_counts": svc_df["split"].value_counts().to_dict(),
        "label_counts": svc_df["label"].value_counts().to_dict(),
        "domain_label_counts": {f"{d}_{l}": int(n) for (d, l), n in svc_df.groupby(["expected_memory_domain", "label_name"]).size().items()},
        "nan_fraction": float(feat_df.drop(columns=["sample_id"]).isna().to_numpy().mean()),
        "service_feature_overlap": sorted(set(feat_df.columns) & set(svc_df.columns) - {"sample_id"}),
        "LIF_available": {c: int((lif_df[c] == 1).sum()) for c in LIF_FLAGS if c in lif_df.columns},
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (OUT / "build_checks.json").write_text(json.dumps(build_checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(build_checks, ensure_ascii=False, indent=2), flush=True)
    print(json.dumps(balance, ensure_ascii=False, indent=2), flush=True)
    return balance


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-only", action="store_true")
    args = ap.parse_args()
    df, val = validate_all()
    (OUT / "collection_validation.json").write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(val, ensure_ascii=False, indent=2), flush=True)
    if val["n_valid"] != 150 or val["n_invalid"] != 0:
        print(f"NOT READY: valid={val['n_valid']}/150 (invalid={val['n_invalid']}, missing={len(val['missing_ids'])}). "
              "No features/training tables written.", flush=True)
        sys.exit(2)
    if args.check_only:
        return
    build_features()


if __name__ == "__main__":
    main()
