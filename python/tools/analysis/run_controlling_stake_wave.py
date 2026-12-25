#!/usr/bin/env python3
"""Run a parallel wave of controlling-stake scenarios into one batch folder.

Writes monitor.json per scenario and merges runner_summary.json so
controlling-stake/analyze_package.py can evaluate the whole batch afterwards.
"""
import argparse
import json
import os
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "controlling-stake"
MANIFEST = PACKAGE / "manifest.json"


def merge_runner_summary(path, batch, duration, idle, heap, rows):
    existing = {"batch": batch, "duration": duration, "idle": idle,
                "heap": heap, "scenario_count": 0, "rows": []}
    if path.exists():
        try:
            existing = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            pass
    by_id = {r["scenario_id"]: r for r in existing.get("rows", [])}
    by_id.update({r["scenario_id"]: r for r in rows})
    existing["rows"] = [by_id[k] for k in sorted(by_id)]
    existing["scenario_count"] = len(existing["rows"])
    existing["full_50_scenario_final_run"] = (
        existing["scenario_count"] == 50 and duration == 1800 and idle == 620)
    path.write_text(json.dumps(existing, indent=2, ensure_ascii=False) + "\n",
                    encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", default="controlling-stake")
    ap.add_argument("--type", choices=["leak", "benign", "all"], default="all")
    ap.add_argument("--base-port", type=int, default=28100)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--idle", type=int, default=620)
    ap.add_argument("--heap", default="512m")
    ap.add_argument("--only", default="")
    args = ap.parse_args()

    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    if args.only:
        ids = [s.strip() for s in args.only.split(",") if s.strip()]
        specs = [s for s in manifest if s["scenario_id"] in set(ids)]
        specs.sort(key=lambda x: ids.index(x["scenario_id"]))
    else:
        specs = [s for s in manifest
                 if args.type == "all" or s["type"] == args.type]

    if len(specs) > 13:
        parser.error("refusing more than 13 concurrent scenarios per wave")
    outroot = ROOT / "runs" / "v10_batches" / args.name
    outroot.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env["LEAKLAB_PARAMS"] = str(ROOT / "catalog" / "calibration_v10.json")
    env["LEAKLAB_CONTAINER_LIMIT_MIB"] = "1024"
    env["LEAKLAB_THREAD_STACK_MIB"] = "1"

    running = {}

    def monitor_proc(sid, port, stop, samples, outdir):
        url = f"http://127.0.0.1:{port}/state"
        while not stop.is_set():
            try:
                with urllib.request.urlopen(url, timeout=2) as response:
                    snap = json.loads(response.read().decode("utf-8"))
                samples.append({
                    "time": time.time(),
                    "state": snap.get("state"),
                    "scenario_state": snap.get("scenario_state"),
                    "requests_total": snap.get("requests_total"),
                    "request_errors": snap.get("request_errors"),
                    "mechanism_stats": snap.get("mechanism_stats"),
                })
            except Exception:
                pass
            stop.wait(5)

    for offset, spec in enumerate(specs):
        sid = spec["scenario_id"]
        port = args.base_port + offset
        out = outroot / sid
        out.mkdir(parents=True, exist_ok=True)
        log = (out / "_runner.log").open("w", encoding="utf-8")
        cmd = [
            "powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
            "-File", str(ROOT / "scripts" / "run_experiment.ps1"),
            "-Scenario", spec["entrypoint"], "-Port", str(port),
            "-DurationSec", str(args.duration), "-IdleSec", str(args.idle),
            "-Heap", args.heap, "-Out", str(out),
        ]
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        start = time.time()
        proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdout=log,
                                stderr=subprocess.STDOUT, creationflags=flags)
        samples = []
        stop = threading.Event()
        watcher = threading.Thread(target=monitor_proc,
                                   args=(sid, port, stop, samples, out),
                                   daemon=True, name=f"monitor-{sid}")
        watcher.start()
        running[sid] = {
            "spec": spec, "proc": proc, "log": log, "start": start,
            "samples": samples, "stop": stop, "watcher": watcher,
            "out": out, "port": port,
        }
        print(f"LAUNCH {sid} port={port}", flush=True)

    deadline = time.time() + args.duration + args.idle + 900
    rows = []
    for sid, r in running.items():
        remain = max(1, int(deadline - time.time()))
        timed_out = False
        try:
            code = r["proc"].wait(timeout=remain)
        except subprocess.TimeoutExpired:
            timed_out = True
            code = -1
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(r["proc"].pid)],
                           capture_output=True, text=True)
        r["stop"].set()
        r["watcher"].join(timeout=3)
        r["log"].close()
        samples = r["samples"]
        monitor = {
            "samples": samples,
            "max_request_errors": max(
                (int(s["request_errors"] or 0) for s in samples), default=None),
            "oom_observed": any(s["scenario_state"] == "OOM" for s in samples),
            "safety_stop_observed": any(s["scenario_state"] == "STOPPED_SAFETY"
                                        for s in samples),
        }
        (r["out"] / "monitor.json").write_text(
            json.dumps(monitor, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
        row = {
            "scenario_id": sid,
            "entrypoint": r["spec"]["entrypoint"],
            "exit": code,
            "timed_out": timed_out,
            "elapsed_sec": round(time.time() - r["start"], 1),
            "bundle_exists": (r["out"] / "bundle.json").exists(),
            "result_exists": (r["out"] / "result.json").exists(),
            "monitor_samples": len(samples),
            "request_errors": monitor["max_request_errors"],
            "oom_observed": monitor["oom_observed"],
            "safety_stop_observed": monitor["safety_stop_observed"],
        }
        rows.append(row)
        print(f"END {sid}: exit={code} bundle={row['bundle_exists']} "
              f"elapsed={row['elapsed_sec']}s monitor_samples={len(samples)}", flush=True)

    merge_runner_summary(outroot / "runner_summary.json", args.name,
                         args.duration, args.idle, args.heap, rows)
    print(f"WAVE DONE: {len(rows)} scenarios in {args.name}")


if __name__ == "__main__":
    main()
