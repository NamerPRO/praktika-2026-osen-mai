"""v9 regression: run DetectorCli with --g1-mode V9 on all 84 bundles and
compare the frozen fields with the stored result.json.

This is intentionally strict: it is the gate for v10-A integration.
"""
import json
import math
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
JAVA = "java"
CP = str(ROOT / "build/classes")
CLI = "lab.detector.DetectorCli"
TOL = 1e-9

OLD_G1 = [
    "status", "seriesPriority", "seriesType", "nGc", "tObs", "bH",
    "deltaHatH", "hMaxR", "deltaHMin", "f1", "S_g1", "e_g1", "S_g1_v2",
    "shortObs", "V_diff", "phiFree", "capacityPressure", "bOld",
    "oldGenGrowing", "sigmaOld", "pAvg", "gcFreedFlag", "gcFreedRatio",
    "gcPairs", "dMatched",
]
OLD_Q = ["n", "tObs", "maxGapSec", "phi1", "inflate", "ciBL", "ciBU",
         "ciState", "collapsed", "discordant"]
OLD_AGG = ["S_g1", "S_g2", "S_g1_proj", "F0", "F1", "F2", "F3", "S_heap",
           "k", "operatorUsed", "boostAllowed", "noBoostReason",
           "delta1_F1_F0", "delta2_F2_F0", "delta12_F1_F2"]
OLD_J = ["S_g1", "S_g2", "M", "m", "F0", "F1", "F2", "F3", "k", "G1_valid",
         "G2_valid", "G1_zone", "G1_series_priority", "boost_allowed",
         "no_boost_reason", "thresholds", "verdict_F0", "verdict_F1",
         "verdict_F2", "verdict_F3", "verdict_active"]


def eq(a, b, path, diffs):
    if isinstance(a, float) or isinstance(b, float):
        if a is None or b is None:
            if a != b:
                diffs.append((path, a, b))
            return
        if math.isnan(a) and math.isnan(b):
            return
        if abs(a - b) > TOL * max(1.0, abs(a), abs(b)):
            diffs.append((path, a, b))
        return
    if a != b:
        diffs.append((path, a, b))


def main():
    val = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    tmpdir = Path(tempfile.mkdtemp(prefix="v9reg_"))
    all_diffs = []
    for i, row in enumerate(val["rows"], 1):
        sid, batch = row["scenario"], row["batch"]
        base = ROOT / "runs/v10_batches" / batch / sid
        out = tmpdir / f"{sid}.json"
        cmd = [JAVA, "-cp", CP, CLI, "--bundle", str(base / "bundle.json"),
               "--g1-mode", "V9", "--out", str(out)]
        p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            all_diffs.append((sid, "CLI", p.returncode, p.stderr[-500:]))
            continue
        old = json.loads((base / "result.json").read_text(encoding="utf-8"))
        new = json.loads(out.read_text(encoding="utf-8"))
        diffs = []
        og, ng = old["channels"]["G1"], new["channels"]["G1"]
        for k in OLD_G1:
            eq(og.get(k), ng.get(k), f"G1.{k}", diffs)
        for k in OLD_Q:
            eq((og.get("Q") or {}).get(k), (ng.get("Q") or {}).get(k), f"Q.{k}", diffs)
        eq(og.get("labels"), ng.get("labels"), "G1.labels", diffs)
        # selected series
        os = [(round(x["t"], 9), round(x["heapUsedMiB"], 9)) for x in og.get("series", [])]
        ns = [(round(x["t"], 9), round(x["heapUsedMiB"], 9)) for x in ng.get("series", [])]
        eq(os, ns, "G1.series", diffs)
        oh, nh = old["verdicts"]["H_heap"], new["verdicts"]["H_heap"]
        for k in ("verdict", "path", "k", "score"):
            eq(oh.get(k), nh.get(k), f"H_heap.{k}", diffs)
        eq(oh.get("labels"), nh.get("labels"), "H_heap.labels", diffs)
        oa, na = old["aggregation"], new["aggregation"]
        for k in OLD_AGG:
            eq(oa.get(k), na.get(k), f"agg.{k}", diffs)
        eq(oa.get("labels"), na.get("labels"), "agg.labels", diffs)
        oj, nj = old["journal"], new["journal"]
        for k in OLD_J:
            eq(oj.get(k), nj.get(k), f"journal.{k}", diffs)
        if diffs:
            all_diffs.append((sid, diffs))
        if i % 10 == 0:
            print(f"checked {i}/84", flush=True)

    print(f"scenarios checked: {len(val['rows'])}")
    print(f"scenarios with diffs: {len(all_diffs)}")
    for item in all_diffs[:10]:
        print(item)
    if all_diffs:
        sys.exit(1)
    print("V9 REGRESSION: 84/84 PASS")


if __name__ == "__main__":
    main()
