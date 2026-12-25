#!/usr/bin/env python3
"""Stage 1 (детектор) на откалиброванном корпусе v9. Детектор не меняется.

Запускает scripts/run_experiment.ps1 для 6 сценариев параллельно (620/1800/512m),
затем складывает сводку.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCN = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
RUNS = os.path.join(ROOT, "runs", "v9_stage1")
REPORTS = os.path.join(ROOT, "reports", "v9_stage1")


def main():
    os.makedirs(RUNS, exist_ok=True)
    procs = []
    for i, s in enumerate(SCN):
        out = os.path.join(RUNS, s)
        cmd = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
               "-File", os.path.join(ROOT, "scripts", "run_experiment.ps1"),
               "-Scenario", s, "-Port", str(19600 + i),
               "-DurationSec", "1800", "-IdleSec", "620", "-Heap", "512m",
               "-Out", out]
        log = open(os.path.join(RUNS, "_%s.log" % s), "w", encoding="utf-8")
        print("LAUNCH Stage1", s, 19600 + i, flush=True)
        procs.append(subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT))
    for p in procs:
        p.wait()
    print("STAGE1 RUNS DONE", flush=True)
    subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "report_summary.py"),
                    "--results", RUNS, "--out-dir", REPORTS])
    print("summary:", REPORTS, flush=True)


if __name__ == "__main__":
    main()