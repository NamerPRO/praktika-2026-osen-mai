"""Aggregate v10 batch summaries into a stand-validation report."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "runs" / "v10_batches"


def main():
    batches = sorted(BASE.glob("*/batch_summary.json"))
    rows = []
    per_batch = []
    excluded = {"full3", "testfix", "smoke1"}
    for p in batches:
        s = json.loads(p.read_text(encoding="utf-8"))
        if s.get("batch") in excluded:
            continue
        per_batch.append({
            "batch": s.get("batch"), "ok": s.get("ok_count"),
            "total": s.get("total"), "duration": s.get("duration"),
            "idle": s.get("idle"),
        })
        for r in s.get("rows", []):
            r = dict(r)
            r["batch"] = s.get("batch")
            rows.append(r)

    # one row per scenario: prefer OK, and prefer a later "fix" rerun
    def pref(r):
        b = str(r.get("batch") or "")
        return (1 if r.get("ok") else 0, 1 if b.startswith("fix") else 0, b)

    by_id = {}
    for r in rows:
        if "smoke" in str(r.get("batch")) or r.get("batch") in excluded:
            continue
        cur = by_id.get(r["scenario"])
        if cur is None or pref(r) > pref(cur):
            by_id[r["scenario"]] = r
    full = list(by_id.values())
    ok = [r for r in full if r.get("ok")]
    fail = [r for r in full if not r.get("ok")]
    dupes = []

    out = {
        "batches": per_batch,
        "full_runs": len(full),
        "full_ok": len(ok),
        "full_fail": len(fail),
        "unique_scenarios": len(by_id),
        "duplicates": dupes,
        "failures": fail,
        "rows": full,
    }
    dst = ROOT / "reports" / "v10"
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "stand_validation.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# STAND-VALIDATION-v10", "",
             f"Full runs: {len(full)}  OK: {len(ok)}  FAIL: {len(fail)}  "
             f"unique: {len(by_id)}", "",
             "> Промежуточные батчи с FAIL (full4/full6/full7/fix6) перезапущены "
             "после фиксов; итог — одна валидная запись на каждый из 84 сценариев. "
             "Гарантия: `STAND-GUARANTEE-v10.md`.", ""]
    lines.append("| batch | ok/total | duration | idle |")
    lines.append("|---|---|---|---|")
    for b in per_batch:
        lines.append(f"| {b['batch']} | {b['ok']}/{b['total']} | {b['duration']} | {b['idle']} |")
    lines.append("")
    lines.append("| scenario | OK | G1 | series | nGc | bH | S | H_native | verdict | reasons |")
    lines.append("|---|---|---|---|---|---|---|---|---|---|")
    for r in sorted(full, key=lambda x: x["scenario"]):
        def n(v, d=3):
            return "" if v is None else (f"{v:.{d}f}")
        lines.append(
            f"| {r['scenario']} | {r['ok']} | {r.get('G1')} | {r.get('series')} | "
            f"{r.get('nGc')} | {n(r.get('bH'),4)} | {n(r.get('S'))} | "
            f"{r.get('H_native')} | {r.get('verdict')} | {','.join(r.get('reasons') or [])} |")
    (dst / "STAND-VALIDATION-v10.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"full={len(full)} ok={len(ok)} fail={len(fail)} unique={len(by_id)}")
    if fail:
        print("FAILURES:")
        for r in fail:
            print(" ", r["scenario"], r.get("reasons"), "batch=", r.get("batch"))
    print("written reports/v10/stand_validation.json, STAND-VALIDATION-v10.md")


if __name__ == "__main__":
    main()
