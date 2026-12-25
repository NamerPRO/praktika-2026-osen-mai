#!/usr/bin/env python3
"""Retained-memory harness (independent of the detector's verdict).

Для сценария:
  1) запускает приложение с заданным -Xmx и JFR;
  2) на интервалах делает принудительный полный GC (jcmd GC.run) и снимает
     post-GC histogram (jcmd GC.class_histogram) -> живые объекты класса;
  3) считает рост живых байт класса (OLS) = retainedGrowthMiBPerSec;
  4) по возможности извлекает GC-root path из JFR OldObjectSample;
  5) может прогнать контрольный сценарий.

Важно: класс-гистограмма даёт SHALLOW-размер живых объектов после GC, а не
доминирующий retained size; для массивов shallow≈retained, для графов
(Picker -> catalog) retained больше shallow. Это документируется в отчёте.
Никаких решений по вердикту Stage 1 harness не использует.

Пример:
  python tools/retained_harness.py --scenario LEAK_004 --heap 8g \
      --duration 30 --interval 3 --target-class 'Leaks$InnerClassReference$Picker' \
      --root-path 'static Leaks$InnerClassReference.RETAINED -> Picker -> this$0 -> catalog' \
      --out reports/retained
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
JDK = r"C:\Program Files\Java\jdk-24\bin"
JAVA = os.path.join(JDK, "java.exe")
JCMD = os.path.join(JDK, "jcmd.exe")
JFR = os.path.join(JDK, "jfr.exe")
CLASSES = os.path.join(ROOT, "build", "classes")
CATALOG = os.path.join(ROOT, "catalog", "index.json")


def catalog():
    return {e["scenario_id"]: e for e in json.load(open(CATALOG, encoding="utf-8"))}


def http(url, method="GET", timeout=10):
    req = urllib.request.Request(url, method=method)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def http_json(port, path, timeout=5):
    return json.loads(http("http://127.0.0.1:%d%s" % (port, path), timeout=timeout).decode("utf-8"))


def wait_health(port, timeout=90):
    base = "http://127.0.0.1:%d/health" % port
    t0 = time.time()
    while time.time() - t0 < timeout:
        try:
            http(base)
            return True
        except Exception:
            time.sleep(0.5)
    return False


def jcmd(pid, *args, timeout=60):
    try:
        r = subprocess.run([JCMD, str(pid)] + list(args), capture_output=True,
                           text=True, timeout=timeout)
        return r.stdout, r.returncode
    except Exception as e:
        return "", -1


def class_histogram(pid):
    out, rc = jcmd(pid, "GC.class_histogram")
    m = {}
    for line in out.splitlines():
        mm = re.match(r"\s*\d+:\s+(\d+)\s+(\d+)\s+(\S+)", line)
        if mm:
            m[mm.group(3)] = (int(mm.group(1)), int(mm.group(2)))
    return m


def heap_used_mib(pid):
    out, _ = jcmd(pid, "GC.heap_info")
    mm = re.search(r"used\s+(\d+)K", out)
    return int(mm.group(1)) / 1024.0 if mm else None


def target_metrics(hist, target):
    # точное имя, иначе — подстрока (для [B и т.п.)
    if target in hist:
        return hist[target]
    for cls, v in hist.items():
        if target in cls:
            return v
    return None


def ols_fit(xs, ys):
    n = len(xs)
    if n < 2:
        return None, None, None
    mx = sum(xs) / n
    my = sum(ys) / n
    den = sum((x - mx) ** 2 for x in xs)
    if den == 0:
        return None, None, None
    slope = sum((x - mx) * (y - my) for x, y in zip(xs, ys)) / den
    intercept = my - slope * mx
    ss_tot = sum((y - my) ** 2 for y in ys)
    ss_res = sum((y - (intercept + slope * x)) ** 2 for x, y in zip(xs, ys))
    r2 = (1 - ss_res / ss_tot) if ss_tot > 0 else None
    return slope, intercept, r2


def ols_slope(xs, ys):
    return ols_fit(xs, ys)[0]


def jfr_old_paths(jfr_path, target, timeout=120):
    """Best-effort извлечение путей из jdk.OldObjectSample (короткая запись)."""
    if not os.path.isfile(jfr_path):
        return [], "no_jfr"
    if os.path.getsize(jfr_path) > 60 * 1024 * 1024:
        return [], "jfr_too_large"
    try:
        r = subprocess.run([JFR, "print", "--json", "--events", "jdk.OldObjectSample",
                            jfr_path], capture_output=True, text=True, timeout=timeout)
    except Exception:
        return [], "jfr_timeout"
    if r.returncode not in (0, 1) or not r.stdout.strip():
        return [], "jfr_error"
    try:
        d = json.loads(r.stdout)
    except Exception:
        return [], "jfr_parse_error"
    evs = d.get("events") if isinstance(d, dict) else d
    paths = []
    for e in (evs or []):
        s = json.dumps(e, ensure_ascii=False)
        if target not in s:
            continue
        # ищем вложенные строки root/referrer/chain
        def walk(o):
            out = []
            if isinstance(o, dict):
                for k, v in o.items():
                    if isinstance(v, str) and any(t in k.lower() for t in ("root", "referr", "chain")):
                        out.append(v)
                    else:
                        out += walk(v)
            elif isinstance(o, list):
                for v in o:
                    out += walk(v)
            return out
        p = walk(e)
        if p:
            paths.append(" | ".join(p))
    if not paths:
        return [], "no_target_samples"
    from collections import Counter
    return [Counter(paths).most_common(1)[0][0]], "ok"


def jfr_retention_paths(jfr_path, target, timeout=180):
    """Парсит retention-дамп (path-to-gc-roots=true): referrer-цепочки и root."""
    if not os.path.isfile(jfr_path):
        return [], "no_retention_file"
    try:
        r = subprocess.run([JFR, "print", "--json", "--events", "jdk.OldObjectSample",
                            jfr_path], capture_output=True, text=True, timeout=timeout)
    except Exception:
        return [], "jfr_timeout"
    try:
        d = json.loads(r.stdout)
        ev = (d.get("recording") or {}).get("events") or []
    except Exception:
        return [], "jfr_parse_error"
    out = []
    for e in ev:
        v = e.get("values") or {}
        obj = v.get("object") or {}
        cls = (obj.get("type") or {}).get("name")
        if not cls or target not in cls:
            continue
        chain = []
        cur = obj.get("referrer")
        while isinstance(cur, dict) and len(chain) < 64:
            fld = (cur.get("field") or {}).get("name")
            holder = cur.get("object") or {}
            hcls = (holder.get("type") or {}).get("name")
            step = ("%s.%s" % (hcls, fld)) if hcls and fld else (fld or hcls)
            if step:
                chain.append(step)
            cur = holder.get("referrer")
        out.append({"class": cls, "root": v.get("root"), "chain": chain,
                    "objectAge": v.get("objectAge"),
                    "allocationTime": v.get("allocationTime"),
                    "objectSize": v.get("objectSize")})
    return out, ("ok" if out else "no_target_samples")


def retention_dump(pid, out_file):
    """jcmd JFR.dump path-to-gc-roots=true (как Collector.retentionDump)."""
    out, _ = jcmd(pid, "JFR.check")
    m = re.search(r"name=([^\s,]+)", out)
    name = m.group(1) if m else "leaklab-app"
    out, rc = jcmd(pid, "JFR.dump", "name=" + name, "path-to-gc-roots=true",
                   "filename=" + out_file, timeout=180)
    if os.path.isfile(out_file) and os.path.getsize(out_file) > 0:
        return True, "ok"
    return False, "dump_failed rc=%s %s" % (rc, out[-200:])


def run_once(scn, entry, args, run_idx, port):
    outdir = os.path.join(args.out, "%s_r%d" % (scn, run_idx))
    os.makedirs(outdir, exist_ok=True)
    jfr_path = os.path.join(outdir, "app.jfr")
    env = dict(os.environ)
    env.update({
        "LEAKLAB_PORT": str(port),
        "LEAKLAB_JFR_FILE": jfr_path,
        "LEAKLAB_RUN_ID": "%s_r%d" % (scn, run_idx),
        "LEAKLAB_SAMPLE_MS": "1000",
        "LEAKLAB_AUTO_START": "false",
        "LEAKLAB_DISABLE_SAFETY_STOP": "true",  # измеряем рост, а не защиту
    })
    log = open(os.path.join(outdir, "app.out.log"), "w", encoding="utf-8")
    err = open(os.path.join(outdir, "app.err.log"), "w", encoding="utf-8")
    p = subprocess.Popen([JAVA, "-Xmx" + args.heap, "-cp", args.classes, entry],
                         env=env, stdout=log, stderr=err)
    rec = {"scenarioId": scn, "runId": "%s_r%d" % (scn, run_idx),
           "durationSec": args.duration, "heap": args.heap,
           "targetClass": args.target_class, "samples": [],
           "validity": "OK", "excludedReasons": []}
    try:
        if not wait_health(port):
            rec["validity"] = "INVALID"
            rec["excludedReasons"].append("app_not_ready")
            return rec
        if args.h0_only:
            jcmd(p.pid, "GC.run")
            time.sleep(0.5)
            rec["h0MiB"] = heap_used_mib(p.pid)
            return rec
        http("http://127.0.0.1:%d/scenario/start" % port, method="POST")
        t0 = time.time()
        while True:
            el = time.time() - t0
            if el > args.duration:
                break
            time.sleep(min(args.interval, max(0.0, args.duration - el)))
            el = round(time.time() - t0, 3)
            _, rc = jcmd(p.pid, "GC.run")
            time.sleep(0.4)
            h = class_histogram(p.pid)
            tm = target_metrics(h, args.target_class)
            hu = heap_used_mib(p.pid)
            try:
                st = http_json(port, "/state")
                mech = st.get("mechanism_stats")
            except Exception:
                mech = None
            if tm is None:
                rec["excludedReasons"].append("target_missing@%ss" % el)
                rec["samples"].append({"t": el, "target": None, "heapUsedMiB": hu, "mech": mech})
            else:
                rec["samples"].append({"t": el, "count": tm[0], "bytes": tm[1],
                                       "heapUsedMiB": hu, "mech": mech})
            if p.poll() is not None:
                rec["termination"] = {"t": el, "exitCode": p.poll()}
                rec["excludedReasons"].append("app_exited@%ss" % el)
                break
        if args.retention and (args.repeats == 1 or run_idx == 1):
            rf = os.path.join(outdir, "app.retention.jfr")
            ok, st = retention_dump(p.pid, rf)
            rec["retentionStatus"] = st
            if ok:
                paths, s = jfr_retention_paths(rf, args.target_class)
                rec["jfrStatus"] = s
                if paths:
                    rec["gcRootPathJfr"] = paths[0]
                    rec["jfrSamples"] = paths[:5]
    except Exception as e:
        rec["excludedReasons"].append("run_error: %r" % e)
    finally:
        try:
            http("http://127.0.0.1:%d/shutdown" % port, method="POST", timeout=5)
        except Exception:
            pass
        try:
            p.wait(timeout=20)
        except Exception:
            try:
                p.kill()
            except Exception:
                pass
        log.close(); err.close()

    try:
        errtext = open(os.path.join(outdir, "app.err.log"), encoding="utf-8", errors="ignore").read()
        rec["oom"] = ("OutOfMemoryError" in errtext)
    except Exception:
        rec["oom"] = None
    good = [s for s in rec["samples"] if s.get("bytes") is not None]
    if len(good) >= 2:
        xs = [s["t"] for s in good]
        ys = [s["bytes"] for s in good]
        slope, intercept, r2 = ols_fit(xs, ys)
        rec["retainedObjects"] = good[-1]["count"]
        rec["retainedHeapMiB"] = round(good[-1]["bytes"] / (1024 * 1024), 3)
        rec["retainedGrowthMiBPerSec"] = round(slope / (1024 * 1024), 4) if slope is not None else None
        rec["r2"] = round(r2, 5) if r2 is not None else None
        rec["fitPoints"] = len(good)
        rec["fitSpanSec"] = round(xs[-1] - xs[0], 3)
        rates = []
        for i in range(1, len(good)):
            dt = good[i]["t"] - good[i - 1]["t"]
            if dt > 0:
                rates.append(round((good[i]["bytes"] - good[i - 1]["bytes"]) / dt / (1024 * 1024), 3))
        rec["intervalRatesMiBPerSec"] = rates
        rec["mechanismStatsLast"] = good[-1].get("mech")
    else:
        rec["validity"] = "INVALID" if rec["validity"] == "OK" else rec["validity"]
        rec["excludedReasons"].append("fewer_than_2_post_gc_samples")
        rec["retainedGrowthMiBPerSec"] = None
        rec["mechanismStatsLast"] = (rec["samples"][-1].get("mech") if rec["samples"] else None)
    rec["gcRootPath"] = args.root_path
    if args.jfr:
        paths, status = jfr_old_paths(jfr_path, args.target_class)
        if status == "ok" and paths:
            rec["gcRootPathJfr"] = paths[0]
        rec["jfrStatus"] = status
    return rec


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scenario", required=True)
    ap.add_argument("--heap", default="4g")
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--interval", type=float, default=10.0)
    ap.add_argument("--target-class", required=True)
    ap.add_argument("--classes", default=CLASSES)
    ap.add_argument("--root-path", default=None)
    ap.add_argument("--control", default=None)
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--port", type=int, default=19700)
    ap.add_argument("--jfr", action="store_true")
    ap.add_argument("--retention", action="store_true")
    ap.add_argument("--h0-only", action="store_true")
    ap.add_argument("--out", default=os.path.join(ROOT, "reports", "retained"))
    args = ap.parse_args()

    cat = catalog()
    if args.scenario not in cat:
        print("unknown scenario", file=sys.stderr); return 2
    os.makedirs(args.out, exist_ok=True)
    records = []
    for i in range(1, args.repeats + 1):
        rec = run_once(args.scenario, cat[args.scenario]["entrypoint"], args, i, args.port + i)
        records.append(rec)
        print("%s r%d: growth=%s MiB/s retained=%s MiB samples=%d validity=%s %s"
              % (rec["scenarioId"], i, rec.get("retainedGrowthMiBPerSec"),
                 rec.get("retainedHeapMiB"), len(rec["samples"]),
                 rec["validity"], rec["excludedReasons"]))
    out = {"scenario": args.scenario, "targetClass": args.target_class,
           "rootPath": args.root_path, "runs": records}
    if args.control:
        c = dict(args); c.scenario = args.control
        ctrl = run_once(args.control, cat[args.control]["entrypoint"], args, 1, args.port + 50)
        out["control"] = ctrl
        out["controlGrowthMiBPerSec"] = ctrl.get("retainedGrowthMiBPerSec")
    path = os.path.join(args.out, "harness_%s.json" % args.scenario)
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    print("written:", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())