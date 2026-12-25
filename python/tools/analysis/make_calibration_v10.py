"""Generate a v10 corpus calibration overlay from the static audit estimates.

Goal: make leak scenarios runnable at -Xmx512m/1800s (no OOM) while keeping a
preregistered mix of fast / borderline / slow rates (F=0.12, B=0.08, S=0.03 MiB/s).
This is a STARTING POINT from upper-bound estimates; a pilot must verify it.

Scaling model: for a scenario with k size knobs, each is scaled by f^(1/k),
f = target / estimated_rate, so the multiplicative rate scales by ~f. Integer
floors are checked; if the floor still exceeds the target, the scenario is
flagged FLOOR_EXCEEDS_TARGET (needs a finer knob or lower rps).

Outputs:
  catalog/calibration_v10.json          (consumed by ParamOverrides)
  reports/v9_stage1/corpus_calibration_v10.csv
"""
import csv
import json
from pathlib import Path

RATES = {r["id"]: r for r in json.load(open("reports/fpr_experiment/_leak_audit_rates.json", encoding="utf-8"))}
MAP = {r["id"]: r for r in json.load(open("reports/fpr_experiment/_leak_map.json", encoding="utf-8"))}

CALIBRATED = {"LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"}
NON_LEAK = {"NO_LEAK_TRANSIENT", "NO/BOUNDED"}
TIER_RATE = {"F": 0.12, "B": 0.08, "S": 0.03}
TIER_CLASSES = {"F": 10, "B": 5, "S": 2}

# Explicit audited values for scenarios without a reliable static rate model
# (native/offheap/thread/strings). Chosen to stay far below heap/direct limits
# over 1800 s and to give a measurable trend.
MANUAL = {
    "LEAK_014": {"keysPerRequest": 5, "keyChars": 64},          # ~0.03 MiB/s
    "LEAK_015": {"keysPerRequest": 5, "keyChars": 64},          # ~0.02 MiB/s
    "LEAK_021": {"threadsPerRequest": 1, "everyNRequests": 1200, "maxThreads": 60},
    "LEAK_022": {"threadsPerRequest": 1, "everyNRequests": 600, "maxThreads": 60},
    "LEAK_094": {"threadsPerRequest": 1, "everyNRequests": 600, "maxThreads": 60},
    "LEAK_050": {"bufferKiB": 3},                                # 3 KiB * 40 rps
    "LEAK_051": {"bufferKiB": 4},                                # 4 KiB * 30 rps
    "LEAK_052": {"bufferKiB": 1},                                # 1 KiB * 100 rps
    "LEAK_055": {"mapKiB": 4},
    "LEAK_056": {"mapKiB": 6},
    "LEAK_053": {"liveLimit": 100, "maxKiB": 1024, "minKiB": 16, "opsPerStep": 10},
    "LEAK_054": {"liveLimit": 100, "maxKiB": 1024, "minKiB": 8, "opsPerStep": 20},
    "LEAK_096": {"classesPerStep": 2, "threadsPerRequest": 1, "everyNRequests": 300, "maxThreads": 50},
    "LEAK_097": {"bufferKiB": 3, "bytes": 64, "perRequest": 1},
    "LEAK_100": {"bufferKiB": 2, "liveLimit": 100, "maxKiB": 1024, "minKiB": 16, "opsPerStep": 10},
    "LEAK_093": {"valueKiB": 2},  # combo: bounded ThreadLocal + unbounded DiyCache
    "LEAK_099": {"bytes": 256, "perRequest": 4, "chunkKiB": 1, "valueChars": 64},
    # per-object overhead makes "size=1 byte" wrong: scale counts, keep a real row
    "LEAK_010": {"eventKiB": 1, "eventsPerRequest": 1},
    "LEAK_089": {"rows": 5, "rowBytes": 512},
    "LEAK_090": {"rows": 25, "rowBytes": 128},
    # metaspace: keep growth measurable but far from OOM
    "LEAK_040": {"classesPerStep": 2, "classPayloadKiB": 4},
    "LEAK_041": {"classesPerStep": 2, "classPayloadKiB": 4},
    "LEAK_042": {"classesPerStep": 2},
    "LEAK_043": {"classesPerStep": 2},
    # quadratic ArrayResizeLeak: OLD holds every previous array -> bound oldLimit
    "LEAK_081": {"growBytes": 128, "oldLimit": 10},
    "LEAK_082": {"growBytes": 64, "oldLimit": 5},
    # Properties: per-entry overhead dominates when valueChars=1
    "LEAK_086": {"perRequest": 10, "valueChars": 64},
    # borderline 0.30 MiB/s -> bring to a safe measurable rate
    "LEAK_092": {"seriesPerRequest": 1},
    "LEAK_095": {"seriesPerRequest": 1, "valueKiB": 2},
    "LEAK_069": {"refsPerRequest": 20, "referentBytes": 64},
    "LEAK_070": {"refsPerRequest": 10, "referentBytes": 64},
    "LEAK_088": {"len": 64, "perRequest": 10},
    "LEAK_079": {"executorEveryN": 500, "tasksPerRequest": 2, "payloadKiB": 4},
    "LEAK_080": {"executorEveryN": 500, "tasksPerRequest": 2, "payloadKiB": 4},
    "LEAK_094": {"threadsPerRequest": 1, "everyNRequests": 600, "maxThreads": 60, "executorEveryN": 300, "tasksPerRequest": 1, "payloadKiB": 4},
}

