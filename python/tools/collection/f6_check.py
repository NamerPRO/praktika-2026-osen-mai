# -*- coding: utf-8 -*-
"""Compute the reverse-F6 check and telemetry summary from validated bundles.

F6 = mean(allocRateMiBps over recording samples) / 512 (Xmx 512 MiB).
PASS criterion per domain: min(meanF6 of leak scenarios) > max(meanF6 of benign).
No ML models are trained or evaluated here.
"""
import json
import math
import statistics
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def load_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def pct(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    if len(s) == 1:
        return s[0]
    pos = (len(s) - 1) * q
    lo = int(math.floor(pos))
    hi = int(math.ceil(pos))
    if lo == hi:
        return s[lo]
    return s[lo] + (s[hi] - s[lo]) * (pos - lo)


def fmt_stats(vals):
    vals = [v for v in vals if isinstance(v, (int, float)) and not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "min": round(min(vals), 6),
        "median": round(statistics.median(vals), 6),
        "mean": round(statistics.mean(vals), 6),
        "max": round(max(vals), 6),
    }


def analyze_scenario(row):
    path = ROOT / row["selected_path"]
    d = path
    b = load_json(d / "bundle.json")
    r = load_json(d / "result.json")
    alloc = []
    for x in b.get("allocRate") or []:
        v = x.get("mibps")
        if isinstance(v, (int, float)) and math.isfinite(v):
            alloc.append(float(v))
    mean_alloc = statistics.mean(alloc) if alloc else None
    med_alloc = statistics.median(alloc) if alloc else None
    gc_names = {}
    for g in b.get("gcCollections") or []:
        nm = str(g.get("name", "?"))
        gc_names[nm] = gc_names.get(nm, 0) + 1
    g1_new = sum(v for k, v in gc_names.items() if "new" in k.lower() or "young" in k.lower())
    heap = [h.get("heapUsedMiB") for h in b.get("heap") or [] if isinstance(h.get("heapUsedMiB"), (int, float))]
    peak_heap = max(heap) if heap else None
    heap_comm_peak = max([h.get("heapCommittedMiB") for h in b.get("heap") or []
                          if isinstance(h.get("heapCommittedMiB"), (int, float))] or [None])
    meta = b.get("metaspace") or []
    meta_used = [m.get("usedMiB") for m in meta if isinstance(m.get("usedMiB"), (int, float))]
    meta_cls = [m.get("classUsedMiB") for m in meta if isinstance(m.get("classUsedMiB"), (int, float))]
    meta_delta_last = (meta_used[-1] - meta_used[0]) if len(meta_used) >= 2 else None
    meta_cls_delta_last = (meta_cls[-1] - meta_cls[0]) if len(meta_cls) >= 2 else None
    cont = b.get("container") or []
    direct = [c.get("directMemoryMiB") for c in cont if isinstance(c.get("directMemoryMiB"), (int, float))]
    mapped = [c.get("mappedMemoryMiB") for c in cont if isinstance(c.get("mappedMemoryMiB"), (int, float))]
    memcur = [c.get("memCurMiB") for c in cont if isinstance(c.get("memCurMiB"), (int, float))]
    direct_last = direct[-1] if direct else None
    mapped_last = mapped[-1] if mapped else None
    direct_max = max(direct) if direct else None
    mapped_max = max(mapped) if mapped else None
    offheap_last = (direct_last or 0.0) + (mapped_last or 0.0) if direct or mapped else None
    offheap_delta = None
    if len(direct) >= 2 and len(mapped) >= 2:
        offheap_delta = (direct[-1] + mapped[-1]) - (direct[0] + mapped[0])
    elif len(direct) >= 2:
        offheap_delta = direct[-1] - direct[0]
    elif len(mapped) >= 2:
        offheap_delta = mapped[-1] - mapped[0]
    offheap_max = (direct_max or 0.0) + (mapped_max or 0.0) if direct or mapped else None
    ss = b.get("stateStats") or []
    last = ss[-1] if ss else {}
    g1 = (r.get("channels") or {}).get("G1") or {}
    rec = b.get("recording") or {}
    out = {
        "scenario_id": row.get("scenario_id"),
        "fqcn": row.get("fqcn"),
        "domain": row.get("domain"),
        "label": row.get("label"),
        "batch": row.get("batch"),
        "selected_path": row.get("selected_path"),
        "valid": row.get("valid"),
        "duration_sec": round(rec.get("durationSec"), 3) if isinstance(rec.get("durationSec"), (int, float)) else None,
        "alloc_samples": len(alloc),
        "mean_alloc_mibps": round(mean_alloc, 5) if mean_alloc is not None else None,
        "median_alloc_mibps": round(med_alloc, 5) if med_alloc is not None else None,
        "min_alloc_mibps": round(min(alloc), 5) if alloc else None,
        "p10_alloc_mibps": round(pct(alloc, 0.10), 5) if alloc else None,
        "p90_alloc_mibps": round(pct(alloc, 0.90), 5) if alloc else None,
        "max_alloc_mibps": round(max(alloc), 5) if alloc else None,
        "mean_f6": round(mean_alloc / 512.0, 7) if mean_alloc is not None else None,
        "median_f6": round(med_alloc / 512.0, 7) if med_alloc is not None else None,
        "g1_new_count": g1_new,
        "gc_names": gc_names,
        "det_g1_status": g1.get("status"),
        "det_g1_nGc": g1.get("nGc"),
        "globalStatus": (r.get("dataQuality") or {}).get("globalStatus"),
        "heap_peak_mib": round(peak_heap, 3) if peak_heap is not None else None,
        "heap_committed_peak_mib": round(heap_comm_peak, 3) if heap_comm_peak is not None else None,
        "meta_start_mib": round(meta_used[0], 3) if meta_used else None,
        "meta_end_mib": round(meta_used[-1], 3) if meta_used else None,
        "meta_max_mib": round(max(meta_used), 3) if meta_used else None,
        "meta_delta_mib": round(meta_delta_last, 3) if meta_delta_last is not None else None,
        "meta_class_delta_mib": round(meta_cls_delta_last, 3) if meta_cls_delta_last is not None else None,
        "direct_end_mib": round(direct_last, 3) if direct_last is not None else None,
        "mapped_end_mib": round(mapped_last, 3) if mapped_last is not None else None,
        "direct_max_mib": round(direct_max, 3) if direct_max is not None else None,
        "mapped_max_mib": round(mapped_max, 3) if mapped_max is not None else None,
        "offheap_end_mib": round(offheap_last, 3) if offheap_last is not None else None,
        "offheap_delta_mib": round(offheap_delta, 3) if offheap_delta is not None else None,
        "offheap_max_mib": round(offheap_max, 3) if offheap_max is not None else None,
        "memcur_peak_mib": round(max(memcur), 3) if memcur else None,
        "requests_total": last.get("requests_total"),
        "request_errors": last.get("request_errors"),
        "mechanisms_last": last.get("mechanisms") or {},
    }
    return out


def group_block(vals_alloc, vals_f6):
    return {
        "n": len(vals_f6),
        "mean_alloc_mibps": fmt_stats(vals_alloc),
        "mean_f6": fmt_stats(vals_f6),
    }


def main():
    vp = HERE / "validation.json"
    if not vp.exists():
        import validate_collection
        val = validate_collection.validate()
        (HERE / "validation.json").write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding="utf-8")
    else:
        val = json.loads(vp.read_text(encoding="utf-8"))

    rows = []
    for r in val.get("scenarios", []):
        if not r.get("selected_path"):
            rows.append({"scenario_id": r.get("scenario_id"), "fqcn": r.get("fqcn"), "domain": r.get("domain"),
                         "label": r.get("label"), "valid": False, "error": "no selected_path"})
            continue
        try:
            rows.append(analyze_scenario(r))
        except Exception as e:
            rows.append({"scenario_id": r.get("scenario_id"), "domain": r.get("domain"), "label": r.get("label"),
                         "fqcn": r.get("fqcn"), "valid": False, "error": repr(e)})

    domains = ["heap", "metaspace", "native"]
    domain_checks = {}
    all_pass = True
    for dom in domains:
        ben = [x for x in rows if x.get("domain") == dom and x.get("label") == "benign" and x.get("mean_f6") is not None]
        leak = [x for x in rows if x.get("domain") == dom and x.get("label") == "leak" and x.get("mean_f6") is not None]
        bfa = [x["mean_alloc_mibps"] for x in ben]
        lfa = [x["mean_alloc_mibps"] for x in leak]
        bff = [x["mean_f6"] for x in ben]
        lff = [x["mean_f6"] for x in leak]
        if bff and lff:
            min_leak = min(lff)
            max_ben = max(bff)
            gap = min_leak - max_ben
            ok = len(ben) == 15 and len(leak) == 15 and min_leak > max_ben
        else:
            min_leak = max_ben = gap = None
            ok = False
        all_pass = all_pass and ok
        domain_checks[dom] = {
            "benign": group_block(bfa, bff),
            "leak": group_block(lfa, lff),
            "min_leak_mean_f6": min_leak,
            "max_benign_mean_f6": max_ben,
            "gap_min_leak_minus_max_benign_f6": round(gap, 7) if gap is not None else None,
            "ratio_min_leak_over_max_benign_f6": round(min_leak / max_ben, 4) if (min_leak and max_ben) else None,
            "pass": ok,
        }

    # G1New by group, peaks, statuses
    groups = {}
    for x in rows:
        g = str(x.get("fqcn") or "").split(".")[-1]
        g = "".join(ch for ch in g if not ch.isdigit())
        groups.setdefault(g, []).append(x)
    g1_by_group = {}
    heap_peak_by_group = {}
    meta_delta_by_group = {}
    offheap_by_group = {}
    for g, xs in sorted(groups.items()):
        g1_by_group[g] = {
            "n": len(xs),
            "g1_new_bundle": fmt_stats([x.get("g1_new_count") for x in xs if isinstance(x.get("g1_new_count"), (int, float))]),
            "det_g1_nGc": fmt_stats([x.get("det_g1_nGc") for x in xs if isinstance(x.get("det_g1_nGc"), (int, float))]),
            "g1_status": {str(x.get("det_g1_status")): sum(1 for y in xs if str(y.get("det_g1_status")) == str(x.get("det_g1_status")))
                          for x in xs},
        }
        heap_peak_by_group[g] = fmt_stats([x.get("heap_peak_mib") for x in xs if isinstance(x.get("heap_peak_mib"), (int, float))])
        meta_delta_by_group[g] = fmt_stats([x.get("meta_delta_mib") for x in xs if isinstance(x.get("meta_delta_mib"), (int, float))])
        offheap_by_group[g] = fmt_stats([x.get("offheap_end_mib") for x in xs if isinstance(x.get("offheap_end_mib"), (int, float))])

    g1_status_counts = {}
    global_status_counts = {}
    for x in rows:
        gs = str(x.get("det_g1_status"))
        g1_status_counts[gs] = g1_status_counts.get(gs, 0) + 1
        gl = str(x.get("globalStatus"))
        global_status_counts[gl] = global_status_counts.get(gl, 0) + 1

    max_heap = max([x.get("heap_peak_mib") for x in rows if isinstance(x.get("heap_peak_mib"), (int, float))] or [None])
    max_offheap = max([x.get("offheap_end_mib") for x in rows if isinstance(x.get("offheap_end_mib"), (int, float))] or [None])
    max_memcur = max([x.get("memcur_peak_mib") for x in rows if isinstance(x.get("memcur_peak_mib"), (int, float))] or [None])
    leak_meta_deltas = fmt_stats([x.get("meta_delta_mib") for x in rows
                                  if x.get("label") == "leak" and x.get("domain") == "metaspace"])
    leak_offheap_deltas = fmt_stats([x.get("offheap_delta_mib") for x in rows
                                     if x.get("label") == "leak" and x.get("domain") == "native"])
    out = {
        "corpus": "a_bullet_reverse_f6_stress_20261222",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "f6_definition": "mean(allocRateMiBps over recording samples) / 512 (Xmx 512 MiB)",
        "criterion": "per domain: min(mean_f6 leak) > max(mean_f6 benign)",
        "all_pass": all_pass,
        "domains": domain_checks,
        "g1_new_by_group": g1_by_group,
        "heap_peak_by_group_mib": heap_peak_by_group,
        "metaspace_delta_by_group_mib": meta_delta_by_group,
        "offheap_end_by_group_mib": offheap_by_group,
        "leak_metaspace_delta_mib": leak_meta_deltas,
        "leak_native_offheap_delta_mib": leak_offheap_deltas,
        "peaks": {"max_heap_peak_mib": max_heap, "max_offheap_end_mib": max_offheap,
                  "max_container_memcur_mib": max_memcur},
        "g1_status_counts": g1_status_counts,
        "globalStatus_counts": global_status_counts,
        "validation_summary": val.get("summary"),
        "scenarios": rows,
    }
    (HERE / "f6_reversal_check.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("F6 REVERSAL CHECK: all_pass=%s" % all_pass)
    for dom in domains:
        c = domain_checks[dom]
        print("  %-9s benign meanF6 median=%.7f range=[%.7f, %.7f] | leak median=%.7f range=[%.7f, %.7f] | gap=%.7f pass=%s" % (
            dom, c["benign"]["mean_f6"].get("median", float("nan")),
            c["benign"]["mean_f6"].get("min", float("nan")), c["benign"]["mean_f6"].get("max", float("nan")),
            c["leak"]["mean_f6"].get("median", float("nan")),
            c["leak"]["mean_f6"].get("min", float("nan")), c["leak"]["mean_f6"].get("max", float("nan")),
            c["gap_min_leak_minus_max_benign_f6"] or 0.0, c["pass"]))
    print("  peaks:", out["peaks"])
    print("  g1_status:", g1_status_counts)
    print("  globalStatus:", global_status_counts)
    for g in sorted(g1_by_group):
        print("  G1New %-13s bundle=%s det=%s status=%s" % (
            g, g1_by_group[g]["g1_new_bundle"], g1_by_group[g]["det_g1_nGc"], g1_by_group[g]["g1_status"]))


if __name__ == "__main__":
    main()
