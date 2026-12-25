"""Run a batch of v10-calibrated leak scenarios (13 concurrent by default).

Each scenario gets its own run_experiment.ps1 process, port, output dir and log.
After all finish, parse result.json / bundle.json / app logs into a summary with
an explicit OK/FAIL judgement for *stand readiness* (not for the detector claim).

Usage:
  python tools/run_v10_batch.py --name smoke1 --scenarios LEAK_007,... --duration 300 --idle 0
  python tools/run_v10_batch.py --name full1  --scenarios ... --duration 1800 --idle 620
"""
import argparse
import json
import os
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_result(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return None


def bundle_state(p):
    try:
        b = json.loads(Path(p).read_text(encoding="utf-8"))
    except Exception:
        return {}
    st = b.get("stateStats") or []
    dur = (b.get("recording") or {}).get("durationSec")
    if not st:
        return {"durationSec": dur}
    last = st[-1]
    oom = any(bool(x.get("out_of_memory")) for x in st)
    stop = any(bool(x.get("safety_stop")) for x in st)
    return {
        "requests_total": last.get("requests_total"),
        "request_errors": last.get("request_errors"),
        "mechanisms": last.get("mechanisms"),
        "durationSec": dur,
        "oom": oom,
        "safety_stop": stop,
    }


def kill_leftovers(outdir):
    """Kill an app/collector that survived an early PowerShell exit (orphan)."""
    info = outdir / "info.json"
    if info.exists():
        try:
            pid = int(json.loads(info.read_text(encoding="utf-8")).get("pid") or 0)
        except Exception:
            pid = 0
        if pid > 0:
            ps = (f"$p=Get-CimInstance Win32_Process -Filter 'ProcessId={pid}'; "
                  f"if($p -and ($p.CommandLine -match 'apps\\.|lab\\.appkit')){{"
                  f"Stop-Process -Id {pid} -Force -ErrorAction SilentlyContinue}}")
            subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                           capture_output=True, text=True)
    out = str(outdir)
    ps = (f"Get-CimInstance Win32_Process -Filter \"Name='java.exe'\" | "
          f"Where-Object {{ $_.CommandLine -like '*lab.telemetry.Collector*' -and "
          f"$_.CommandLine -like '*{out}*' }} | "
          f"ForEach-Object {{ Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }}")
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps],
                   capture_output=True, text=True)


def app_err_oom(outdir):
    p = outdir / "app.err.log"
    if not p.exists():
        return False
    try:
        return "OutOfMemoryError" in p.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return False


