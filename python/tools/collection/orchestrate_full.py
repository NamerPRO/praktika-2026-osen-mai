#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the 12 full-collection waves sequentially for the extended corpus
a_bullet_load_matched_extended_20261223 using tools/run_v10_batch.py.

- Writes per-wave logs wNN_batch.log to runs/collection_absth_ext_20261223.
- Updates progress.json atomically (UTC + local times, statuses).
- Resumable: skips waves already done with rc=0 and batch_summary.json present.
- Final top-level status is strictly "done" (not "finished").
- After all waves runs analyze_ext.py and records its result.
Does not touch other corpora/batches; no ML training/evaluation.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]                      # .../доказательство
OUT = HERE                                  # runs/collection_absth_ext_20261223
WAVES = OUT / "waves.json"
PROGRESS = OUT / "progress.json"
PY = sys.executable


def now_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def now_local():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def log(msg):
    print(f"[orchestrator] {now_utc()} {now_local()} {msg}", flush=True)


def save_progress(doc):
    tmp = PROGRESS.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    tmp.replace(PROGRESS)


def refresh_totals(doc, waves):
    done = 0
    failed = 0
    ok_scen = 0
    total_scen = 0
    for w in waves:
        e = doc["waves"].get(w["name"])
        if not e:
            continue
        st = e.get("status")
        if st == "done":
            done += 1
        elif st == "failed":
            failed += 1
        if isinstance(e.get("ok_count"), int):
            ok_scen += e["ok_count"]
        if isinstance(e.get("total"), int):
            total_scen += e["total"]
    doc["completed_waves"] = done
    doc["failed_waves_count"] = failed
    doc["remaining_waves"] = len(waves) - done - failed
    doc["ok_scenarios_so_far"] = ok_scen
    doc["scenarios_recorded_so_far"] = total_scen


