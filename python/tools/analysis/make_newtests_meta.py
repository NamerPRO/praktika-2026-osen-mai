from pathlib import Path
import json

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
D = ROOT / "newtests"
S = D / "scenarios"
S.mkdir(parents=True, exist_ok=True)

items = [
    ("NT_LEAK_DELAYED", "apps.newtests.NtLeakDelayed", "leak", "heap_retention",
     "Delayed Retention", "delayed_linear", "Leak starts after 600 s; 4 KiB/request.",
     {"delaySec": 600, "bytesPerRequest": 4096}, 30.0, 4.0, 9001,
     "DelayedRetention"),
    ("NT_LEAK_SLOW", "apps.newtests.NtLeakSlow", "leak", "heap_retention",
     "Slow Retention", "linear", "Very slow linear leak; 1 KiB/request at 20 rps.",
     {"bytesPerRequest": 1024}, 20.0, 4.0, 9002,
     "SlowRetention"),
    ("NT_LEAK_SAWTOOTH", "apps.newtests.NtLeakSawtooth", "leak", "heap_retention",
     "Sawtooth Retention", "sawtooth_growth", "Net growth with 15% release every 300 s.",
     {"bytesPerRequest": 4096, "periodSec": 300, "releaseFrac": 0.15}, 30.0, 4.0, 9003,
     "SawtoothRetention"),
    ("NT_LEAK_BURSTY", "apps.newtests.NtLeakBursty", "leak", "heap_retention",
     "Bursty Retention", "bursty_growth", "Retention during 20 s of every 120 s.",
     {"bytesPerRequest": 8192}, 40.0, 4.0, 9004,
     "BurstyRetention"),
    ("NT_LEAK_ACCEL", "apps.newtests.NtLeakAccel", "leak", "unbounded_growth",
     "Accelerating Retention", "accelerating", "Retained bytes/request grow with time.",
     {"bytesPerRequest": 1024, "growthBytesPerSec": 2}, 30.0, 4.0, 9005,
     "AcceleratingRetention"),
    ("NT_BENIGN_FILL", "apps.newtests.NtBenignFill", "benign", "benign_bounded_cache",
     "", "fill_then_flat", "Bounded fill to 220 MiB, then flat.",
     {"maxMiB": 220, "valueBytes": 4096}, 60.0, 4.0, 9101,
     "BoundedFill"),
    ("NT_BENIGN_SOFT", "apps.newtests.NtBenignSoft", "benign", "benign_reference",
     "", "fill_then_release", "SoftReference cache with release under pressure.",
     {"valueKiB": 32}, 50.0, 4.0, 9102,
     "SoftRelease"),
    ("NT_BENIGN_LOAD", "apps.newtests.NtBenignLoad", "benign", "benign_load_change",
     "", "transient", "Retain 16 KiB/request for 300 s, then release.",
     {"holdSec": 300, "valueBytes": 16384}, 40.0, 4.0, 9103,
     "LoadStepTransient"),
    ("NT_BENIGN_RING", "apps.newtests.NtBenignRing", "benign", "benign_bounded_queue",
     "", "bounded", "Bounded ring of 16 KiB buffers, max 12k entries.",
     {"valueBytes": 16384, "maxEntries": 12000}, 50.0, 4.0, 9104,
     "BoundedRing"),
    ("NT_BENIGN_CHURN", "apps.newtests.NtBenignChurn", "benign", "benign_churn",
     "", "flat", "High transient allocation churn, no retained live set.",
     {"valueKiB": 256}, 30.0, 4.0, 9105,
     "ChurnStable"),
]

manifest = []
for sid, entry, typ, cls, leak_type, growth, desc, params, rps, conc, seed, mech in items:
    manifest.append({
        "scenario_id": sid, "entrypoint": entry, "scenario_type": typ,
        "scenario_class": cls, "expected_growth_pattern": growth,
        "parameters": params, "base_rps": rps, "base_concurrency": conc,
        "seed": seed, "mechanism": mech,
    })
    lines = [
        f"scenario_id: {sid}",
        f"scenario_type: {typ}",
        f"scenario_class: {cls}",
        f"entrypoint: {entry}",
        "leak_types:",
        f"  [{leak_type}]" if leak_type else "  []",
        f'description: "{desc}"',
        f'expected_growth_pattern: {growth}',
        "expected_memory_domain:",
        "  - heap",
        f'expected_detection: "G1: {desc}"',
        f"combination: \"single:{mech}\"",
        "parameters:",
    ]
    for k, v in params.items():
        lines.append(f"  {k}: {v}")
    lines += [
        "load:",
        f"  base_rps: {rps}",
        f"  base_concurrency: {conc}",
        "profile: constant",
        "mechanisms:",
        f"  - {mech}",
        f"seed: {seed}",
    ]
    (S / f"{sid}.yaml").write_text("\n".join(lines) + "\n", encoding="utf-8")

(D / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
(D / "params_v10a_060.json").write_text(json.dumps({
    "g1Mode": "V10A", "tTrigger": 0.60, "tObsValidMin": 1200,
    "tDurFix": 1800, "operator": "F0"
}, indent=2), encoding="utf-8")
print("wrote", len(items), "scenarios")
