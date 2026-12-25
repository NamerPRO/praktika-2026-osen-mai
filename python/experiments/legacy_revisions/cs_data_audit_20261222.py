# -*- coding: utf-8 -*-
"""Audit observability/data availability for:
  - training corpus col_20261220_full_w01..w18 (reference, 228)
  - old controlling_stake col_controlling_stake_20261221 (50)
  - new adversarial corpus col_absth_20261221_w01..w07 (90)

Read-only; writes only ml-research/data/cs_data_audit_20261222.json.
"""
from __future__ import annotations

import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCHES = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "cs_data_audit_20261222.json"


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _g1_available(result):
    g1 = ((result.get("channels") or {}).get("G1") or {})
    gamma = _f((result.get("config") or {}).get("gamma")) or 0.25
    status = str(g1.get("status") or "").upper()
    hmax = _f(g1.get("hMaxR"))
    dhmin = _f(g1.get("deltaHMin"))
    return bool(
        g1.get("seriesType") is not None
        and hmax is not None and hmax > 0
        and dhmin is not None and gamma * hmax - dhmin > 0
        and status in ("VALID", "DEGRADED")
    )


def _summarize(dirs, name, with_groups=False):
    rows = []
    for p in dirs:
        b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
        r = json.loads((p / "result.json").read_text(encoding="utf-8"))
        inf = json.loads((p / "info.json").read_text(encoding="utf-8"))
        sc = inf.get("scenario") or {}
        stype = str(sc.get("scenario_type") or b.get("scenarioType") or "")
        label = int(stype == "leak")
        gcs = [x for x in (b.get("gcCollections") or []) if isinstance(x, dict)]
        names = Counter(str(x.get("name") or "") for x in gcs)
        young = sum(1 for n in names.elements() if any(k in n.lower() for k in ("new", "young", "scavenge", "parnew")))
        old = sum(1 for n in names.elements() if "old" in n.lower() and "full" not in n.lower())
        full = sum(1 for n in names.elements() if "full" in n.lower() or "marksweep" in n.lower())
        # Young GC Before/After pairs with oldUsedMiB
        pairs = {}
        for g in b.get("gc") or []:
            if not isinstance(g, dict):
                continue
            if str(g.get("name") or "") != "G1New":
                continue
            when = str(g.get("when") or "")
            if when not in ("Before GC", "After GC"):
                continue
            gid = g.get("gcId")
            if gid is None:
                continue
            pairs.setdefault(gid, {})[when] = g
        valid_pairs = 0
        for p2 in pairs.values():
            bef, aft = p2.get("Before GC"), p2.get("After GC")
            if bef and aft and _f(bef.get("oldUsedMiB")) is not None and _f(aft.get("oldUsedMiB")) is not None:
                valid_pairs += 1
        # Full-GC Before/After heapUsed pairs
        fpairs = {}
        for g in b.get("gc") or []:
            if not isinstance(g, dict):
                continue
            nm = str(g.get("name") or "").lower()
            if "full" not in nm and "marksweep" not in nm:
                continue
            when = str(g.get("when") or "")
            if when not in ("Before GC", "After GC"):
                continue
            gid = g.get("gcId")
            if gid is not None:
                fpairs.setdefault(gid, {})[when] = g
        f4p = sum(1 for x in fpairs.values() if "Before GC" in x and "After GC" in x)
        olds = [s for s in (b.get("oldSamples") or []) if isinstance(s, dict)]
        ocount = b.get("objectCountAfterGc") or []
        ar = [float(x["mibps"]) for x in (b.get("allocRate") or [])
              if isinstance(x, dict) and _f(x.get("mibps")) is not None]
        ld = b.get("load") or []
        rps = [float(x["rps"]) for x in ld if isinstance(x, dict) and _f(x.get("rps")) is not None]
        rec = b.get("recording") or {}
        gc_coll_t = [float(x["t"]) for x in gcs if isinstance(x, dict) and _f(x.get("t")) is not None]
        first_gc = (min(gc_coll_t) - float(rec.get("startSec"))) if gc_coll_t and _f(rec.get("startSec")) is not None else None
        rows.append({
            "sample_id": sc.get("scenario_id") or p.name,
            "folder": p.name,
            "label": label,
            "scenario_type": stype,
            "domain": ";".join(sc.get("expected_memory_domain") or []),
            "duration": _f(rec.get("durationSec")),
            "schemaVersion": b.get("schemaVersion"),
            "young": young, "old": old, "full": full,
            "f3_valid_pairs": valid_pairs, "f4_pairs": f4p,
            "old_samples_n": len(olds), "f5_sufficient": int(len(olds) >= 20),
            "object_count_slices": len(ocount),
            "alloc_mean": float(np.mean(ar)) if ar else None,
            "rps_mean": float(np.mean(rps)) if rps else None,
            "first_gc_t": first_gc,
            "g1_status": (r.get("channels") or {}).get("G1", {}).get("status"),
            "g1_seriesType": (r.get("channels") or {}).get("G1", {}).get("seriesType"),
            "g1_score_available": int(_g1_available(r)),
            "heap_peak": max((_f(h.get("heapUsedMiB")) or 0.0 for h in (b.get("heap") or []) if isinstance(h, dict)), default=None),
            "req_err": (b.get("stateStats") or [{}])[-1].get("request_errors"),
            "collection_errors": len(b.get("collectionErrors") or []),
            "wave": b.get("wave"),
        })
    df = pd.DataFrame(rows)

    def med_q(s, qs=(0.25, 0.5, 0.75)):
        s = pd.to_numeric(s, errors="coerce").dropna()
        if len(s) == 0:
            return None
        return {f"q{int(q*100)}": float(s.quantile(q)) for q in qs}

    out = {
        "name": name,
        "n": int(len(df)),
        "labels": {str(k): int(v) for k, v in df["label"].value_counts().sort_index().items()},
        "scenario_types": df["scenario_type"].value_counts().to_dict(),
        "domains": df["domain"].value_counts().to_dict(),
        "schemaVersion": df["schemaVersion"].value_counts().to_dict(),
        "duration_sec": {"min": float(df.duration.min()), "median": float(df.duration.median()), "max": float(df.duration.max())},
        "gc": {
            "young_total": int(df.young.sum()),
            "young_median": float(df.young.median()),
            "young_quantiles": med_q(df.young),
            "young_min": int(df.young.min()), "young_max": int(df.young.max()),
            "young_dist": {str(k): int(v) for k, v in df.young.value_counts().sort_index().items()},
            "old_total": int(df.old.sum()), "scenarios_with_old": int((df.old > 0).sum()),
            "full_total": int(df.full.sum()), "scenarios_with_full": int((df.full > 0).sum()),
            "f3_valid_pairs_total": int(df.f3_valid_pairs.sum()),
            "f3_valid_pairs_median": float(df.f3_valid_pairs.median()),
            "scenarios_f3_available": int((df.f3_valid_pairs > 0).sum()),
            "f4_available_scenarios": int((df.f4_pairs > 0).sum()),
            "first_gc_t_median": float(df.first_gc_t.median()) if df.first_gc_t.notna().any() else None,
            "first_gc_t_min": float(df.first_gc_t.min()) if df.first_gc_t.notna().any() else None,
            "first_gc_t_max": float(df.first_gc_t.max()) if df.first_gc_t.notna().any() else None,
        },
        "g1_status": df.g1_status.fillna("NA").value_counts().to_dict(),
        "g1_score_available": int(df.g1_score_available.sum()),
        "old_samples": {
            "median": float(df.old_samples_n.median()),
            "min": int(df.old_samples_n.min()), "max": int(df.old_samples_n.max()),
            "f5_sufficient": int(df.f5_sufficient.sum()),
        },
        "object_count_slices_total": int(df.object_count_slices.sum()),
        "scenarios_with_object_count": int((df.object_count_slices > 0).sum()),
        "alloc_mean_mibps": {"median": float(df.alloc_mean.median()), "min": float(df.alloc_mean.min()), "max": float(df.alloc_mean.max())},
        "rps_mean": {"median": float(df.rps_mean.median()), "min": float(df.rps_mean.min()), "max": float(df.rps_mean.max())},
        "heap_peak_mib": {"median": float(df.heap_peak.median()), "max": float(df.heap_peak.max())},
        "req_errors_nonzero": int((pd.to_numeric(df.req_err, errors="coerce").fillna(0) != 0).sum()),
        "collection_errors_nonzero": int((df.collection_errors != 0).sum()),
    }
    if with_groups:
        df["group"] = df["domain"] + "_" + df["label"].map({0: "benign", 1: "leak"})
        grp = {}
        for g, sub in df.groupby("group"):
            grp[g] = {
                "n": int(len(sub)),
                "young_median": float(sub.young.median()),
                "young_min": int(sub.young.min()), "young_max": int(sub.young.max()),
                "young_quantiles": med_q(sub.young),
                "alloc_median": float(sub.alloc_mean.median()),
                "old_samples_median": float(sub.old_samples_n.median()),
                "f5_sufficient": int(sub.f5_sufficient.sum()),
                "f3_available": int((sub.f3_valid_pairs > 0).sum()),
            }
        out["by_group"] = grp
    return out, df


