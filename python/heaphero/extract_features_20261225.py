# -*- coding: utf-8 -*-
# Author: Авдиянц Петр Станиславович, группа М8О-206СВ-25
"""Compact 10+2 HeapHero features (2026-12-25).

Two HeapHero publications define the ten core telemetry signals used here;
two additional features describe Metaspace and native/off-heap residual.

CORE10 (article signals):
  1 hh_heap_velocity_norm_per_min            - heap usage trend / Heap Velocity Vector
  2 hh_heap_stochastic_dev_frac              - Stochastic Deviation (std of heap fraction)
  3 hh_alloc_rate_mean_norm_per_min          - Allocation Rate
  4 hh_alloc_spike_ratio_q99_q50             - Allocation Spikes (robust burst ratio; literal p95 count is ~5% by construction)
  5 hh_gc_pause_max_ms                       - GC pause time / Peak Latency ms
  6 hh_gc_pause_share                        - GC pause time share / GC throughput complement
  7 hh_gc_recovery_efficiency_mean           - GC recovery efficiency
  8 hh_postgc_old_baseline_slope_mib_per_cycle - post-GC old-gen baseline trend
  9 hh_oldgen_promotion_velocity_mean_mib_per_min - old-gen promotion velocity
 10 hh_thread_count_slope_per_min            - thread count trend
ANALOGY2 (non-heap zones):
 11 hh_metaspace_velocity_mib_per_min        - metaspace/class metadata growth analog
 12 hh_offheap_residual_slope_mib_per_min    - native/direct/off-heap residual (RSS - heap - nonheap)

Inputs: raw bundle.json only from:
  * train300: loadmatched training 150 + extended 150
  * external: old228, reverse90, ABSTH90, controlling_stake new_schema2 (50), legacy (50)
No load descriptors, no scenario metadata, no mechanism state as model features.
"""
from __future__ import annotations

import json
import math
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT.parent
PKG1 = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
PROOF = PKG1 / "repro" / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
ORIGINAL_PROOF = None
for _cand in [WORKSPACE.parent, WORKSPACE, PKG1.parent]:
    for _d in (_cand.iterdir() if _cand.exists() else []):
        if _d.is_dir() and (_d / "runs" / "v10_batches").exists():
            ORIGINAL_PROOF = _d
            break
    if ORIGINAL_PROOF is not None:
        break
ORIGINAL_BATCHES = (ORIGINAL_PROOF / "runs" / "v10_batches") if ORIGINAL_PROOF else None

OUT_TRAIN = ROOT / "data" / "training"
OUT_EVAL = ROOT / "data" / "evaluation"
OUT_TRAIN.mkdir(parents=True, exist_ok=True)
OUT_EVAL.mkdir(parents=True, exist_ok=True)
EPS = 1e-9

CORE10 = [
    "hh_heap_velocity_norm_per_min",
    "hh_heap_stochastic_dev_frac",
    "hh_alloc_rate_mean_norm_per_min",
    "hh_alloc_spike_ratio_q99_q50",
    "hh_gc_pause_max_ms",
    "hh_gc_pause_share",
    "hh_gc_recovery_efficiency_mean",
    "hh_postgc_old_baseline_slope_mib_per_cycle",
    "hh_oldgen_promotion_velocity_mean_mib_per_min",
    "hh_thread_count_slope_per_min",
]
ANALOGY2 = [
    "hh_metaspace_velocity_mib_per_min",
    "hh_offheap_residual_slope_mib_per_min",
]
FEATURES12 = CORE10 + ANALOGY2


def _f(v):
    if v is None or isinstance(v, bool):
        return None
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def _series(items, key, tkey="t"):
    pts = []
    for it in items or []:
        if not isinstance(it, dict):
            continue
        t, v = _f(it.get(tkey)), _f(it.get(key))
        if t is not None and v is not None:
            pts.append((t, v))
    if not pts:
        return np.array([], dtype=float), np.array([], dtype=float)
    pts.sort(key=lambda p: p[0])
    return np.array([p[0] for p in pts], dtype=float), np.array([p[1] for p in pts], dtype=float)