def main():
    waves_doc = json.loads(WAVES.read_text(encoding="utf-8"))
    waves = waves_doc["waves"]
    total_scenarios = int(waves_doc.get("total", 150))

    existing = None
    if PROGRESS.exists():
        try:
            existing = json.loads(PROGRESS.read_text(encoding="utf-8"))
        except Exception:
            existing = None

    if existing and existing.get("status") == "done":
        # Already finished earlier; do not relaunch.
        log("progress already done; nothing to do")
        return

    if existing and existing.get("status") == "running":
        progress = existing
        progress["resumed_utc"] = now_utc()
        progress["resumed_local"] = now_local()
        progress.setdefault("resume_count", 0)
        progress["resume_count"] = int(progress.get("resume_count", 0)) + 1
    else:
        progress = {
            "corpus_id": "a_bullet_load_matched_extended_20261223",
            "started_utc": now_utc(),
            "started_local": now_local(),
            "started_epoch": time.time(),
            "status": "running",
            "duration": 1800,
            "idle": 620,
            "heap": "512m",
            "total_waves": len(waves),
            "total_scenarios": total_scenarios,
            "waves": {},
            "analysis": None,
        }
    progress["corpus_id"] = progress.get("corpus_id", "a_bullet_load_matched_extended_20261223")
    progress["orchestrator_pid"] = os.getpid()
    progress["updated_utc"] = now_utc()
    progress["updated_local"] = now_local()
    progress.setdefault("waves", {})
    progress["status"] = "running"
    refresh_totals(progress, waves)
    save_progress(progress)
    (OUT / "orchestrator.pid").write_text(str(os.getpid()), encoding="utf-8")
    log(f"START orchestrator pid={os.getpid()} waves={len(waves)} total={total_scenarios}")

    for w in waves:
        wname = w["name"]
        summary_path = ROOT / "runs" / "v10_batches" / wname / "batch_summary.json"
        entry = progress["waves"].get(wname, {})
        if (entry.get("status") == "done" and entry.get("returncode") == 0
                and summary_path.exists()):
            log(f"SKIP {wname} (already done ok={entry.get('ok_count')}/{entry.get('total')})")
            continue

        log_path = OUT / f"w{w['wave']:02d}_batch.log"
        entry = {
            "wave": w["wave"],
            "name": wname,
            "status": "running",
            "started_utc": now_utc(),
            "started_local": now_local(),
            "started_epoch": time.time(),
            "log": str(log_path.relative_to(ROOT)),
            "scenarios": w["size"],
            "base_port": w["base_port"],
            "batch_root": str((ROOT / "runs" / "v10_batches" / wname).relative_to(ROOT)),
        }
        progress["current_wave"] = wname
        progress["waves"][wname] = entry
        progress["updated_utc"] = now_utc()
        progress["updated_local"] = now_local()
        save_progress(progress)
        log(f"START {wname} n={w['size']} port={w['base_port']}")

        cmd = [
            PY, "-X", "utf8", str(ROOT / "tools" / "run_v10_batch.py"),
            "--name", wname,
            "--scenarios", ",".join(w["fqcns"]),
            "--duration", "1800", "--idle", "620", "--heap", "512m",
            "--base-port", str(w["base_port"]),
        ]
        t0 = time.time()
        rc = -999
        err = None
        try:
            with open(log_path, "w", encoding="utf-8") as lf:
                p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT)
                rc = p.wait()
        except Exception as e:
            err = repr(e)
            log(f"ERROR running {wname}: {err}")
        elapsed = time.time() - t0
        entry["returncode"] = rc
        entry["finished_utc"] = now_utc()
        entry["finished_local"] = now_local()
        entry["finished_epoch"] = time.time()
        entry["elapsed_sec"] = round(elapsed, 1)
        entry["status"] = "done" if rc == 0 else "failed"
        entry["batch_summary_exists"] = summary_path.exists()
        if err:
            entry["error"] = err
        if summary_path.exists():
            try:
                bs = json.loads(summary_path.read_text(encoding="utf-8"))
                entry["ok_count"] = bs.get("ok_count")
                entry["total"] = bs.get("total")
                bad = [r.get("scenario") for r in bs.get("rows", []) if not r.get("ok")]
                entry["failed_scenarios"] = bad
            except Exception as e:
                entry["summary_error"] = str(e)
        progress["waves"][wname] = entry
        progress["updated_utc"] = now_utc()
        progress["updated_local"] = now_local()
        refresh_totals(progress, waves)
        save_progress(progress)
        log(f"END {wname} rc={rc} status={entry['status']} "
            f"ok={entry.get('ok_count')}/{entry.get('total')} elapsed={elapsed:.1f}s")

    # Analysis after all waves
    progress["updated_utc"] = now_utc()
    progress["updated_local"] = now_local()
    refresh_totals(progress, waves)
    analysis_log = OUT / "analysis_run.log"
    cmd = [PY, "-X", "utf8", str(OUT / "analyze_ext.py"), "--out", str(OUT)]
    analysis = {"started_utc": now_utc(), "started_local": now_local(),
                "cmd": cmd, "log": str(analysis_log.relative_to(ROOT))}
    log("START analyze_ext.py")
    rc_a = -999
    try:
        with open(analysis_log, "w", encoding="utf-8") as lf:
            p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=lf, stderr=subprocess.STDOUT)
            rc_a = p.wait()
    except Exception as e:
        analysis["error"] = repr(e)
    analysis["returncode"] = rc_a
    analysis["finished_utc"] = now_utc()
    analysis["finished_local"] = now_local()
    for fn in ("full_analysis.json", "collection_validation.json", "EXT_COLLECTION_REPORT.md"):
        fp = OUT / fn
        analysis[fn] = {"exists": fp.exists(), "size": fp.stat().st_size if fp.exists() else 0}
    progress["analysis"] = analysis
    log(f"END analyze_ext.py rc={rc_a}")

    # Final status MUST be "done" (not "finished") for the watcher.
    progress["status"] = "done"
    progress["all_waves_ok"] = all(
        progress["waves"].get(w["name"], {}).get("status") == "done"
        and progress["waves"].get(w["name"], {}).get("returncode") == 0
        for w in waves
    )
    progress["finished_utc"] = now_utc()
    progress["finished_local"] = now_local()
    progress["finished_epoch"] = time.time()
    if "started_epoch" in progress:
        progress["elapsed_sec"] = round(progress["finished_epoch"] - progress["started_epoch"], 1)
    progress["current_wave"] = None
    refresh_totals(progress, waves)
    progress["updated_utc"] = now_utc()
    progress["updated_local"] = now_local()
    save_progress(progress)
    log(f"ALL WAVES DONE status=done all_waves_ok={progress['all_waves_ok']} "
        f"analysis_rc={rc_a} elapsed={progress.get('elapsed_sec')}s")


if __name__ == "__main__":
    main()
