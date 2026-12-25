"""Run the 100 independent benign scenarios in chunks (default 13 concurrent).

Each chunk is delegated to tools/run_v10_batch.py (same stand, same params).
After a chunk, app.retention.jfr is deleted by default: G1 FPR uses the
extracted bundle.json; retention snapshots are not needed for the v10-A/v9
G1 comparison. app.jfr is kept for now.

This is a long-running experiment. It does NOT tune any detector parameter.
"""
import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
APPS = ROOT / "catalog" / "apps.tsv"


def benign_ids():
    with open(APPS, encoding="utf-8") as f:
        return [r["scenario_id"] for r in csv.DictReader(f, delimiter="\t")
                if r["scenario_type"] == "benign"]


def chunks(xs, n):
    for i in range(0, len(xs), n):
        yield xs[i:i + n]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--chunk-size", type=int, default=13)
    ap.add_argument("--duration", type=int, default=1800)
    ap.add_argument("--idle", type=int, default=620)
    ap.add_argument("--base-port", type=int, default=23000)
    ap.add_argument("--name-prefix", default="benign_v10a")
    ap.add_argument("--keep-retention", action="store_true")
    ap.add_argument("--start-index", type=int, default=0)
    ap.add_argument("--chunk-offset", type=int, default=0,
                    help="first chunk number = chunk-offset + 1")
    args = ap.parse_args()

    ids = benign_ids()[args.start_index:]
    outroot = ROOT / "runs" / "v10_batches"
    print(f"benign scenarios: {len(ids)} (from index {args.start_index}); "
          f"chunk={args.chunk_size}", flush=True)
    summaries = []
    for ci, part in enumerate(chunks(ids, args.chunk_size), 1):
        name = f"{args.name_prefix}_c{ci + args.chunk_offset:02d}"
        print(f"\n=== chunk {ci}: {part[0]}..{part[-1]} ({len(part)}) ===", flush=True)
        cmd = [sys.executable, str(ROOT / "tools" / "run_v10_batch.py"),
               "--name", name, "--scenarios", ",".join(part),
               "--duration", str(args.duration), "--idle", str(args.idle),
               "--base-port", str(args.base_port)]
        p = subprocess.run(cmd, cwd=str(ROOT))
        summ = outroot / name / "batch_summary.json"
        if summ.exists():
            s = json.loads(summ.read_text(encoding="utf-8"))
            summaries.append(s)
            print(f"chunk {ci}: OK {s.get('ok_count')}/{s.get('total')}", flush=True)
        else:
            summaries.append({"batch": name, "ok_count": 0, "total": len(part),
                              "rows": [], "missing_summary": True})
            print(f"chunk {ci}: NO SUMMARY (runner exit {p.returncode})", flush=True)
        if not args.keep_retention:
            removed = 0
            for sid in part:
                for fn in ("app.retention.jfr",):
                    f = outroot / name / sid / fn
                    if f.exists():
                        f.unlink()
                        removed += 1
            print(f"chunk {ci}: removed retention files {removed}", flush=True)

    # Combine every existing chunk for this prefix (including a previous run).
    all_summaries = []
    for sfile in sorted(outroot.glob(f"{args.name_prefix}_c*/batch_summary.json")):
        all_summaries.append(json.loads(sfile.read_text(encoding="utf-8")))
    all_rows = [r for s in all_summaries for r in s.get("rows", [])]
    combined = {
        "scenarios": 100,
        "chunks": len(all_summaries),
        "ok_count": sum(1 for r in all_rows if r.get("ok")),
        "total_rows": len(all_rows),
        "duration": args.duration,
        "idle": args.idle,
        "rows": all_rows,
        "chunk_summaries": all_summaries,
    }
    (outroot / f"{args.name_prefix}_combined.json").write_text(
        json.dumps(combined, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nCOMBINED: OK {combined['ok_count']}/{combined['total_rows']}", flush=True)


if __name__ == "__main__":
    main()
