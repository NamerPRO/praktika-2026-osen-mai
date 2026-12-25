"""Run the 100 independent control tests through the existing collector/detector.

Compiles control_tests Java sources against доказ/build/classes into
доказ/build/classes (generated build output only; existing source code and
scenarios are not modified), then launches existing scripts/run_experiment.ps1
for each manifest entry with concurrency, unique ports and per-scenario logs.

Usage:
    python ml-research/experiments/run_control_tests.py --parallel 30
    python ml-research/experiments/run_control_tests.py --only CTRL_BENIGN_01 --duration 30 --idle 2
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT_ROOT = ROOT.parent
DETECTOR_ROOT = PROJECT_ROOT.parent / "proof"
CONTROL_ROOT = PROJECT_ROOT / "control_tests"
MANIFEST_PATH = CONTROL_ROOT / "manifest.json"
RUNS_DIR = CONTROL_ROOT / "runs"
RUN_EXPERIMENT = DETECTOR_ROOT / "scripts" / "run_experiment.ps1"
DETECTOR_CLASSES = DETECTOR_ROOT / "build" / "classes"


def compile_control_sources() -> None:
    if not DETECTOR_CLASSES.is_dir():
        raise FileNotFoundError(f"Missing detector classes directory: {DETECTOR_CLASSES}")
    src_dir = CONTROL_ROOT / "src"
    sources = sorted(str(p.relative_to(CONTROL_ROOT)).replace("\\", "/") for p in src_dir.rglob("*.java")) if src_dir.is_dir() else []
    if not sources:
        raise FileNotFoundError(f"No Java sources under {src_dir}")
    cmd = [
        "javac", "-encoding", "UTF-8",
        "-cp", str(DETECTOR_CLASSES),
        "-d", str(DETECTOR_CLASSES),
        *sources,
    ]
    print(f"[compile] {len(sources)} sources -> {DETECTOR_CLASSES}", flush=True)
    rr = subprocess.run(cmd, cwd=str(CONTROL_ROOT), capture_output=True, text=True, encoding="utf-8", errors="replace")
    if rr.returncode != 0:
        print(rr.stdout[-4000:])
        print(rr.stderr[-4000:])
        raise RuntimeError(f"javac failed rc={rr.returncode}")
    print("[compile] OK", flush=True)


def kill_leftovers(outdir: Path, out_arg: str | None = None) -> None:
    info = outdir / "info.json"
    if info.exists():
        try:
            pid = int(json.loads(info.read_text(encoding="utf-8")).get("pid") or 0)
        except Exception:
            pid = 0
        if pid > 0:
            ps = (
                f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId={pid}'; "
                f"if($p -and ($p.CommandLine -match 'control\\.')) {{"
                f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue}}"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                capture_output=True, text=True,
            )
    # collector matching this out dir (either real path or subst alias)
    out_s = str(outdir)
    for needle in {out_s, str(out_arg or out_s)}:
        ps = (
            "Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
            f"Where-Object {{ $_.CommandLine -like '*lab.telemetry.Collector*' -and $_.CommandLine -like '*{needle}*' }} | "
            "ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
            capture_output=True, text=True,
        )


def ensure_alias_drive(root: Path) -> str | None:
    """Create a no-space subst drive alias for Windows runner (avoids Start-Process quoting bug)."""
    if os.name != "nt":
        return None
    for letter in "RSTUVWXYZ":
        drive = f"{letter}:"
        if not Path(drive + "\\").exists():
            rr = subprocess.run(["subst", drive, str(root)], capture_output=True, text=True)
            if rr.returncode == 0:
                return drive
    return None


def run_one(entry: dict, idx: int, args) -> dict:
    sid = str(entry["scenario_id"])
    entrypoint = str(entry["entrypoint"])
    outdir = RUNS_DIR / sid
    outdir.mkdir(parents=True, exist_ok=True)
    result_path = outdir / "result.json"
    if args.skip_existing and result_path.exists():
        return {
            "scenario_id": sid,
            "entrypoint": entrypoint,
            "label": entry.get("label"),
            "skipped_existing": True,
            "exit": 0,
            "result_exists": True,
            "bundle_exists": (outdir / "bundle.json").exists(),
            "elapsed_sec": 0.0,
            "timed_out": False,
        }
    port = args.base_port + int(idx)
    log_path = outdir / "_runner.log"
    env = dict(os.environ)
    env["LEAKLAB_CONTAINER_LIMIT_MIB"] = "1024"
    env["LEAKLAB_THREAD_STACK_MIB"] = "1"
    out_arg = str(args.alias_runs / sid) if getattr(args, "alias_runs", None) is not None else str(outdir)
    cmd = [
        "powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
        "-File", str(RUN_EXPERIMENT),
        "-Scenario", entrypoint,
        "-Port", str(port),
        "-DurationSec", str(args.duration),
        "-IdleSec", str(args.idle),
        "-Heap", args.heap,
        "-Out", out_arg,
    ]
    start = time.time()
    timed_out = False
    code = -1
    with open(log_path, "w", encoding="utf-8") as log:
        try:
            proc = subprocess.run(
                cmd, cwd=str(DETECTOR_ROOT), env=env,
                stdout=log, stderr=subprocess.STDOUT,
                timeout=args.duration + args.idle + 900,
            )
            code = int(proc.returncode)
        except subprocess.TimeoutExpired:
            timed_out = True
            code = -2
        except Exception as exc:
            log.write(f"\nRUNNER EXCEPTION: {exc}\n")
            code = -3
    kill_leftovers(outdir, out_arg)
    row = {
        "scenario_id": sid,
        "entrypoint": entrypoint,
        "label": entry.get("label"),
        "skipped_existing": False,
        "exit": code,
        "timed_out": timed_out,
        "elapsed_sec": round(time.time() - start, 1),
        "result_exists": result_path.exists(),
        "bundle_exists": (outdir / "bundle.json").exists(),
    }
    print(
        f"[done] {sid}: exit={code} result={row['result_exists']} "
        f"elapsed={row['elapsed_sec']}s",
        flush=True,
    )
    return row


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", default=str(MANIFEST_PATH))
    ap.add_argument("--parallel", type=int, default=30)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--idle", type=int, default=620)
    ap.add_argument("--heap", default="512m")
    ap.add_argument("--base-port", type=int, default=32000)
    ap.add_argument("--only", default="")
    ap.add_argument("--skip-existing", action="store_true")
    ap.add_argument("--no-compile", action="store_true")
    args = ap.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    if args.only:
        only = {x.strip() for x in args.only.split(",") if x.strip()}
        manifest = [e for e in manifest if e["scenario_id"] in only]
    assert len(manifest) > 0
    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    if not args.no_compile:
        compile_control_sources()
    alias_drive = ensure_alias_drive(PROJECT_ROOT)
    if alias_drive is not None:
        args.alias_runs = Path(alias_drive + "\\") / "control_tests" / "runs"
        print(f"[alias] {alias_drive} -> {PROJECT_ROOT}", flush=True)
    else:
        args.alias_runs = None

    t0 = time.time()
    rows = []
    with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as ex:
        futs = {ex.submit(run_one, e, i, args): e for i, e in enumerate(manifest)}
        for fut in as_completed(futs):
            try:
                rows.append(fut.result())
            except Exception as exc:
                e = futs[fut]
                rows.append(
                    {
                        "scenario_id": e.get("scenario_id"),
                        "entrypoint": e.get("entrypoint"),
                        "label": e.get("label"),
                        "exit": -99,
                        "error": str(exc),
                        "result_exists": False,
                        "bundle_exists": False,
                    }
                )
    if alias_drive is not None:
        subprocess.run(["subst", f"{alias_drive}", "/D"], capture_output=True, text=True)
    rows.sort(key=lambda r: str(r["scenario_id"]))
    summary = {
        "n_scenarios": len(rows),
        "parallel": args.parallel,
        "duration": args.duration,
        "idle": args.idle,
        "heap": args.heap,
        "ok_result": sum(1 for r in rows if r.get("result_exists")),
        "rows": rows,
        "elapsed_sec": round(time.time() - t0, 1),
    }
    summary_name = "runner_summary.json" if not args.only else "runner_summary_followup.json"
    (CONTROL_ROOT / summary_name).write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(
        f"[summary] result.json exists: {summary['ok_result']}/{summary['n_scenarios']} "
        f"elapsed={summary['elapsed_sec']}s",
        flush=True,
    )


if __name__ == "__main__":
    main()