# params that drive the retained bytes/sec (curated; not every numeric param)
SIZE_PARAMS = {
    "warehouseMiB", "warehouseKiB", "warehouseBytes", "cacheMiB", "cacheKiB", "cacheBytes",
    "stateMiB", "stateKiB", "stateBytes", "payloadMiB", "payloadKiB", "payloadBytes",
    "valueKiB", "eventKiB", "nodesPerRequest", "seriesPerRequest",
    "entitiesPerTransaction", "entityKiB", "connBufferKiB", "poolSize",
    "clientsPerRequest", "inputKiB", "attrs", "attrKiB", "refsPerRequest",
    "referentBytes", "bytes", "perRequest", "chunkKiB", "growBytes",
    "bufferKiB", "valueChars", "len", "rows", "rowBytes",
    "tasksPerRequest", "keysPerRequest", "classesPerStep", "classPayloadKiB",
    "threadsPerRequest", "eventsPerRequest",
}
INT_PARAMS = SIZE_PARAMS | {"oldLimit", "bucket", "keySpace", "maxEntries", "plateauEntries"}

# coarse MiB knobs rewritten to KiB (backward-compatible mechanisms)
UNIT_REWRITE = {"cacheMiB": ("cacheKiB", 1024), "stateMiB": ("stateKiB", 1024),
                "warehouseMiB": ("warehouseKiB", 1024), "payloadMiB": ("payloadKiB", 1024)}


def tier_of(sid):
    return "FBS"[sum(ord(c) for c in sid) % 3]


