"""Run the remaining leak scenarios after full1/full2/full3b, 13 at a time."""
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DONE_BATCHES = ["full1", "full2", "full3b"]

ids = [r["scenario_id"] for r in
       csv.DictReader(open(ROOT / "catalog" / "apps.tsv", encoding="utf-8"), delimiter="\t")
       if r["scenario_type"] == "leak"]

done = set()
for b in DONE_BATCHES:
    p = ROOT / "runs" / "v10_batches" / b / "batch_summary.json"
    if not p.exists():
        print(f"missing {p}; abort", flush=True)
        sys.exit(2)
    s = json.loads(p.read_text(encoding="utf-8"))
    done |= {r["scenario"] for r in s["rows"] if r.get("ok")}

rest = [s for s in ids if s not in done]
print(f"valid so far={len(done)} remaining={len(rest)}", flush=True)

for bi in range(0, len(rest), 13):
    batch = rest[bi:bi + 13]
    name = f"full{4 + bi // 13}"
    base = 20200 + 20 * (bi // 13)
    print(f"=== {name} ({len(batch)}) base={base} ===", flush=True)
    cmd = [sys.executable, str(ROOT / "tools" / "run_v10_batch.py"),
           "--name", name, "--scenarios", ",".join(batch),
           "--duration", "1800", "--idle", "620", "--base-port", str(base)]
    r = subprocess.run(cmd, cwd=str(ROOT))
    print(f"=== {name} exit={r.returncode} ===", flush=True)

print("ALL REMAINING DONE", flush=True)
subprocess.run([sys.executable, str(ROOT / "tools" / "aggregate_v10.py")], cwd=str(ROOT))
