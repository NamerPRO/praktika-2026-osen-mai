"""Descriptive v10-A replay over the 84 v10 bundles.

Runs the integrated DetectorCli with --g1-mode V10A, reads the existing v9
result.json for old_verdict/S_v9, and writes:
  reports/v10/V10A-REPLAY.csv
  reports/v10/V10A-REPLAY.md

This is NOT an independent validation. tObsValidMin is fixed at 1200 before
this run; the 1000/1200/1500 table is sensitivity only.
"""
import csv
import json
import math
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
JAVA = "java"
CP = str(ROOT / "build/classes")
CLI = "lab.detector.DetectorCli"
GATE = 1200.0
TRIGGER = 0.7

POSITIVE = {"POTENTIAL_LEAK", "HIGH_SUSPICION"}
HEAP_CLASSES = {"heap_retention", "unbounded_growth", "input_driven",
                "pressure_dependent_retention"}


def main():
    val = json.loads((ROOT / "reports/v10/stand_validation.json").read_text(encoding="utf-8"))
    rows = []
    tmpdir = Path(tempfile.mkdtemp(prefix="v10a_replay_"))
    for i, r in enumerate(val["rows"], 1):
        sid, batch = r["scenario"], r["batch"]
        base = ROOT / "runs/v10_batches" / batch / sid
        old = json.loads((base / "result.json").read_text(encoding="utf-8"))
        out = tmpdir / f"{sid}.json"
        cmd = [JAVA, "-cp", CP, CLI, "--bundle", str(base / "bundle.json"),
               "--g1-mode", "V10A", "--out", str(out)]
        p = subprocess.run(cmd, capture_output=True, text=True,
                           encoding="utf-8", errors="replace")
        if p.returncode != 0:
            raise RuntimeError(f"{sid}: {p.stderr[-1000:]}")
        new = json.loads(out.read_text(encoding="utf-8"))
        g = new["channels"]["G1"]
        h = new["verdicts"]["H_heap"]
        old_h = old["verdicts"]["H_heap"]
        cls = old.get("scenarioClass") or r.get("scenario_class")
        s_ref = g.get("S_g1_ref")
        t_obs = g.get("tObs")
        exp = g.get("exposureStatus")
        would = (h["verdict"] not in POSITIVE
                 and s_ref is not None and not math.isnan(s_ref)
                 and s_ref >= TRIGGER and exp != "VALID")
        old_v = old_h["verdict"]
        new_v = h["verdict"]
        if old_v == new_v:
            reason = "NONE"
        elif new_v in POSITIVE and old_v not in POSITIVE:
            reason = "REF_CROSS_UP" if (old.get("channels", {}).get("G1", {}).get("S_g1", 0) < TRIGGER <= s_ref) else "STRICT_FULL_ONLY_DIFF"
        elif old_v in POSITIVE and new_v not in POSITIVE:
            reason = "EXPOSURE_CAP" if would else "REF_CROSS_DOWN"
        elif would:
            reason = "EXPOSURE_CAP"
        else:
            reason = "OTHER"
        rows.append({
            "scenario": sid,
            "scenario_class": cls,
            "old_verdict": old_v,
            "new_verdict": new_v,
            "verdict_changed": old_v != new_v,
            "change_reason": reason,
            "S_v9": old.get("channels", {}).get("G1", {}).get("S_g1"),
            "S_ref": s_ref,
            "bH": g.get("bH"),
            "tObs": t_obs,
            "n_full": g.get("nGc"),
            "exposure_status": exp,
            "extrapolation_factor": g.get("extrapolationFactor"),
            "S_ref_lo": g.get("S_g1_ref_lo"),
            "S_ref_hi": g.get("S_g1_ref_hi"),
            "ci_state": (g.get("Q") or {}).get("ciState"),
            "ci_autocorr_suspect": g.get("ciAutocorrSuspect"),
            "would_be_positive_without_cap": would,
            "g1_status": g.get("status"),
            "labels": ";".join(h.get("labels") or []),
        })
        if i % 10 == 0:
            print(f"replayed {i}/84", flush=True)

    dst = ROOT / "reports/v10"
    csv_path = dst / "V10A-REPLAY.csv"
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

    old_pos = [x for x in rows if x["old_verdict"] in POSITIVE]
    new_pos = [x for x in rows if x["new_verdict"] in POSITIVE]
    changed = [x for x in rows if x["verdict_changed"]]
    would = [x for x in rows if x["would_be_positive_without_cap"]]

    def count_gate(gate):
        return sum(1 for x in rows
                   if x["S_ref"] is not None and not math.isnan(x["S_ref"])
                   and x["S_ref"] >= TRIGGER and x["tObs"] >= gate
                   and x["g1_status"] == "VALID")

    def count_gate_heap(gate):
        return sum(1 for x in rows
                   if x["scenario_class"] in HEAP_CLASSES
                   and x["S_ref"] is not None and not math.isnan(x["S_ref"])
                   and x["S_ref"] >= TRIGGER and x["tObs"] >= gate
                   and x["g1_status"] == "VALID")

    lines = [
        "# V10-A — descriptive replay 84",
        "",
        "**Это descriptive analysis, не независимая валидация.** "
        "`tObsValidMin=1200` зафиксирован до запуска; таблица 1000/1200/1500 — "
        "только чувствительность, не выбор параметра.",
        "",
        f"- v9 positive: **{len(old_pos)}/84**",
        f"- v10-A positive (gate 1200): **{len(new_pos)}/84**",
        f"- would-be positive without exposure cap: **{len(would)}**",
        f"- changed verdicts: **{len(changed)}**",
        "",
        "## Переходы",
        "",
        "| сценарий | класс | old | new | причина | S_v9 | S_ref | tObs | exposure | would-be |",
        "|---|---|---|---|---|---:|---:|---:|---|---|",
    ]
    for x in changed:
        lines.append(
            f"| {x['scenario']} | {x['scenario_class']} | {x['old_verdict']} | "
            f"{x['new_verdict']} | {x['change_reason']} | {x['S_v9']:.3f} | "
            f"{x['S_ref']:.3f} | {x['tObs']:.0f} | {x['exposure_status']} | "
            f"{x['would_be_positive_without_cap']} |")
    lines += [
        "",
        "## Sensitivity по exposure gate (только отчёт)",
        "",
        "| gate | H_heap positive (все) | heap-домен |",
        "|---:|---:|---:|",
    ]
    for gate in (1000, 1200, 1500):
        lines.append(f"| {gate} | {count_gate(gate)}/84 | {count_gate_heap(gate)}/57 |")
    lines += [
        "",
        "## Все 84",
        "",
        "| сценарий | класс | old | new | S_v9 | S_ref | tObs | n | exposure | would-be |",
        "|---|---|---|---|---:|---:|---:|---:|---|---|",
    ]
    for x in rows:
        lines.append(
            f"| {x['scenario']} | {x['scenario_class']} | {x['old_verdict']} | "
            f"{x['new_verdict']} | {x['S_v9']:.3f} | {x['S_ref']:.3f} | "
            f"{x['tObs']:.0f} | {x['n_full']} | {x['exposure_status']} | "
            f"{x['would_be_positive_without_cap']} |")
    (dst / "V10A-REPLAY.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"old positive: {len(old_pos)}/84")
    print(f"new positive: {len(new_pos)}/84")
    print(f"would-be: {len(would)} {[x['scenario'] for x in would]}")
    print(f"changed: {len(changed)}")
    for gate in (1000, 1200, 1500):
        print(f"gate {gate}: {count_gate(gate)}/84, heap {count_gate_heap(gate)}/57")
    print(f"wrote {csv_path} and {dst / 'V10A-REPLAY.md'}")


if __name__ == "__main__":
    main()
