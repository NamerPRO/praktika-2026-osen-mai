#!/usr/bin/env python3
"""Честные контроли: тот же payload, но без фикса (ctrl_this0 / ctrl_queue)."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
H = os.path.join(ROOT, "tools", "retained_harness.py")
OUT = os.path.join(ROOT, "reports", "retained", "calib", "ctrl")
CTRL = {
    "LEAK_004": r"build\ctrl_this0;build\classes",
    "LEAK_005": r"build\ctrl_this0;build\classes",
    "LEAK_006": r"build\ctrl_this0;build\classes",
    "LEAK_023": r"build\ctrl_queue;build\classes",
    "LEAK_024": r"build\ctrl_queue;build\classes",
    "LEAK_098": r"build\ctrl_queue;build\classes",
}


def launch(s, port):
    a = [PY, H, "--scenario", s, "--heap", "512m", "--duration", "1800",
         "--interval", "60", "--target-class", "[B", "--repeats", "1",
         "--out", OUT, "--port", str(port), "--classes", CTRL[s]]
    log = open(os.path.join(OUT, "_%s.log" % s), "w", encoding="utf-8")
    print("LAUNCH ctrl", s, port, flush=True)
    return subprocess.Popen(a, stdout=log, stderr=subprocess.STDOUT)


def main():
    os.makedirs(OUT, exist_ok=True)
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 19900
    procs = [launch(s, port + i) for i, s in enumerate(CTRL)]
    for p in procs:
        p.wait()
    print("FAIR CTRL DONE", flush=True)


if __name__ == "__main__":
    main()