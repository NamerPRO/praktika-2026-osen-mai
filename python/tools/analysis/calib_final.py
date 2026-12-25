#!/usr/bin/env python3
"""Финальная агрегация калибровки: 3 валидных повтора v9 + честный контроль.

Валидность по параметрам: 004/005/023/024 — run1+run2+run3; 006/098 — run2+run3
(run1 для них был на v1-параметрах). raw = median(retainedGrowth) по валидным
повторам; controlAdjusted = raw − контроль (честный).
"""
import json
import os
import statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "reports", "retained", "calib")
DIRS = {
    "LEAK_004": ["run1", "run2", "run3"], "LEAK_005": ["run1", "run2", "run3"],
    "LEAK_006": ["run2", "run3"], "LEAK_023": ["run1", "run2", "run3"],
    "LEAK_024": ["run1", "run2", "run3"], "LEAK_098": ["run2", "run3"],
}
TARGET = {
    "LEAK_004": ("O", 0.12, 0.209, False), "LEAK_005": ("B", 0.08, 0.12, True),
    "LEAK_006": ("S", 0.02, 0.08, True), "LEAK_023": ("B", 0.08, 0.12, True),
    "LEAK_024": ("O", 0.12, 0.209, False), "LEAK_098": ("S", 0.02, 0.08, True),
}


def load(p):
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def collect(s):
    runs = []
    for d in DIRS[s]:
        f = None
        for sub in ("v9", ""):
            p = os.path.join(BASE, d, sub, "harness_%s.json" % s)
            if os.path.isfile(p):
                f = load(p)
                break
        if f:
            runs += (f.get("runs") or [])
    return runs


def ctrl(s):
    f = load(os.path.join(BASE, "ctrl", "harness_%s.json" % s))
    return (f.get("runs") or [None])[0] if f else None


def in_range(g, lo, hi, li):
    return g is not None and ((g >= lo) if li else (g > lo)) and g <= hi


def main():
    rows = []
    for s in DIRS:
        runs = collect(s)
        growths = [r["retainedGrowthMiBPerSec"] for r in runs
                   if r.get("retainedGrowthMiBPerSec") is not None]
        ok_runs = [r for r in runs if not r.get("oom")]
        oom_any = any(r.get("oom") for r in runs)
        r2s = [r.get("r2") for r in runs if r.get("r2") is not None]
        pts = [r.get("fitPoints") for r in runs if r.get("fitPoints")]
        raw = statistics.median(growths) if growths else None
        c = ctrl(s) or {}
        cg = c.get("retainedGrowthMiBPerSec")
        adj = round(raw - cg, 4) if (raw is not None and cg is not None) else None
        cat, lo, hi, li = TARGET[s]
        st = []
        if len(ok_runs) < 3:
            st.append("LT3_VALID")
        if oom_any:
            st.append("FAIL_OOM")
        if r2s and min(r2s) < 0.9:
            st.append("FAIL_NONLINEAR")
        if pts and min(pts) < 20:
            st.append("FAIL_SHORT")
        if not in_range(raw, lo, hi, li):
            st.append("OUT_OF_RANGE")
        if adj is None or adj <= 0:
            st.append("NO_CAUSAL")
        if s == "LEAK_024":
            if not (cg is not None and cg > 0):
                st.append("V8_NOT_POSITIVE")
        if s == "LEAK_098" and adj is not None and adj < 0.02:
            st.append("COMBINED_QUEUE_SMALL")
        accepted = not any(x.startswith(("FAIL", "OUT", "LT3", "NO_", "V8_")) for x in st) \
            and "COMBINED_QUEUE_SMALL" not in st
        rows.append({"scenario": s, "category": cat, "target": [lo, hi],
                     "v9_runs": len(runs), "v9_valid": len(ok_runs),
                     "raw_median_MiBps": raw, "growths": growths,
                     "control_MiBps": cg, "controlAdjusted": adj,
                     "r2_min": min(r2s) if r2s else None,
                     "control_status": c.get("mechanismStatsLast"),
                     "status": st, "accepted": accepted})
        print("%-9s %s raw=%.4f adj=%s ctrl=%s valid=%d/%d R2min=%s | %s"
              % (s, cat, raw or 0, adj, round(cg, 4) if cg is not None else None,
                 len(ok_runs), len(runs),
                 round(min(r2s), 3) if r2s else None,
                 "ACCEPTED" if accepted else ",".join(st)))
    json.dump(rows, open(os.path.join(BASE, "calibration_final.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("written:", os.path.join(BASE, "calibration_final.json"))


if __name__ == "__main__":
    main()