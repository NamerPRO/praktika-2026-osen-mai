# -*- coding: utf-8 -*-
"""Heap-peak projection for pilot batches (own corpus only).

Uses the observed 300 s heap series/GC events + manifest retention targets to
project the 1800 s heap peak and a conservative worst-case bound for G1 with
-Xmx512m (young generation cap ~60% of heap = 307.2 MiB).
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCH_ROOT = ROOT / "runs" / "v10_batches"
G1_YOUNG_CAP_MIB = 0.60 * 512.0
SAFETY_MIB = 0.92 * 512.0
TARGET_PEAK_MIB = 400.0


def load_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def project(batch, out_name, extra_note=""):
    manifest = load_json(HERE / "manifest.json", {})
    by_fqcn = {s["fqcn"]: s for s in manifest.get("scenarios", [])}
    bdir = BATCH_ROOT / batch
    summ = load_json(bdir / "batch_summary.json", {})
    rows_out = []
    for srow in (summ.get("rows") or []):
        fqcn = srow["scenario"]
        sc = by_fqcn.get(fqcn, {})
        d = bdir / fqcn
        b = load_json(d / "bundle.json", {})
        heap = [h for h in b.get("heap", []) if isinstance(h.get("heapUsedMiB"), (int, float))]
        dur = b.get("recording", {}).get("durationSec") or 0.0
        t0 = heap[0]["t"] if heap else 0.0
        peak_h = max(heap, key=lambda h: h["heapUsedMiB"]) if heap else None
        peak_mib = peak_h["heapUsedMiB"] if peak_h else None
        t_peak = (peak_h["t"] - t0) if peak_h else None
        # GC events
        gcrows = b.get("gc", [])
        gcc = b.get("gcCollections", [])
        gc_names = {}
        for g in gcc:
            nm = str(g.get("name", "?"))
            gc_names[nm] = gc_names.get(nm, 0) + 1
        by_id = {}
        for r in gcrows:
            gid = r.get("gcId")
            if gid is None:
                continue
            by_id.setdefault(gid, {})[r.get("when")] = r
        eden_peaks = []
        live_after = []
        for gid, pair in sorted(by_id.items()):
            bef = pair.get("Before GC")
            aft = pair.get("After GC")
            if bef and aft and isinstance(bef.get("heapUsedMiB"), (int, float)) and isinstance(aft.get("heapUsedMiB"), (int, float)):
                eden_peaks.append(bef["heapUsedMiB"] - aft["heapUsedMiB"])
                live_after.append(aft["heapUsedMiB"])
        # mechanism stats final
        ss = b.get("stateStats", [])
        mechs = (ss[-1].get("mechanisms") if ss else {}) or {}
        domain = sc.get("domain")
        label = sc.get("label")
        params = sc.get("params", {})
        retained = None
        retained_at_end_target = 0.0
        if domain == "heap" and label == "leak":
            st = mechs.get("HeapLeakMech", {})
            retained = st.get("retainedMiB")
            tgt = float(params.get("retainMiB", 0.0))
            if batch == "col_absth_rev_pilot_20261222":
                # archived pilot v1 targets (pre-mitigation design): HeapLeak13=60, HeapLeak04=33
                short = fqcn.split(".")[-1]
                tgt = {"HeapLeak13": 60.0, "HeapLeak04": 33.0}.get(short, tgt)
        elif domain == "heap":
            tgt = 0.0
        elif domain == "metaspace":
            # Class objects + collections retained on heap; small allowance
            tgt = 0.0
        else:
            tgt = 0.0
        eff_retained = float(retained) if isinstance(retained, (int, float)) else 0.0
        if label == "leak" and domain != "heap":
            # class objects (<=9500 refs) or buffers (<=40 objects) are negligible vs 48 MiB scale;
            # use a 2 MiB conservative allowance
            eff_retained = min(2.0, 0.05 * dur)
            tgt_heap = 2.0
        elif label == "leak" and domain == "heap":
            if batch == "col_absth_rev_pilot_20261222":
                tgt_heap = float({"HeapLeak13": 60.0, "HeapLeak04": 33.0}.get(fqcn.split(".")[-1], params.get("retainMiB", 0.0)))
            else:
                tgt_heap = float(params.get("retainMiB", 0.0))
        else:
            tgt_heap = 0.0
        remaining = max(0.0, tgt_heap - eff_retained)
        baseline_after = max(live_after) if live_after else (min(h["heapUsedMiB"] for h in heap) if heap else 0.0)
        # empirical projection: assume same G1 Eden/peak regime as observed at 300 s, add remaining retention
        proj_emp = (peak_mib + remaining) if peak_mib is not None else None
        # conservative bound: G1 max young cap + full target heap retention + live baseline/overhead allowance
        proj_bound = G1_YOUNG_CAP_MIB + tgt_heap + max(10.0, baseline_after - eff_retained + 4.0)
        row = {
            "fqcn": fqcn,
            "scenario_id": sc.get("scenario_id"),
            "domain": domain,
            "label": label,
            "exit": srow.get("exit"),
            "duration_sec": round(dur, 2),
            "heap_peak_observed_mib": round(peak_mib, 2) if peak_mib is not None else None,
            "t_peak_sec": round(t_peak, 1) if t_peak is not None else None,
            "g1_new_count": gc_names.get("G1New", 0),
            "gc_names": gc_names,
            "eden_garbage_peak_mib": round(max(eden_peaks), 2) if eden_peaks else None,
            "live_after_gc_max_mib": round(max(live_after), 2) if live_after else None,
            "heap_retention_target_mib": tgt_heap,
            "heap_retention_at_300s_mib": eff_retained if domain == "heap" else None,
            "remaining_retention_mib": round(remaining, 2),
            "projected_1800s_peak_empirical_mib": round(proj_emp, 2) if proj_emp is not None else None,
            "projected_1800s_peak_conservative_bound_mib": round(proj_bound, 2),
            "g1_young_cap_mib": G1_YOUNG_CAP_MIB,
            "safety_threshold_mib": SAFETY_MIB,
            "target_peak_mib": TARGET_PEAK_MIB,
            "margin_bound_to_400_mib": round(TARGET_PEAK_MIB - proj_bound, 2),
            "margin_bound_to_safety_mib": round(SAFETY_MIB - proj_bound, 2),
            "targets": {
                "heap": {"retainMiB": params.get("retainMiB")} if domain == "heap" and label == "leak" else None,
                "meta": {"targetMetaMiB": params.get("targetMetaMiB"), "targetClasses": params.get("targetClasses"),
                         "payloadBytes": params.get("payloadBytes")} if domain == "metaspace" and label == "leak" else None,
                "native": {"totalMiB": params.get("totalMiB"), "chunkBytes": params.get("chunkBytes")} if domain == "native" and label == "leak" else None,
            },
            "mechanisms_last": mechs,
        }
        rows_out.append(row)
    worst = max(rows_out, key=lambda r: r["projected_1800s_peak_conservative_bound_mib"]) if rows_out else None
    max_obs = max(rows_out, key=lambda r: (r["heap_peak_observed_mib"] or 0)) if rows_out else None
    out = {
        "batch": batch,
        "analyzed_at_utc": datetime.now(timezone.utc).isoformat(),
        "assumptions": {
            "g1_young_cap_mib": G1_YOUNG_CAP_MIB,
            "safety_threshold_mib": SAFETY_MIB,
            "empirical_projection": "observed 300 s heap peak + remaining heap retention target (assumes same G1 young/peak regime; no growth of young cap beyond observed)",
            "conservative_bound": "G1 max young cap (60% of 512 MiB = 307.2) + full heap retention target + baseline/overhead allowance (>=10 MiB)",
            "decision_rule": "proceed if conservative bound < 400 MiB with margin >= 20 MiB; otherwise reduce churn/retention and re-pilot",
        },
        "note": extra_note,
        "worst_conservative_bound": worst,
        "highest_observed_peak": max_obs,
        "rows": rows_out,
    }
    (HERE / out_name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("PEAK PROJECTION %s: worst_bound=%.1f MiB (%s) max_observed=%.1f MiB (%s) margin_to_400=%.1f" % (
        batch,
        worst["projected_1800s_peak_conservative_bound_mib"] if worst else -1,
        worst["fqcn"].split(".")[-1] if worst else "?",
        max_obs["heap_peak_observed_mib"] if max_obs else -1,
        max_obs["fqcn"].split(".")[-1] if max_obs else "?",
        worst["margin_bound_to_400_mib"] if worst else -1))
    for r in rows_out:
        print("  %-16s %-9s %-6s obsPeak=%6.1f EdenGarbage=%6.1f target=%4.1f remain=%5.1f projEmp=%6.1f bound=%6.1f margin400=%5.1f G1New=%d" % (
            r["fqcn"].split(".")[-1], r["domain"], r["label"], r["heap_peak_observed_mib"] or 0,
            r["eden_garbage_peak_mib"] or 0, r["heap_retention_target_mib"], r["remaining_retention_mib"],
            r["projected_1800s_peak_empirical_mib"] or 0, r["projected_1800s_peak_conservative_bound_mib"],
            r["margin_bound_to_400_mib"], r["g1_new_count"]))
    return out


if __name__ == "__main__":
    if len(sys.argv) >= 3:
        project(sys.argv[1], sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "")
    else:
        project("col_absth_rev_pilot_20261222", "heap_peak_projection_pilot1.json",
                "pilot v1 (pre-mitigation): leak band 2.85-3.93 MiB/s, heap retention up to 60 MiB")
        project("col_absth_rev_pilot2_20261222", "heap_peak_projection_pilot2.json",
                "pilot v2 (post-mitigation): leak band 2.54-3.09 MiB/s, heap retention up to 48 MiB")
