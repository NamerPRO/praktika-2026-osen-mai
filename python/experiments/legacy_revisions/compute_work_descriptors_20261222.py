# -*- coding: utf-8 -*-
"""Compute per-scenario workload descriptors from bundle.json for old/ABSTH/reverse.

Outputs:
  ml-research/data/load_correction_20261222/work_descriptors_{old228,absth90,reverse90}.csv
  ml-research/data/load_correction_20261222/work_descriptors_all.csv
Descriptors:
  total_alloc_mib = trapezoid integral of allocRate.mibps over recording span
  total_requests_est = trapezoid integral of load.rps over recording span
  mean_alloc_mibps, mean_rps, duration_sec, n samples, span sec.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "load_correction_20261222"
OUT.mkdir(parents=True, exist_ok=True)


def _num(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _integral(pairs):
    pts = []
    for t, v in pairs:
        if t is not None and v is not None:
            pts.append((t, v))
    if len(pts) < 2:
        return float("nan"), float("nan"), float("nan"), len(pts)
    pts.sort()
    # collapse duplicate times
    ts, vs = [], []
    for t, v in pts:
        if ts and abs(t - ts[-1]) < 1e-9:
            vs[-1] = 0.5 * (vs[-1] + v)
        else:
            ts.append(t)
            vs.append(v)
    if len(ts) < 2:
        return float("nan"), float("nan"), float("nan"), len(pts)
    t = np.asarray(ts, dtype=float)
    v = np.asarray(vs, dtype=float)
    span = float(t[-1] - t[0])
    if span <= 1e-9:
        return float("nan"), float("nan"), span, len(pts)
    total = float(np.trapezoid(v, t) if hasattr(np, "trapezoid") else np.trapz(v, t))
    mean = float(total / span)
    return total, mean, span, len(pts)


def _bundle_descriptor(bundle):
    rec = bundle.get("recording") or {}
    dur = _num(rec.get("durationSec"))
    ar = bundle.get("allocRate") or []
    al_pairs = []
    for x in ar:
        if isinstance(x, dict):
            al_pairs.append((_num(x.get("t")), _num(x.get("mibps"))))
    total_alloc, mean_alloc, al_span, al_n = _integral(al_pairs)
    ld = bundle.get("load") or []
    rps_pairs = []
    for x in ld:
        if isinstance(x, dict):
            rps_pairs.append((_num(x.get("t")), _num(x.get("rps"))))
    total_req, mean_rps, rps_span, rps_n = _integral(rps_pairs)
    return {
        "duration_sec": dur if dur is not None else float("nan"),
        "total_alloc_mib": total_alloc,
        "mean_alloc_mibps": mean_alloc,
        "alloc_span_s": al_span,
        "alloc_n": float(al_n),
        "total_requests_est": total_req,
        "mean_rps": mean_rps,
        "rps_span_s": rps_span,
        "rps_n": float(rps_n),
    }


def _run_dirs(prefix, exclude=("pilot", "smoke", "backup", "failed", "rerun")):
    dirs = []
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir() or not d.name.startswith(prefix):
            continue
        if any(k in d.name for k in exclude):
            continue
        for p in sorted(d.iterdir()):
            if p.is_dir() and (p / "bundle.json").exists():
                dirs.append(p)
    return dirs


def _scenario_id(run_dir):
    p = run_dir / "info.json"
    if p.exists():
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
            sid = (j.get("scenario") or {}).get("scenario_id")
            if sid:
                return str(sid)
        except Exception:
            pass
    try:
        b = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        return str(b.get("scenarioId") or run_dir.name)
    except Exception:
        return run_dir.name


def build_one(name, prefix, service_csv, expected_n):
    svc = pd.read_csv(service_csv)
    ids = svc["sample_id"].astype(str).tolist()
    rows = []
    missing_bundles = []
    by_id = {}
    for d in _run_dirs(prefix):
        sid = _scenario_id(d)
        if sid not in by_id:
            by_id[sid] = d
    for sid in ids:
        if sid not in by_id:
            missing_bundles.append(sid)
            rows.append({"sample_id": sid, "corpus": name})
            continue
        b = json.loads((by_id[sid] / "bundle.json").read_text(encoding="utf-8"))
        rows.append({"sample_id": sid, "corpus": name, **_bundle_descriptor(b)})
    df = pd.DataFrame(rows)
    assert not missing_bundles, (name, missing_bundles[:5])
    assert len(df) == expected_n, (name, len(df))
    # map labels/domains from service
    keep = ["sample_id", "label", "expected_memory_domain", "scenario_type"]
    m = svc[[c for c in keep if c in svc.columns]].copy()
    df = df.merge(m, on="sample_id", how="left", validate="one_to_one")
    df.to_csv(OUT / f"work_descriptors_{name}.csv", index=False)
    return df


def main():
    old = build_one("old228", "col_20261220_full_w",
                    ROOT / "data/new_collection_20261220/dataset_228_service_fields.csv", 228)
    ab = build_one("absth90", "col_absth_20261221_w",
                   ROOT / "data/absth_controlling_stake_20261221/dataset_service_fields.csv", 90)
    rev = build_one("reverse90", "col_absth_rev_20261222_w",
                    ROOT / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv", 90)
    all_df = pd.concat([old, ab, rev], ignore_index=True)
    all_df.to_csv(OUT / "work_descriptors_all.csv", index=False)
    summary = {}
    for name, df in [("old228", old), ("absth90", ab), ("reverse90", rev)]:
        summary[name] = {
            "n": int(len(df)),
            "positive_alloc": int((df["total_alloc_mib"] > 0).sum()),
            "positive_requests": int((df["total_requests_est"] > 0).sum()),
            "median_total_alloc_mib": float(df["total_alloc_mib"].median()),
            "median_total_requests": float(df["total_requests_est"].median()),
            "missing": {c: int(df[c].isna().sum()) for c in ["total_alloc_mib", "total_requests_est", "duration_sec", "mean_alloc_mibps", "mean_rps"]},
            "label_median_alloc": df.groupby("label")["total_alloc_mib"].median().to_dict(),
            "label_median_requests": df.groupby("label")["total_requests_est"].median().to_dict(),
        }
    (OUT / "work_descriptors_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
