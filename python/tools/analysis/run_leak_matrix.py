#!/usr/bin/env python3
"""Полная матрица retained-измерений v9 (некалиброванные размеры).

6 исправленных сценариев x 3 повтора x {v9, v8-контроль} + отдельные
retention-дампы для динамической GC-root атрибуции. Результаты — в НОВЫЙ
каталог reports/retained/v9-matrix (пилот v9-retention-pilot не трогается).

Запуск: python tools/run_leak_matrix.py
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PY = sys.executable
H = os.path.join(ROOT, "tools", "retained_harness.py")
OUT = os.path.join(ROOT, "reports", "retained", "v9-matrix")
SCN = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
V8 = r"build\v8classes;build\classes"


def run(args):
    print("RUN", " ".join(args), flush=True)
    r = subprocess.run([PY, H] + args, capture_output=True, text=True)
    print((r.stdout or "")[-1500:], flush=True)
    if r.returncode != 0:
        print("ERR", (r.stderr or "")[-800:], flush=True)


def main():
    for variant, classes in [("v9", None), ("v8", V8)]:
        out = os.path.join(OUT, variant)
        for s in SCN:
            a = ["--scenario", s, "--heap", "12g", "--duration", "12",
                 "--interval", "3", "--target-class", "[B", "--repeats", "3",
                 "--out", out]
            if classes:
                a += ["--classes", classes]
            run(a)
    out = os.path.join(OUT, "dynattr")
    for s in SCN:
        run(["--scenario", s, "--heap", "4g", "--duration", "2", "--interval", "1.5",
             "--target-class", "[B", "--retention", "--out", out])
    print("MATRIX DONE", flush=True)


if __name__ == "__main__":
    main()