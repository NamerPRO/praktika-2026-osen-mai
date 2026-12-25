#!/usr/bin/env python3
"""Свод матрицы retained-измерений v9 (per-scenario, без усреднения между сценариями)."""
import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "reports", "retained", "v9-matrix")
SCN = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]


def load(p):
    if not os.path.isfile(p):
        return None
    return json.load(open(p, encoding="utf-8"))


def agg(runs):
    g = [r.get("retainedGrowthMiBPerSec") for r in runs if r.get("retainedGrowthMiBPerSec") is not None]
    ret = [r.get("retainedHeapMiB") for r in runs if r.get("retainedHeapMiB") is not None]
    r2 = [r.get("r2") for r in runs if r.get("r2") is not None]
    oom = sum(1 for r in runs if r.get("oom"))
    return {
        "n": len(runs),
        "growth": g,
        "growth_median": statistics.median(g) if g else None,
        "retained": ret,
        "r2_median": statistics.median(r2) if r2 else None,
        "oom_runs": oom,
    }


def chain_short(rec):
    j = (rec or {}).get("gcRootPathJfr") or {}
    if not j:
        return None
    ch = j.get("chainCollapsed") or j.get("chain") or []
    return " <- ".join(ch[:8]) + (" ..." if len(ch) > 8 else "")


def main():
    rows = []
    for s in SCN:
        v9f = load(os.path.join(BASE, "v9", "harness_%s.json" % s))
        v8f = load(os.path.join(BASE, "v8", "harness_%s.json" % s))
        dyn = load(os.path.join(BASE, "dynattr", "harness_%s.json" % s))
        a9 = agg((v9f or {}).get("runs", []))
        a8 = agg((v8f or {}).get("runs", []))
        dyn0 = ((dyn or {}).get("runs") or [{}])[0]
        rows.append({"scenario": s, "v9": a9, "v8": a8,
                     "dyn": {"status": dyn0.get("jfrStatus"),
                             "path": chain_short(dyn0),
                             "root": ((dyn0.get("gcRootPathJfr") or {}).get("root"))}})
        print("%-9s v9 growth=%s (med %.1f) retained=%s r2=%s oom=%d | v8 med=%s | %s"
              % (s,
                 [round(x, 1) for x in a9["growth"]],
                 a9["growth_median"] or 0,
                 [round(x, 1) for x in a9["retained"]],
                 a9["r2_median"], a9["oom_runs"],
                 a8["growth_median"],
                 (rows[-1]["dyn"]["path"] or "no-path")[:80]))
    os.makedirs(BASE, exist_ok=True)
    json.dump(rows, open(os.path.join(BASE, "matrix_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("written:", os.path.join(BASE, "matrix_summary.json"))


if __name__ == "__main__":
    main()