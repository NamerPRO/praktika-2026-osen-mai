# -*- coding: utf-8 -*-
"""Own collection orchestrator modeled on tools/run_v10_batch.py + scripts/run_experiment.ps1.

Reason for this runner: the shared build/classes directory is concurrently modified by
other independent subagents (Gradle cleans/failed compiles), so this orchestrator uses
a private, immutable classpath directory containing the stand's lab/* classes plus this
corpus's package, compiled once with javac (Java 24, UTF-8). It launches the same
app main classes and the same lab.telemetry.Collector with the same environment and
arguments as scripts/run_experiment.ps1, writes all artifacts to the standard batch
layout runs/v10_batches/<batch>/<FQCN>/, and writes batch_summary.json.

Usage:
  python collect_private.py --name col_absth_rev_20261222_w01 --scenarios "FQ1,..." \
      --duration 1800 --idle 620 --heap 512m --base-port 33000
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
RUNTIME = ROOT / "runs" / "collection_absth_rev_20261222"
DEFAULT_CLASSES = RUNTIME / "private_classes"
JAVA = shutil.which("java") or "java"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def now_utc():
    return datetime.now(timezone.utc).isoformat()


def load_json(p, default=None):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return default


def http_get_json(url, timeout=10):
    with urllib.request.urlopen(url, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def http_post_json(url, timeout=10):
    req = urllib.request.Request(url, data=b"{}", method="POST",
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def kill_tree(pid):
    if not pid:
        return
    try:
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(pid)],
                       capture_output=True, text=True, timeout=30)
    except Exception:
        pass


class Progress:
    def __init__(self, path):
        self.path = Path(path)
        self.lock = threading.Lock()
        self.data = {"started_at_utc": now_utc(), "updated_at_utc": now_utc(), "scenarios": {}}
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")

    def update(self, short, status, **kw):
        with self.lock:
            ent = self.data["scenarios"].setdefault(short, {})
            ent["status"] = status
            ent["updated_at_utc"] = now_utc()
            ent.update(kw)
            self.data["updated_at_utc"] = now_utc()
            try:
                self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:
                pass


def wait_ready(base, timeout_sec, proc):
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if proc.poll() is not None:
            return False, "app_exited"
        try:
            h = http_get_json(base + "/health", 5)
            if h.get("ready"):
                return True, "ok"
        except Exception:
            pass
        time.sleep(0.5)
    return False, "timeout"


def run_scenario(fqcn, port, out, duration, idle, heap, classes, progress):
    out.mkdir(parents=True, exist_ok=True)
    short = fqcn.split(".")[-1]
    run_id = "%s_%s" % (short, datetime.now().strftime("%Y%m%d_%H%M%S"))
    runner_log = open(out / "_runner.log", "w", encoding="utf-8")
    app_out_p = out / "app.out.log"
    app_err_p = out / "app.err.log"
    col_out_p = out / "collector.out.log"
    col_err_p = out / "collector.err.log"

    def log(msg):
        line = "[%s] %s" % (now_utc(), msg)
        runner_log.write(line + "\n")
        runner_log.flush()

    env = dict(os.environ)
    env["LEAKLAB_PORT"] = str(port)
    env["LEAKLAB_JFR_FILE"] = str(out / "app.jfr")
    env["LEAKLAB_RUN_ID"] = run_id
    env["LEAKLAB_SAMPLE_MS"] = "1000"
    env["LEAKLAB_AUTO_START"] = "false"
    env["LEAKLAB_PARAMS"] = str(ROOT / "catalog" / "calibration_v10.json")
    env["LEAKLAB_CONTAINER_LIMIT_MIB"] = "1024"
    env["LEAKLAB_THREAD_STACK_MIB"] = "1"

    base = "http://127.0.0.1:%d" % port
    app = None
    col = None
    exit_code = 1
    app_f = open(app_out_p, "w", encoding="utf-8", errors="replace")
    app_e = open(app_err_p, "w", encoding="utf-8", errors="replace")
    try:
        progress.update(short, "launching", port=port, fqcn=fqcn, out=str(out))
        log("LAUNCH %s port=%d classes=%s" % (fqcn, port, classes))
        app = subprocess.Popen([JAVA, "-Xmx" + heap, "-cp", str(classes), fqcn],
                               cwd=str(ROOT), env=env, stdout=app_f, stderr=app_e,
                               creationflags=CREATE_NO_WINDOW)
        progress.update(short, "waiting_ready", pid=app.pid, port=port)
        ok, why = wait_ready(base, 90, app)
        if not ok:
            log("READY_FAILED %s (%s)" % (why, fqcn))
            raise RuntimeError("app not ready: " + why)
        log("READY %s" % fqcn)
        progress.update(short, "ready", pid=app.pid)

        if idle > 0:
            idle_end = time.time() + idle
            progress.update(short, "idle", idle_sec=idle)
            log("IDLE %d sec" % idle)
            while time.time() < idle_end:
                if app.poll() is not None:
                    log("DIED_DURING_IDLE exit=%s" % app.poll())
                    raise RuntimeError("app exited during idle")
                time.sleep(min(10.0, max(0.1, idle_end - time.time())))
            if app.poll() is not None:
                raise RuntimeError("app exited during idle")

        ok, why = wait_ready(base, 10, app)
        if not ok:
            log("HEALTH_BEFORE_START_FAILED %s" % why)
            raise RuntimeError("app not healthy before scenario start")
        http_post_json(base + "/scenario/start", 10)
        log("SCENARIO_STARTED %s" % fqcn)
        progress.update(short, "collecting", app_pid=app.pid)

        col_f = open(col_out_p, "w", encoding="utf-8", errors="replace")
        col_e = open(col_err_p, "w", encoding="utf-8", errors="replace")
        try:
            col_cmd = [JAVA, "-Xmx2g", "-cp", str(classes), "lab.telemetry.Collector",
                       "--port", str(port), "--out", str(out), "--run-id", run_id,
                       "--app-id", short, "--duration-sec", str(duration),
                       "--interval-ms", "1000", "--detect", "true", "--auto-start", "false"]
            col = subprocess.Popen(col_cmd, cwd=str(ROOT), env=env, stdout=col_f, stderr=col_e,
                                   creationflags=CREATE_NO_WINDOW)
            progress.update(short, "collecting", app_pid=app.pid, collector_pid=col.pid)
            try:
                col_code = col.wait(timeout=duration + 300)
            except subprocess.TimeoutExpired:
                log("COLLECTOR_TIMEOUT killed")
                kill_tree(col.pid)
                col_code = -1
        finally:
            col_f.close()
            col_e.close()
        log("COLLECTOR_EXIT %s" % col_code)
        if col_code != 0:
            log("WARN collector exit=%s (see collector.err.log)" % col_code)

        if not (out / "result.json").exists():
            log("NO_RESULT_JSON")
            exit_code = 2
        else:
            exit_code = 0
        try:
            st = http_get_json(base + "/state", 10)
            err_count = int(st.get("request_errors") or 0)
            req_total = int(st.get("requests_total") or 0)
            if err_count > 0:
                log("HEALTH request_errors=%d/%d" % (err_count, req_total))
                if exit_code == 0:
                    exit_code = 3
            else:
                log("HEALTH OK request_errors=0/%d" % req_total)
        except Exception as e:
            log("HEALTH check failed: %r" % (e,))
    except Exception as e:
        log("ERROR %r" % (e,))
    finally:
        try:
            http_post_json(base + "/shutdown", 10)
            log("SHUTDOWN sent")
        except Exception as e:
            log("SHUTDOWN request failed: %r" % (e,))
        if app is not None:
            try:
                app.wait(timeout=15)
            except subprocess.TimeoutExpired:
                log("FORCE_KILL app pid=%s" % app.pid)
                kill_tree(app.pid)
                try:
                    app.wait(timeout=10)
                except Exception:
                    pass
        if col is not None and col.poll() is None:
            log("FORCE_KILL collector pid=%s" % col.pid)
            kill_tree(col.pid)
        app_f.close()
        app_e.close()
        log("DONE exit_code=%s" % exit_code)
        runner_log.close()
    progress.update(short, "done", exit_code=exit_code, port=port)
    return fqcn, exit_code, port, str(out)


def make_row(fqcn, exit_code, port, out_str, duration_req):
    out = Path(out_str)
    res = load_json(out / "result.json", None)
    b = load_json(out / "bundle.json", None)
    dq = (res or {}).get("dataQuality", {}) if isinstance(res, dict) else {}
    g1 = ((res or {}).get("channels", {}) or {}).get("G1", {}) if isinstance(res, dict) else {}
    nat = ((res or {}).get("channels", {}) or {}).get("H_native", {}) if isinstance(res, dict) else {}
    st = (b or {}).get("stateStats", []) if isinstance(b, dict) else []
    last = st[-1] if st else {}
    rec = (b or {}).get("recording", {}) if isinstance(b, dict) else {}
    app_err = ""
    p = out / "app.err.log"
    if p.exists():
        try:
            app_err = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            pass
    app_oom = "OutOfMemoryError" in app_err
    reasons = []
    ok = True
    if exit_code != 0:
        ok = False
        reasons.append("exit=%s" % exit_code)
    if res is None:
        ok = False
        reasons.append("no result.json")
    if dq.get("collectionErrors"):
        ok = False
        reasons.append("collectionErrors")
    if app_oom:
        ok = False
        reasons.append("OOM")
    if last.get("request_errors") not in (None, 0):
        ok = False
        reasons.append("request_errors=%s" % last.get("request_errors"))
    if g1.get("status") not in ("VALID", "DEGRADED"):
        ok = False
        reasons.append("G1=%s" % g1.get("status"))
    return {
        "scenario": fqcn,
        "ok": ok,
        "reasons": reasons,
        "exit": exit_code,
        "globalStatus": dq.get("globalStatus"),
        "verdict": ((res or {}).get("verdicts", {}) or {}).get("H_heap", {}).get("verdict") if isinstance(res, dict) else None,
        "G1": g1.get("status"),
        "series": g1.get("seriesType"),
        "nGc": g1.get("nGc"),
        "bH": g1.get("bH"),
        "S": g1.get("S_g1_v2"),
        "H_native": nat.get("status"),
        "b_res": nat.get("b_res"),
        "requests": last.get("requests_total"),
        "request_errors": last.get("request_errors"),
        "oom": False,
        "app_err_oom": app_oom,
        "recordingSec": rec.get("durationSec"),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--idle", type=int, default=620)
    ap.add_argument("--heap", default="512m")
    ap.add_argument("--base-port", type=int, required=True)
    ap.add_argument("--classes", default=str(DEFAULT_CLASSES))
    args = ap.parse_args()

    classes = Path(args.classes)
    if not (classes / "lab" / "appkit" / "App.class").exists():
        print("ERROR: private classes missing at %s" % classes, flush=True)
        return 2
    ids = [s.strip() for s in args.scenarios.split(",") if s.strip()]
    outroot = ROOT / "runs" / "v10_batches" / args.name
    outroot.mkdir(parents=True, exist_ok=True)
    progress = Progress(RUNTIME / (args.name + "_progress.json"))
    print("[%s] BATCH %s launching %d scenarios ports %d..%d duration=%d idle=%d heap=%s classes=%s" % (
        now_utc(), args.name, len(ids), args.base_port, args.base_port + len(ids) - 1,
        args.duration, args.idle, args.heap, classes), flush=True)

    results = []
    with ThreadPoolExecutor(max_workers=len(ids)) as ex:
        futs = []
        for i, fqcn in enumerate(ids):
            p = args.base_port + i
            print("[%s] LAUNCH %s port=%d" % (now_utc(), fqcn, p), flush=True)
            futs.append(ex.submit(run_scenario, fqcn, p, outroot / fqcn, args.duration,
                                  args.idle, args.heap, classes, progress))
        for f in futs:
            try:
                fqcn, code, port, out_str = f.result()
                print("[%s] DONE %s exit=%s port=%d" % (now_utc(), fqcn, code, port), flush=True)
                results.append((fqcn, code, port, out_str))
            except Exception as e:
                print("[%s] FUTURE_ERROR %r" % (now_utc(), e), flush=True)

    rows = []
    for fqcn, code, port, out_str in results:
        rows.append(make_row(fqcn, code, port, out_str, args.duration))
    summary = {
        "batch": args.name,
        "duration": args.duration,
        "idle": args.idle,
        "heap": args.heap,
        "orchestrator": "collect_private.py (modeled on tools/run_v10_batch.py + scripts/run_experiment.ps1, private classpath)",
        "classes_dir": str(classes),
        "ok_count": sum(1 for r in rows if r["ok"]),
        "total": len(rows),
        "rows": rows,
    }
    (outroot / "batch_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("[%s] BATCH %s DONE: ok=%d/%d" % (now_utc(), args.name, summary["ok_count"], summary["total"]), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