def judge(exit_code, res, bstate, oom, duration):
    reasons = []
    ok = True
    if exit_code != 0:
        ok = False
        reasons.append(f"exit={exit_code}")
    if res is None:
        ok = False
        reasons.append("no result.json")
        return ok, reasons
    dq = res.get("dataQuality", {})
    gs = dq.get("globalStatus")
    if gs not in ("OK", None):
        ok = False
        reasons.append(f"globalStatus={gs}")
    if dq.get("collectionErrors"):
        ok = False
        reasons.append("collectionErrors")
    if oom:
        ok = False
        reasons.append("OOM")
    if bstate.get("request_errors") not in (None, 0):
        ok = False
        reasons.append(f"request_errors={bstate.get('request_errors')}")
    g1 = res.get("channels", {}).get("G1", {})
    if g1.get("status") not in ("VALID", "DEGRADED"):
        ok = False
        reasons.append(f"G1={g1.get('status')}")
    if duration and duration >= 600:
        rd = bstate.get("durationSec")
        if rd is None or not (1500 <= rd <= 2500):
            ok = False
            reasons.append(f"recording_duration={rd}")
    return ok, reasons


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--name", required=True)
    ap.add_argument("--scenarios", required=True)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--idle", type=int, default=620)
    ap.add_argument("--heap", default="512m")
    ap.add_argument("--base-port", type=int, default=19800)
    ap.add_argument("--timeout-extra", type=int, default=900)
    args = ap.parse_args()

    ids = [s.strip() for s in args.scenarios.split(",") if s.strip()]
    outroot = ROOT / "runs" / "v10_batches" / args.name
    outroot.mkdir(parents=True, exist_ok=True)

    env = dict(os.environ)
    env["LEAKLAB_PARAMS"] = str(ROOT / "catalog" / "calibration_v10.json")
    env["LEAKLAB_CONTAINER_LIMIT_MIB"] = "1024"
    env["LEAKLAB_THREAD_STACK_MIB"] = "1"

    procs = []
    for i, sid in enumerate(ids):
        out = outroot / sid
        out.mkdir(parents=True, exist_ok=True)
        log = open(out / "_runner.log", "w", encoding="utf-8")
        cmd = ["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass",
               "-File", str(ROOT / "scripts" / "run_experiment.ps1"),
               "-Scenario", sid, "-Port", str(args.base_port + i),
               "-DurationSec", str(args.duration), "-IdleSec", str(args.idle),
               "-Heap", args.heap, "-Out", str(out)]
        print(f"LAUNCH {sid} port={args.base_port + i}", flush=True)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        procs.append((sid, out, log, subprocess.Popen(cmd, cwd=str(ROOT), env=env,
                                                      stdout=log, stderr=subprocess.STDOUT,
                                                      creationflags=flags)))

    deadline = time.time() + args.duration + args.idle + args.timeout_extra
    killed = set()
    for sid, out, log, p in procs:
        remain = max(1, int(deadline - time.time()))
        try:
            p.wait(timeout=remain)
        except subprocess.TimeoutExpired:
            killed.add(sid)
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)],
                           capture_output=True, text=True)
        log.close()
        kill_leftovers(out)

    rows = []
    for sid, out, log, p in procs:
        res = load_result(out / "result.json")
        bstate = bundle_state(out / "bundle.json")
        oom = bool(bstate.get("oom"))
        ok, reasons = judge(p.returncode, res, bstate, oom, args.duration)
        if sid in killed:
            ok = False
            reasons.append("runner timeout/killed")
        g1 = (res or {}).get("channels", {}).get("G1", {})
        nat = (res or {}).get("channels", {}).get("H_native", {})
        rows.append({
            "scenario": sid,
            "ok": ok,
            "reasons": reasons,
            "exit": p.returncode,
            "globalStatus": (res or {}).get("dataQuality", {}).get("globalStatus"),
            "verdict": (res or {}).get("verdicts", {}).get("H_heap", {}).get("verdict"),
            "G1": g1.get("status"),
            "series": g1.get("seriesType"),
            "nGc": g1.get("nGc"),
            "bH": g1.get("bH"),
            "S": g1.get("S_g1_v2"),
            "H_native": nat.get("status"),
            "b_res": nat.get("b_res"),
            "requests": bstate.get("requests_total"),
            "request_errors": bstate.get("request_errors"),
            "oom": oom,
            "app_err_oom": app_err_oom(out),
            "recordingSec": bstate.get("durationSec"),
        })

    summary = {"batch": args.name, "duration": args.duration, "idle": args.idle,
               "heap": args.heap, "ok_count": sum(1 for r in rows if r["ok"]),
               "total": len(rows), "rows": rows}
    (outroot / "batch_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nBATCH {args.name}: OK {summary['ok_count']}/{summary['total']}")
    print(f"{'scenario':10s} {'ok':3s} {'exit':4s} {'G1':10s} {'series':10s} {'nGc':4s} "
          f"{'bH':>8s} {'S':>6s} {'verdict':16s} reasons")
    for r in rows:
        print(f"{r['scenario']:10s} {str(r['ok']):3s} {str(r['exit']):4s} "
              f"{str(r['G1']):10s} {str(r['series']):10s} {str(r['nGc']):4s} "
              f"{(r['bH'] if r['bH'] is not None else 0):8.4f} "
              f"{(r['S'] if r['S'] is not None else 0):6.3f} {str(r['verdict']):16s} "
              f"{','.join(r['reasons'])}")


if __name__ == "__main__":
    main()
