#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validate and summarize the full collection of the extended load-matched corpus
a_bullet_load_matched_extended_20261223.

Reads all 150 bundles produced by tools/run_v10_batch.py under
runs/v10_batches/<wave>/<fqcn>/ and writes:
  full_analysis.json
  collection_validation.json
  EXT_COLLECTION_REPORT.md

No ML training or evaluation is performed: only descriptive statistics and
range overlap of measured load/memory/thread metrics between benign and leak.
"""
import argparse
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
CORPUS_ID = "a_bullet_load_matched_extended_20261223"
MANIFEST = ROOT / CORPUS_ID / "manifest.json"
WAVES_FILE = HERE / "waves.json"
PROGRESS_FILE = HERE / "progress.json"
BATCH_ROOT = ROOT / "runs" / "v10_batches"

THREAD_KEYS = [
    "t", "threadCount", "daemonThreadCount", "peakThreadCount", "startedThreadCount",
    "newCount", "runnableCount", "blockedCount", "waitingCount", "timedWaitingCount",
    "terminatedCount", "deadlockedCount", "monitorDeadlockedCount",
    "ownableDeadlockedCount", "blockedCountTotal", "blockedTimeMsTotal",
    "waitedCountTotal", "waitedTimeMsTotal", "cpuTimeTotalMs",
    "allocatedBytesTotal", "allocatedBytesMax",
]
SUPPORT_KEYS = ["threadMxBean", "threadContention", "threadCpuTime",
                "threadAllocatedBytes", "deadlockDetection"]
REQUIRED_ARTIFACTS = ["bundle.json", "raw_samples.jsonl", "result.json", "info.json",
                      "metadata.json", "app.jfr", "app.retention.jfr",
                      "app.err.log", "app.out.log", "collector.out.log"]


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_local():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def read_json(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def read_text(p):
    try:
        return Path(p).read_text(encoding="utf-8", errors="replace")
    except Exception:
        return ""


def rnd(x, nd=4):
    if x is None:
        return None
    if isinstance(x, float) and (math.isnan(x) or math.isinf(x)):
        return None
    return round(float(x), nd)


def mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return statistics.mean(vals) if vals else None


def median(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    return statistics.median(vals) if vals else None


def stat(vals, nd=4):
    vals = [v for v in vals if isinstance(v, (int, float)) and not isinstance(v, bool)]
    if not vals:
        return None
    return {
        "n": len(vals),
        "min": rnd(min(vals), nd),
        "median": rnd(statistics.median(vals), nd),
        "max": rnd(max(vals), nd),
        "mean": rnd(statistics.mean(vals), nd),
    }


def series_num(rows, key):
    out = []
    for r in rows or []:
        v = r.get(key) if isinstance(r, dict) else None
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            out.append(float(v))
    return out


def nonnull_count(rows, key):
    return sum(1 for r in rows or [] if isinstance(r, dict) and r.get(key) is not None)


def required_telemetry_check(bundle, required):
    """Return list of missing/invalid telemetry tokens for the scenario."""
    missing = []
    for tok in required or []:
        ok = True
        if tok == "threads":
            th = bundle.get("threads")
            ok = isinstance(th, list) and len(th) > 0
        elif tok == "threadSupport":
            ts = bundle.get("threadSupport")
            ok = isinstance(ts, dict) and all(k in ts for k in SUPPORT_KEYS)
        elif tok == "heap":
            h = bundle.get("heap")
            ok = isinstance(h, list) and len(h) > 0 and any(isinstance(r.get("heapUsedMiB"), (int, float)) for r in h)
        elif tok == "load":
            l = bundle.get("load")
            ok = isinstance(l, list) and len(l) > 0 and all(k in l[0] for k in ("rps", "conc", "queue"))
        elif tok == "allocRate":
            a = bundle.get("allocRate")
            ok = isinstance(a, list) and len(a) > 0 and any(isinstance(r.get("mibps"), (int, float)) for r in a)
        elif tok == "stateStats":
            s = bundle.get("stateStats")
            ok = isinstance(s, list) and len(s) > 0
        elif tok == "gc":
            ok = isinstance(bundle.get("gc"), list) and (len(bundle.get("gc")) > 0 or len(bundle.get("gcCollections") or []) > 0)
        elif tok == "metaspace":
            m = bundle.get("metaspace")
            ok = isinstance(m, list) and len(m) > 0 and any(isinstance(r.get("usedMiB"), (int, float)) for r in m)
        elif tok == "classLoading":
            cl = bundle.get("classLoading")
            ok = isinstance(cl, list) and len(cl) > 0
        elif tok == "directBuffers":
            db = bundle.get("directBuffers")
            ok = isinstance(db, list) and len(db) > 0
        elif tok == "container":
            ct = bundle.get("container")
            ok = isinstance(ct, list) and len(ct) > 0 and "directMemoryMiB" in ct[0] and "mappedMemoryMiB" in ct[0]
        else:
            ok = tok in bundle
        if not ok:
            missing.append(tok)
    return missing


def g1new_count(bundle):
    gc_cols = bundle.get("gcCollections") or []
    cnt = 0
    for g in gc_cols:
        name = str(g.get("name", "")).lower().replace(" ", "")
        if ("g1new" in name or "g1young" in name or "young" in name or "scavenge" in name):
            cnt += 1
    if gc_cols:
        return cnt
    # fallback: count After GC events? keep 0 if no gcCollections
    return 0


def validate_thread_series(bundle, issues):
    """Check presence/shape of bundle.threads and bundle.threadSupport."""
    th = bundle.get("threads")
    ts = bundle.get("threadSupport")
    if not isinstance(ts, dict):
        issues.append("threadSupport_missing")
        ts = {}
    else:
        for k in SUPPORT_KEYS:
            if not isinstance(ts.get(k), bool):
                issues.append(f"threadSupport_{k}_not_bool")
    if not isinstance(th, list) or not th:
        issues.append("threads_series_missing_or_empty")
        return ts, {}, {}
    n = len(th)
    if n < 1000:
        issues.append(f"threads_series_too_short:{n}")
    bad_keys = 0
    missing_counts = Counter()
    nonnull = Counter()
    for row in th:
        if not isinstance(row, dict):
            bad_keys += 1
            continue
        for k in THREAD_KEYS:
            if k not in row:
                missing_counts[k] += 1
            elif row[k] is not None:
                nonnull[k] += 1
    if bad_keys:
        issues.append(f"threads_rows_not_objects:{bad_keys}")
    if missing_counts:
        issues.append("threads_missing_keys:" + ",".join(sorted(missing_counts)))
    nn_frac = {k: round(nonnull[k] / max(1, n), 4) for k in THREAD_KEYS}
    # Availability consistency for optional metrics
    if ts.get("threadMxBean") is True:
        for k in ("threadCount", "daemonThreadCount", "peakThreadCount", "startedThreadCount",
                  "newCount", "runnableCount", "blockedCount", "waitingCount",
                  "timedWaitingCount", "terminatedCount"):
            if nn_frac.get(k, 0.0) < 0.5:
                issues.append(f"thread_metric_unexpectedly_null:{k}")
    if ts.get("deadlockDetection") is True:
        for k in ("deadlockedCount", "monitorDeadlockedCount", "ownableDeadlockedCount"):
            if nn_frac.get(k, 0.0) < 0.5:
                issues.append(f"deadlock_metric_unexpectedly_null:{k}")
    if ts.get("threadCpuTime") is True:
        if nn_frac.get("cpuTimeTotalMs", 0.0) < 0.5:
            issues.append("cpu_time_unexpectedly_null")
    elif ts.get("threadCpuTime") is False:
        if nonnull["cpuTimeTotalMs"] != 0:
            issues.append("cpu_time_nonnull_when_unsupported")
    if ts.get("threadAllocatedBytes") is True:
        for k in ("allocatedBytesTotal", "allocatedBytesMax"):
            if nn_frac.get(k, 0.0) < 0.5:
                issues.append(f"allocated_bytes_unexpectedly_null:{k}")
    elif ts.get("threadAllocatedBytes") is False:
        if nonnull["allocatedBytesTotal"] != 0 or nonnull["allocatedBytesMax"] != 0:
            issues.append("allocated_bytes_nonnull_when_unsupported")
    if ts.get("threadContention") is True:
        for k in ("blockedCountTotal", "blockedTimeMsTotal", "waitedCountTotal", "waitedTimeMsTotal"):
            if nn_frac.get(k, 0.0) < 0.5:
                issues.append(f"contention_metric_unexpectedly_null:{k}")
    elif ts.get("threadContention") is False:
        for k in ("blockedCountTotal", "blockedTimeMsTotal", "waitedCountTotal", "waitedTimeMsTotal"):
            if nonnull[k] != 0:
                issues.append(f"contention_metric_nonnull_when_unsupported:{k}")
    return ts, nn_frac, nonnull


def extract_thread_summary(th):
    out = {}
    keys = [k for k in THREAD_KEYS if k != "t"]
    for k in keys:
        vals = series_num(th, k)
        out[k] = {
            "first": rnd(vals[0], 4) if vals else None,
            "last": rnd(vals[-1], 4) if vals else None,
            "min": rnd(min(vals), 4) if vals else None,
            "max": rnd(max(vals), 4) if vals else None,
            "median": rnd(statistics.median(vals), 4) if vals else None,
            "n": len(vals),
        }
    tc = series_num(th, "threadCount")
    dcount = series_num(th, "daemonThreadCount")
    tstart = series_num(th, "startedThreadCount")
    out["deltas"] = {
        "thread_first": tc[0] if tc else None,
        "thread_last": tc[-1] if tc else None,
        "thread_peak": max(tc) if tc else None,
        "thread_delta_last": (tc[-1] - tc[0]) if tc else None,
        "thread_delta_peak": (max(tc) - tc[0]) if tc else None,
        "daemon_first": dcount[0] if dcount else None,
        "daemon_last": dcount[-1] if dcount else None,
        "daemon_peak": max(dcount) if dcount else None,
        "daemon_delta_peak": (max(dcount) - dcount[0]) if dcount else None,
        "started_first": tstart[0] if tstart else None,
        "started_last": tstart[-1] if tstart else None,
        "started_delta": (tstart[-1] - tstart[0]) if tstart else None,
        "deadlocked_max": max(series_num(th, "deadlockedCount"), default=None),
        "monitor_deadlocked_max": max(series_num(th, "monitorDeadlockedCount"), default=None),
        "blocked_max": max(series_num(th, "blockedCount"), default=None),
        "waiting_max": max(series_num(th, "waitingCount"), default=None),
        "timed_waiting_max": max(series_num(th, "timedWaitingCount"), default=None),
        "blocked_count_total_last": (series_num(th, "blockedCountTotal") or [None])[-1],
        "waited_count_total_last": (series_num(th, "waitedCountTotal") or [None])[-1],
        "blocked_time_ms_total_last": (series_num(th, "blockedTimeMsTotal") or [None])[-1],
        "waited_time_ms_total_last": (series_num(th, "waitedTimeMsTotal") or [None])[-1],
        "cpu_time_total_ms_last": (series_num(th, "cpuTimeTotalMs") or [None])[-1],
        "allocated_bytes_total_last": (series_num(th, "allocatedBytesTotal") or [None])[-1],
        "allocated_bytes_max_last": (series_num(th, "allocatedBytesMax") or [None])[-1],
    }
    return out


def check_thread_signature(sc, bundle, ts, th_sum, mech_last):
    """Return (ok, detail_string, metrics dict)."""
    sig = sc["expected_thread_signature"]
    d = th_sum.get("deltas", {})
    tc_peak_delta = d.get("thread_delta_peak")
    tc_last_delta = d.get("thread_delta_last")
    started_delta = d.get("started_delta")
    dead_max = d.get("deadlocked_max")
    waiting_max = d.get("waiting_max")
    metrics = {
        "expected": sig,
        "thread_delta_peak": tc_peak_delta,
        "thread_delta_last": tc_last_delta,
        "started_delta": started_delta,
        "deadlocked_max": dead_max,
        "monitor_deadlocked_max": d.get("monitor_deadlocked_max"),
        "waiting_max": waiting_max,
        "thread_peak": d.get("thread_peak"),
        "thread_last": d.get("thread_last"),
    }

    def is_zero(v):
        return v is not None and abs(v) < 1e-9

    if tc_peak_delta is None or tc_last_delta is None or started_delta is None:
        return False, "thread_series_insufficient", metrics

    if sig == "thread_count_growth":
        ok = (tc_peak_delta >= 30 and tc_last_delta >= 20 and started_delta >= 20)
        if dead_max not in (None, 0) and dead_max != 0:
            ok = False
        detail = (f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, "
                  f"started_delta={started_delta:.0f}, deadlocked_max={dead_max}")
        return ok, detail, metrics

    if sig == "thread_count_stable":
        ok = (tc_peak_delta <= 60 and abs(tc_last_delta) <= 50)
        if dead_max not in (None,) and dead_max != 0:
            ok = False
        detail = f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, deadlocked_max={dead_max}"
        return ok, detail, metrics

    if sig == "thread_count_bounded":
        ok = (tc_peak_delta <= 200 and tc_last_delta <= 160 and tc_peak_delta >= -5)
        if dead_max not in (None,) and dead_max != 0:
            ok = False
        # virtual-thread variants must show their own counters
        if sc["variant"] in ("VirtualThreadsFinishBounded",):
            ms = mech_last.get("VirtualThreadsFinishBounded") or {}
            if not isinstance(ms, dict) or not (ms.get("virtualStarted") or 0) > 0:
                ok = False
                metrics["mech_virtualStarted"] = ms.get("virtualStarted") if isinstance(ms, dict) else None
        detail = (f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, "
                  f"deadlocked_max={dead_max}, peak={d.get('thread_peak')}")
        return ok, detail, metrics

    if sig == "thread_count_bounded_started_growth":
        ok = (tc_peak_delta <= 200 and tc_last_delta <= 160 and tc_peak_delta >= -5)
        if dead_max not in (None,) and dead_max != 0:
            ok = False
        ms = mech_last.get("VirtualThreadsFinishStreamingParse") or {}
        vs = ms.get("virtualStarted") if isinstance(ms, dict) else None
        cp = ms.get("chunksProcessed") if isinstance(ms, dict) else None
        if not (isinstance(vs, (int, float)) and vs > 0 and isinstance(cp, (int, float)) and cp > 0):
            ok = False
        metrics["mech_virtualStarted"] = vs
        metrics["mech_chunksProcessed"] = cp
        detail = (f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, "
                  f"deadlocked_max={dead_max}, virtualStarted={vs}, chunksProcessed={cp}")
        return ok, detail, metrics

    if sig == "deadlock_count>=2":
        mon_max = d.get("monitor_deadlocked_max")
        ok = (dead_max is not None and dead_max >= 2 and mon_max is not None and mon_max >= 2)
        detail = f"deadlocked_max={dead_max}, monitor_deadlocked_max={mon_max}"
        return ok, detail, metrics

    if sig == "thread_count_bounded_pool_starved":
        ok = (tc_peak_delta <= 80 and tc_peak_delta >= -5 and abs(tc_last_delta) <= 40)
        if dead_max not in (None,) and dead_max != 0:
            ok = False
        ms = mech_last.get("ThreadPoolSelfSubmitStarve") or {}
        active = ms.get("activeCount") if isinstance(ms, dict) else None
        qdepth = ms.get("queueDepth") if isinstance(ms, dict) else None
        rejected = ms.get("rejected") if isinstance(ms, dict) else None
        psize = sc["params"].get("poolSize", 3)
        qcap = sc["params"].get("queueCapacity", 64)
        if not (isinstance(active, (int, float)) and active >= psize
                and isinstance(qdepth, (int, float)) and 0 <= qdepth <= qcap
                and (qdepth > 0 or (isinstance(rejected, (int, float)) and rejected > 0))):
            ok = False
        metrics.update({"mech_activeCount": active, "mech_queueDepth": qdepth,
                        "mech_rejected": rejected})
        detail = (f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, "
                  f"deadlocked_max={dead_max}, active={active}, queueDepth={qdepth}, rejected={rejected}")
        return ok, detail, metrics

    if sig == "thread_count_stable_queue_growth":
        ok = (tc_peak_delta <= 60 and abs(tc_last_delta) <= 50)
        if dead_max not in (None,) and dead_max != 0:
            ok = False
        loads = bundle.get("load") or []
        queues = series_num(loads, "queue")
        q_first = queues[0] if queues else None
        q_last = queues[-1] if queues else None
        q_max = max(queues) if queues else None
        if not (q_max is not None and q_max >= 100 and q_last is not None and q_first is not None
                and (q_max - q_first >= 50 or q_last - q_first >= 50)):
            ok = False
        metrics.update({"queue_first": q_first, "queue_last": q_last, "queue_max": q_max})
        detail = (f"delta_peak={tc_peak_delta:.0f}, delta_last={tc_last_delta:.0f}, "
                  f"deadlocked_max={dead_max}, queue_first={q_first}, queue_last={q_last}, queue_max={q_max}")
        return ok, detail, metrics

    if sig == "waiting_threads>=2_phaser_deadlock":
        ms = mech_last.get("PhaserCyclicBarrierDeadlock") or {}
        stuck = ms.get("stuckThreads") if isinstance(ms, dict) else None
        ok = (tc_peak_delta <= 60 and abs(tc_last_delta) <= 50
              and waiting_max is not None and waiting_max >= 2
              and (stuck == 2))
        if dead_max not in (None, 0) and dead_max != 0:
            ok = False
        metrics.update({"mech_stuckThreads": stuck})
        detail = (f"delta_peak={tc_peak_delta:.0f}, waiting_max={waiting_max}, "
                  f"deadlocked_max={dead_max}, mech_stuckThreads={stuck}")
        return ok, detail, metrics

    # unknown signature: treat as failure
    return False, f"unknown_signature:{sig}", metrics


def analyze_scenario(sc, wave, out_root):
    fqcn = sc["fqcn"]
    d = out_root / "runs" / "v10_batches" / wave["name"] / fqcn
    issues = []
    artifacts = {}
    for fn in REQUIRED_ARTIFACTS:
        p = d / fn
        ok = p.exists() and (p.stat().st_size > 0 if fn != "app.err.log" else p.exists())
        artifacts[fn] = {"exists": p.exists(), "size": p.stat().st_size if p.exists() else 0}
        if not ok:
            issues.append(f"missing_artifact:{fn}")
    raw_lines = 0
    rawp = d / "raw_samples.jsonl"
    if rawp.exists():
        try:
            with rawp.open("r", encoding="utf-8", errors="replace") as f:
                raw_lines = sum(1 for _ in f)
        except Exception:
            raw_lines = 0
    if rawp.exists() and raw_lines < 1000:
        issues.append(f"raw_samples_too_few:{raw_lines}")

    bundle = read_json(d / "bundle.json")
    result = read_json(d / "result.json")
    info = read_json(d / "info.json")
    meta = read_json(d / "metadata.json")
    if bundle is None:
        issues.append("bundle_unreadable")
        bundle = {}
    if result is None:
        issues.append("result_unreadable")
        result = {}
    if info is None:
        issues.append("info_unreadable")
    if meta is None:
        issues.append("metadata_unreadable")
    app_err = read_text(d / "app.err.log")
    app_out = read_text(d / "app.out.log")
    col_err = read_text(d / "collector.err.log")

    # schemaVersion / duration
    schema = bundle.get("schemaVersion")
    if schema != 2:
        issues.append(f"schemaVersion!=2:{schema}")
    rec = bundle.get("recording") or {}
    dur = rec.get("durationSec")
    if not isinstance(dur, (int, float)) or not (1500.0 <= float(dur) <= 2500.0):
        issues.append(f"duration_out_of_range:{dur}")

    # request errors
    state = bundle.get("stateStats") or []
    req_errors_vals = [r.get("request_errors") for r in state
                       if isinstance(r, dict) and isinstance(r.get("request_errors"), (int, float))]
    req_errors_max = max(req_errors_vals) if req_errors_vals else None
    if req_errors_max is None:
        issues.append("request_errors_missing")
    elif req_errors_max != 0:
        issues.append(f"request_errors={req_errors_max}")
    last_state = state[-1] if state and isinstance(state[-1], dict) else {}
    mech_last = last_state.get("mechanisms") if isinstance(last_state.get("mechanisms"), dict) else {}

    # collection errors (bundle + result dataQuality)
    ce_bundle = bundle.get("collectionErrors")
    if ce_bundle is None:
        issues.append("collectionErrors_missing")
    elif len(ce_bundle) != 0:
        issues.append(f"collectionErrors_bundle={len(ce_bundle)}")
    dq = (result.get("dataQuality") or {}) if isinstance(result, dict) else {}
    ce_result = dq.get("collectionErrors")
    if ce_result not in (None, []):
        issues.append(f"collectionErrors_result={len(ce_result) if isinstance(ce_result, list) else ce_result}")

    # OOM / safety_stop
    oom = ("OutOfMemoryError" in app_err) or ("OutOfMemoryError" in app_out)
    if oom:
        issues.append("OOM")
    safety_flag = any(isinstance(r, dict) and bool(r.get("safety_stop")) for r in state)
    safety_text = ("STOPPED_SAFETY" in app_out) or ("STOPPED_SAFETY" in app_err)
    if safety_flag or safety_text:
        issues.append("STOPPED_SAFETY")
    oom_flag = any(isinstance(r, dict) and bool(r.get("out_of_memory")) for r in state)
    if oom_flag:
        issues.append("out_of_memory_state")
    if "FATAL:" in app_err:
        issues.append("app_fatal_in_stderr")

    # thread series/support shape
    ts, nn_frac, nonnull = validate_thread_series(bundle, issues)
    th = bundle.get("threads") if isinstance(bundle.get("threads"), list) else []
    th_sum = extract_thread_summary(th)

    # required telemetry from manifest
    required = sc.get("required_telemetry") or []
    missing_req = required_telemetry_check(bundle, required)
    if missing_req:
        issues.append("required_telemetry_missing:" + ",".join(missing_req))

    # expected thread signature
    sig_ok, sig_detail, sig_metrics = check_thread_signature(sc, bundle, ts, th_sum, mech_last)
    if not sig_ok:
        issues.append(f"thread_signature_failed:{sig_detail}")

    # descriptive metrics
    heap = bundle.get("heap") or []
    heap_used = series_num(heap, "heapUsedMiB")
    oldgen = series_num(heap, "oldGenUsedMiB")
    meta_used = series_num(bundle.get("metaspace") or [], "usedMiB")
    meta_class = series_num(bundle.get("metaspace") or [], "classUsedMiB")
    cont = bundle.get("container") or []
    direct = series_num(cont, "directMemoryMiB")
    mapped = series_num(cont, "mappedMemoryMiB")
    memcur = series_num(cont, "memCurMiB")
    alloc = series_num(bundle.get("allocRate") or [], "mibps")
    loads = bundle.get("load") or []
    rps = series_num(loads, "rps")
    conc = series_num(loads, "conc")
    queues = series_num(loads, "queue")
    alloc_mean = mean(alloc)
    alloc_med = median(alloc)
    rps_mean = mean(rps)
    rps_med = median(rps)
    heap_peak = max(heap_used) if heap_used else None
    g1new = g1new_count(bundle)
    g1 = ((result.get("channels") or {}).get("G1") or {}) if isinstance(result, dict) else {}

    # availability counts per field
    n_th = len(th)
    avail = {
        "threadSupport": ts,
        "nonnull_fraction": nn_frac,
        "rows": n_th,
        "support_all_true": all(ts.get(k) is True for k in SUPPORT_KEYS) if ts else False,
    }

    rec_out = {
        "class": sc["class"],
        "fqcn": fqcn,
        "scenario_id": sc["scenario_id"],
        "group": sc["group"],
        "domain": sc["domain"],
        "label": sc["label"],
        "label_name": sc["label_name"],
        "scenario_type": sc["scenario_type"],
        "load_band": sc["load_band"],
        "variant": sc["variant"],
        "wave": wave["name"],
        "wave_num": wave["wave"],
        "base_port": wave["base_port"],
        "dir": str(d.relative_to(ROOT)),
        "valid": len(issues) == 0,
        "issues": issues,
        "artifacts": artifacts,
        "raw_samples_lines": raw_lines,
        "schemaVersion": schema,
        "durationSec": rnd(dur, 3),
        "request_errors": req_errors_max,
        "requests_total": last_state.get("requests_total"),
        "collectionErrors_bundle": ce_bundle,
        "collectionErrors_result": ce_result,
        "collectionWarnings": bundle.get("collectionWarnings"),
        "oom": oom,
        "safety_stop": safety_flag or safety_text,
        "app_err_lines": len([l for l in app_err.splitlines() if l.strip()]),
        "globalStatus": dq.get("globalStatus"),
        "g1_status": g1.get("status"),
        "g1_seriesType": g1.get("seriesType"),
        "g1_nGc_result": g1.get("nGc"),
        "g1new_count": g1new,
        "heap_peak_mib": rnd(heap_peak, 3),
        "heap_first_mib": rnd(heap_used[0], 3) if heap_used else None,
        "heap_last_mib": rnd(heap_used[-1], 3) if heap_used else None,
        "oldgen_peak_mib": rnd(max(oldgen), 3) if oldgen else None,
        "oldgen_last_mib": rnd(oldgen[-1], 3) if oldgen else None,
        "meta_first_mib": rnd(meta_used[0], 3) if meta_used else None,
        "meta_last_mib": rnd(meta_used[-1], 3) if meta_used else None,
        "meta_peak_mib": rnd(max(meta_used), 3) if meta_used else None,
        "meta_growth_mib": rnd(meta_used[-1] - meta_used[0], 3) if len(meta_used) >= 2 else None,
        "meta_class_growth_mib": rnd(meta_class[-1] - meta_class[0], 3) if len(meta_class) >= 2 else None,
        "direct_peak_mib": rnd(max(direct), 3) if direct else None,
        "direct_last_mib": rnd(direct[-1], 3) if direct else None,
        "mapped_peak_mib": rnd(max(mapped), 3) if mapped else None,
        "mapped_last_mib": rnd(mapped[-1], 3) if mapped else None,
        "memcur_peak_mib": rnd(max(memcur), 3) if memcur else None,
        "alloc_mibps_mean": rnd(alloc_mean, 4),
        "alloc_mibps_median": rnd(alloc_med, 4),
        "f6_mean": rnd(alloc_mean / 512.0, 6) if alloc_mean is not None else None,
        "f6_median": rnd(alloc_med / 512.0, 6) if alloc_med is not None else None,
        "rps_mean": rnd(rps_mean, 3),
        "rps_median": rnd(rps_med, 3),
        "conc_mean": rnd(mean(conc), 3),
        "queue_max": rnd(max(queues), 2) if queues else None,
        "queue_last": rnd(queues[-1], 2) if queues else None,
        "required_telemetry": required,
        "required_telemetry_missing": missing_req,
        "thread_support": ts,
        "thread_availability": avail,
        "thread_summary": th_sum,
        "thread_signature_expected": sc["expected_thread_signature"],
        "thread_signature_ok": sig_ok,
        "thread_signature_detail": sig_detail,
        "thread_signature_metrics": sig_metrics,
        "mechanism_stats_last": mech_last,
    }
    return rec_out


def agg(records):
    if not records:
        return {"n": 0}
    r = {
        "n": len(records),
        "valid": sum(1 for x in records if x["valid"]),
        "invalid": sum(1 for x in records if not x["valid"]),
        "labels": dict(Counter(x["label_name"] for x in records)),
        "groups": dict(Counter(x["group"] for x in records)),
        "domains": dict(Counter(x["domain"] for x in records)),
        "load_bands": dict(Counter(x["load_band"] for x in records)),
        "signature_ok": sum(1 for x in records if x["thread_signature_ok"]),
        "signature_fail": sum(1 for x in records if not x["thread_signature_ok"]),
        "heap_peak_mib": stat([x["heap_peak_mib"] for x in records], 3),
        "heap_last_mib": stat([x["heap_last_mib"] for x in records], 3),
        "oldgen_peak_mib": stat([x["oldgen_peak_mib"] for x in records], 3),
        "g1new_count": stat([x["g1new_count"] for x in records], 3),
        "alloc_mibps_mean": stat([x["alloc_mibps_mean"] for x in records], 4),
        "f6_mean": stat([x["f6_mean"] for x in records], 6),
        "rps_mean": stat([x["rps_mean"] for x in records], 3),
        "queue_max": stat([x["queue_max"] for x in records], 2),
        "meta_growth_mib": stat([x["meta_growth_mib"] for x in records], 3),
        "direct_peak_mib": stat([x["direct_peak_mib"] for x in records], 3),
        "mapped_peak_mib": stat([x["mapped_peak_mib"] for x in records], 3),
        "memcur_peak_mib": stat([x["memcur_peak_mib"] for x in records], 3),
        "thread_first": stat([x["thread_summary"]["deltas"]["thread_first"] for x in records], 3),
        "thread_last": stat([x["thread_summary"]["deltas"]["thread_last"] for x in records], 3),
        "thread_peak": stat([x["thread_summary"]["deltas"]["thread_peak"] for x in records], 3),
        "thread_delta_last": stat([x["thread_summary"]["deltas"]["thread_delta_last"] for x in records], 3),
        "thread_delta_peak": stat([x["thread_summary"]["deltas"]["thread_delta_peak"] for x in records], 3),
        "daemon_last": stat([x["thread_summary"]["deltas"]["daemon_last"] for x in records], 3),
        "daemon_peak": stat([x["thread_summary"]["deltas"]["daemon_peak"] for x in records], 3),
        "daemon_delta_peak": stat([x["thread_summary"]["deltas"]["daemon_delta_peak"] for x in records], 3),
        "started_delta": stat([x["thread_summary"]["deltas"]["started_delta"] for x in records], 3),
        "deadlocked_max": stat([x["thread_summary"]["deltas"]["deadlocked_max"] for x in records], 3),
        "blocked_max": stat([x["thread_summary"]["deltas"]["blocked_max"] for x in records], 3),
        "waiting_max": stat([x["thread_summary"]["deltas"]["waiting_max"] for x in records], 3),
        "timed_waiting_max": stat([x["thread_summary"]["deltas"]["timed_waiting_max"] for x in records], 3),
        "blocked_count_total_last": stat([x["thread_summary"]["deltas"]["blocked_count_total_last"] for x in records], 3),
        "waited_count_total_last": stat([x["thread_summary"]["deltas"]["waited_count_total_last"] for x in records], 3),
        "blocked_time_ms_total_last": stat([x["thread_summary"]["deltas"]["blocked_time_ms_total_last"] for x in records], 2),
        "waited_time_ms_total_last": stat([x["thread_summary"]["deltas"]["waited_time_ms_total_last"] for x in records], 2),
        "cpu_time_total_ms_last": stat([x["thread_summary"]["deltas"]["cpu_time_total_ms_last"] for x in records], 2),
        "allocated_bytes_total_last": stat([x["thread_summary"]["deltas"]["allocated_bytes_total_last"] for x in records], 0),
        "allocated_bytes_max_last": stat([x["thread_summary"]["deltas"]["allocated_bytes_max_last"] for x in records], 0),
    }
    for field, label in [
        ("cpu_nonnull_frac", "cpuTimeTotalMs"),
        ("alloc_total_nonnull_frac", "allocatedBytesTotal"),
        ("alloc_max_nonnull_frac", "allocatedBytesMax"),
        ("blocked_total_nonnull_frac", "blockedCountTotal"),
        ("waited_total_nonnull_frac", "waitedCountTotal"),
        ("deadlocked_nonnull_frac", "deadlockedCount"),
        ("thread_count_nonnull_frac", "threadCount"),
    ]:
        vals = [x["thread_availability"]["nonnull_fraction"].get(label) for x in records
                if isinstance(x["thread_availability"]["nonnull_fraction"].get(label), (int, float))]
        r[field] = stat(vals, 4)
    # support availability counts
    sup = {k: {"true": 0, "false": 0, "other": 0} for k in SUPPORT_KEYS}
    for x in records:
        ts = x.get("thread_support") or {}
        for k in SUPPORT_KEYS:
            v = ts.get(k)
            if v is True:
                sup[k]["true"] += 1
            elif v is False:
                sup[k]["false"] += 1
            else:
                sup[k]["other"] += 1
    r["threadSupport_counts"] = sup
    return r


def overlap_two(label_a, rows_a, label_b, rows_b, metrics):
    out = {}
    for key in metrics:
        va = [r[key] for r in rows_a if isinstance(r.get(key), (int, float))]
        vb = [r[key] for r in rows_b if isinstance(r.get(key), (int, float))]
        if not va or not vb:
            continue
        lo = max(min(va), min(vb))
        hi = min(max(va), max(vb))
        out[key] = {
            label_a: {"n": len(va), "min": rnd(min(va), 4), "median": rnd(median(va), 4),
                      "max": rnd(max(va), 4), "mean": rnd(mean(va), 4)},
            label_b: {"n": len(vb), "min": rnd(min(vb), 4), "median": rnd(median(vb), 4),
                      "max": rnd(max(vb), 4), "mean": rnd(mean(vb), 4)},
            "range_overlap": bool(lo <= hi),
            "overlap_interval": [rnd(lo, 4), rnd(hi, 4)],
        }
    return out


def build_report(analysis, validation, progress):
    L = []
    L.append("# EXT_COLLECTION_REPORT — полный сбор расширенного load-matched корпуса")
    L.append("")
    L.append(f"Корпус: `{CORPUS_ID}`; сценариев: {validation.get('found', 0)}/150; "
             f"сформировано: {analysis.get('generated_utc')} ({analysis.get('generated_local')}).")
    if progress:
        L.append(f"Сбор: статус `{progress.get('status')}`, старт `{progress.get('started_local')}` "
                 f"(`{progress.get('started_utc')}`), финиш `{progress.get('finished_local')}` "
                 f"(`{progress.get('finished_utc')}`), длительность {progress.get('elapsed_sec')} с.")
    L.append("")
    L.append("> Только описательная валидация и статистика; ML-модели не обучались и не оценивались.")
    L.append("")
    L.append("## 1. Валидация сбора")
    L.append("")
    L.append(f"- Найдено сценариев: **{validation.get('found')}/150**; валидных: **{validation.get('valid')}**, "
             f"невалидных: **{validation.get('invalid')}**.")
    L.append(f"- Волн: {validation.get('waves_found', 0)}/{validation.get('waves_expected', 12)}; "
             f"все волны ok: {validation.get('all_waves_ok')}.")
    L.append("- Критерии: `schemaVersion=2`; duration 1500–2500 с; `request_errors=0`; "
             "`collectionErrors` пуст; OOM/`STOPPED_SAFETY`=0; серия `threads` (21 поле на сэмпл) и "
             "top-level `threadSupport`; `required_telemetry` из манифеста; ожидаемая сигнатура потоков; "
             "наличие артефактов (`bundle.json`, `raw_samples.jsonl`, `result.json`, `info.json`, "
             "`metadata.json`, `app.jfr`, `app.retention.jfr`, логи).")
    L.append(f"- Артефакты: {validation.get('artifact_counts')}.")
    L.append(f"- Проблемы по типам: {validation.get('issues_by_type') or 'нет'}.")
    L.append("")
    L.append("### Доступность threadSupport (150 сценариев)")
    L.append("")
    L.append("| Флаг | true | false | other |")
    L.append("|---|---:|---:|---:|")
    for k, v in (validation.get("threadSupport_counts") or {}).items():
        L.append(f"| `{k}` | {v.get('true')} | {v.get('false')} | {v.get('other')} |")
    L.append("")
    nn = validation.get("nonnull_fraction_summary") or {}
    L.append("Доля непустых значений (из серии `threads`):")
    L.append("")
    L.append("| Поле | min | median | max |")
    L.append("|---|---:|---:|---:|")
    for k, v in nn.items():
        if v:
            L.append(f"| `{k}` | {v.get('min')} | {v.get('median')} | {v.get('max')} |")
    L.append("")
    L.append("### Проверка ожидаемых сигнатур потоков")
    L.append("")
    L.append("| Подпись | Всего | OK | Fail |")
    L.append("|---|---:|---:|---:|")
    for sig, cnt in sorted((analysis.get("signature_summary") or {}).items()):
        L.append(f"| `{sig}` | {cnt.get('total')} | {cnt.get('ok')} | {cnt.get('fail')} |")
    L.append("")
    inv = validation.get("invalid_scenarios") or []
    if inv:
        L.append("### Невалидные сценарии")
        L.append("")
        L.append("| Сценарий | Группа | Волна | Причины |")
        L.append("|---|---|---|---|")
        for x in inv[:100]:
            L.append(f"| `{x.get('class')}` | {x.get('group')} | {x.get('wave')} | "
                     f"{'; '.join(x.get('issues', []))} |")
        if len(inv) > 100:
            L.append(f"| ... | | | ещё {len(inv) - 100} |")
        L.append("")
    else:
        L.append("Невалидных сценариев нет: **150/150 валидны**.")
        L.append("")

    def table(title, obj):
        L.append(f"## {title}")
        L.append("")
        L.append("| Ключ | n | valid | heap peak med/max MiB | G1New min/med/max | "
                 "alloc mean med/max MiB/s | F6 med | RPS med | thread last med/max | "
                 "daemon last med/max | deadlocked max | sig OK/fail |")
        L.append("|---|---:|---:|---|---|---|---:|---:|---|---|---:|---|")
        for key, a in obj.items():
            if not isinstance(a, dict) or not a.get("n"):
                continue
            hp = a.get("heap_peak_mib") or {}
            gn = a.get("g1new_count") or {}
            al = a.get("alloc_mibps_mean") or {}
            rp = a.get("rps_mean") or {}
            f6 = a.get("f6_mean") or {}
            tl = a.get("thread_last") or {}
            dl = a.get("daemon_last") or {}
            dm = a.get("deadlocked_max") or {}
            L.append(
                f"| `{key}` | {a.get('n')} | {a.get('valid')} | "
                f"{hp.get('median')}/{hp.get('max')} | "
                f"{gn.get('min')}/{gn.get('median')}/{gn.get('max')} | "
                f"{al.get('median')}/{al.get('max')} | {f6.get('median')} | {rp.get('median')} | "
                f"{tl.get('median')}/{tl.get('max')} | {dl.get('median')}/{dl.get('max')} | "
                f"{dm.get('max')} | {a.get('signature_ok')}/{a.get('signature_fail')} |")
        L.append("")

    table("2. Сводка по группам", analysis.get("by_group") or {})
    table("3. Сводка по доменам", analysis.get("by_domain") or {})
    table("4. Сводка по меткам (label_name)", analysis.get("by_label_name") or {})
    table("5. Сводка по load_band", analysis.get("by_load_band") or {})
    table("6. Сводка по scenario_type", analysis.get("by_scenario_type") or {})

    L.append("## 7. Перекрытие benign/leak по измеренным метрикам")
    L.append("")
    L.append("Диапазоны (min..max, медиана) для доменов, где есть оба класса; "
             "`range_overlap` — пересекаются ли диапазоны.")
    L.append("")
    ov = analysis.get("overlap_by_domain") or {}
    metric_keys = ["heap_peak_mib", "g1new_count", "alloc_mibps_mean", "f6_mean", "rps_mean",
                   "thread_last", "daemon_last"]
    for dom, ent in sorted(ov.items()):
        L.append(f"### Домен `{dom}`")
        L.append("")
        L.append("| Метрика | benign min..max (med) | leak min..max (med) | overlap |")
        L.append("|---|---|---|---|")
        for mk in metric_keys:
            e = (ent or {}).get(mk)
            if not e:
                continue
            b, l = e.get("benign"), e.get("leak")
            L.append(f"| `{mk}` | {b.get('min')}..{b.get('max')} ({b.get('median')}) | "
                     f"{l.get('min')}..{l.get('max')} ({l.get('median')}) | "
                     f"{e.get('range_overlap')} {e.get('overlap_interval')} |")
        L.append("")
    if not ov:
        L.append("Нет доменов с обоими классами.")
        L.append("")

    L.append("## 8. Примечания")
    L.append("")
    L.append("- `ThreadStarvationSlowHandlers` (resource_exhaustion) намеренно снижает обработанный RPS "
             "и измеренный allocRate/F6; это ожидаемое поведение, а не load-дефект.")
    L.append("- Phaser-дедлок может не определяться `findDeadlockedThreads` (`deadlockedCount=0`) — "
             "ожидается `waitingCount` и счётчик механизма `stuckThreads=2`.")
    L.append("- Виртуальные потоки могут дать разовый ограниченный шаг `threadCount` до carrier-пула "
             "ForkJoinPool; это не монотонный рост (см. THREAD_METRICS.md).")
    L.append("- ML-модели не обучались и не оценивались; отчёт содержит только валидацию и описательную статистику.")
    L.append("")
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE))
    ap.add_argument("--manifest", default=str(MANIFEST))
    ap.add_argument("--waves", default=str(WAVES_FILE))
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    scenarios = manifest["scenarios"]
    by_fqcn = {s["fqcn"]: s for s in scenarios}
    waves_doc = json.loads(Path(args.waves).read_text(encoding="utf-8"))
    waves = waves_doc["waves"]
    wave_by_fqcn = {}
    for w in waves:
        for fq in w["fqcns"]:
            wave_by_fqcn[fq] = w

    records = []
    for sc in scenarios:
        w = wave_by_fqcn.get(sc["fqcn"])
        if w is None:
            continue
        records.append(analyze_scenario(sc, w, ROOT))
    missing_scenarios = [s["class"] for s in scenarios if s["fqcn"] not in wave_by_fqcn]

    # wave-level status
    wave_status = {}
    for w in waves:
        bdir = BATCH_ROOT / w["name"]
        bs = read_json(bdir / "batch_summary.json")
        wave_status[w["name"]] = {
            "wave": w["wave"],
            "size": w["size"],
            "dir_exists": bdir.exists(),
            "batch_summary_exists": bs is not None,
            "ok_count": bs.get("ok_count") if isinstance(bs, dict) else None,
            "total": bs.get("total") if isinstance(bs, dict) else None,
            "thread_leaks": w.get("thread_leaks"),
            "base_port": w.get("base_port"),
        }

    # aggregates
    by_group = {}
    for g in sorted({r["group"] for r in records}):
        by_group[g] = agg([r for r in records if r["group"] == g])
    by_domain = {}
    for d in sorted({r["domain"] for r in records}):
        by_domain[d] = agg([r for r in records if r["domain"] == d])
    by_label_name = {k: agg([r for r in records if r["label_name"] == k])
                     for k in ("benign", "leak")}
    by_scenario_type = {}
    for t in sorted({r["scenario_type"] for r in records}):
        by_scenario_type[t] = agg([r for r in records if r["scenario_type"] == t])
    by_load_band = {b: agg([r for r in records if r["load_band"] == b])
                    for b in ("low", "medium", "high")}
    by_domain_label_band = defaultdict(dict)
    for dom in sorted({r["domain"] for r in records}):
        for band in ("low", "medium", "high"):
            for lab in ("benign", "leak"):
                rows = [r for r in records if r["domain"] == dom and r["load_band"] == band
                        and r["label_name"] == lab]
                if rows:
                    by_domain_label_band[dom][f"{lab}_{band}"] = agg(rows)
    # overlap benign vs leak per domain and domain+band
    overlap_metrics = ["heap_peak_mib", "g1new_count", "alloc_mibps_mean", "f6_mean",
                       "rps_mean", "queue_max", "thread_last", "thread_peak", "daemon_last",
                       "deadlocked_max", "waiting_max", "blocked_max"]
    overlap_by_domain = {}
    overlap_by_domain_band = {}
    for dom in sorted({r["domain"] for r in records}):
        b = [r for r in records if r["domain"] == dom and r["label_name"] == "benign"]
        l = [r for r in records if r["domain"] == dom and r["label_name"] == "leak"]
        if b and l:
            overlap_by_domain[dom] = overlap_two("benign", b, "leak", l, overlap_metrics)
        for band in ("low", "medium", "high"):
            bb = [r for r in b if r["load_band"] == band]
            ll = [r for r in l if r["load_band"] == band]
            if bb and ll:
                overlap_by_domain_band.setdefault(dom, {})[band] = overlap_two(
                    "benign", bb, "leak", ll, overlap_metrics)
    overlap_overall = overlap_two("benign", [r for r in records if r["label_name"] == "benign"],
                                  "leak", [r for r in records if r["label_name"] == "leak"],
                                  overlap_metrics)

    # validation summary
    invalid = [r for r in records if not r["valid"]]
    issues_by_type = Counter()
    for r in records:
        for iss in r["issues"]:
            code = str(iss).split(":")[0]
            issues_by_type[code] += 1
    sig_summary = defaultdict(lambda: {"total": 0, "ok": 0, "fail": 0})
    for r in records:
        s = sig_summary[r["thread_signature_expected"]]
        s["total"] += 1
        if r["thread_signature_ok"]:
            s["ok"] += 1
        else:
            s["fail"] += 1
    artifact_counts = {}
    for fn in REQUIRED_ARTIFACTS:
        artifact_counts[fn] = sum(1 for r in records if r["artifacts"].get(fn, {}).get("exists"))
    support_counts = {k: {"true": 0, "false": 0, "other": 0} for k in SUPPORT_KEYS}
    for r in records:
        ts = r["thread_support"] or {}
        for k in SUPPORT_KEYS:
            if ts.get(k) is True:
                support_counts[k]["true"] += 1
            elif ts.get(k) is False:
                support_counts[k]["false"] += 1
            else:
                support_counts[k]["other"] += 1
    nn_fields = ["threadCount", "daemonThreadCount", "startedThreadCount", "deadlockedCount",
                 "blockedCountTotal", "waitedCountTotal", "cpuTimeTotalMs",
                 "allocatedBytesTotal", "allocatedBytesMax"]
    nn_summary = {}
    for k in nn_fields:
        vals = [r["thread_availability"]["nonnull_fraction"].get(k) for r in records
                if isinstance(r["thread_availability"]["nonnull_fraction"].get(k), (int, float))]
        nn_summary[k] = stat(vals, 4)
    all_waves_ok = all(v["batch_summary_exists"] and v["ok_count"] == v["total"]
                       for v in wave_status.values()) if wave_status else False
    validation = {
        "generated_utc": now_utc(),
        "generated_local": now_local(),
        "corpus_id": CORPUS_ID,
        "manifest": str(Path(args.manifest)),
        "waves_file": str(Path(args.waves)),
        "expected_total": len(scenarios),
        "found": len(records),
        "valid": len(records) - len(invalid),
        "invalid": len(invalid),
        "missing_scenarios": missing_scenarios,
        "criteria": [
            "schemaVersion == 2",
            "durationSec in [1500, 2500]",
            "request_errors == 0 (max over stateStats)",
            "bundle.collectionErrors == [] and result.dataQuality.collectionErrors empty",
            "no OOM / STOPPED_SAFETY / FATAL",
            "bundle.threads non-empty with 21 fields per sample, >=1000 samples",
            "bundle.threadSupport dict with 5 boolean flags; unavailable metrics null/NaN",
            "required_telemetry from manifest present in bundle",
            "expected_thread_signature validated per scenario",
            "required artifacts present (bundle/raw/result/info/metadata/app.jfr/app.retention.jfr/logs)",
        ],
        "waves_expected": len(waves),
        "waves_found": sum(1 for v in wave_status.values() if v["batch_summary_exists"]),
        "all_waves_ok": all_waves_ok,
        "wave_status": wave_status,
        "artifact_counts": artifact_counts,
        "issues_by_type": dict(sorted(issues_by_type.items())),
        "threadSupport_counts": support_counts,
        "nonnull_fraction_summary": nn_summary,
        "signature_summary": {k: dict(v) for k, v in sorted(sig_summary.items())},
        "invalid_scenarios": [
            {"class": r["class"], "scenario_id": r["scenario_id"], "group": r["group"],
             "wave": r["wave"], "issues": r["issues"]}
            for r in invalid
        ],
        "signature_failures": [
            {"class": r["class"], "expected": r["thread_signature_expected"],
             "detail": r["thread_signature_detail"]}
            for r in records if not r["thread_signature_ok"]
        ],
    }

    analysis = {
        "generated_utc": validation["generated_utc"],
        "generated_local": validation["generated_local"],
        "corpus_id": CORPUS_ID,
        "manifest": validation["manifest"],
        "waves": waves_doc.get("summary"),
        "total": len(records),
        "valid": validation["valid"],
        "invalid": validation["invalid"],
        "by_group": by_group,
        "by_domain": by_domain,
        "by_label_name": by_label_name,
        "by_scenario_type": by_scenario_type,
        "by_load_band": by_load_band,
        "by_domain_label_band": {k: v for k, v in by_domain_label_band.items()},
        "overlap_by_domain": overlap_by_domain,
        "overlap_by_domain_band": overlap_by_domain_band,
        "overlap_overall": overlap_overall,
        "signature_summary": {k: dict(v) for k, v in sorted(sig_summary.items())},
        "threadSupport_counts": support_counts,
        "nonnull_fraction_summary": nn_summary,
        "failures": validation["invalid_scenarios"],
        "records": records,
    }
    (out_dir / "full_analysis.json").write_text(
        json.dumps(analysis, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (out_dir / "collection_validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    progress = read_json(PROGRESS_FILE)
    report = build_report(analysis, validation, progress)
    (out_dir / "EXT_COLLECTION_REPORT.md").write_text(report, encoding="utf-8")
    print(f"ANALYZE_EXT found={len(records)}/150 valid={validation['valid']} invalid={validation['invalid']} "
          f"signature_fail={sum(1 for r in records if not r['thread_signature_ok'])}")
    print(f"threadSupport_counts={support_counts}")
    if validation["invalid"]:
        for x in validation["invalid_scenarios"][:20]:
            print("INVALID", x["class"], x["issues"])
    print(f"Wrote {out_dir / 'full_analysis.json'}, {out_dir / 'collection_validation.json'}, "
          f"{out_dir / 'EXT_COLLECTION_REPORT.md'}")


if __name__ == "__main__":
    main()
