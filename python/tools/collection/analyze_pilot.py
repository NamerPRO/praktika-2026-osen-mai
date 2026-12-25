# -*- coding: utf-8 -*-
"""Summarize the smoke or pilot batch of this corpus (own directories only).

Checks: exit=0, schema=2, request_errors=0, collectionErrors empty, no OOM,
heap peak < 400 MiB, allocRate bands (reverse-F6), GC counts, retention deltas.
"""
import json
import math
import statistics
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def main():
    batch = sys.argv[1] if len(sys.argv) > 1 else "col_absth_rev_pilot_20261222"
    out_name = sys.argv[2] if len(sys.argv) > 2 else "pilot_analysis.json"
    bdir = ROOT / "runs" / "v10_batches" / batch
    manifest = load_json(HERE / "manifest.json", {})
    meta_by_fqcn = {s["fqcn"]: s for s in manifest.get("scenarios", [])}
    summ = load_json(bdir / "batch_summary.json", {})
    exit_by_fqcn = {r["scenario"]: r for r in summ.get("rows", [])} if isinstance(summ, dict) else {}

    rows = []
    for fqcn in sorted(exit_by_fqcn.keys()):
        d = bdir / fqcn
        sc = meta_by_fqcn.get(fqcn, {})
        b = load_json(d / "bundle.json", {})
        r = load_json(d / "result.json", {})
        info = load_json(d / "info.json", {})
        srow = exit_by_fqcn[fqcn]
        alloc = [float(x["mibps"]) for x in b.get("allocRate", []) if isinstance(x.get("mibps"), (int, float))]
        mean_alloc = statistics.mean(alloc) if alloc else None
        med_alloc = statistics.median(alloc) if alloc else None
        gc_names = {}
        for g in b.get("gcCollections", []):
            nm = str(g.get("name", "?"))
            gc_names[nm] = gc_names.get(nm, 0) + 1
        g1_new = sum(v for k, v in gc_names.items() if "new" in k.lower() or "young" in k.lower())
        heap = [h.get("heapUsedMiB") for h in b.get("heap", []) if isinstance(h.get("heapUsedMiB"), (int, float))]
        peak_heap = max(heap) if heap else None
        meta = b.get("metaspace", [])
        mu = [m.get("usedMiB") for m in meta if isinstance(m.get("usedMiB"), (int, float))]
        mc = [m.get("classUsedMiB") for m in meta if isinstance(m.get("classUsedMiB"), (int, float))]
        cont = b.get("container", [])
        direct = [c.get("directMemoryMiB") for c in cont if isinstance(c.get("directMemoryMiB"), (int, float))]
        mapped = [c.get("mappedMemoryMiB") for c in cont if isinstance(c.get("mappedMemoryMiB"), (int, float))]
        memcur = [c.get("memCurMiB") for c in cont if isinstance(c.get("memCurMiB"), (int, float))]
        ss = b.get("stateStats", [])
        last = ss[-1] if ss else {}
        logs_oom = False
        for name in ("app.err.log", "app.out.log", "collector.err.log"):
            lp = d / name
            if lp.exists():
                t = lp.read_text(encoding="utf-8", errors="replace")
                if "OutOfMemoryError" in t:
                    logs_oom = True
        g1 = (r.get("channels") or {}).get("G1", {}) if isinstance(r, dict) else {}
        rec = b.get("recording", {}) or {}
        row = {
            "fqcn": fqcn,
            "scenario_id": sc.get("scenario_id"),
            "domain": sc.get("domain"),
            "label": sc.get("label"),
            "exit": srow.get("exit"),
            "batch_ok_field": srow.get("ok"),
            "batch_reasons": srow.get("reasons"),
            "schemaVersion": b.get("schemaVersion"),
            "duration_sec": round(rec.get("durationSec"), 3) if isinstance(rec.get("durationSec"), (int, float)) else None,
            "alloc_samples": len(alloc),
            "mean_alloc_mibps": round(mean_alloc, 4) if mean_alloc is not None else None,
            "median_alloc_mibps": round(med_alloc, 4) if med_alloc is not None else None,
            "max_alloc_mibps": round(max(alloc), 4) if alloc else None,
            "mean_f6": round(mean_alloc / 512.0, 6) if mean_alloc is not None else None,
            "first_alloc_mibps": round(alloc[0], 3) if alloc else None,
            "g1_new_count": g1_new,
            "gc_names": gc_names,
            "det_g1_status": g1.get("status"),
            "det_g1_nGc": g1.get("nGc"),
            "globalStatus": (r.get("dataQuality") or {}).get("globalStatus") if isinstance(r, dict) else None,
            "collectionErrors_bundle": b.get("collectionErrors"),
            "collectionErrors_result": (r.get("dataQuality") or {}).get("collectionErrors") if isinstance(r, dict) else None,
            "requests_total": last.get("requests_total"),
            "request_errors": last.get("request_errors"),
            "heap_peak_mib": round(peak_heap, 2) if peak_heap is not None else None,
            "meta_start_mib": round(mu[0], 2) if mu else None,
            "meta_end_mib": round(mu[-1], 2) if mu else None,
            "meta_delta_mib": round(mu[-1] - mu[0], 2) if len(mu) >= 2 else None,
            "meta_class_delta_mib": round(mc[-1] - mc[0], 2) if len(mc) >= 2 else None,
            "direct_end_mib": round(direct[-1], 2) if direct else None,
            "mapped_end_mib": round(mapped[-1], 2) if mapped else None,
            "offheap_end_mib": round((direct[-1] if direct else 0) + (mapped[-1] if mapped else 0), 2) if (direct or mapped) else None,
            "memcur_peak_mib": round(max(memcur), 2) if memcur else None,
            "logs_oom": logs_oom,
            "mechanisms_last": last.get("mechanisms"),
            "bundle_path": str((d / "bundle.json").relative_to(ROOT)).replace("\\", "/"),
        }
        # target progress
        params = sc.get("params", {})
        if sc.get("label") == "leak":
            if sc.get("domain") == "heap":
                st = (last.get("mechanisms") or {}).get("HeapLeakMech", {})
                row["target_check"] = {"retainedMiB": st.get("retainedMiB"), "targetMiB": params.get("retainMiB")}
            elif sc.get("domain") == "metaspace":
                st = (last.get("mechanisms") or {}).get("MetaLeakMech", {})
                row["target_check"] = {"definedClasses": st.get("definedClasses"), "targetClasses": params.get("targetClasses"),
                                       "schedule": params.get("schedule")}
            else:
                st = (last.get("mechanisms") or {}).get("NativeLeakMech", {})
                row["target_check"] = {"totalMiB": st.get("totalMiB"), "targetMiB": params.get("totalMiB"),
                                       "directMiB": st.get("directMiB"), "mappedMiB": st.get("mappedMiB")}
        rows.append(row)

    ok_flags = []
    for x in rows:
        problems = []
        if x["exit"] != 0:
            problems.append("exit=%s" % x["exit"])
        if x["schemaVersion"] != 2:
            problems.append("schema=%s" % x["schemaVersion"])
        if x["request_errors"] != 0:
            problems.append("request_errors=%s" % x["request_errors"])
        if x["collectionErrors_bundle"]:
            problems.append("bundle collectionErrors")
        if x["collectionErrors_result"]:
            problems.append("result collectionErrors")
        if x["logs_oom"]:
            problems.append("OOM log")
        if x["heap_peak_mib"] is None or x["heap_peak_mib"] >= 400.0:
            problems.append("heap_peak=%s" % x["heap_peak_mib"])
        x["smoke_problems"] = problems
        ok_flags.append(not problems)

    out = {
        "batch": batch,
        "analyzed_at_utc": datetime.now(timezone.utc).isoformat(),
        "scenarios": rows,
        "all_hard_checks_pass": all(ok_flags),
        "notes": "G1 INSUFFICIENT/DEGRADED is not a failure; pilot duration is short, full runs use 1800 s.",
    }
    (HERE / out_name).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("BATCH %s: scenarios=%d hard_checks_pass=%s" % (batch, len(rows), out["all_hard_checks_pass"]))
    for x in rows:
        print("- %-16s %-9s %-6s exit=%s dur=%.1f alloc(mean=%.3f med=%.3f F6=%.5f) G1New=%d heapPeak=%.1f metaDelta=%s offheap=%s reqErr=%s probs=%s" % (
            x["fqcn"].split(".")[-1], x["domain"], x["label"], x["exit"], x["duration_sec"] or 0,
            x["mean_alloc_mibps"] or 0, x["median_alloc_mibps"] or 0, x["mean_f6"] or 0,
            x["g1_new_count"], x["heap_peak_mib"] or 0, x["meta_delta_mib"], x["offheap_end_mib"],
            x["request_errors"], x["smoke_problems"]))
        if x.get("target_check"):
            print("    target: %s  mechanisms=%s" % (x["target_check"], x["mechanisms_last"]))
    # benign/leak bands
    for dom in ("heap", "metaspace", "native"):
        ben = [x["mean_alloc_mibps"] for x in rows if x["domain"] == dom and x["label"] == "benign"]
        leak = [x["mean_alloc_mibps"] for x in rows if x["domain"] == dom and x["label"] == "leak"]
        if ben and leak:
            print("  band %-9s benign=%s leak=%s separated=%s" % (dom, ben, leak, min(leak) > max(ben)))


if __name__ == "__main__":
    main()
