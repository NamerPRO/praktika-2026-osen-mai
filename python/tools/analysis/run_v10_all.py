"""Run all remaining leak scenarios in sequential batches of 13 (v10 overlay)."""
import csv
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

DONE = {
    "LEAK_007", "LEAK_010", "LEAK_011", "LEAK_014", "LEAK_021", "LEAK_043",
    "LEAK_046", "LEAK_050", "LEAK_053", "LEAK_055", "LEAK_063", "LEAK_089", "LEAK_090",
}

ids = [r["scenario_id"] for r in
       csv.DictReader(open(ROOT / "catalog" / "apps.tsv", encoding="utf-8"), delimiter="\t")
       if r["scenario_type"] == "leak"]
rest = [s for s in ids if s not in DONE]
print(f"remaining={len(rest)}", flush=True)

for bi in range(0, len(rest), 13):
    batch = rest[bi:bi + 13]
    name = f"full{bi // 13 + 2}"
    base = 20000 + 20 * (bi // 13)
    print(f"=== {name} ({len(batch)}) base_port={base} ===", flush=True)
    cmd = [sys.executable, str(ROOT / "tools" / "run_v10_batch.py"),
           "--name", name, "--scenarios", ",".join(batch),
           "--duration", "1800", "--idle", "620", "--base-port", str(base)]
    r = subprocess.run(cmd, cwd=str(ROOT))
    print(f"=== {name} exit={r.returncode} ===", flush=True)

print("ALL BATCHES DONE", flush=True)
subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_v10.py")], cwd=str(ROOT))
