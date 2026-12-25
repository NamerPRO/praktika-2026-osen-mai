#!/usr/bin/env python3
"""Пилот подтверждающих окон (BOUNDED_CACHE_SOLUTION-1.md §5-6, вариант
«удвоенное окно на том же живом процессе»).

Для указанного прогона:
  1. снимает вердикты детектора по подпериодам одной записи
     (DetectorCli --window t0,t1 — без перезапуска JVM);
  2. строит timeline заполнения кэша из диагностического ряда stateStats
     (когда cacheEntries достигает maxEntries);
  3. печатает точки кучи после GC (аналог «распознанных точек») с метками
     времени относительно начала нагрузки.

Использование:
  python tools/confirm_window_analysis.py <run_dir> BENIGN_006 480,960
  python tools/confirm_window_analysis.py <run_dir> BENIGN_014 480,960,1920
"""
import json
import os
import subprocess
import sys

JAVA = r"C:\Program Files\Java\jdk-24\bin\java.exe"
# JVM в UTF-8 (иначе System.out печатает JSON в кодировке консоли Windows)
JVM_UTF8 = ["-Dstdout.encoding=UTF-8", "-Dstderr.encoding=UTF-8"]
CP = "build/classes"


def detect_window(bundle_path, t0, t1):
    cmd = [JAVA] + JVM_UTF8 + ["-cp", CP, "lab.detector.DetectorCli",
           "--bundle", bundle_path, "--window", f"{t0},{t1}"]
    out = subprocess.run(cmd, capture_output=True, timeout=180)
    stdout = out.stdout.decode("utf-8", errors="replace")
    stderr = out.stderr.decode("utf-8", errors="replace")
    if out.returncode != 0:
        return {"error": (stderr or stdout).strip()[:300]}
    try:
        return json.loads(stdout)
    except Exception:
        return {"error": stdout[:300]}


def main(run_dir, scenario, extra_marks):
    bundle_path = os.path.join(run_dir, "bundle.json")
    b = json.load(open(bundle_path, encoding="utf-8"))
    res_full = json.load(open(os.path.join(run_dir, "result.json"), encoding="utf-8"))
    rec = b.get("recording") or {}
    start, end = rec.get("startSec"), rec.get("endSec")
    dur = end - start
    print(f"=== {scenario}: запись {dur:.0f} с (нагрузка), прогрев JVM до окна "
          f"{start - rec.get('jvmStartSec', start):.0f} с ===")

    # 1. Вердикты по подпериодам (та же запись, один живой процесс).
    full = res_full.get("verdicts", {}).get("H_heap", {})
    print("\n-- Вердикты детектора по подпериодам одной записи --")
    print(f"[0,{dur:.0f}]  (полное окно, как собрано): "
          f"{full.get('verdict')} S={full.get('score')}")
    marks = [float(m) for m in extra_marks.split(",")]
    edges = [0.0] + marks + [dur]
    rows = []
    for i in range(len(edges) - 1):
        t0, t1 = edges[i], edges[i + 1]
        r = detect_window(bundle_path, t0, t1)
        if "error" in r:
            print(f"[{t0:.0f},{t1:.0f}]  ERROR: {r['error']}")
            continue
        h = r.get("verdicts", {}).get("H_heap", {})
        g1 = r.get("channels", {}).get("G1", {})
        g2 = r.get("channels", {}).get("G2", {})
        line = (f"[{t0:.0f},{t1:.0f}]  {h.get('verdict')}  S_g1={g1.get('S_g1')} "
                f"S_g2={g2.get('S_g2')} k={h.get('k')} labels={h.get('labels')}")
        print(line)
        rows.append((t0, t1, h.get("verdict")))
    # накопленное окно [0, t] для каждой метки (политика «продолжаем смотреть»)
    for m in marks:
        if m >= dur:
            continue
        r = detect_window(bundle_path, 0, m)
        if "error" in r:
            continue
        h = r.get("verdicts", {}).get("H_heap", {})
        print(f"[0,{m:.0f}] (накопленное): {h.get('verdict')} S_g1="
              f"{(r.get('channels') or {}).get('G1', {}).get('S_g1')}")

    # 2. Заполнение кэша из stateStats.
    ss = b.get("stateStats") or []
    print(f"\n-- stateStats: {len(ss)} строк --")
    series = []
    for row in ss:
        t = row.get("t")
        mechs = row.get("mechanisms") or {}
        for name, st in mechs.items():
            if isinstance(st, dict) and ("cacheEntries" in st or "cacheSize" in st
                                         or "cache" in st):
                series.append((t - start, name, st))
    if series:
        name = series[0][1]
        st0 = series[0][2]
        key = "cacheEntries" if "cacheEntries" in st0 else ("cacheSize" if "cacheSize" in st0 else "cache")
        mx = st0.get("maxEntries") or st0.get("maxSize")
        print(f"механизм {name}, счётчик {key}, предел {mx}")
        hit = None
        for t, _, st in series:
            v = st.get(key)
            if mx is not None and v is not None and v >= mx and hit is None:
                hit = t
        if series:
            print(f"t=0:      {series[0][2]}")
            print(f"t={series[len(series)//2][0]:.0f}с: {series[len(series)//2][2]}")
            print(f"t={series[-1][0]:.0f}с: {series[-1][2]}  (конец окна)")
        print(f"достигнут предел: "
              f"{'t=+%.0f с от начала нагрузки' % hit if hit is not None else 'НЕТ за окно'}")
    else:
        print("(счётчиков кэша в stateStats нет)")

    # 3. Точки кучи после GC (полные сборки + старшая генерация).
    gc = b.get("gc") or []
    print(f"\n-- Точки кучи после GC (всего GC-событий {len(gc)}) --")
    fulls = [g for g in gc if "Full" in str(g.get("name", "")) and g.get("when") == "After GC"]
    olds = [g for g in gc if g.get("name") == "G1Old" and g.get("when") == "After GC"]
    print("полные сборки (инспекционные и естественные):")
    for g in fulls:
        print(f"  t={g['t']-start:8.1f}  heapAfter={g.get('heapUsedMiB'):.1f} МиБ  {g.get('name')}")
    if olds:
        print("старшая генерация (G1Old, после GC): первые/последние по 6:")
        for g in olds[:6]:
            print(f"  t={g['t']-start:8.1f}  heapAfter={g.get('heapUsedMiB'):.1f} МиБ")
        print("  ...")
        for g in olds[-6:]:
            print(f"  t={g['t']-start:8.1f}  heapAfter={g.get('heapUsedMiB'):.1f} МиБ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2],
                  sys.argv[3] if len(sys.argv) > 3 else "480,960"))