def _ols_slope_per_min(t_sec, y):
    x = np.asarray(t_sec, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 2:
        return float("nan")
    xm = (x - x[0]) / 60.0
    xm = xm - xm.mean()
    denom = float(np.dot(xm, xm))
    if denom <= 1e-12:
        return float("nan")
    return float(np.dot(xm, y - y.mean()) / denom)


def _ols_slope_index(y):
    y = np.asarray(y, dtype=float)
    if len(y) < 2:
        return float("nan")
    x = np.arange(len(y), dtype=float)
    xm = x - x.mean()
    denom = float(np.dot(xm, xm))
    if denom <= 1e-12:
        return float("nan")
    return float(np.dot(xm, y - y.mean()) / denom)


def _median_positive(vals, default):
    v = np.asarray([x for x in vals if _f(x) is not None and _f(x) > 0], dtype=float)
    return float(np.median(v)) if len(v) else float(default)


def extract_compact(bundle: dict) -> tuple[dict[str, float], dict]:
    feats = {c: float("nan") for c in FEATURES12}
    extras = {}
    rec = bundle.get("recording") or {}
    duration_s = _f(rec.get("durationSec")) or 1800.0
    extras["duration_s"] = duration_s

    # Heap / Hmax
    h = bundle.get("heap") or []
    t_h, y_h = _series(h, "heapUsedMiB")
    hmax = _median_positive([it.get("heapMaxMiB") for it in h if isinstance(it, dict)], 512.0)
    extras["heap_max_mib"] = hmax
    if len(y_h) >= 2:
        frac = y_h / (hmax + EPS)
        feats["hh_heap_velocity_norm_per_min"] = _ols_slope_per_min(t_h, frac)
        feats["hh_heap_stochastic_dev_frac"] = float(np.std(frac, ddof=0))

    # Allocation rate / spikes
    t_a, y_a = _series(bundle.get("allocRate"), "mibps")
    if len(y_a):
        feats["hh_alloc_rate_mean_norm_per_min"] = float(np.mean(y_a) * 60.0 / (hmax + EPS))
        q50 = float(np.median(y_a))
        q99 = float(np.percentile(y_a, 99))
        feats["hh_alloc_spike_ratio_q99_q50"] = float(q99 / (q50 + EPS))

    # GC pause max / share: prefer gcCollections; fallback to pauses events (legacy)
    pause_share = float("nan")
    pause_max_ms = float("nan")
    gcs = [x for x in (bundle.get("gcCollections") or []) if isinstance(x, dict)]
    if gcs:
        pause_s, longest_s = [], []
        for g in gcs:
            ps = _f(g.get("sumOfPausesSec"))
            if ps is None:
                ps = _f(g.get("durationSec"))
            lp = _f(g.get("longestPauseSec"))
            if lp is None:
                lp = _f(g.get("durationSec"))
            if ps is not None:
                pause_s.append(max(0.0, ps))
            if lp is not None:
                longest_s.append(max(0.0, lp))
        if pause_s:
            pause_share = float(np.sum(pause_s) / duration_s)
        if longest_s:
            pause_max_ms = float(np.max(longest_s) * 1000.0)
        extras["gc_pause_source"] = "gcCollections"
    else:
        pauses = [x for x in (bundle.get("pauses") or []) if isinstance(x, dict)]
        durs = [max(0.0, _f(x.get("durationSec"))) for x in pauses if _f(x.get("durationSec")) is not None]
        if durs:
            pause_share = float(np.sum(durs) / duration_s)
            pause_max_ms = float(np.max(durs) * 1000.0)
        extras["gc_pause_source"] = "pauses" if durs else "none"
    feats["hh_gc_pause_max_ms"] = pause_max_ms
    feats["hh_gc_pause_share"] = pause_share

    # GC Before/After pairs: recovery efficiency, post-GC old baseline slope, promotion velocity
    pairs: dict[object, dict] = {}
    for e in bundle.get("gc") or []:
        if not isinstance(e, dict):
            continue
        gid = e.get("gcId")
        if gid is None:
            continue
        when = str(e.get("when") or "").lower()
        if "before" in when:
            pairs.setdefault(gid, {})["before"] = e
        elif "after" in when:
            pairs.setdefault(gid, {})["after"] = e
    cycles = []
    for gid, pair in pairs.items():
        if "before" not in pair or "after" not in pair:
            continue
        b, a = pair["before"], pair["after"]
        cycles.append({
            "gid": gid,
            "tb": _f(b.get("t")), "ta": _f(a.get("t")),
            "hb": _f(b.get("heapUsedMiB")), "ha": _f(a.get("heapUsedMiB")),
            "ob": _f(b.get("oldUsedMiB")), "oa": _f(a.get("oldUsedMiB")),
        })
    cycles.sort(key=lambda c: (c["tb"] if c["tb"] is not None else c["ta"] if c["ta"] is not None else 0.0, str(c["gid"])))
    eta = [float((c["hb"] - c["ha"]) / (c["hb"] + EPS))
           for c in cycles if c["hb"] is not None and c["ha"] is not None and c["hb"] > EPS]
    if eta:
        feats["hh_gc_recovery_efficiency_mean"] = float(np.mean(eta))
    post_old = [float(c["oa"]) for c in cycles if c["oa"] is not None]
    if len(post_old) >= 2:
        feats["hh_postgc_old_baseline_slope_mib_per_cycle"] = _ols_slope_index(np.array(post_old))
    promo = []
    for i in range(1, len(cycles)):
        prev, cur = cycles[i - 1], cycles[i]
        if None in (prev["oa"], cur["ob"], prev["ta"], cur["tb"]):
            continue
        dt_min = (cur["tb"] - prev["ta"]) / 60.0
        if dt_min <= EPS:
            continue
        promo.append(float((cur["ob"] - prev["oa"]) / dt_min))
    if promo:
        feats["hh_oldgen_promotion_velocity_mean_mib_per_min"] = float(np.mean(promo))
    extras["gc_pairs_n"] = len(cycles)
    extras["gc_old_samples_n"] = len(post_old)

    # Thread count trend (heap.threadCount; fallback threads.threadCount)
    t_th, y_th = _series(h, "threadCount")
    if len(y_th) == 0 and isinstance(bundle.get("threads"), list):
        t_th, y_th = _series(bundle.get("threads"), "threadCount")
    if len(y_th) >= 2:
        feats["hh_thread_count_slope_per_min"] = _ols_slope_per_min(t_th, y_th)

    # Metaspace velocity
    t_ms, y_ms = _series(bundle.get("metaspace"), "usedMiB")
    if len(y_ms) >= 2:
        feats["hh_metaspace_velocity_mib_per_min"] = _ols_slope_per_min(t_ms, y_ms)

    # Off-heap residual slope: RSS - heap - nonheap on RSS timestamps
    t_rss, y_rss = _series(bundle.get("container"), "rssMiB")
    if len(t_rss) >= 2 and len(t_h) >= 2 and len(y_h) >= 2:
        t_nh, y_nh = _series(h, "nonHeapUsedMiB")
        heap_i = np.interp(t_rss, t_h, y_h)
        nonheap_i = np.interp(t_rss, t_nh, y_nh) if len(t_nh) >= 2 and len(y_nh) >= 2 else 0.0
        resid = y_rss - heap_i - nonheap_i
        feats["hh_offheap_residual_slope_mib_per_min"] = _ols_slope_per_min(t_rss, resid)

    return {c: float(feats[c]) for c in FEATURES12}, extras


def _scan_runs(roots_and_prefixes):
    """Return mapping {corpus: {scenario_id: run_dir}} by scanning waves."""
    result = {}
    for corpus, batch_root, prefixes, exclude in roots_and_prefixes:
        runs = {}
        if batch_root is None or not batch_root.exists():
            result[corpus] = runs
            continue
        for wave in sorted(batch_root.iterdir()):
            if not wave.is_dir() or not any(wave.name.startswith(p) for p in prefixes):
                continue
            if any(x in wave.name.lower() for x in exclude):
                continue
            for rd in sorted(p for p in wave.iterdir() if p.is_dir()):
                if not (rd / "bundle.json").exists():
                    continue
                try:
                    info = json.loads((rd / "info.json").read_text(encoding="utf-8"))
                    sid = str((info.get("scenario") or {}).get("scenario_id") or "")
                except Exception:
                    sid = ""
                if not sid:
                    continue
                if sid in runs:
                    raise AssertionError(f"duplicate {corpus} {sid}: {runs[sid]} vs {rd}")
                runs[sid] = rd
        result[corpus] = runs
    return result


def main():
    t0 = time.perf_counter()
    run_maps = _scan_runs([
        ("loadmatched150", BATCH_ROOT, ["col_absth_loadmatched_20261222_w"], ["rerun", "pilot", "smoke"]),
        ("extended150", BATCH_ROOT, ["col_absth_ext_20261223_w"], ["rerun", "pilot", "smoke"]),
        ("old228", BATCH_ROOT, ["col_20261220_full_w"], ["rerun", "pilot", "smoke"]),
        ("reverse90", BATCH_ROOT, ["col_absth_rev_20261222_w"], ["rerun", "pilot", "smoke"]),
        ("absth90", BATCH_ROOT, ["col_absth_20261221_w"], ["rerun", "pilot", "smoke"]),
        ("controlling_stake_new", ORIGINAL_BATCHES, ["col_controlling_stake_20261221"], ["smoke"]),
        ("controlling_stake_legacy", ORIGINAL_BATCHES, ["controlling-stake"], ["smoke", "col_"]),
    ])
    for k, v in run_maps.items():
        print("discovered", k, len(v), flush=True)
    expected_counts = {"loadmatched150": 150, "extended150": 150, "old228": 228, "reverse90": 90,
                       "absth90": 90, "controlling_stake_new": 50, "controlling_stake_legacy": 50}
    for k, n in expected_counts.items():
        if len(run_maps[k]) != n:
            raise AssertionError((k, len(run_maps[k]), n))

    # ---------- metadata builders ----------
    def norm_meta(df, corpus, id_col="sample_id"):
        rows = []
        for _, r in df.iterrows():
            sid = str(r[id_col])
            def g(*names, default=""):
                for nm in names:
                    if nm in r.index and pd.notna(r.get(nm)):
                        return str(r.get(nm))
                return default
            label = r.get("label")
            if pd.isna(label) if not isinstance(label, str) else False:
                label = 1 if g("label_name").lower() == "leak" else 0
            elif isinstance(label, str):
                label = 1 if label.lower() == "leak" else 0
            else:
                label = int(label)
            rows.append({
                "sample_id": sid, "corpus": corpus, "label": int(label),
                "label_name": "leak" if int(label) == 1 else "benign",
                "scenario_type": g("scenario_type"),
                "group": g("group", "scenario_class"),
                "scenario_class": g("scenario_class"),
                "domain": g("expected_memory_domain", "domain"),
                "load_band": g("load_band"),
                "wave": g("wave"),
            })
        out = pd.DataFrame(rows)
        if out["sample_id"].duplicated().any():
            raise AssertionError(f"duplicate metadata ids in {corpus}")
        return out

    tr_manifest = json.loads((PROOF / "a_bullet_load_matched_train_20261222" / "manifest.json").read_text(encoding="utf-8"))
    lm_rows = []
    for s in tr_manifest["scenarios"]:
        lm_rows.append({
            "sample_id": str(s["scenario_id"]),
            "label": 1 if str(s.get("label")) == "leak" else 0,
            "label_name": str(s.get("label")),
            "scenario_type": str(s.get("scenario_type") or ""),
            "group": str(s.get("scenario_class") or ""),
            "scenario_class": str(s.get("scenario_class") or ""),
            "domain": str(s.get("expected_memory_domain") or s.get("domain") or ""),
            "load_band": str(s.get("load_band") or ""),
            "wave": "",
        })
    meta_lm = pd.DataFrame(lm_rows)
    meta_lm["corpus"] = "loadmatched150"
    meta_lm["sample_id"] = meta_lm["sample_id"].astype(str)

    service_sources = {
        "extended150": (PKG1 / "data/evaluation/extended150_real/service_fields_extended_all150.csv", "sample_id"),
        "old228": (PKG1 / "data/features/new_collection_20261220/dataset_228_service_fields.csv", "sample_id"),
        "reverse90": (PKG1 / "data/evaluation/reverse90_service/dataset_90_service_fields.csv", "sample_id"),
        "absth90": (PKG1 / "data/evaluation/absth90_service/dataset_service_fields.csv", "sample_id"),
        "controlling_stake_new": (PKG1 / "repro/workspace/ml-research/data/loadproof_v3_controlling_stake_20261223/new_schema2_20261221/service_fields_controlling_stake.csv", "sample_id"),
        "controlling_stake_legacy": (PKG1 / "repro/workspace/ml-research/data/loadproof_v3_controlling_stake_20261223/legacy_20261216/service_fields_controlling_stake.csv", "sample_id"),
    }
    metas = {"loadmatched150": meta_lm}
    for corpus, (path, idc) in service_sources.items():
        df = pd.read_csv(path)
        metas[corpus] = norm_meta(df, corpus, idc)
    for corpus, meta in metas.items():
        ids = set(meta["sample_id"].astype(str))
        runs = run_maps[corpus]
        missing_runs = sorted(ids - set(runs))
        extra_runs = sorted(set(runs) - ids)
        print(corpus, "meta", len(ids), "runs", len(runs), "missing_runs", len(missing_runs), "extra_runs", len(extra_runs), flush=True)
        if missing_runs:
            raise AssertionError((corpus, "missing_runs", missing_runs[:5]))
        if extra_runs:
            raise AssertionError((corpus, "extra_runs", extra_runs[:5]))
        assert meta["sample_id"].is_unique
        if corpus in ("loadmatched150", "extended150", "old228", "reverse90", "absth90",
                      "controlling_stake_new", "controlling_stake_legacy"):
            assert set(meta["label"].astype(int).unique()) <= {0, 1}

    # ---------- extract compact features ----------
    feat_tables = {}
    extra_tables = {}
    for corpus in ["loadmatched150", "extended150", "old228", "reverse90", "absth90",
                   "controlling_stake_new", "controlling_stake_legacy"]:
        meta = metas[corpus]
        rows, extras = [], []
        t1 = time.perf_counter()
        for i, sid in enumerate(meta["sample_id"].astype(str), 1):
            rd = run_maps[corpus][sid]
            bundle = json.loads((rd / "bundle.json").read_text(encoding="utf-8"))
            f, ex = extract_compact(bundle)
            rows.append({"sample_id": sid, **f})
            extras.append({"sample_id": sid, **ex})
            if i % 50 == 0:
                print(f"[{corpus}] {i}/{len(meta)} {time.perf_counter()-t1:.1f}s", flush=True)
        X = pd.DataFrame(rows)[["sample_id"] + FEATURES12]
        for c in FEATURES12:
            X[c] = pd.to_numeric(X[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
        E = pd.DataFrame(extras)
        assert len(X) == len(meta) and X["sample_id"].is_unique
        feat_tables[corpus] = X
        extra_tables[corpus] = E
        out_dir = OUT_TRAIN if corpus in ("loadmatched150", "extended150") else OUT_EVAL
        X.to_csv(out_dir / f"features_{corpus}.csv", index=False)
        meta.to_csv(out_dir / f"service_fields_{corpus}.csv", index=False)
        E.to_csv(out_dir / f"diagnostics_{corpus}.csv", index=False)
        print(f"saved {corpus}: {X.shape} NaN={int(X[FEATURES12].isna().sum().sum())} in {time.perf_counter()-t1:.1f}s", flush=True)

    # combined train300
    train_ids = list(meta_lm["sample_id"].astype(str)) + list(metas["extended150"]["sample_id"].astype(str))
    train_meta = pd.concat([metas["loadmatched150"], metas["extended150"]], ignore_index=True)
    train_X = pd.concat([feat_tables["loadmatched150"], feat_tables["extended150"]], ignore_index=True)
    assert list(train_X["sample_id"]) == train_ids
    train_X.to_csv(OUT_TRAIN / "features_train300.csv", index=False)
    train_meta.to_csv(OUT_TRAIN / "service_fields_train300.csv", index=False)

    # feature column doc
    col_doc = {
        "release": "HEAPHERO_COMPACT_20261225",
        "n_features_core10": 10,
        "n_features_total12": 12,
        "core10": CORE10,
        "analogy2": ANALOGY2,
        "columns": FEATURES12,
        "note": "10 article-derived signals + 2 non-heap analogies (metaspace, native/offheap residual).",
    }
    (ROOT / "config" / "feature_columns.json").write_text(json.dumps(col_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # validation summary
    def nan_info(X):
        n = X[FEATURES12].isna().sum()
        return {
            "n": int(len(X)),
            "nan_total": int(n.sum()),
            "nan_fraction": float(X[FEATURES12].isna().to_numpy().mean()),
            "nan_by_feature": {k: int(v) for k, v in n.items() if v > 0},
            "constant_features": [c for c in FEATURES12 if X[c].nunique(dropna=True) <= 1],
        }

    val = {
        "release": "HEAPHERO_COMPACT_20261225",
        "feature_count": 12, "core10": CORE10, "analogy2": ANALOGY2,
        "counts": {c: int(len(metas[c])) for c in metas},
        "label_counts": {c: metas[c]["label"].value_counts().to_dict() for c in metas},
        "nan_summary": {c: nan_info(feat_tables[c]) for c in feat_tables},
        "gc_pause_sources": {c: extra_tables[c]["gc_pause_source"].value_counts().to_dict() for c in extra_tables},
        "gc_pairs_range": {c: [int(extra_tables[c]["gc_pairs_n"].min()), int(extra_tables[c]["gc_pairs_n"].max())] for c in extra_tables},
        "gc_old_samples_available": {c: int((extra_tables[c]["gc_old_samples_n"] > 0).sum()) for c in extra_tables},
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (OUT_EVAL / "extraction_validation.json").write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in val.items() if k not in ("nan_summary",)}, ensure_ascii=False, indent=2), flush=True)
    print("NaN summary:", json.dumps(val["nan_summary"], ensure_ascii=False, indent=2), flush=True)
    print("saved", OUT_TRAIN, OUT_EVAL, flush=True)


if __name__ == "__main__":
    main()
