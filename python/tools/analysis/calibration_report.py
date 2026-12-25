#!/usr/bin/env python3
"""Свод калибровки: raw vs control-adjusted, полнота окна, OOM/нелинейность.

Контроли сравнимы только если используют ТОТ ЖЕ payload и отличаются ТОЛЬКО
фиксом (this$0 / старая модель очереди). Исходные v8-классы для 006/024/098
используют другой payload и потому помечаются controlComparable=false.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = os.path.join(ROOT, "reports", "retained", "calib", "run1")
SCN = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
TARGET = {
    "LEAK_004": ("O", 0.12, 0.209, False),
    "LEAK_005": ("B", 0.08, 0.12, True),
    "LEAK_006": ("S", 0.02, 0.08, True),
    "LEAK_023": ("B", 0.08, 0.12, True),
    "LEAK_024": ("O", 0.12, 0.209, False),
    "LEAK_098": ("S", 0.02, 0.08, True),
}
# Сравнимость исходных v8-контролей (False = другой payload / общий InputRetention)
COMPARABLE = {"LEAK_004": False, "LEAK_005": False, "LEAK_006": False,
              "LEAK_023": False, "LEAK_024": False, "LEAK_098": False}


def load(p):
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def one(rec):
    runs = (rec or {}).get("runs") or []
    if not runs:
        return None
    r = runs[0]
    return {"growth": r.get("retainedGrowthMiBPerSec"), "retained": r.get("retainedHeapMiB"),
            "r2": r.get("r2"), "fitPoints": r.get("fitPoints"), "fitSpan": r.get("fitSpanSec"),
            "oom": r.get("oom"), "validity": r.get("validity"),
            "intervals": r.get("intervalRatesMiBPerSec"), "mech": r.get("mechanismStatsLast")}


def in_range(g, lo, hi, li):
    return g is not None and ((g >= lo) if li else (g > lo)) and g <= hi


def main():
    global BASE
    if len(sys.argv) > 1:
        BASE = os.path.join(ROOT, "reports", "retained", "calib", sys.argv[1])
    rows = []
    for s in SCN:
        v9 = one(load(os.path.join(BASE, "v9", "harness_%s.json" % s)))
        v8 = one(load(os.path.join(BASE, "v8", "harness_%s.json" % s)))
        cat, lo, hi, li = TARGET[s]
        g9 = v9.get("growth") if v9 else None
        g8 = v8.get("growth") if v8 else None
        raw = g9
        adjusted = round(g9 - g8, 4) if (g9 is not None and g8 is not None) else None
        status = []
        if not v9:
            status.append("NO_V9")
        if v9 and v9.get("oom"):
            status.append("FAIL_OOM")
        if v9 and ((v9.get("r2") if v9.get("r2") is not None else 0) < 0.9
                   or (v9.get("fitPoints") or 0) < 20):
            status.append("FAIL_NONLINEAR")
        if not in_range(g9, lo, hi, li):
            status.append("OUT_OF_RANGE")
        if s == "LEAK_024":
            if v8 and v8.get("oom") and not (g8 is not None and g8 > 0):
                status.append("OOM_BEFORE_VALID_RATE_v8")
            if not ((g8 is not None and g8 > 0) or (v8 and v8.get("oom"))):
                status.append("V8_NOT_POSITIVE")
        else:
            if not (g8 is not None and abs(g8) < 5):
                status.append("CONTROL_NOT_ZERO")
        if not COMPARABLE.get(s, False):
            status.append("CONTROL_NOT_COMPARABLE")
        ok = not any(x.startswith("FAIL") or x.startswith("OUT") or x.startswith("NO_")
                     or x in ("CONTROL_NOT_ZERO", "V8_NOT_POSITIVE") for x in status)
        rows.append({"scenario": s, "category": cat, "target": [lo, hi],
                     "rawRetainedGrowthMiBPerSec": raw,
                     "controlRetainedGrowthMiBPerSec": g8,
                     "controlAdjustedGrowthMiBPerSec": adjusted,
                     "retained": v9.get("retained") if v9 else None,
                     "r2": v9.get("r2") if v9 else None,
                     "fitPoints": v9.get("fitPoints") if v9 else None,
                     "oom": v9.get("oom") if v9 else None,
                     "status": status, "accepted": ok})
        print("%-9s %s raw=%s ctrl=%s adj=%s R2=%s pts=%s oom=%s | %s"
              % (s, cat,
                 round(raw, 3) if raw is not None else None,
                 round(g8, 3) if g8 is not None else None,
                 adjusted,
                 round(v9["r2"], 3) if v9 and v9.get("r2") is not None else None,
                 v9.get("fitPoints") if v9 else None,
                 v9.get("oom") if v9 else None,
                 "ACCEPTED" if ok else ",".join(status)))
    os.makedirs(BASE, exist_ok=True)
    json.dump(rows, open(os.path.join(BASE, "calibration_summary.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=2)
    print("written:", os.path.join(BASE, "calibration_summary.json"))


if __name__ == "__main__":
    main()