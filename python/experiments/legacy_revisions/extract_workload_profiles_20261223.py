# -*- coding: utf-8 -*-
"""Canonical workload-profile extraction from bundle telemetry (all corpora).

Only workload signals are used here: load.rps, load.conc, load.queue (reported
separately), allocRate.mibps.  Memory outcome series are NOT used for balancing.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "load_even_20261223"
OUT.mkdir(parents=True, exist_ok=True)
SPLIT = ROOT / "data" / "retrain_old153_absth30_20261222"


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else np.nan
    except (TypeError, ValueError):
        return np.nan


def discover(prefix, exclude=("pilot", "smoke", "backup", "failed", "rerun")):
    by_id = {}
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir() or not d.name.startswith(prefix):
            continue
        if any(k in d.name for k in exclude):
            continue
        for p in sorted(d.iterdir()):
            if not p.is_dir() or not (p / "bundle.json").exists():
                continue
            sid = None
            ip = p / "info.json"
            if ip.exists():
                try:
                    info = json.loads(ip.read_text(encoding="utf-8"))
                    sid = (info.get("scenario") or {}).get("scenario_id")
                except Exception:
                    pass
            if not sid:
                try:
                    b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
                    sid = b.get("scenarioId") or p.name
                except Exception:
                    sid = p.name
            by_id.setdefault(str(sid), p)
    return by_id


def _series(rows, tkey, vkey, start):
    ts, vs = [], []
    for r in rows or []:
        if not isinstance(r, dict):
            continue
        t = _f(r.get(tkey))
        v = _f(r.get(vkey))
        if np.isfinite(t) and np.isfinite(v):
            ts.append(t - start if np.isfinite(start) else t)
            vs.append(v)
    if not ts:
        return np.array([]), np.array([])
    order = np.argsort(ts, kind="mergesort")
    ts = np.asarray(ts, float)[order]
    vs = np.asarray(vs, float)[order]
    keep = np.r_[np.diff(ts) > 0, True]
    return ts[keep], vs[keep]


def stats_for(t, v):
    if len(v) == 0:
        return {k: np.nan for k in ("mean", "p90", "max", "cv", "peak_over_mean", "late_early_ratio")}
    mean = float(np.mean(v))
    std = float(np.std(v))
    dur = float(t[-1] - t[0]) if len(t) > 1 else 0.0
    e = v[t <= 0.2 * t[-1]] if t[-1] > 0 else v
    l = v[t >= 0.8 * t[-1]] if t[-1] > 0 else v
    early = float(np.median(e)) if len(e) else np.nan
    late = float(np.median(l)) if len(l) else np.nan
    return {
        "mean": mean,
        "p90": float(np.percentile(v, 90)),
        "max": float(np.max(v)),
        "cv": float(std / (mean + 1e-12)),
        "peak_over_mean": float(np.max(v) / (mean + 1e-12)),
        "late_early_ratio": float((late + 1e-12) / (early + 1e-12)) if np.isfinite(early) and np.isfinite(late) else np.nan,
    }


def extract_profile(bundle):
    rec = bundle.get("recording") or {}
    start = _f(rec.get("startSec"))
    dur = _f(rec.get("durationSec"))
    if not np.isfinite(dur) or dur <= 0:
        dur = 1800.0
    load_rows = bundle.get("load") or []
    alloc_rows = bundle.get("allocRate") or []
    out = {"duration_sec": dur}
    for name, rows, key in [("rps", load_rows, "rps"), ("conc", load_rows, "conc"), ("queue", load_rows, "queue"),
                            ("alloc_rate", alloc_rows, "mibps")]:
        t, v = _series(rows, "t", key, start)
        s = stats_for(t, v)
        for k, val in s.items():
            out[f"{name}_{k}"] = val
        if name in ("rps", "alloc_rate"):
            out[f"total_{'requests_est' if name == 'rps' else 'alloc_mib'}"] = float(np.sum(v * np.r_[0.0, np.diff(t)])) if len(v) else np.nan
    return out


def main():
    t0 = time.perf_counter()
    specs = {
        "old228": ("col_20261220_full_w", ROOT / "data/new_collection_20261220/dataset_228_service_fields.csv"),
        "absth90": ("col_absth_20261221_w", ROOT / "data/absth_controlling_stake_20261221/dataset_service_fields.csv"),
        "reverse90": ("col_absth_rev_20261222_w", ROOT / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv"),
    }
    parts = []
    for corpus, (prefix, svc_path) in specs.items():
        svc = pd.read_csv(svc_path).set_index("sample_id")
        runs = discover(prefix)
        rows = []
        missing = []
        for sid in svc.index.astype(str):
            p = runs.get(sid)
            if p is None:
                missing.append(sid)
                continue
            b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
            prof = extract_profile(b)
            prof["sample_id"] = sid
            prof["corpus"] = corpus
            prof["label"] = int(svc.loc[sid, "label"])
            prof["scenario_type"] = str(svc.loc[sid, "scenario_type"])
            prof["domain"] = str(svc.loc[sid, "expected_memory_domain"])
            rows.append(prof)
        df = pd.DataFrame(rows)
        assert not missing, (corpus, len(missing), missing[:5])
        df.to_csv(OUT / f"workload_profiles_{corpus}.csv", index=False)
        parts.append(df)
        print(corpus, df.shape, "missing", len(missing), flush=True)
    allp = pd.concat(parts, ignore_index=True)
    old_train = set(json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8")))
    old_test = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))
    allp["split"] = np.where(allp["corpus"] == "old228",
                             np.where(allp["sample_id"].isin(old_train), "old_train153",
                                      np.where(allp["sample_id"].isin(old_test), "old_test75", "other")),
                             allp["corpus"])
    allp.to_csv(OUT / "workload_profiles_all_corpora.csv", index=False)
    print("saved all", allp.shape, "elapsed", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