def main():
    overlay = {}
    rows = []
    for sid, r in sorted(RATES.items()):
        cat, mech = r["cat"], r["mech"]
        rate = r.get("rate_MiBps") or 0.0
        if sid in CALIBRATED:
            rows.append([sid, mech, cat, rate, "", "", "", "keep (calibrated)"])
            continue
        if sid in MANUAL:
            overlay.setdefault(sid, {}).update(MANUAL[sid])
            ch = ", ".join(f"{k}={v}" for k, v in MANUAL[sid].items())
            rows.append([sid, mech, cat, rate, "M", ch, "", "manual safe"])
            continue
        if cat in NON_LEAK:
            rows.append([sid, mech, cat, rate, "", "", "", "keep (non-leak)"])
            continue
        params = dict(MAP.get(sid, {}).get("params", []))
        tier = tier_of(sid)
        target = TIER_RATE[tier]

        if mech in ("ClassLoaderLeak", "MetaspaceClassGrowth"):
            old = int(float(params.get("classesPerStep", 0) or 0))
            new = min(old, TIER_CLASSES[tier])
            if new != old:
                overlay.setdefault(sid, {})["classesPerStep"] = new
            rows.append([sid, mech, cat, rate, tier, "classesPerStep", f"{old} -> {new}", "metaspace"])
            continue

        # Special knobs: XmlDomNodes leaks a fixed document; HttpClientLeak has a
        # minimum of one client per creation -> calibrate by creation frequency.
        if mech == "XmlDomNodes":
            old = 400
            new = max(1, int(round(old * target / rate)))
            overlay.setdefault(sid, {})["documentKiB"] = new
            after = rate * new / old
            note = f"documentKiB scale x{new/old:.4g}"
            rows.append([sid, mech, cat, rate, tier, f"documentKiB {old}->{new}", f"{rate:.4g} -> {after:.4g}", note])
            continue
        if mech == "HttpClientLeak":
            every = max(1, int(round(rate / target)))
            overlay.setdefault(sid, {})["everyNRequests"] = every
            after = rate / every
            rows.append([sid, mech, cat, rate, tier, f"everyNRequests->{every}", f"{rate:.4g} -> {after:.4g}", "throttle"])
            continue

        knobs = [(k, float(v)) for k, v in params.items() if k in SIZE_PARAMS]
        if not knobs:
            note = "NO_RATE_MODEL" if rate <= 0 else "NO_KNOB"
            rows.append([sid, mech, cat, rate, tier, "", "", note])
            continue
        if rate <= 0:
            rows.append([sid, mech, cat, rate, tier, ",".join(k for k, _ in knobs), "", "RATE_UNKNOWN"])
            continue
        if rate <= target * 1.25:
            rows.append([sid, mech, cat, rate, tier, ",".join(k for k, _ in knobs), "", "already <= target"])
            continue

        k = len(knobs)
        f = target / rate
        changes = {}
        after = rate
        if k == 1:
            name, old = knobs[0]
            out_name, factor = UNIT_REWRITE.get(name, (name, 1))
            old_out = old * factor
            new = max(1, int(round(old_out * f))) if name in INT_PARAMS else max(1e-6, old_out * f)
            changes[out_name] = new
            after = rate * new / old_out
        else:
            # greedy: set all but one to floor 1, solve the dominant knob
            order = sorted(knobs, key=lambda kv: kv[1], reverse=True)
            dom_name, dom_old = order[0]
            prod_old = 1.0
            for name, old in knobs:
                out_name, factor = UNIT_REWRITE.get(name, (name, 1))
                prod_old *= old * factor
            for name, old in knobs:
                out_name, factor = UNIT_REWRITE.get(name, (name, 1))
                if name == dom_name:
                    continue
                changes[out_name] = 1
            out_name, factor = UNIT_REWRITE.get(dom_name, (dom_name, 1))
            dom_old_out = dom_old * factor
            new_dom = max(1, int(round(f * prod_old)))
            if new_dom > dom_old_out:
                new_dom = int(round(dom_old_out))
            changes[out_name] = new_dom
            after = rate
            for name, old in knobs:
                out_name, factor = UNIT_REWRITE.get(name, (name, 1))
                after *= changes[out_name] / (old * factor)
        if after > target * 1.5:
            note = f"FLOOR_EXCEEDS_TARGET est_after={after:.4f}"
        elif after < target / 3:
            note = f"CLAMPED_LOW est_after={after:.4f}"
        else:
            note = f"scale x{f:.4g}"
        overlay.setdefault(sid, {}).update(changes)
        ch = ", ".join(f"{a}->{b}" for a, b in changes.items())
        rows.append([sid, mech, cat, rate, tier, ch, f"{rate:.4g} -> {after:.4g}", note])

    Path("catalog/calibration_v10.json").write_text(
        json.dumps(overlay, indent=2, ensure_ascii=False), encoding="utf-8")
    out = Path("reports/v9_stage1/corpus_calibration_v10.csv")
    with out.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["scenario", "mechanism", "cat", "rate_est", "tier", "changes", "rate_after_est", "note"])
        w.writerows(rows)

    flags = {}
    for x in rows:
        key = str(x[-1]).split(" ")[0]
        flags[key] = flags.get(key, 0) + 1
    print("overrides:", len(overlay), "scenarios")
    print("notes:", flags)
    print("written catalog/calibration_v10.json,", out)
    print("\nexamples:")
    for x in rows:
        if "->" in str(x[5]) and x[0] in ("LEAK_007", "LEAK_009", "LEAK_050", "LEAK_063", "LEAK_079", "LEAK_089", "LEAK_011", "LEAK_044", "LEAK_046"):
            print(f"  {x[0]:9s} {x[1]:24s} {x[5]}  [{x[-1]}]")


if __name__ == "__main__":
    main()
