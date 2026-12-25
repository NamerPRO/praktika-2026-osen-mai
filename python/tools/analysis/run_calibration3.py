#!/usr/bin/env python3
"""Третий v9-проход: добирает до 3 валидных повторов.
004/005/023/024: run1+run2 уже 2 -> +1.
006/098: run1 был v1-параметров (невалиден) -> run2 уже 1 -> +2.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
H = os.path.join(ROOT, "tools", "retained_harness.py")
OUT = os.path.join(ROOT, "reports", "retained", "calib", "run3")
REPEATS = {"LEAK_004": 1, "LEAK_005": 1, "LEAK_006": 2,
           "LEAK_023": 1, "LEAK_024": 1, "LEAK_098": 2}


def launch(s, port):
    a = [PY, H, "--scenario", s, "--heap", "512m", "--duration", "1800",
         "--interval", "60", "--target-class", "[B", "--repeats", str(REPEATS[s]),
         "--out", OUT, "--port", str(port)]
    log = open(os.path.join(OUT, "_%s.log" % s), "w", encoding="utf-8")
    print("LAUNCH run3", s, "repeats", REPEATS[s], port, flush=True)
    return subprocess.Popen(a, stdout=log, stderr=subprocess.STDOUT)


def main():
    os.makedirs(OUT, exist_ok=True)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 19700
    procs = [launch(s, port + i) for i, s in enumerate(REPEATS)]
    for p in procs:
        p.wait()
    print("RUN3 DONE", flush=True)


if __name__ == "__main__":
    main()