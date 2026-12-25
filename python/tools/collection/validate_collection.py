# -*- coding: utf-8 -*-
"""Validator for the independent reverse-F6 corpus collection (own batches only).

Validity criteria (per task):
  - runner exit code == 0 (from batch_summary.json of the batch that produced the dir)
  - bundle.json / result.json / info.json exist and parse
  - bundle.schemaVersion == 2
  - recording.durationSec in [1500, 2500] (full runs)
  - request_errors == 0 (all stateStats rows, last value)
  - collectionErrors empty (bundle and result.dataQuality)
  - no OutOfMemoryError in logs
  - no safety stop (detected via heap peak, request plateau, leak target completion)
G1.status INSUFFICIENT/DEGRADED/DEGRADED_OLD_GEN is explicitly NOT an invalidity
criterion (G1 channel may be unavailable; noted for information only).
"""
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCH_ROOT = ROOT / "runs" / "v10_batches"
MANIFEST = HERE / "manifest.json"
DESIGN = HERE / "design_waves.json"
MAIN_PREFIX = "col_absth_rev_20261222_w"
RERUN_PREFIX = "col_absth_rev_20261222_rerun"
RUNTIME_DIR = ROOT / "runs" / "collection_absth_rev_20261222"


def load_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def get_exit_code(batch_dir, fqcn):
    summ = load_json(batch_dir / "batch_summary.json", None)
    if not isinstance(summ, dict):
        return None, "missing batch_summary.json"
    for row in summ.get("rows", []):
        if row.get("scenario") == fqcn:
            return row.get("exit"), None
    return None, "scenario row missing in batch_summary.json"


def find_mech_stats(mechs, name):
    if not isinstance(mechs, dict):
        return {}
    for k, v in mechs.items():
        if k == name or k.endswith(name):
            return v if isinstance(v, dict) else {}
    return {}


