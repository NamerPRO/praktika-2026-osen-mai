# -*- coding: utf-8 -*-
"""Telemetry validator + load-dominance + signal checks for the ABSTH corpus.

Reads ONLY the new waves col_absth_20261221_w01..w07 of the controlling-stake
corpus (apps.a_bullet_straight_to_the_heart_controlling_stake). Writes:
  data/absth_controlling_stake_20261221/
      collection_validation.json, load_dominance_checks.json,
      signal_checks.json, scenario_summary.csv
  reports/tables/absth_controlling_stake_20261221/ (same tables)

Validity is deliberately independent of G1.status: INSUFFICIENT / OLD_GEN /
DEGENERATE G1 is a valid state for this corpus. Only exit != 0, missing/broken
files, schemaVersion != 2, collectionErrors, request_errors > 0, OOM,
safety_stop, truncated recording/duration out of [1500, 2500], or empty base
telemetry arrays make a run invalid.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

EXP_DIR = Path(__file__).resolve().parent
ML_ROOT = EXP_DIR.parent
WORKSPACE = ML_ROOT.parent
DOK_ROOT = WORKSPACE.parent / "proof"
BATCH_ROOT = DOK_ROOT / "runs" / "v10_batches"
MANIFEST_PATH = DOK_ROOT / "a_bullet_straight_to_the_heart_controlling_stake" / "manifest.json"
PREFIX = "col_absth_20261221"
WAVES = [f"{PREFIX}_w{i:02d}" for i in range(1, 8)]
DATA_OUT = ML_ROOT / "data" / "absth_controlling_stake_20261221"
REPORT_TABLES = ML_ROOT / "reports" / "tables" / "absth_controlling_stake_20261221"
PKG = "apps.a_bullet_straight_to_the_heart_controlling_stake"


def wave_lists():
    w1 = ["HeapBenign01", "HeapBenign02", "HeapBenign03",
          "HeapLeak01", "HeapLeak02",
          "MetaBenign01", "MetaBenign02",
          "MetaLeak01", "MetaLeak02",
          "NativeBenign01", "NativeBenign02",
          "NativeLeak01", "NativeLeak02"]
    w2 = [f"HeapBenign{i:02d}" for i in range(4, 16)] + ["HeapLeak03"]
    w3 = [f"HeapLeak{i:02d}" for i in range(4, 16)] + ["MetaBenign03"]
    w4 = [f"MetaBenign{i:02d}" for i in range(4, 16)] + ["MetaLeak03"]
    w5 = [f"MetaLeak{i:02d}" for i in range(4, 16)] + ["NativeBenign03"]
    w6 = [f"NativeBenign{i:02d}" for i in range(4, 16)] + ["NativeLeak03"]
    w7 = [f"NativeLeak{i:02d}" for i in range(4, 16)]
    waves = [w1, w2, w3, w4, w5, w6, w7]
    assert [len(w) for w in waves] == [13, 13, 13, 13, 13, 13, 12]
    return waves


def fqcn(cls):
    return f"{PKG}.{cls}"


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _nan(v):
    x = _f(v)
    return float(x) if x is not None else float("nan")


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except Exception:
        return None


def g1_available(result):
    if not isinstance(result, dict):
        return 0.0
    g1 = ((result.get("channels") or {}).get("G1") or {})
    gamma = float((result.get("config") or {}).get("gamma", 0.25))
    hmax = _f(g1.get("hMaxR"))
    dhmin = _f(g1.get("deltaHMin"))
    status = str(g1.get("status") or "").upper()
    ok = (g1.get("seriesType") is not None
          and hmax is not None and hmax > 0
          and dhmin is not None and gamma * hmax - dhmin > 0
          and status in ("VALID", "DEGRADED"))
    return 1.0 if ok else 0.0


def series_stats(t, y, late_window_sec=600.0):
    t = np.asarray(t, dtype=float)
    y = np.asarray(y, dtype=float)
    m = np.isfinite(t) & np.isfinite(y)
    t, y = t[m], y[m]
    out = {
        "n": int(len(y)), "start_med": float("nan"), "end_med": float("nan"),
        "early_med": float("nan"), "late_med": float("nan"), "min": float("nan"),
        "max": float("nan"), "delta": float("nan"), "slope_per_min": float("nan"),
        "late_slope_per_min": float("nan"), "late_delta": float("nan"),
    }
    if len(y) == 0:
        return out
    order = np.argsort(t) if len(t) == len(y) else np.arange(len(y))
    t, y = t[order], y[order]
    n = len(y)
    k = min(30, max(3, n // 10))
    early = float(np.median(y[:k]))
    late = float(np.median(y[-k:]))
    out.update({
        "n": int(n),
        "start_med": float(np.median(y[:k])),
        "end_med": float(np.median(y[-k:])),
        "early_med": early, "late_med": late,
        "min": float(np.min(y)), "max": float(np.max(y)),
        "delta": float(late - early),
    })

    def slope(tt, yy):
        if len(yy) < 3 or len(np.unique(tt)) < 2:
            return float("nan")
        tm = (tt - tt[0]) / 60.0
        if len(yy) > 300:
            idx = np.unique(np.linspace(0, len(yy) - 1, 300).astype(int))
            tm, yy = tm[idx], yy[idx]
        try:
            return float(theilslopes(np.asarray(yy, float), np.asarray(tm, float)).slope)
        except Exception:
            return float("nan")

    out["slope_per_min"] = slope(t, y)
    t_end = float(t[-1])
    mask_late = t >= (t_end - late_window_sec)
    if int(mask_late.sum()) >= 3:
        out["late_slope_per_min"] = slope(t[mask_late], y[mask_late])
        yl = y[mask_late]
        kl = min(30, max(3, len(yl) // 5))
        out["late_delta"] = float(np.median(yl[-kl:]) - np.median(yl[:kl]))
    else:
        half = max(3, n // 3)
        out["late_slope_per_min"] = slope(t[-half:], y[-half:])
        out["late_delta"] = float(np.median(y[-half:]) - np.median(y[-2 * half:-half])) if n >= 2 * half else float("nan")
    return out


def _pairs(arr, key, tkey="t"):
    ts, ys = [], []
    for x in arr or []:
        if not isinstance(x, dict):
            continue
        tv, yv = _f(x.get(tkey)), _f(x.get(key))
        if tv is not None and yv is not None:
            ts.append(tv)
            ys.append(yv)
    if not ts:
        return np.array([]), np.array([])
    order = np.argsort(np.asarray(ts, dtype=float))
    return np.asarray(ts, dtype=float)[order], np.asarray(ys, dtype=float)[order]


def count_young_gc(bundle):
    gcs = [x for x in (bundle.get("gcCollections") or []) if isinstance(x, dict)]
    seen = set()
    rows = 0
    for i, x in enumerate(gcs):
        nm = str(x.get("name") or "").lower()
        if any(k in nm for k in ("new", "young", "scavenge", "parnew")):
            rows += 1
            gid = x.get("gcId")
            seen.add(gid if gid is not None else ("row", i))
    return len(seen) if seen else 0, rows


def compute_metrics(bundle):
    m = {}
    load = bundle.get("load") or []
    ar = bundle.get("allocRate") or []
    rps = [_f(x.get("rps")) for x in load if isinstance(x, dict)]
    conc = [_f(x.get("conc")) for x in load if isinstance(x, dict)]
    mib = [_f(x.get("mibps")) for x in ar if isinstance(x, dict)]
    rps = [x for x in rps if x is not None]
    conc = [x for x in conc if x is not None]
    mib = [x for x in mib if x is not None]
    m["mean_rps"] = float(np.mean(rps)) if rps else float("nan")
    m["mean_conc"] = float(np.mean(conc)) if conc else float("nan")
    m["mean_alloc_mibps"] = float(np.mean(mib)) if mib else float("nan")

    heap = [x for x in (bundle.get("heap") or []) if isinstance(x, dict)]
    th, yh = _pairs(heap, "heapUsedMiB")
    to, yo = _pairs(heap, "oldGenUsedMiB")
    hstat = series_stats(th, yh)
    ostat = series_stats(to, yo)
    m["heap_used_max_mib"] = hstat["max"]
    m["oldgen_start_med_mib"] = ostat["early_med"]
    m["oldgen_end_med_mib"] = ostat["late_med"]
    m["oldgen_delta_mib"] = ostat["delta"]
    m["oldgen_late_slope_mib_per_min"] = ostat["late_slope_per_min"]
    m["oldgen_full_slope_mib_per_min"] = ostat["slope_per_min"]
    m["oldgen_max_mib"] = ostat["max"]

    ms = bundle.get("metaspace") or []
    tm, ym = _pairs(ms, "usedMiB")
    if len(ym) == 0:
        tm, ym = _pairs(heap, "metaUsedMiB")
    mstat = series_stats(tm, ym)
    m["meta_start_med_mib"] = mstat["early_med"]
    m["meta_end_med_mib"] = mstat["late_med"]
    m["meta_delta_mib"] = mstat["delta"]
    m["meta_late_slope_mib_per_min"] = mstat["late_slope_per_min"]
    m["meta_max_mib"] = mstat["max"]
    cl = bundle.get("classLoading") or []
    tc, yc = _pairs(cl, "loadedClassCount")
    cstat = series_stats(tc, yc)
    m["loaded_start"] = cstat["early_med"]
    m["loaded_end"] = cstat["late_med"]
    m["loaded_delta"] = cstat["delta"]

    cont = [x for x in (bundle.get("container") or []) if isinstance(x, dict)]
    td, yd = _pairs(cont, "directMemoryMiB")
    tmp_, ymapped = _pairs(cont, "mappedMemoryMiB")
    db = bundle.get("directBuffers") or []
    tdb, ydb = _pairs(db, "memoryUsedMiB")
    if len(yd) == 0 and len(ydb) > 0:
        td, yd = tdb, ydb
    # align direct + mapped on container timeline (both normally present as numbers)
    if len(td) > 0 and len(tmp_) > 0:
        t_nat = td
        y_nat = yd + np.interp(td, tmp_, ymapped)
    elif len(td) > 0:
        t_nat, y_nat = td, yd
    elif len(ydb) > 0:
        t_nat, y_nat = tdb, ydb
    else:
        t_nat, y_nat = np.array([]), np.array([])
    nstat = series_stats(t_nat, y_nat)
    m["native_direct_start_mib"] = float(yd[0]) if len(yd) else float("nan")
    m["native_direct_end_mib"] = float(yd[-1]) if len(yd) else float("nan")
    m["native_mapped_end_mib"] = float(ymapped[-1]) if len(ymapped) else float("nan")
    m["native_db_last_mib"] = float(ydb[-1]) if len(ydb) else float("nan")
    m["native_total_start_mib"] = float(np.median(y_nat[:min(30, max(1, len(y_nat)))])) if len(y_nat) else float("nan")
    m["native_total_end_mib"] = float(np.median(y_nat[-min(30, max(1, len(y_nat))):])) if len(y_nat) else float("nan")
    m["native_delta_mib"] = nstat["delta"]
    m["native_max_mib"] = nstat["max"]
    m["native_late_slope_mib_per_min"] = nstat["late_slope_per_min"]

    # G1New After-GC live heap/old series: captures growth even when G1 keeps
    # retained survivors in the young generation instead of promoting to Old Gen.
    after_pts = []
    for g in bundle.get("gc") or []:
        if not isinstance(g, dict):
            continue
        if str(g.get("when") or "") != "After GC":
            continue
        nm = str(g.get("name") or "").lower()
        if not any(k in nm for k in ("g1new", "new", "young", "scavenge", "parnew")):
            continue
        tg = _f(g.get("t"))
        hg = _f(g.get("heapUsedMiB"))
        og = _f(g.get("oldUsedMiB"))
        if tg is not None and hg is not None:
            after_pts.append((tg, hg, og if og is not None else float("nan")))
    after_pts.sort(key=lambda z: z[0])
    m["n_g1new_after"] = float(len(after_pts))
    if after_pts:
        ah = np.array([p[1] for p in after_pts], dtype=float)
        ao = np.array([p[2] for p in after_pts], dtype=float)
        k = min(3, max(1, len(ah) // 2))
        m["g1new_after_heap_start_mib"] = float(np.median(ah[:k]))
        m["g1new_after_heap_end_mib"] = float(np.median(ah[-k:]))
        m["g1new_after_heap_delta_mib"] = float(np.median(ah[-k:]) - np.median(ah[:k]))
        ao_f = ao[np.isfinite(ao)]
        if len(ao_f):
            m["g1new_after_old_start_mib"] = float(np.median(ao_f[:min(3, len(ao_f))]))
            m["g1new_after_old_end_mib"] = float(np.median(ao_f[-min(3, len(ao_f)):]))
            m["g1new_after_old_delta_mib"] = float(m["g1new_after_old_end_mib"] - m["g1new_after_old_start_mib"])
        else:
            m["g1new_after_old_start_mib"] = m["g1new_after_old_end_mib"] = m["g1new_after_old_delta_mib"] = float("nan")
    else:
        for k in ("g1new_after_heap_start_mib", "g1new_after_heap_end_mib", "g1new_after_heap_delta_mib",
                  "g1new_after_old_start_mib", "g1new_after_old_end_mib", "g1new_after_old_delta_mib"):
            m[k] = float("nan")

    ngc_unique, ngc_rows = count_young_gc(bundle)
    m["n_young_gc"] = float(ngc_unique)
    m["n_young_gc_rows"] = float(ngc_rows)
    return m


def validate_one(spec, wave, batch_rows):
    cls = spec["class"]
    f = fqcn(cls)
    folder = f
    run_dir = BATCH_ROOT / wave / folder
    info_p = run_dir / "info.json"
    res_p = run_dir / "result.json"
    bun_p = run_dir / "bundle.json"
    info = load_json(info_p)
    result = load_json(res_p)
    bundle = load_json(bun_p)
    monitor = load_json(run_dir / "monitor.json") or {}
    brow = batch_rows.get(f) or batch_rows.get(cls) or {}
    reasons = []

    exit_code = brow.get("exit")
    if exit_code is None:
        # fallback: batch_summary missing -> try inferring failure
        reasons.append("missing_batch_summary_exit")
    elif int(exit_code) != 0:
        reasons.append(f"exit={exit_code}")

    if bundle is None:
        reasons.append("bundle_missing_or_unparsable")
    if result is None:
        reasons.append("result_missing_or_unparsable")
    if info is None:
        reasons.append("info_missing_or_unparsable")

    schema = bundle.get("schemaVersion") if isinstance(bundle, dict) else None
    if schema != 2:
        reasons.append(f"schemaVersion={schema}")

    rec = (bundle or {}).get("recording") or {}
    dur = _f(rec.get("durationSec"))
    start_s = _f(rec.get("startSec"))
    end_s = _f(rec.get("endSec"))
    if dur is None or end_s is None or start_s is None:
        reasons.append("recording_missing")
    else:
        if not (1500.0 <= dur <= 2500.0):
            reasons.append(f"duration_out_of_range={dur}")
        if end_s <= start_s:
            reasons.append("recording_end_le_start")

    dq = (result or {}).get("dataQuality") or {}
    coll_errors = list(dq.get("collectionErrors") or []) + list((bundle or {}).get("collectionErrors") or [])
    coll_warnings = list(dq.get("collectionWarnings") or []) + list((bundle or {}).get("collectionWarnings") or [])
    if coll_errors:
        reasons.append("collectionErrors")

    st = (bundle or {}).get("stateStats") or []
    req_total = None
    req_errors_vals = []
    for s in st:
        if not isinstance(s, dict):
            continue
        if s.get("requests_total") is not None:
            req_total = s.get("requests_total")
        if s.get("request_errors") is not None:
            req_errors_vals.append(int(s.get("request_errors") or 0))
    max_re_state = max(req_errors_vals) if req_errors_vals else None
    mon_re = monitor.get("max_request_errors")
    req_errors = max([x for x in (max_re_state, mon_re) if x is not None], default=None)
    if req_errors is None:
        reasons.append("request_errors_missing")
    elif req_errors != 0:
        reasons.append(f"request_errors={req_errors}")

    err_text = ""
    for fn in ("app.err.log", "app.out.log", "collector.err.log"):
        p = run_dir / fn
        if p.exists():
            try:
                err_text += "\n" + p.read_text(encoding="utf-8", errors="replace")
            except Exception:
                pass
    oom = bool(monitor.get("oom_observed"))
    if "OutOfMemoryError" in err_text or "java.lang.OutOfMemoryError" in err_text:
        oom = True
    if any(isinstance(s, dict) and (s.get("out_of_memory") or s.get("scenario_state") == "OOM") for s in st):
        oom = True
    if oom:
        reasons.append("OOM")

    safety = bool(monitor.get("safety_stop_observed"))
    if any(isinstance(s, dict) and (s.get("safety_stop") or s.get("scenario_state") == "STOPPED_SAFETY") for s in st):
        safety = True
    if "STOPPED_SAFETY" in err_text:
        safety = True
    if safety:
        reasons.append("safety_stop")

    # base arrays
    arr_sizes = {}
    for key in ("heap", "oldGenJmx", "metaspace", "classLoading", "container", "load",
                "allocRate", "gcCollections", "gc"):
        val = (bundle or {}).get(key)
        arr_sizes[key] = len(val) if isinstance(val, list) else None
        if not isinstance(val, list) or len(val) == 0:
            reasons.append(f"empty_{key}")
    for key in ("directBuffers", "oldSamples", "objectCountAfterGc"):
        val = (bundle or {}).get(key)
        arr_sizes[key] = len(val) if isinstance(val, list) else None
    direct_source = "none"
    if arr_sizes.get("directBuffers"):
        direct_source = "directBuffers"
    cont_first = ((bundle or {}).get("container") or [None])[0]
    if isinstance(cont_first, dict) and (_f(cont_first.get("directMemoryMiB")) is not None
                                         or _f(cont_first.get("mappedMemoryMiB")) is not None):
        direct_source = "directBuffers+container" if arr_sizes.get("directBuffers") else "container"
    if direct_source == "none":
        reasons.append("no_direct_telemetry_source")

    ngc_unique, ngc_rows = count_young_gc(bundle or {})
    if ngc_unique <= 0:
        reasons.append("no_young_gc")

    # bundle completeness: last heap/load sample close to recording end
    complete = False
    heap = (bundle or {}).get("heap") or []
    load = (bundle or {}).get("load") or []
    if heap and load and start_s is not None and dur is not None:
        last_heap_t = _f((heap[-1] or {}).get("t"))
        last_load_t = _f((load[-1] or {}).get("t"))
        need = max(1.0, dur * 0.8)
        if (len(heap) >= need and len(load) >= need
                and last_heap_t is not None and last_load_t is not None
                and last_heap_t >= start_s + dur - 15.0
                and last_load_t >= start_s + dur - 15.0):
            complete = True
    if not complete:
        reasons.append("bundle_incomplete_or_truncated")

    g1 = ((result or {}).get("channels") or {}).get("G1") or {}
    g1_status = g1.get("status")
    g1_series = g1.get("seriesType")
    g1_avail = g1_available(result or {})

    metrics = compute_metrics(bundle or {})
    metrics["g1_status"] = g1_status
    metrics["g1_series_type"] = g1_series
    metrics["g1_score_available"] = g1_avail

    row = {
        "sample_id": spec["scenario_id"],
        "class": cls,
        "fqcn": f,
        "folder": folder,
        "wave": wave,
        "domain": spec["domain"],
        "label": spec["label"],
        "exit": exit_code,
        "schemaVersion": schema,
        "bundle_ok": bundle is not None,
        "result_ok": result is not None,
        "info_ok": info is not None,
        "duration_sec": dur if dur is not None else float("nan"),
        "recording_start_sec": start_s if start_s is not None else float("nan"),
        "recording_end_sec": end_s if end_s is not None else float("nan"),
        "requests_total": req_total if req_total is not None else float("nan"),
        "request_errors": req_errors if req_errors is not None else float("nan"),
        "oom": int(oom), "safety_stop": int(safety),
        "collection_errors_n": len(coll_errors),
        "collection_warnings": ";".join(str(x) for x in coll_warnings),
        "n_heap": arr_sizes.get("heap"),
        "n_oldgen_jmx": arr_sizes.get("oldGenJmx"),
        "n_metaspace": arr_sizes.get("metaspace"),
        "n_classloading": arr_sizes.get("classLoading"),
        "n_container": arr_sizes.get("container"),
        "n_load": arr_sizes.get("load"),
        "n_allocrate": arr_sizes.get("allocRate"),
        "n_gc": arr_sizes.get("gc"),
        "n_gc_collections": arr_sizes.get("gcCollections"),
        "n_young_gc": ngc_unique,
        "n_directbuffers": arr_sizes.get("directBuffers"),
        "n_old_samples": arr_sizes.get("oldSamples"),
        "n_objectcount": arr_sizes.get("objectCountAfterGc"),
        "direct_source": direct_source,
        "bundle_complete": int(complete),
        "valid": int(len(reasons) == 0),
        "invalid_reasons": ";".join(reasons),
    }
    row.update(metrics)
    return row


def signal_check(row):
    domain = row["domain"]
    label = row["label"]
    reasons = []
    target_in_range = None
    if domain == "heap":
        if label == "leak":
            d_old = row["oldgen_delta_mib"]
            d_heap = row.get("g1new_after_heap_delta_mib", float("nan"))
            cands = [x for x in (d_old, d_heap) if isinstance(x, (int, float)) and math.isfinite(x)]
            d = max(cands) if cands else float("nan")
            ok = math.isfinite(d) and d >= 20.0
            target_in_range = bool(math.isfinite(d) and 22.0 <= d <= 65.0)
            reasons.append(f"heap_growth=max(oldgen_delta={d_old:.1f}, g1new_after_heap_delta={d_heap:.1f})={d:.1f}MiB (target 24-60), "
                           f"oldgen_late_slope={row['oldgen_late_slope_mib_per_min']:.2f}MiB/min")
        else:
            slope = row["oldgen_late_slope_mib_per_min"]
            ok = math.isfinite(slope) and slope < 1.0
            target_in_range = True
            reasons.append(f"oldgen_late_slope={slope:.2f}MiB/min (<1.0), oldgen_delta={row['oldgen_delta_mib']:.1f}MiB")
    elif domain == "metaspace":
        if label == "leak":
            dm = row["meta_delta_mib"]
            dc = row["loaded_delta"]
            ok = (math.isfinite(dm) and dm >= 7.0 and math.isfinite(dc) and dc >= 1800.0)
            target_in_range = bool(math.isfinite(dm) and 7.0 <= dm <= 42.0 and 1800.0 <= dc <= 10500.0)
            reasons.append(f"meta_delta={dm:.1f}MiB (target 8-40), loaded_delta={dc:.0f} (target 2000-10000)")
        else:
            slope = row["meta_late_slope_mib_per_min"]
            ok = math.isfinite(slope) and slope < 0.5
            target_in_range = True
            reasons.append(f"meta_late_slope={slope:.3f}MiB/min (<0.5), meta_delta={row['meta_delta_mib']:.1f}MiB")
    else:  # native
        if label == "leak":
            d = row["native_delta_mib"]
            mx = row["native_max_mib"]
            ok = math.isfinite(d) and d >= 20.0 and math.isfinite(mx) and mx <= 160.0
            target_in_range = bool(math.isfinite(d) and 22.0 <= d <= 100.0)
            reasons.append(f"native_delta={d:.1f}MiB (target 24-96), native_max={mx:.1f}MiB (<=160)")
        else:
            slope = row["native_late_slope_mib_per_min"]
            mx = row["native_max_mib"]
            ok = (math.isfinite(slope) and slope < 2.0 and math.isfinite(mx) and mx <= 160.0)
            target_in_range = True
            reasons.append(f"native_late_slope={slope:.2f}MiB/min (<2.0), native_max={mx:.1f}MiB (<=160)")
    heap_max = row["heap_used_max_mib"]
    if not (math.isfinite(heap_max) and heap_max < 400.0):
        ok = False
        reasons.append(f"heap_used_max={heap_max:.1f}MiB (>=400 safety guideline)")
    return bool(ok), "; ".join(reasons), target_in_range


def run_validation(write=True, verbose=False):
    manifest = load_json(MANIFEST_PATH) or []
    specs = {x["class"]: x for x in manifest}
    waves = wave_lists()
    rows = []
    batch_rows = {}
    for wi, wave_name in enumerate(WAVES, 1):
        summary = load_json(BATCH_ROOT / wave_name / "batch_summary.json") or {}
        for r in summary.get("rows") or []:
            if isinstance(r, dict) and r.get("scenario"):
                batch_rows[r["scenario"]] = r
                batch_rows[str(r["scenario"]).split(".")[-1]] = r
    for wi, wave in enumerate(waves, 1):
        wave_name = WAVES[wi - 1]
        for cls in wave:
            spec = specs.get(cls)
            if spec is None:
                rows.append({"sample_id": cls, "class": cls, "wave": wave_name, "valid": 0,
                             "invalid_reasons": "missing_in_manifest"})
                continue
            r = validate_one(spec, wave_name, batch_rows)
            sig_ok, sig_note, target_ok = signal_check(r)
            r["signal_ok"] = int(sig_ok)
            r["signal_note"] = sig_note
            r["signal_target_in_range"] = int(bool(target_ok)) if target_ok is not None else int(0)
            rows.append(r)
            if verbose:
                print(f"{r['sample_id']} valid={r['valid']} sig={r['signal_ok']} {r['invalid_reasons']} | {sig_note}", flush=True)

    df = pd.DataFrame(rows)
    valid_mask = df["valid"] == 1
    invalid_rows = df[~valid_mask][["sample_id", "class", "wave", "invalid_reasons"]].to_dict(orient="records")
    collection_validation = {
        "corpus": "absth_controlling_stake_20261221",
        "n_expected": 90, "n_runs": int(len(df)),
        "n_valid": int(valid_mask.sum()),
        "n_invalid": int((~valid_mask).sum()),
        "invalid_runs": invalid_rows,
        "schemaVersion_counts": {str(k): int(v) for k, v in df["schemaVersion"].value_counts(dropna=False).items()},
        "exit_counts": {str(k): int(v) for k, v in df["exit"].value_counts(dropna=False).items()},
        "duration_sec_min": float(df["duration_sec"].min()) if len(df) else None,
        "duration_sec_max": float(df["duration_sec"].max()) if len(df) else None,
        "duration_sec_median": float(df["duration_sec"].median()) if len(df) else None,
        "oom_count": int(df["oom"].sum()) if len(df) else 0,
        "safety_stop_count": int(df["safety_stop"].sum()) if len(df) else 0,
        "request_errors_nonzero": int((pd.to_numeric(df["request_errors"], errors="coerce").fillna(0) != 0).sum()),
        "collection_errors_nonzero": int((df["collection_errors_n"] > 0).sum()),
        "bundle_complete_count": int(df["bundle_complete"].sum()),
        "waves": {w: int((df["wave"] == w).sum()) for w in WAVES},
        "groups": {f"{d}_{l}": int(((df["domain"] == d) & (df["label"] == l)).sum())
                   for d in ("heap", "metaspace", "native") for l in ("benign", "leak")},
        "g1_status_counts": {str(k): int(v) for k, v in df["g1_status"].value_counts(dropna=False).items()},
        "g1_score_available": int((df["g1_score_available"] == 1).sum()),
        "direct_source_counts": {str(k): int(v) for k, v in df["direct_source"].value_counts(dropna=False).items()},
        "signal_ok_count": int(df["signal_ok"].sum()),
        "signal_not_ok": df[df["signal_ok"] == 0][["sample_id", "signal_note"]].to_dict(orient="records"),
        "validity_note": "G1 status INSUFFICIENT/OLD_GEN/DEGENERATE is valid for this corpus and never invalidates a run.",
    }

    # load dominance per domain
    dominance = {"rule": "min(mean benign) >= max(mean leak) per domain for mean RPS, mean conc, mean allocRate",
                 "domains": {}}
    all_dom_ok = True
    for dom in ("heap", "metaspace", "native"):
        sub = df[df["domain"] == dom]
        ben = sub[sub["label"] == "benign"]
        leak = sub[sub["label"] == "leak"]
        entry = {"n_benign": int(len(ben)), "n_leak": int(len(leak)), "metrics": {}}
        dom_ok = True
        for col, name in (("mean_rps", "rps"), ("mean_conc", "concurrency"), ("mean_alloc_mibps", "allocRate_mibps")):
            b_vals = pd.to_numeric(ben[col], errors="coerce")
            l_vals = pd.to_numeric(leak[col], errors="coerce")
            min_b = float(b_vals.min()) if len(b_vals) else float("nan")
            max_l = float(l_vals.max()) if len(l_vals) else float("nan")
            ok = bool(math.isfinite(min_b) and math.isfinite(max_l) and min_b >= max_l)
            dom_ok = dom_ok and ok
            entry["metrics"][name] = {
                "min_benign": min_b, "max_leak": max_l, "margin": float(min_b - max_l) if ok else float("nan"),
                "benign_argmin": str(ben.loc[b_vals.idxmin(), "sample_id"]) if len(b_vals) and b_vals.notna().any() else None,
                "leak_argmax": str(leak.loc[l_vals.idxmax(), "sample_id"]) if len(l_vals) and l_vals.notna().any() else None,
                "pass": ok,
            }
        entry["pass"] = dom_ok
        all_dom_ok = all_dom_ok and dom_ok
        dominance["domains"][dom] = entry
    dominance["all_pass"] = all_dom_ok

    signal_checks = {
        "n_scenarios": int(len(df)),
        "signal_ok": int(df["signal_ok"].sum()),
        "by_group": {},
        "rows": df[["sample_id", "class", "domain", "label", "signal_ok", "signal_target_in_range", "signal_note"]].to_dict(orient="records"),
    }
    for d in ("heap", "metaspace", "native"):
        for l in ("benign", "leak"):
            sub = df[(df["domain"] == d) & (df["label"] == l)]
            signal_checks["by_group"][f"{d}_{l}"] = {
                "n": int(len(sub)), "signal_ok": int(sub["signal_ok"].sum()),
                "target_in_range": int(sub["signal_target_in_range"].sum()),
                "target_range_note": "leak target: heap oldgen +24..60 MiB; metaspace +8..40 MiB and 2000..10000 classes; native +24..96 MiB; benign expected bounded/plateau",
            }

    if write:
        DATA_OUT.mkdir(parents=True, exist_ok=True)
        REPORT_TABLES.mkdir(parents=True, exist_ok=True)
        df.to_csv(DATA_OUT / "scenario_summary.csv", index=False, encoding="utf-8")
        df.to_csv(REPORT_TABLES / "scenario_summary.csv", index=False, encoding="utf-8")
        for name, obj in (("collection_validation.json", collection_validation),
                          ("load_dominance_checks.json", dominance),
                          ("signal_checks.json", signal_checks)):
            txt = json.dumps(obj, ensure_ascii=False, indent=2) + "\n"
            (DATA_OUT / name).write_text(txt, encoding="utf-8")
            (REPORT_TABLES / name).write_text(txt, encoding="utf-8")
    return {"rows": rows, "df": df, "collection_validation": collection_validation,
            "load_dominance": dominance, "signal_checks": signal_checks}


def main():
    res = run_validation(write=True, verbose=True)
    print(json.dumps(res["collection_validation"], ensure_ascii=False, indent=2))
    print(json.dumps(res["load_dominance"], ensure_ascii=False, indent=2))
    print(json.dumps(res["signal_checks"]["by_group"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
