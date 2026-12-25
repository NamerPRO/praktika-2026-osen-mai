"""Build the all-feature dataset for the 2026-12-20 new collection (228 scenarios).

Sources:
  доказательство/runs/v10_batches/col_20261220_full_w01..w18
  (new collector schemaVersion=2; benign + leak + metaspace + nativemem + newtests)

DOES NOT read controlling-stake / col_controlling_stake_*.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2, fingerprint_v2_vectors  # noqa: E402
from features.m1_fingerprint import merge_segments_to_k  # noqa: E402
from features.theil_sen import theil_sen_slope_mib_per_min  # noqa: E402
from segmentation.attempt2 import DEFAULT_ATTEMPT2_CONFIG, segment_window_attempt2  # noqa: E402

K = 8
DETECTOR_ROOT = ROOT.parent.parent / "proof" / "runs" / "v10_batches"
OUT_DIR = ROOT / "data" / "new_collection_20261220"
OUT_DIR.mkdir(parents=True, exist_ok=True)
M1D_COLUMNS = list(feature_column_names_v2(K, "D"))


def _f(v):
    if v is None:
        return None
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _nan(v):
    x = _f(v)
    return float(x) if x is not None else float("nan")


def _flag(v):
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return 1.0 if float(v) != 0.0 else 0.0
    return 1.0 if str(v).strip().lower() in ("true", "1", "yes", "valid") else 0.0


def _slope(t, y):
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(t) < 2:
        return float("nan")
    if np.all(t == t[0]):
        return 0.0
    n = len(t)
    if n > 120:
        idx = np.unique(np.linspace(0, n - 1, 120).astype(int))
        t, y = t[idx], y[idx]
    try:
        return float(theil_sen_slope_mib_per_min(t, y))
    except Exception:
        return float("nan")


def _pairs(arr, key, tkey="t"):
    ts, ys = [], []
    for item in arr or []:
        if not isinstance(item, dict):
            continue
        x, y = _f(item.get(tkey)), _f(item.get(key))
        if x is not None and y is not None:
            ts.append(x)
            ys.append(y)
    if not ts:
        return np.array([]), np.array([])
    order = np.argsort(np.asarray(ts, dtype=float))
    return np.asarray(ts, dtype=float)[order], np.asarray(ys, dtype=float)[order]


def _series_feats(prefix, t, y, duration_s):
    out = {}
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(y) == 0:
        keys = ["n", "start", "end", "min", "max", "delta", "slope_per_min",
                "slope_over_window", "early_med", "late_med", "late_delta",
                "late_rel", "slope_rel", "range", "std"]
        return {f"{prefix}_{k}": float("nan") for k in keys}
    T = float(duration_s) if duration_s and math.isfinite(float(duration_s)) and float(duration_s) > 0 else (
        float(t[-1] - t[0]) if len(t) >= 2 else 1.0)
    T = max(T, 1e-9)
    slope = _slope(t, y)
    n = len(y)
    e = max(1, n // 3)
    early = float(np.median(y[:e]))
    late = float(np.median(y[-e:]))
    slope_win = slope * (T / 60.0) if math.isfinite(slope) else float("nan")
    denom = abs(early) + 1e-6
    out.update({
        f"{prefix}_n": float(n),
        f"{prefix}_start": float(y[0]),
        f"{prefix}_end": float(y[-1]),
        f"{prefix}_min": float(np.min(y)),
        f"{prefix}_max": float(np.max(y)),
        f"{prefix}_delta": float(y[-1] - y[0]),
        f"{prefix}_slope_per_min": float(slope),
        f"{prefix}_slope_over_window": float(slope_win),
        f"{prefix}_early_med": early,
        f"{prefix}_late_med": late,
        f"{prefix}_late_delta": float(late - early),
        f"{prefix}_late_rel": float((late - early) / denom),
        f"{prefix}_slope_rel": float(slope_win / denom),
        f"{prefix}_range": float(np.max(y) - np.min(y)),
        f"{prefix}_std": float(np.std(y)),
    })
    return out


def _m1d_features(bundle):
    rec = bundle.get("recording") or {}
    dur = _f(rec.get("durationSec")) or 1800.0
    heap = bundle.get("heap") or []
    pts = []
    t0 = _f(rec.get("startSec"))
    for item in heap:
        if not isinstance(item, dict):
            continue
        tv, hv = _f(item.get("t")), _f(item.get("heapUsedMiB"))
        if tv is not None and hv is not None:
            pts.append((tv, hv))
    if len(pts) < 2:
        return {c: float("nan") for c in M1D_COLUMNS}, 0
    pts.sort()
    base_t = t0 if t0 is not None else pts[0][0]
    t = np.array([p[0] - base_t for p in pts], dtype=float)
    y = np.array([p[1] for p in pts], dtype=float)
    t_min = np.min(t)
    t = t - t_min
    segs, _ = segment_window_attempt2(t, y, float(dur), DEFAULT_ATTEMPT2_CONFIG)
    if len(segs) > K:
        segs, _ = merge_segments_to_k(segs, K, t, y)
    vec = fingerprint_v2_vectors(segs, K, float(y[0]), float(y[-1]), "D")["x"]
    return dict(zip(M1D_COLUMNS, map(float, vec))), len(segs)


def _meta_native_result_features(result):
    out = {}
    ch = result.get("channels") or {}
    meta = ch.get("H_meta") or {}
    nat = ch.get("H_native") or {}

    def status_flags(prefix, status):
        s = str(status or "").upper()
        for suf in ["VALID", "DEGRADED", "UNCERTAIN", "INSUFFICIENT", "UNAVAILABLE", "MISSING"]:
            out[f"{prefix}_status_{suf.lower()}"] = 1.0 if s == suf else 0.0
        out[f"{prefix}_status_ok"] = 1.0 if s in ("VALID", "DEGRADED") else 0.0
        out[f"{prefix}_status_missing"] = 1.0 if s in ("", "INSUFFICIENT", "UNAVAILABLE", "MISSING", "UNCERTAIN") else 0.0

    status_flags("meta", meta.get("status"))
    status_flags("native", nat.get("status"))

    meta_fields = [
        "n", "tObs", "b_meta_used", "Meta_scale_used", "deltaMeta_min", "L_m1", "U_m1",
        "S_meta", "uncertain", "META_UNBOUNDED", "COMMITTED_LAGGING", "b_meta_committed",
        "Committed_last", "hasMetaLimit", "metaLimit", "x_m2", "r_unload",
    ]
    for k in meta_fields:
        out[f"meta_{k}"] = _nan(meta.get(k))
    out["meta_labels_n"] = float(len(meta.get("labels") or []))
    for lab in ["BASELINE_UNAVAILABLE", "EARLY_BASE_UNSTABLE_COMMITTED_METASPACE",
                "META_UNBOUNDED", "COMMITTED_LAGGING"]:
        out[f"meta_label_{lab}"] = 1.0 if lab in (meta.get("labels") or []) else 0.0
    mrisk = meta.get("risk") or {}
    for k in ["n", "b_global", "b_recent", "T_OOM_sec", "recentPoints", "V_diff",
              "withinHorizon", "urgent"]:
        out[f"meta_risk_{k}"] = _nan(mrisk.get(k)) if mrisk else float("nan")

    nat_fields = [
        "b_cont", "b_heap", "b_res", "b_anon", "M_scale", "L_res", "RESIDUAL_GROWTH",
        "uncertain", "SERIES_SPANS_MISMATCH", "truncationFrac", "hasContainerLimit",
        "M_limit", "MemCur_last", "nCommon",
    ]
    for k in nat_fields:
        out[f"native_{k}"] = _nan(nat.get(k))
    out["native_labels_n"] = float(len(nat.get("labels") or []))
    for lab in ["BASELINE_UNAVAILABLE", "EARLY_BASE_UNSTABLE_MEMCUR", "SERIES_SPANS_MISMATCH",
                "RESIDUAL_GROWTH", "LIMIT_REACHED", "LIMIT_UNKNOWN"]:
        out[f"native_label_{lab}"] = 1.0 if lab in (nat.get("labels") or []) else 0.0
    nrisk = nat.get("risk") or {}
    for k in ["n", "b_global", "b_recent", "T_OOM_sec", "recentPoints", "V_diff",
              "withinHorizon", "urgent"]:
        out[f"native_risk_{k}"] = _nan(nrisk.get(k)) if nrisk else float("nan")
    return out


def _bundle_features(bundle, result):
    out = {}
    rec = bundle.get("recording") or {}
    start = _f(rec.get("startSec"))
    jvm_start = _f(rec.get("jvmStartSec"))
    dur = _f(rec.get("durationSec")) or 1800.0
    out["ctx_duration_s"] = dur
    out["ctx_jvm_uptime_at_rec_start_min"] = (
        (start - jvm_start) / 60.0 if start is not None and jvm_start is not None else float("nan")
    )

    heap = bundle.get("heap") or []
    t_h, y_h = _pairs(heap, "heapUsedMiB")
    out.update(_series_feats("h_used", t_h, y_h, dur))
    # repeated for several heap fields (early/late/slope are useful)
    for src_key, pref in [
        ("heapCommittedMiB", "h_committed"), ("nonHeapUsedMiB", "h_nonheap"),
        ("oldGenUsedMiB", "h_old_jfr"), ("metaUsedMiB", "h_meta_jfr"),
        ("threadCount", "h_threads"),
    ]:
        tt, yy = _pairs(heap, src_key)
        out.update(_series_feats(pref, tt, yy, dur))
    heap_max_vals = [_f(x.get("heapMaxMiB")) for x in heap if isinstance(x, dict) and _f(x.get("heapMaxMiB")) is not None]
    hmax = max(heap_max_vals) if heap_max_vals else float("nan")
    out["h_max_mib"] = hmax
    if len(y_h) and math.isfinite(hmax):
        out["h_headroom_end"] = float(hmax - y_h[-1])
        out["h_headroom_frac_end"] = float((hmax - y_h[-1]) / (hmax + 1e-6))
        out["h_used_over_max_end"] = float(y_h[-1] / (hmax + 1e-6))
    else:
        out["h_headroom_end"] = out["h_headroom_frac_end"] = out["h_used_over_max_end"] = float("nan")

    # OldGen JMX
    old = bundle.get("oldGenJmx") or []
    t_o, y_o = _pairs(old, "usedMiB")
    out.update(_series_feats("old_used", t_o, y_o, dur))
    t_oc, y_oc = _pairs(old, "committedMiB")
    out.update(_series_feats("old_committed", t_oc, y_oc, dur))
    share = []
    for x in old:
        if not isinstance(x, dict):
            continue
        tt = _f(x.get("t"))
        u, h = _f(x.get("usedMiB")), _f(x.get("heapUsedMiB"))
        if tt is not None and u is not None and h is not None and h > 1e-9:
            share.append((tt, u / h))
    if share:
        ts, ys = zip(*sorted(share))
        out.update(_series_feats("old_share_live", np.asarray(ts), np.asarray(ys), dur))
    else:
        out.update(_series_feats("old_share_live", np.array([]), np.array([]), dur))

    # Metaspace
    ms = bundle.get("metaspace") or []
    for src_key, pref in [
        ("usedMiB", "ms_used"), ("committedMiB", "ms_committed"), ("reservedMiB", "ms_reserved"),
        ("classUsedMiB", "ms_class_used"), ("classCommittedMiB", "ms_class_committed"),
    ]:
        tt, yy = _pairs(ms, src_key)
        out.update(_series_feats(pref, tt, yy, dur))
    ms_max_vals = [_f(x.get("maxMiB")) for x in ms if isinstance(x, dict) and _f(x.get("maxMiB")) is not None]
    ms_max = max(ms_max_vals) if ms_max_vals else float("nan")
    out["ms_max_mib"] = ms_max
    out["ms_max_known"] = 1.0 if math.isfinite(ms_max) else 0.0
    if math.isfinite(ms_max):
        used_end = out.get("ms_used_end", float("nan"))
        out["ms_headroom_frac_end"] = float((ms_max - used_end) / (ms_max + 1e-6)) if math.isfinite(used_end) else float("nan")
    else:
        out["ms_headroom_frac_end"] = float("nan")

    # Class loading
    cl = bundle.get("classLoading") or []
    for src_key, pref in [("loadedClassCount", "cls_loaded"), ("totalLoadedClassCount", "cls_total"),
                          ("unloadedClassCount", "cls_unloaded")]:
        tt, yy = _pairs(cl, src_key)
        out.update(_series_feats(pref, tt, yy, dur))
    d_total = out.get("cls_total_delta", float("nan"))
    d_unl = out.get("cls_unloaded_delta", float("nan"))
    out["cls_unload_frac"] = float(d_unl / d_total) if math.isfinite(d_total) and abs(d_total) > 1e-9 and math.isfinite(d_unl) else float("nan")
    class_load = bundle.get("classLoad") or []
    class_unload = bundle.get("classUnload") or []
    out["cls_load_events_n"] = float(len(class_load))
    out["cls_unload_events_n"] = float(len(class_unload))
    out["cls_load_classes_sum"] = float(sum(_f(x.get("classesLoaded")) or 0.0 for x in class_load if isinstance(x, dict)))
    out["cls_unload_classes_sum"] = float(sum((_f(x.get("classesUnloaded")) or _f(x.get("classesLoaded")) or 0.0) for x in class_unload if isinstance(x, dict)))

    # Container / native
    cont = bundle.get("container") or []
    for src_key, pref in [
        ("memCurMiB", "cont_mem"), ("anonMiB", "cont_anon"), ("fileMiB", "cont_file"),
        ("rssMiB", "cont_rss"), ("directMemoryMiB", "cont_direct"),
        ("directCapacityMiB", "cont_direct_cap"), ("directCount", "cont_direct_count"),
        ("mappedMemoryMiB", "cont_mapped"), ("mappedCapacityMiB", "cont_mapped_cap"),
        ("mappedCount", "cont_mapped_count"),
    ]:
        tt, yy = _pairs(cont, src_key)
        out.update(_series_feats(pref, tt, yy, dur))
    limits = [_f(x.get("memLimitMiB")) for x in cont if isinstance(x, dict) and _f(x.get("memLimitMiB")) is not None]
    lim = limits[-1] if limits else float("nan")
    out["cont_limit_mib"] = lim
    out["cont_has_limit"] = 1.0 if math.isfinite(lim) else 0.0
    t_c, y_mem = _pairs(cont, "memCurMiB")
    y_mem_end = y_mem[-1] if len(y_mem) else float("nan")
    if math.isfinite(lim) and math.isfinite(y_mem_end):
        out["cont_headroom_end"] = float(lim - y_mem_end)
        out["cont_headroom_frac_end"] = float((lim - y_mem_end) / (lim + 1e-6))
        out["cont_mem_over_limit_end"] = float(y_mem_end / (lim + 1e-6))
    else:
        out["cont_headroom_end"] = out["cont_headroom_frac_end"] = out["cont_mem_over_limit_end"] = float("nan")

    # residual vs heap / JVM - interpolate JVM series on container timestamps
    if len(t_c) >= 2 and len(t_h) >= 2:
        heap_i = np.interp(t_c, t_h, y_h)
        res_heap = y_mem - heap_i
        out.update(_series_feats("cont_res_heap", t_c, res_heap, dur))
        t_nh, y_nh = _pairs(heap, "nonHeapUsedMiB")
        if len(t_nh) >= 2:
            nonheap_i = np.interp(t_c, t_nh, y_nh)
            out.update(_series_feats("cont_res_jvm", t_c, y_mem - heap_i - nonheap_i, dur))
        else:
            out.update(_series_feats("cont_res_jvm", np.array([]), np.array([]), dur))
    else:
        out.update(_series_feats("cont_res_heap", np.array([]), np.array([]), dur))
        out.update(_series_feats("cont_res_jvm", np.array([]), np.array([]), dur))

    # JFR DirectBufferStatistics
    db = bundle.get("directBuffers") or []
    for src_key, pref in [("memoryUsedMiB", "db_used"), ("totalCapacityMiB", "db_capacity"), ("count", "db_count")]:
        tt, yy = _pairs(db, src_key)
        out.update(_series_feats(pref, tt, yy, dur))

    # Native memory tracking events (usually empty without NMT)
    nmt_tot = bundle.get("nativeMemoryTotal") or []
    nmt_by = bundle.get("nativeMemoryByType") or []
    out["nmt_total_events_n"] = float(len(nmt_tot))
    out["nmt_type_events_n"] = float(len(nmt_by))
    if nmt_tot:
        last_t = max(_f(x.get("t")) or -1e30 for x in nmt_tot if isinstance(x, dict))
        last_events = [x for x in nmt_tot if isinstance(x, dict) and (_f(x.get("t")) or -1e30) == last_t]
        out["nmt_committed_last"] = float(sum(_f(x.get("committedMiB")) or 0.0 for x in last_events))
        out["nmt_reserved_last"] = float(sum(_f(x.get("reservedMiB")) or 0.0 for x in last_events))
    else:
        out["nmt_committed_last"] = out["nmt_reserved_last"] = float("nan")

    # GC collections
    gcs = bundle.get("gcCollections") or []
    gcs = [x for x in gcs if isinstance(x, dict)]
    names = [str(x.get("name") or "").lower() for x in gcs]
    causes = [str(x.get("cause") or "").lower() for x in gcs]
    out["gc_collections_n"] = float(len(gcs))
    out["gc_telemetry_present"] = 1.0 if gcs else 0.0
    out["gc_new_n"] = float(sum(any(k in n for k in ("new", "young", "scavenge", "parnew")) for n in names))
    out["gc_old_n"] = float(sum(("old" in n or "mixed" in n or "cms" in n or "mark" in n) and "full" not in n and "marksweep" not in n for n in names))
    out["gc_full_n"] = float(sum(("full" in n or "marksweep" in n) for n in names))
    out["gc_full_observed"] = 1.0 if out["gc_full_n"] > 0 else 0.0
    out["gc_rate_per_min"] = float(len(gcs) / (dur / 60.0)) if dur > 0 else float("nan")
    out["gc_full_rate_per_min"] = float(out["gc_full_n"] / (dur / 60.0)) if dur > 0 else float("nan")
    durs = [_f(x.get("durationSec")) for x in gcs if _f(x.get("durationSec")) is not None]
    pauses = [_f(x.get("sumOfPausesSec")) for x in gcs if _f(x.get("sumOfPausesSec")) is not None]
    longs = [_f(x.get("longestPauseSec")) for x in gcs if _f(x.get("longestPauseSec")) is not None]
    out["gc_pause_total_s"] = float(sum(durs)) if durs else float("nan")
    out["gc_pause_sum_pauses_s"] = float(sum(pauses)) if pauses else float("nan")
    out["gc_pause_max_s"] = float(max(longs)) if longs else float("nan")
    out["gc_pause_share"] = float(sum(durs) / dur) if durs and dur > 0 else float("nan")
    out["gc_metadata_cause_n"] = float(sum("metadata" in c for c in causes))
    out["gc_evacuation_cause_n"] = float(sum("evacuation" in c for c in causes))
    if gcs and start is not None:
        ts_gc = [_f(x.get("t")) for x in gcs if _f(x.get("t")) is not None]
        if ts_gc:
            out["gc_first_t_rel"] = float(min(ts_gc) - start)
            out["gc_last_t_rel"] = float(max(ts_gc) - start)
            out["gc_span_frac"] = float((max(ts_gc) - min(ts_gc)) / dur) if dur > 0 else float("nan")
        else:
            out["gc_first_t_rel"] = out["gc_last_t_rel"] = out["gc_span_frac"] = float("nan")
    else:
        out["gc_first_t_rel"] = out["gc_last_t_rel"] = out["gc_span_frac"] = float("nan")
    gpp = bundle.get("gcPhasePauses") or []
    gpp_durs = [_f(x.get("durationSec")) for x in gpp if isinstance(x, dict) and _f(x.get("durationSec")) is not None]
    out["gc_phase_n"] = float(len(gpp))
    out["gc_phase_pause_sum_s"] = float(sum(gpp_durs)) if gpp_durs else float("nan")
    out["gc_phase_pause_max_s"] = float(max(gpp_durs)) if gpp_durs else float("nan")

    # ObjectCountAfterGC -> H4-like features
    oc = bundle.get("objectCountAfterGc") or []
    oc = [x for x in oc if isinstance(x, dict)]
    out["h4_slices_n"] = float(len(oc))
    pts = []
    for x in oc:
        tv, nv = _f(x.get("t")), _f(x.get("totalCount"))
        if tv is not None and nv is not None and nv > 0:
            pts.append((tv, nv))
    if pts:
        pts.sort()
        tt = np.array([p[0] for p in pts], dtype=float)
        nn = np.array([p[1] for p in pts], dtype=float)
        out["h4_total_first"] = float(nn[0])
        out["h4_total_last"] = float(nn[-1])
        out["h4_total_delta"] = float(nn[-1] - nn[0])
        out["h4_total_rel"] = float((nn[-1] - nn[0]) / (abs(nn[0]) + 1e-6))
        if len(tt) >= 2:
            t_min = tt / 60.0
            idx = np.unique(np.linspace(0, len(t_min) - 1, min(len(t_min), 60)).astype(int))
            try:
                from scipy.stats import theilslopes
                slope_log, _, _, _ = theilslopes(np.log(nn[idx] + 1.0), t_min[idx], method="joint")
                out["h4_trend_log_per_window"] = float(slope_log * (dur / 60.0))
            except Exception:
                out["h4_trend_log_per_window"] = float("nan")
            half = max(1, len(nn) // 2)
            early = float(np.median(np.log(nn[:half] + 1.0)))
            late = float(np.median(np.log(nn[-half:] + 1.0)))
            out["h4_window_log_delta"] = float(late - early)
        else:
            out["h4_trend_log_per_window"] = out["h4_window_log_delta"] = float("nan")
    else:
        for k in ["h4_total_first", "h4_total_last", "h4_total_delta", "h4_total_rel",
                  "h4_trend_log_per_window", "h4_window_log_delta"]:
            out[k] = float("nan")

    # OldObjectSample summary
    old_s = bundle.get("oldSamples") or []
    old_s = [x for x in old_s if isinstance(x, dict)]
    out["old_samples_n"] = float(len(old_s))
    ages = [_f(x.get("objectAgeSec")) for x in old_s if _f(x.get("objectAgeSec")) is not None]
    out["old_samples_age_mean"] = float(np.mean(ages)) if ages else float("nan")
    out["old_samples_age_max"] = float(max(ages)) if ages else float("nan")
    out["old_samples_age_p90"] = float(np.quantile(ages, 0.9)) if ages else float("nan")
    out["old_samples_classes_distinct"] = float(len({str(x.get("objectClass")) for x in old_s if x.get("objectClass") is not None}))
    before = 0
    if start is not None:
        for x in old_s:
            at = _f(x.get("allocationTime"))
            if at is not None and at < start:
                before += 1
    out["old_samples_before_window_n"] = float(before)
    out["old_samples_per_min"] = float(len(old_s) / (dur / 60.0)) if dur > 0 else float("nan")

    # Load and allocation rate
    load = bundle.get("load") or []
    for src_key, pref in [("rps", "load_rps"), ("conc", "load_conc"), ("queue", "load_queue")]:
        tt, yy = _pairs(load, src_key)
        out.update(_series_feats(pref, tt, yy, dur))
    ar = bundle.get("allocRate") or []
    tt, yy = _pairs(ar, "mibps")
    out.update(_series_feats("alloc_rate", tt, yy, dur))

    # State counters
    st = bundle.get("stateStats") or []
    if st and isinstance(st[-1], dict):
        req = _f(st[-1].get("requests_total"))
        out["state_requests_total"] = req if req is not None else float("nan")
        out["state_requests_per_min"] = float(req / (dur / 60.0)) if req is not None and dur > 0 else float("nan")
    else:
        out["state_requests_total"] = out["state_requests_per_min"] = float("nan")
    return out


def main():
    t_start = time.time()
    waves = sorted([p for p in DETECTOR_ROOT.iterdir() if p.is_dir() and p.name.startswith("col_20261220_full_w")])
    if len(waves) != 18:
        print("WARNING: waves found:", len(waves), [w.name for w in waves])
    meta_rows, feature_rows, all_feature_names = [], [], []
    feature_name_set = []
    seen = set()
    for wi, wave in enumerate(waves, 1):
        for run_dir in sorted([p for p in wave.iterdir() if p.is_dir()]):
            fp_bundle = run_dir / "bundle.json"
            fp_result = run_dir / "result.json"
            fp_info = run_dir / "info.json"
            if not (fp_bundle.exists() and fp_result.exists() and fp_info.exists()):
                raise FileNotFoundError(run_dir)
            bundle = json.loads(fp_bundle.read_text(encoding="utf-8"))
            result = json.loads(fp_result.read_text(encoding="utf-8"))
            info = json.loads(fp_info.read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            folder = run_dir.name
            sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or folder)
            stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or "")
            label = 1 if stype == "leak" else 0
            if folder.startswith("BENIGN_"):
                src_group, analysis_source = "benign_pkg", "old_catalog"
            elif folder.startswith("LEAK_"):
                src_group, analysis_source = "leak_pkg", "old_catalog"
            elif folder.startswith("apps.metaspace."):
                src_group, analysis_source = "metaspace_pkg", "metaspace_pkg"
            elif folder.startswith("apps.nativemem."):
                src_group, analysis_source = "nativemem_pkg", "nativemem_pkg"
            elif folder.startswith("apps.newtests."):
                src_group, analysis_source = "newtests_pkg", "newtests_pkg"
            else:
                src_group, analysis_source = "other", "other"
            meta = {
                "sample_id": sid,
                "folder": folder,
                "wave": wave.name,
                "scenario_id": sid,
                "scenario_type": stype,
                "scenario_class": str(sc.get("scenario_class") or bundle.get("scenarioClass") or ""),
                "combination": str(sc.get("combination") or ""),
                "leak_types": ";".join(sc.get("leak_types") or []),
                "expected_memory_domain": ";".join(sc.get("expected_memory_domain") or []),
                "expected_growth_pattern": str(sc.get("expected_growth_pattern") or ""),
                "label": label,
                "label_name": "leak" if label else "benign",
                "source_group": src_group,
                "analysis_source": analysis_source,
                "family_id": str(sc.get("scenario_class") or bundle.get("scenarioClass") or "unknown"),
                "mechanism_id": str(sc.get("combination") or sc.get("scenario_class") or "unknown"),
            }
            meta_rows.append(meta)

            feats = {}
            m1d, nsegs = _m1d_features(bundle)
            feats.update(m1d)
            feats["m1d_segments_n"] = float(nsegs)
            an = extract_analytic_features(result)
            for c in ANALYTIC_FEATURE_COLUMNS:
                feats[c] = _nan(an.get(c))
            feats.update(_meta_native_result_features(result))
            feats.update(_bundle_features(bundle, result))
            feature_rows.append(feats)
            for k in feats:
                if k not in seen:
                    seen.add(k)
                    feature_name_set.append(k)
            if len(meta_rows) % 25 == 0:
                print(f"processed {len(meta_rows)} elapsed {time.time()-t_start:.1f}s", flush=True)

    meta_df = pd.DataFrame(meta_rows)
    feat_df = pd.DataFrame(feature_rows).reindex(columns=feature_name_set)
    # Numeric conversion; replace inf by NaN
    for c in feat_df.columns:
        feat_df[c] = pd.to_numeric(feat_df[c], errors="coerce")
    feat_df = feat_df.replace([np.inf, -np.inf], np.nan)
    full = pd.concat([meta_df.reset_index(drop=True), feat_df.reset_index(drop=True)], axis=1)
    assert len(full) == 228, len(full)
    assert full["sample_id"].is_unique
    feature_cols = list(feat_df.columns)
    # Leakage audit: feature names must not collide with metadata service fields.
    service_cols = list(meta_df.columns)
    overlap = sorted(set(feature_cols) & set(service_cols))
    assert not overlap, overlap
    # Atomic guard: only waves col_20261220_full_w* were read.
    full.to_csv(OUT_DIR / "dataset_228_all_features.csv", index=False)
    meta_df.to_csv(OUT_DIR / "dataset_228_service_fields.csv", index=False)
    full.to_parquet(OUT_DIR / "dataset_228_all_features.parquet", index=False)
    (OUT_DIR / "feature_columns.json").write_text(
        json.dumps({"all_features": feature_cols, "n_features": len(feature_cols),
                    "m1d_features": M1D_COLUMNS, "analytic_features": ANALYTIC_FEATURE_COLUMNS,
                    "waves": [w.name for w in waves]}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    checks = {
        "n_rows": int(len(full)),
        "n_features": len(feature_cols),
        "n_benign_label": int((full.label == 0).sum()),
        "n_leak_label": int((full.label == 1).sum()),
        "scenario_type_counts": full.scenario_type.value_counts().to_dict(),
        "source_group_counts": full.source_group.value_counts().to_dict(),
        "analysis_source_counts": full.analysis_source.value_counts().to_dict(),
        "family_count": int(full.family_id.nunique()),
        "mechanism_count": int(full.mechanism_id.nunique()),
        "feature_nan_fraction_overall": float(feat_df.isna().to_numpy().mean()),
        "n_features_all_nan": int(feat_df.isna().all().sum()),
        "n_features_with_any_nan": int(feat_df.isna().any().sum()),
        "service_feature_overlap": overlap,
        "waves": [w.name for w in waves],
        "runtime_s": round(time.time() - t_start, 1),
    }
    (OUT_DIR / "dataset_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