def evaluate_candidate(sc, batch_dir):
    fqcn = sc["fqcn"]
    sid = sc["scenario_id"]
    params = sc["params"]
    reasons = []
    checks = {}
    out = {"batch": batch_dir.name, "path": str(batch_dir / fqcn), "checks": checks, "reasons": reasons,
           "scenario_id": sid, "fqcn": fqcn, "domain": sc["domain"], "label": sc["label"]}

    exit_code, exit_note = get_exit_code(batch_dir, fqcn)
    checks["exit_code"] = (exit_code == 0)
    if exit_code != 0:
        reasons.append("exit_code=%r (%s)" % (exit_code, exit_note or "non-zero"))

    d = batch_dir / fqcn
    files = {"bundle.json": d / "bundle.json", "result.json": d / "result.json", "info.json": d / "info.json"}
    files_ok = all(p.exists() for p in files.values())
    checks["files_present"] = files_ok
    if not files_ok:
        reasons.append("missing files: " + ",".join(k for k, p in files.items() if not p.exists()))
        out["valid"] = False
        return out

    bundle = load_json(files["bundle.json"], None)
    result = load_json(files["result.json"], None)
    info = load_json(files["info.json"], None)
    parse_ok = isinstance(bundle, dict) and isinstance(result, dict) and isinstance(info, dict)
    checks["files_parse"] = parse_ok
    if not parse_ok:
        reasons.append("json parse failure")
        out["valid"] = False
        return out

    # schemaVersion
    schema = bundle.get("schemaVersion")
    checks["schemaVersion_2"] = (schema == 2)
    if schema != 2:
        reasons.append("schemaVersion=%r" % (schema,))

    # duration
    rec = bundle.get("recording") or {}
    dur = rec.get("durationSec")
    dur_ok = isinstance(dur, (int, float)) and 1500.0 <= float(dur) <= 2500.0
    checks["duration_1500_2500"] = dur_ok
    if not dur_ok:
        reasons.append("durationSec=%r" % (dur,))

    # stateStats / request_errors / mechanism stats
    ss = bundle.get("stateStats") or []
    req_errs = []
    for row in ss:
        if isinstance(row, dict) and row.get("request_errors") is not None:
            req_errs.append(row.get("request_errors"))
    last = ss[-1] if ss and isinstance(ss[-1], dict) else {}
    last_req_err = last.get("request_errors")
    max_req_err = max(req_errs) if req_errs else None
    req_ok = bool(ss) and last_req_err == 0 and max_req_err == 0
    checks["request_errors_zero"] = req_ok
    if not req_ok:
        reasons.append("request_errors last=%r max=%r" % (last_req_err, max_req_err))

    # collectionErrors
    coll_b = bundle.get("collectionErrors")
    dq = result.get("dataQuality") or {}
    coll_r = dq.get("collectionErrors")
    coll_ok = isinstance(coll_b, list) and len(coll_b) == 0 and isinstance(coll_r, list) and len(coll_r) == 0
    checks["collectionErrors_empty"] = coll_ok
    if not coll_ok:
        reasons.append("collectionErrors bundle=%r result=%r" % (coll_b, coll_r))

    # logs / OOM / safety markers
    log_oom = False
    log_safety = False
    log_details = []
    for name in ("app.err.log", "app.out.log", "collector.err.log", "collector.out.log", "_runner.log"):
        lp = d / name
        if not lp.exists():
            continue
        try:
            txt = lp.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if "OutOfMemoryError" in txt:
            log_oom = True
            log_details.append("OutOfMemoryError in " + name)
        if "STOPPED_SAFETY" in txt or "safety_stop" in txt:
            log_safety = True
            log_details.append("safety marker in " + name)
    checks["no_oom_logs"] = not log_oom
    if log_oom:
        reasons.append("OOM marker in logs: " + ",".join(log_details))

    # heap peak / plateau / target completion
    heap = bundle.get("heap") or []
    heap_vals = [h.get("heapUsedMiB") for h in heap if isinstance(h, dict) and isinstance(h.get("heapUsedMiB"), (int, float))]
    peak_heap = max(heap_vals) if heap_vals else None
    peak_ok = peak_heap is not None and peak_heap < 0.90 * 512.0  # 460.8 MiB (safety triggers ~471 MiB)
    checks["heap_peak_below_safety"] = peak_ok
    if not peak_ok:
        reasons.append("heap peak=%r MiB" % (peak_heap,))

    mechs = last.get("mechanisms") or {}
    label = sc["label"]
    domain = sc["domain"]
    target_ok = True
    target_note = ""
    if label == "leak":
        if domain == "heap":
            st = find_mech_stats(mechs, "HeapLeakMech")
            got = st.get("retainedMiB")
            tgt = float(params.get("retainMiB", 0.0))
            target_ok = isinstance(got, (int, float)) and got >= 0.90 * tgt
            target_note = "heap retainedMiB=%r target=%.1f" % (got, tgt)
        elif domain == "metaspace":
            st = find_mech_stats(mechs, "MetaLeakMech")
            got = st.get("definedClasses")
            tgt = int(params.get("targetClasses", 0))
            target_ok = isinstance(got, (int, float)) and got >= tgt
            target_note = "meta definedClasses=%r target=%d" % (got, tgt)
        elif domain == "native":
            st = find_mech_stats(mechs, "NativeLeakMech")
            got = st.get("totalMiB")
            tgt = float(params.get("totalMiB", 0.0))
            target_ok = isinstance(got, (int, float)) and got >= 0.98 * tgt
            target_note = "native totalMiB=%r target=%.1f" % (got, tgt)
    checks["leak_retention_target_reached"] = target_ok
    if label == "leak" and not target_ok:
        reasons.append("leak target not reached: " + target_note)

    # request plateau detection over last part of stateStats (safety stop stops dispatching)
    plateau = False
    req_total = last.get("requests_total")
    if len(ss) >= 30 and isinstance(req_total, (int, float)):
        tail_span = min(len(ss) // 3, 180)
        tail_row = ss[-1 - tail_span]
        if isinstance(tail_row, dict) and tail_row.get("requests_total") == req_total:
            plateau = True
    safety_suspected = log_safety or (not peak_ok) or (not target_ok if label == "leak" else False) or plateau
    checks["no_safety_stop"] = not safety_suspected
    if safety_suspected:
        reasons.append("safety stop suspected (log=%s peak_ok=%s target_ok=%s plateau=%s)" % (
            log_safety, peak_ok, target_ok, plateau))

    # diagnostic information
    alloc = [x.get("mibps") for x in (bundle.get("allocRate") or []) if isinstance(x, dict) and isinstance(x.get("mibps"), (int, float))]
    mean_alloc = sum(alloc) / len(alloc) if alloc else None
    g1 = (result.get("channels") or {}).get("G1") or {}
    gc_names = {}
    for g in bundle.get("gcCollections") or []:
        if isinstance(g, dict):
            nm = g.get("name", "?")
            gc_names[nm] = gc_names.get(nm, 0) + 1
    g1_new_bundle = sum(v for k, v in gc_names.items() if ("new" in str(k).lower() or "young" in str(k).lower()))
    g1_new_bundle_compat = sum(v for k, v in gc_names.items() if "New" in str(k) or "young" in str(k).lower())

    out.update({
        "scenario_id": sid,
        "fqcn": fqcn,
        "domain": domain,
        "label": label,
        "exit_code": exit_code,
        "duration_sec": round(float(dur), 3) if isinstance(dur, (int, float)) else None,
        "requests_total": req_total,
        "request_errors_last": last_req_err,
        "request_errors_max": max_req_err,
        "collectionErrors_bundle": len(coll_b) if isinstance(coll_b, list) else None,
        "collectionErrors_result": len(coll_r) if isinstance(coll_r, list) else None,
        "globalStatus": dq.get("globalStatus"),
        "g1_status": g1.get("status"),
        "g1_seriesType": g1.get("seriesType"),
        "g1_nGc": g1.get("nGc"),
        "gc_names": gc_names,
        "g1_new_bundle": g1_new_bundle,
        "g1_new_bundle_compat": g1_new_bundle_compat,
        "heap_peak_mib": round(peak_heap, 2) if isinstance(peak_heap, (int, float)) else None,
        "mean_alloc_mibps": round(mean_alloc, 4) if mean_alloc is not None else None,
        "mean_f6": round(mean_alloc / 512.0, 6) if mean_alloc is not None else None,
        "oom_log": log_oom,
        "safety_suspected": safety_suspected,
        "target_note": target_note,
        "stateStats_rows": len(ss),
        "mechanisms_last": mechs,
        "valid": all(checks.values()),
    })
    return out


def make_candidates():
    design = load_json(DESIGN, {})
    wave_of = {}
    wave_dirs = {}
    for w in design.get("waves", []):
        name = w["name"]
        bdir = BATCH_ROOT / name
        wave_dirs[name] = bdir
        for f in w["scenarios"]:
            wave_of[f] = name
    reruns = []
    if BATCH_ROOT.exists():
        try:
            for p in sorted(BATCH_ROOT.glob(RERUN_PREFIX + "*")):
                if p.is_dir():
                    reruns.append(p)
        except Exception:
            pass
    return wave_of, wave_dirs, reruns


def validate():
    manifest = load_json(MANIFEST, None)
    reasons_manifest = []
    scenarios = []
    if not isinstance(manifest, dict) or not isinstance(manifest.get("scenarios"), list):
        reasons_manifest.append("manifest.json missing or malformed")
    else:
        scenarios = manifest["scenarios"]
        if len(scenarios) != 90:
            reasons_manifest.append("scenario_count=%d (expected 90)" % len(scenarios))
        ids = [s.get("scenario_id") for s in scenarios]
        seeds = [s.get("seed") for s in scenarios]
        fqcns = [s.get("fqcn") for s in scenarios]
        if len(set(ids)) != len(ids):
            reasons_manifest.append("duplicate scenario_id")
        if len(set(seeds)) != len(seeds):
            reasons_manifest.append("duplicate seed")
        if len(set(fqcns)) != len(fqcns):
            reasons_manifest.append("duplicate fqcn")
        counts = {"benign": 0, "leak": 0}
        groups = {}
        for s in scenarios:
            counts[s.get("label", "?")] = counts.get(s.get("label", "?"), 0) + 1
            groups[s.get("group", "?")] = groups.get(s.get("group", "?"), 0) + 1
            req_fields = ["scenario_id", "fqcn", "domain", "label", "scenario_class", "description",
                          "expected", "expectedGrowthPattern", "expectedDetection", "retentionMechanism",
                          "classificationRationale", "combination", "variant_key"]
            for f in req_fields:
                if not isinstance(s.get(f), str) or not s.get(f).strip():
                    reasons_manifest.append("%s: empty field %s" % (s.get("scenario_id"), f))
            if s.get("scenario_type") not in ("leak", "benign"):
                reasons_manifest.append("%s: bad scenario_type" % s.get("scenario_id"))
            if s.get("expectedMemoryDomain") not in ("heap", "metaspace", "native"):
                reasons_manifest.append("%s: bad expectedMemoryDomain" % s.get("scenario_id"))
            if s.get("label") == "leak" and not str(s.get("leakTypes", "")).strip():
                reasons_manifest.append("%s: empty leakTypes for leak" % s.get("scenario_id"))
            if s.get("label") == "benign" and str(s.get("leakTypes", "")).strip():
                reasons_manifest.append("%s: non-empty leakTypes for benign" % s.get("scenario_id"))
            if s.get("scenario_id") and not str(s.get("scenario_id")).startswith("ABSTH_REV_"):
                reasons_manifest.append("%s: scenario_id prefix" % s.get("scenario_id"))
            for f in ("base_rps", "base_conc", "seed", "params", "profile"):
                if f not in s:
                    reasons_manifest.append("%s: missing %s" % (s.get("scenario_id"), f))
        if counts != {"benign": 45, "leak": 45}:
            reasons_manifest.append("label counts=%r" % (counts,))
        if len(groups) != 6 or any(v != 15 for v in groups.values()):
            reasons_manifest.append("group counts=%r" % (groups,))
    manifest_ok = not reasons_manifest

    wave_of, wave_dirs, reruns = make_candidates()
    rows = []
    rerun_notes = []
    for sc in scenarios:
        fqcn = sc["fqcn"]
        cand_dirs = []
        wname = wave_of.get(fqcn)
        if wname:
            cand_dirs.append(wave_dirs[wname])
        else:
            rerun_notes.append({"scenario": fqcn, "note": "not assigned to a main wave"})
        for rd in reruns:
            if (rd / fqcn).is_dir():
                cand_dirs.append(rd)
        evals = []
        for bd in cand_dirs:
            if (bd / fqcn).is_dir():
                evals.append(evaluate_candidate(sc, bd))
        chosen = None
        # prefer latest valid candidate (rerun if valid), else last available (for diagnostics)
        valid_evals = [e for e in evals if e.get("valid")]
        if valid_evals:
            chosen = valid_evals[-1]
        elif evals:
            chosen = evals[-1]
        if chosen is None:
            chosen = {
                "scenario_id": sc["scenario_id"], "fqcn": fqcn, "domain": sc["domain"], "label": sc["label"],
                "batch": None, "path": None, "valid": False, "reasons": ["no result directory found"],
                "checks": {}, "exit_code": None, "duration_sec": None, "request_errors_last": None,
                "collectionErrors_bundle": None, "collectionErrors_result": None,
                "globalStatus": None, "g1_status": None, "g1_nGc": None, "gc_names": {},
                "g1_new_bundle": None, "heap_peak_mib": None, "mean_alloc_mibps": None, "mean_f6": None,
                "oom_log": None, "safety_suspected": None, "stateStats_rows": 0,
            }
        chosen["candidate_batches"] = [e["batch"] for e in evals]
        chosen["replaced_previous"] = len(evals) > 1 and chosen["batch"] != evals[0]["batch"]
        if chosen.get("path"):
            chosen["selected_path"] = str(Path(chosen["path"]).relative_to(ROOT)).replace("\\", "/")
        rows.append(chosen)
        if chosen["replaced_previous"]:
            rerun_notes.append({
                "scenario": fqcn, "scenario_id": sc["scenario_id"],
                "previous_batch": evals[0]["batch"], "used_batch": chosen["batch"],
                "previous_reasons": evals[0].get("reasons", []), "used_valid": chosen.get("valid"),
            })

    valid_count = sum(1 for r in rows if r.get("valid"))
    by_group = {}
    for r in rows:
        g = r.get("batch")
        d = by_group.setdefault((r.get("domain"), r.get("label")), {"total": 0, "valid": 0})
        d["total"] += 1
        if r.get("valid"):
            d["valid"] += 1
    g1_status_counts = {}
    global_status_counts = {}
    for r in rows:
        g1_status_counts[str(r.get("g1_status"))] = g1_status_counts.get(str(r.get("g1_status")), 0) + 1
        global_status_counts[str(r.get("globalStatus"))] = global_status_counts.get(str(r.get("globalStatus")), 0) + 1

    out = {
        "corpus": "a_bullet_reverse_f6_stress_20261222",
        "validated_at_utc": datetime.now(timezone.utc).isoformat(),
        "criteria": [
            "exit_code == 0 from batch_summary.json",
            "bundle.json, result.json, info.json exist and parse",
            "bundle.schemaVersion == 2",
            "1500 <= recording.durationSec <= 2500",
            "request_errors == 0 across all stateStats rows",
            "collectionErrors empty in bundle and result.dataQuality",
            "no OutOfMemoryError in logs",
            "no safety stop (heap peak < 460.8 MiB, no request plateau, leak retention target reached)",
            "G1.status INSUFFICIENT/DEGRADED is NOT an invalidity reason",
        ],
        "manifest": {
            "ok": manifest_ok,
            "errors": reasons_manifest[:50],
            "scenario_count": len(scenarios),
            "counts": {"benign": sum(1 for s in scenarios if s.get("label") == "benign"),
                       "leak": sum(1 for s in scenarios if s.get("label") == "leak")},
        },
        "summary": {
            "total": len(rows),
            "valid": valid_count,
            "invalid": len(rows) - valid_count,
            "all_valid": valid_count == len(rows) and len(rows) == 90,
            "by_domain_label": {"%s/%s" % k: v for k, v in sorted(by_group.items())},
            "g1_status_counts": g1_status_counts,
            "globalStatus_counts": global_status_counts,
        },
        "reruns": rerun_notes,
        "scenarios": rows,
    }
    return out


def main():
    out = validate()
    RUNTIME_DIR.mkdir(parents=True, exist_ok=True)
    text = json.dumps(out, ensure_ascii=False, indent=2)
    (HERE / "validation.json").write_text(text, encoding="utf-8")
    (HERE / "collection_validation.json").write_text(text, encoding="utf-8")
    s = out["summary"]
    print("VALIDATION: %d/%d valid (all_valid=%s) manifest_ok=%s" % (
        s["valid"], s["total"], s["all_valid"], out["manifest"]["ok"]))
    for k, v in s["by_domain_label"].items():
        print("  %-18s %d/%d" % (k, v["valid"], v["total"]))
    for r in out["scenarios"]:
        if not r.get("valid"):
            print("  INVALID %s batch=%s reasons=%s" % (r.get("scenario_id"), r.get("batch"), r.get("reasons")))


if __name__ == "__main__":
    main()
