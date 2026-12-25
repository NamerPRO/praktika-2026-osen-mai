"""Audit the v10-A replay: boundary precision, exposure gate, event order,
production/replay identity, and Stage-2 independence.

Reads reports/v10/V10A-REPLAY.csv and the stored v9 result.json files. Writes
reports/v10/V10A-AUDIT.md and .json. No parameter is changed.
"""
import csv
import json
import math
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
JAVA = "java"
CP = str(ROOT / "build/classes")
CLI = "lab.detector.DetectorCli"
POSITIVE = {"POTENTIAL_LEAK", "HIGH_SUSPICION"}
HEAP_CLASSES = {"heap_retention", "unbounded_growth", "input_driven",
                "pressure_dependent_retention"}


def load_replay():
    with open(ROOT / "reports/v10/V10A-REPLAY.csv", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    for x in rows:
        for k in ("S_v9", "S_ref", "bH", "tObs", "extrapolation_factor",
                  "S_ref_lo", "S_ref_hi"):
            x[k] = float(x[k]) if x[k] not in ("", "None") else float("nan")
        x["n_full"] = int(x["n_full"])
        x["ci_autocorr_suspect"] = x["ci_autocorr_suspect"] == "True"
        x["would_be_positive_without_cap"] = x["would_be_positive_without_cap"] == "True"
    return rows


def main():
    rows = load_replay()
    by = {x["scenario"]: x for x in rows}
    checks = []
    findings = []

    def check(name, ok, detail):
        checks.append({"check": name, "ok": bool(ok), "detail": detail})

    check("84 replay rows", len(rows) == 84, len(rows))
    old_pos = [x for x in rows if x["old_verdict"] in POSITIVE]
    new_pos = [x for x in rows if x["new_verdict"] in POSITIVE]
    heap_pos = [x for x in new_pos if x["scenario_class"] in HEAP_CLASSES]
    would = [x for x in rows if x["would_be_positive_without_cap"]]
    check("v9 positive 14", len(old_pos) == 14, len(old_pos))
    check("v10-A positive 24", len(new_pos) == 24, len(new_pos))
    check("v10-A heap-domain 23", len(heap_pos) == 23, len(heap_pos))
    check("would-be 2 (049/096)", {x["scenario"] for x in would} == {"LEAK_049", "LEAK_096"},
          [x["scenario"] for x in would])

    # Boundary precision: no rounded comparison.
    near = sorted([x for x in rows if abs(x["S_ref"] - 0.7) <= 0.01],
                  key=lambda x: abs(x["S_ref"] - 0.7))
    for x in near:
        raw_positive = x["S_ref"] >= 0.7
        if raw_positive and x["exposure_status"] == "VALID" and x["g1_status"] == "VALID":
            expected = "POTENTIAL_LEAK"
        elif x["would_be_positive_without_cap"]:
            expected = "INSUFFICIENT_DATA"
        else:
            expected = "NO_INDICATION"
        check(f"boundary {x['scenario']} raw {x['S_ref']:.12f} -> {x['new_verdict']}",
              x["new_verdict"] == expected,
              f"raw_positive={raw_positive}, expected={expected}")
    check("LEAK_093 raw 0.700307... is positive",
          by["LEAK_093"]["S_ref"] > 0.7 and by["LEAK_093"]["new_verdict"] == "POTENTIAL_LEAK",
          by["LEAK_093"]["S_ref"])

    # Every tObs<1200 must be non-positive; diagnostics preserved.
    below = [x for x in rows if x["tObs"] < 1200.0]
    check("all tObs<1200 non-positive", all(x["new_verdict"] not in POSITIVE for x in below),
          [(x["scenario"], x["new_verdict"], x["exposure_status"]) for x in below])
    check("all tObs<1200 preserve S_ref", all(not math.isnan(x["S_ref"]) for x in below),
          [x["scenario"] for x in below])
    check("all tObs<1200 would-be are flagged",
          all(x["would_be_positive_without_cap"] for x in below
              if x["S_ref"] >= 0.7 and x["g1_status"] == "VALID"),
          [(x["scenario"], x["S_ref"]) for x in below if x["S_ref"] >= 0.7])

    # Event-order regression.
    check("LEAK_081 n_full=443", by["LEAK_081"]["n_full"] == 443, by["LEAK_081"]["n_full"])
    check("LEAK_081 S_ref=0.804958", abs(by["LEAK_081"]["S_ref"] - 0.8049580788217289) < 1e-12,
          by["LEAK_081"]["S_ref"])
    check("LEAK_082 n_full=848", by["LEAK_082"]["n_full"] == 848, by["LEAK_082"]["n_full"])

    # Production identity for three boundary/representative scenarios.
    tmp = Path(tempfile.mkdtemp(prefix="v10a_audit_"))
    val = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    batch = {r["scenario"]: r["batch"] for r in val["rows"]}
    prod = {}
    for sid in ("LEAK_005", "LEAK_049", "LEAK_093", "LEAK_096"):
        base = ROOT / "runs/v10_batches" / batch[sid] / sid
        out = tmp / f"{sid}.json"
        p = subprocess.run([JAVA, "-cp", CP, CLI, "--bundle", str(base / "bundle.json"),
                            "--g1-mode", "V10A", "--out", str(out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if p.returncode != 0:
            check(f"production {sid}", False, p.stderr[-300:])
            continue
        res = json.loads(out.read_text(encoding="utf-8"))
        prod[sid] = res
        g = res["channels"]["G1"]
        h = res["verdicts"]["H_heap"]
        rec = by[sid]
        check(f"production {sid} S_ref",
              abs(g["S_g1_ref"] - rec["S_ref"]) < 1e-12,
              (g["S_g1_ref"], rec["S_ref"]))
        check(f"production {sid} verdict",
              h["verdict"] == rec["new_verdict"],
              (h["verdict"], rec["new_verdict"]))

    # 049/096 cap + Stage 2 independence.
    for sid in ("LEAK_049", "LEAK_096"):
        base = ROOT / "runs/v10_batches" / batch[sid] / sid
        out = tmp / f"{sid}_full.json"
        p = subprocess.run([JAVA, "-cp", CP, CLI, "--bundle", str(base / "bundle.json"),
                            "--g1-mode", "V10A", "--out", str(out)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        res = json.loads(out.read_text(encoding="utf-8"))
        h = res["verdicts"]["H_heap"]
        byop = res["verdicts"]["H_heap_byOperator"]
        s2 = res["stage2"]
        check(f"{sid} capped path", h.get("path") == "G1_PRIMARY_EXPOSURE_CAPPED", h.get("path"))
        check(f"{sid} byOperator capped",
              all(v == "INSUFFICIENT_DATA" for v in byop.values()), byop)
        check(f"{sid} OOM urgency independent",
              bool(s2.get("runStage2")) and s2.get("reason") == "OOM_URGENCY", s2)

    # 005: trend uncertainty is diagnostic, not a gate.
    p005 = prod.get("LEAK_005", {})
    check("LEAK_005 trend HIGH but positive",
          p005.get("channels", {}).get("G1", {}).get("trendUncertainty") == "HIGH"
          and p005.get("verdicts", {}).get("H_heap", {}).get("verdict") == "POTENTIAL_LEAK",
          (p005.get("channels", {}).get("G1", {}).get("trendUncertainty"),
           p005.get("verdicts", {}).get("H_heap", {}).get("verdict")))

    audit = {
        "replay_rows": len(rows),
        "old_positive": len(old_pos),
        "new_positive": len(new_pos),
        "heap_positive": len(heap_pos),
        "would_be": [x["scenario"] for x in would],
        "near_threshold": [
            {"scenario": x["scenario"], "S_ref": x["S_ref"],
             "verdict": x["new_verdict"], "exposure": x["exposure_status"]}
            for x in near
        ],
        "checks": checks,
        "all_ok": all(c["ok"] for c in checks),
    }
    (ROOT / "reports/v10/V10A-AUDIT.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# V10-A — replay audit", "",
             f"Rows: {len(rows)}; v9 positive: {len(old_pos)}; "
             f"v10-A positive: {len(new_pos)} (heap {len(heap_pos)}); "
             f"would-be: {', '.join(x['scenario'] for x in would)}.", "",
             "| check | ok | detail |", "|---|---|---|"]
    for c in checks:
        detail = str(c["detail"]).replace("|", "\\|")
        lines.append(f"| {c['check']} | {c['ok']} | {detail} |")
    lines += ["", "## Near threshold (raw double)", "",
              "| scenario | S_ref | verdict | exposure |", "|---|---:|---|---|"]
    for x in near:
        lines.append(f"| {x['scenario']} | {x['S_ref']:.12f} | {x['new_verdict']} | {x['exposure_status']} |")
    (ROOT / "reports/v10/V10A-AUDIT.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"checks: {len(checks)}, ok: {sum(c['ok'] for c in checks)}")
    for c in checks:
        if not c["ok"]:
            print("FAIL", c)
    print("audit all_ok:", audit["all_ok"])
    print("wrote reports/v10/V10A-AUDIT.md/.json")


if __name__ == "__main__":
    main()
