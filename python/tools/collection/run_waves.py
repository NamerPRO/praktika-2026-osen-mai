# -*- coding: utf-8 -*-
"""Sequential wave orchestrator for the full 90-scenario reverse-F6 collection.

Uses the shared tools/run_v10_batch.py (never modified) once per wave, 7 waves
of 13,13,13,13,13,13,12 scenarios, base ports 33000,33020,...,33120.
Strictly sequential: a new wave starts only after the previous run_v10_batch
process has exited and its ports/processes are free (<= 13 scenarios active).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNTIME = ROOT / "runs" / "collection_absth_rev_20261222"
DESIGN = json.loads((HERE / "design_waves.json").read_text(encoding="utf-8"))
BATCH_TOOL = HERE / "collect_private.py"
PRIVATE_CLASSES = RUNTIME / "private_classes"


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def listening_ports(port_lo, port_hi):
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-NetTCPConnection -State Listen | Where-Object { $_.LocalPort -ge %d -and $_.LocalPort -le %d } | "
          "ForEach-Object { $_.LocalPort }" % (port_lo, port_hi))
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=30)
        return [l.strip() for l in r.stdout.splitlines() if l.strip()]
    except Exception:
        return []


def our_java_count():
    ps = ("$ErrorActionPreference='SilentlyContinue';"
          "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
          "Where-Object { $_.CommandLine -match 'a_bullet_reverse_f6_stress_20261222|col_absth_rev_20261222' } | "
          "Measure-Object | ForEach-Object { $_.Count }")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True, timeout=30)
        return int((r.stdout or "0").strip().splitlines()[-1] or 0)
    except Exception:
        return -1


def cleanup_temp():
    d = Path(tempfile.gettempdir()) / "absth_rev_native_20261222"
    if d.exists():
        shutil.rmtree(d, ignore_errors=True)


def quick_wave_stats(name, scenarios):
    """Small post-wave summary of our own bundles (heap peak, alloc means, errors)."""
    bdir = ROOT / "runs" / "v10_batches" / name
    peaks, means, reqerr, g1new = [], [], [], []
    oom = 0
    found = 0
    for fqcn in scenarios:
        d = bdir / fqcn
        try:
            b = json.loads((d / "bundle.json").read_text(encoding="utf-8"))
            found += 1
            heap = [h.get("heapUsedMiB") for h in b.get("heap", []) if isinstance(h.get("heapUsedMiB"), (int, float))]
            if heap:
                peaks.append(max(heap))
            alloc = [x.get("mibps") for x in b.get("allocRate", []) if isinstance(x.get("mibps"), (int, float))]
            if alloc:
                means.append(sum(alloc) / len(alloc))
            ss = b.get("stateStats", [])
            if ss:
                reqerr.append(ss[-1].get("request_errors"))
            g1new.append(sum(1 for g in b.get("gcCollections", []) if "new" in str(g.get("name", "")).lower()))
            for logn in ("app.err.log", "app.out.log"):
                lp = d / logn
                if lp.exists() and "OutOfMemoryError" in lp.read_text(encoding="utf-8", errors="replace"):
                    oom += 1
        except Exception:
            pass
    return {
        "bundles_found": found,
        "max_heap_peak_mib": round(max(peaks), 2) if peaks else None,
        "min_mean_alloc_mibps": round(min(means), 3) if means else None,
        "max_mean_alloc_mibps": round(max(means), 3) if means else None,
        "request_errors_max": max(reqerr) if reqerr else None,
        "g1_new_total": sum(g1new),
        "oom_logs": oom,
    }


def save_progress(progress):
    RUNTIME.mkdir(parents=True, exist_ok=True)
    (RUNTIME / "progress.json").write_text(json.dumps(progress, ensure_ascii=False, indent=2), encoding="utf-8")


def log_line(progress, msg):
    ts = now_utc()
    line = "[%s] %s" % (ts, msg)
    print(line, flush=True)
    with open(RUNTIME / "orchestrator.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=1)
    ap.add_argument("--end", type=int, default=7)
    args = ap.parse_args()

    RUNTIME.mkdir(parents=True, exist_ok=True)
    progress = {
        "started_at_utc": now_utc(),
        "updated_at_utc": now_utc(),
        "status": "running",
        "waves": {},
    }
    save_progress(progress)
    log_line(progress, "orchestrator start waves %d..%d" % (args.start, args.end))

    for w in DESIGN["waves"]:
        wi = w["wave"]
        if wi < args.start or wi > args.end:
            continue
        name = w["name"]
        ports = range(w["base_port"], w["base_port"] + w["size"])
        # wait for ports / own java leftovers before launching the next wave
        for attempt in range(30):
            busy = listening_ports(w["base_port"], w["base_port"] + w["size"] - 1)
            jc = our_java_count()
            if not busy and jc <= 0:
                break
            log_line(progress, "wave %d waiting: busy_ports=%s own_java=%s attempt=%d" % (wi, busy, jc, attempt))
            time.sleep(5)
        cleanup_temp()

        wave_log = RUNTIME / ("wave%02d.log" % wi)
        cmd = [sys.executable, "-X", "utf8", str(BATCH_TOOL),
               "--name", name,
               "--scenarios", ",".join(w["scenarios"]),
               "--duration", "1800", "--idle", "620", "--heap", "512m",
               "--base-port", str(w["base_port"]),
               "--classes", str(PRIVATE_CLASSES)]
        entry = {
            "wave": wi, "name": name, "base_port": w["base_port"], "size": w["size"],
            "ports": [w["base_port"], w["base_port"] + w["size"] - 1],
            "started_at_utc": now_utc(), "status": "running", "log": str(wave_log.relative_to(ROOT)).replace("\\", "/"),
            "scenarios": w["scenarios"],
        }
        progress["waves"][str(wi)] = entry
        progress["current_wave"] = wi
        progress["updated_at_utc"] = now_utc()
        save_progress(progress)
        log_line(progress, "wave %d launching: %s ports %d..%d n=%d" % (
            wi, name, w["base_port"], w["base_port"] + w["size"] - 1, w["size"]))
        t0 = time.time()
        with open(wave_log, "w", encoding="utf-8") as lf:
            proc = subprocess.run(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT)
        dt = time.time() - t0
        entry["ended_at_utc"] = now_utc()
        entry["elapsed_sec"] = round(dt, 1)
        entry["exit_code"] = proc.returncode
        entry["status"] = "done" if proc.returncode == 0 else "runner_exit_%d" % proc.returncode
        entry["quick_stats"] = quick_wave_stats(name, w["scenarios"])
        progress["updated_at_utc"] = now_utc()
        save_progress(progress)
        log_line(progress, "wave %d finished exit=%d elapsed=%.1fs quick=%s" % (
            wi, proc.returncode, dt, json.dumps(entry["quick_stats"], ensure_ascii=False)))
        # give OS a moment to release sockets / file handles
        time.sleep(3)

    # wait for our processes to disappear
    for attempt in range(12):
        jc = our_java_count()
        if jc <= 0:
            break
        log_line(progress, "post-waves waiting own_java=%s attempt=%d" % (jc, attempt))
        time.sleep(5)
    cleanup_temp()
    progress["status"] = "waves_complete"
    progress["updated_at_utc"] = now_utc()
    save_progress(progress)
    log_line(progress, "all requested waves complete; running validator and f6 check")

    val_log = RUNTIME / "final_validation.log"
    with open(val_log, "w", encoding="utf-8") as lf:
        for script in ("validate_collection.py", "f6_check.py"):
            lf.write("===== %s =====\n" % script)
            lf.flush()
            r = subprocess.run([sys.executable, "-X", "utf8", str(HERE / script)],
                               cwd=str(HERE), stdout=lf, stderr=subprocess.STDOUT)
            lf.write("\n[exit=%d]\n\n" % r.returncode)
            lf.flush()
            progress.setdefault("scripts", {})[script] = {"exit": r.returncode, "log": str(val_log.relative_to(ROOT)).replace("\\", "/")}
    progress["status"] = "complete"
    progress["finished_at_utc"] = now_utc()
    progress["updated_at_utc"] = now_utc()
    save_progress(progress)
    log_line(progress, "orchestrator complete")
    return 0


if __name__ == "__main__":
    sys.exit(main())
