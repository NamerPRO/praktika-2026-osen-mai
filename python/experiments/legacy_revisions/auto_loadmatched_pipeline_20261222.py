# -*- coding: utf-8 -*-
"""Watcher: after load-matched 150 corpus finishes AND validates 150/150, run features + final training.

Writes logs/status under ml-research/reports/tables/loadmatched_final_20261222/.
No action if validation fails; keeps polling for reruns up to MAX_WAIT_H hours.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
PROGRESS = PROOF / "runs" / "collection_absth_loadmatched_20261222" / "progress.json"
TABLES = ROOT / "reports" / "tables" / "loadmatched_final_20261222"
TABLES.mkdir(parents=True, exist_ok=True)
LOG = TABLES / "auto_pipeline.log"
STATUS = TABLES / "auto_pipeline_status.json"
PU = ROOT / "experiments" / "process_loadmatched_20261222.py"
FINAL = ROOT / "experiments" / "final_loadmatched_train_eval_20261222.py"
VENV_PY = ROOT / ".venv" / "Scripts" / "python.exe"
PY = str(VENV_PY) if VENV_PY.exists() else sys.executable
MAX_WAIT_H = 16.0


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def log(msg):
    line = f"[{now()}] {msg}"
    print(line, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def status(**kw):
    cur = {}
    if STATUS.exists():
        try:
            cur = json.loads(STATUS.read_text(encoding="utf-8"))
        except Exception:
            cur = {}
    cur.update(kw)
    cur["updated_utc"] = now()
    STATUS.write_text(json.dumps(cur, ensure_ascii=False, indent=2), encoding="utf-8")


def run(cmd, label, timeout=3600):
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    log(f"RUN {label}: {' '.join(map(str, cmd))}")
    with LOG.open("a", encoding="utf-8") as f:
        p = subprocess.run([str(x) for x in cmd], cwd=str(WORKSPACE), env=env,
                           stdout=f, stderr=subprocess.STDOUT, timeout=timeout)
    log(f"END {label}: returncode={p.returncode}")
    return p.returncode


def collection_done_and_valid():
    if not PROGRESS.exists():
        return False, "no_progress"
    try:
        pr = json.loads(PROGRESS.read_text(encoding="utf-8"))
    except Exception:
        return False, "progress_unparsable"
    if str(pr.get("status")) != "done":
        return False, f"collection_status={pr.get('status')}"
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    p = subprocess.run([PY, "-X", "utf8", str(PU), "--check-only"], cwd=str(WORKSPACE), env=env,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    return (p.returncode == 0), f"validation_check_rc={p.returncode}"


def main():
    status(state="waiting", started_utc=now(), pid=os.getpid(),
           progress_path=str(PROGRESS), note="waits for collection status=done and 150/150 valid")
    log("watcher started")
    t0 = time.time()
    last_note = None
    while True:
        if time.time() - t0 > MAX_WAIT_H * 3600:
            log("TIMEOUT waiting for collection/validation")
            status(state="timeout")
            return 1
        try:
            ok, note = collection_done_and_valid()
        except Exception as e:
            ok, note = False, f"check_error:{type(e).__name__}:{e}"
        if ok:
            log("collection done and validation 150/150 OK")
            status(state="validated", note=note)
            break
        if note != last_note:
            log(f"waiting: {note}")
            status(state="waiting", note=note)
            last_note = note
        time.sleep(60)

    rc = run([PY, "-X", "utf8", PU], "build_loadmatched_features", timeout=3600)
    if rc != 0:
        log("feature build failed; abort")
        status(state="features_failed", returncode=rc)
        return 2
    status(state="features_built")
    rc = run([PY, "-X", "utf8", FINAL], "final_train_eval", timeout=7200)
    if rc != 0:
        log("final training/eval failed; abort")
        status(state="training_failed", returncode=rc)
        return 3
    status(state="final_trained")
    CORR = ROOT / "experiments" / "eval_corrected_models_on_loadmatched_20261222.py"
    rc = run([PY, "-X", "utf8", CORR], "corrected_models_lm_test45", timeout=3600)
    if rc != 0:
        log("corrected-model eval failed; abort")
        status(state="correction_eval_failed", returncode=rc)
        return 4
    log("pipeline completed successfully")
    status(state="completed", finished_utc=now())
    return 0


if __name__ == "__main__":
    sys.exit(main())