def main():
    def waves(pattern):
        return sorted(
            p for p in BATCHES.iterdir()
            if p.is_dir() and re.fullmatch(pattern, p.name)
        )

    train_dirs = sorted([p for w in waves(r"col_20261220_full_w\d{2}") for p in sorted(w.iterdir()) if p.is_dir()])
    old_dirs = sorted([p for p in (BATCHES / "col_controlling_stake_20261221").iterdir() if p.is_dir()])
    new_dirs = sorted([p for w in waves(r"col_absth_20261221_w\d{2}") for p in sorted(w.iterdir()) if p.is_dir()])

    out = {}
    for key, dirs, nm, groups in [
        ("training_228", train_dirs, "col_20261220_full_w01..w18", False),
        ("old_controlling_stake_50", old_dirs, "col_controlling_stake_20261221", False),
        ("new_absth_controlling_stake_90", new_dirs, "col_absth_20261221_w01..w07", True),
    ]:
        summary, df = _summarize(dirs, nm, with_groups=groups)
        out[key] = summary
        df.to_csv(ROOT / "data" / f"cs_data_audit_{key}.csv", index=False)
        print(key, json.dumps({k: summary[k] for k in ("n", "labels", "gc", "g1_status", "g1_score_available", "old_samples")}, ensure_ascii=False))
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT)


if __name__ == "__main__":
    main()
