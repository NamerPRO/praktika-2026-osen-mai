#!/usr/bin/env python3
"""Полный 1800-с калибровочный проход v9 + контроли v8 (по 6 параллельно)."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
H = os.path.join(ROOT, "tools", "retained_harness.py")
OUT = os.path.join(ROOT, "reports", "retained", "calib", "run1")
SCN = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
V8 = r"build\v8classes;build\classes"


def launch(s, variant, classes, port):
    out = os.path.join(OUT, variant)
    a = [PY, H, "--scenario", s, "--heap", "512m", "--duration", "1800",
         "--interval", "60", "--target-class", "[B", "--repeats", "1",
         "--out", out, "--port", str(port)]
    if classes:
        a += ["--classes", classes]
    log = open(os.path.join(out, "_%s.log" % s), "w", encoding="utf-8")
    print("LAUNCH", variant, s, port, flush=True)
    return subprocess.Popen(a, stdout=log, stderr=subprocess.STDOUT)


def main():
    global OUT
    if len(sys.argv) > 1:
        OUT = os.path.join(ROOT, "reports", "retained", "calib", sys.argv[1])
    for variant, classes in [("v9", None), ("v8", V8)]:
        os.makedirs(os.path.join(OUT, variant), exist_ok=True)
        procs = [launch(s, variant, classes, 19800 + i) for i, s in enumerate(SCN)]
        for p in procs:
            p.wait()
        print("WAVE DONE", variant, flush=True)
    print("CALIB RUN1 DONE", flush=True)


if __name__ == "__main__":
    main()