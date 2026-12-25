"""Paired v9/v10-A benign FPR analysis.

Runs both detector modes on the same benign bundle.json files. This is the
primary v10-A validation artifact; it does not tune any parameter.

Usage:
  python tools/analyze_benign.py
"""
import csv
import json
import math
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
sys.path.insert(0, str(ROOT / "tools"))
from leak_success_pl import betai, beta_ppf  # noqa: E402

JAVA = "java"
CP = str(ROOT / "build/classes")
CLI = "lab.detector.DetectorCli"
POSITIVE = {"POTENTIAL_LEAK", "HIGH_SUSPICION"}
ALPHA = 0.05


def p_upper(k, n):
    if k >= n:
        return 1.0
    if k <= 0:
        return 1.0 - ALPHA ** (1.0 / n)
    return beta_ppf(1.0 - ALPHA, k + 1, n - k)


def benign_ids():
    with open(ROOT / "catalog/apps.tsv", encoding="utf-8") as f:
        return [r["scenario_id"] for r in csv.DictReader(f, delimiter="\t")
                if r["scenario_type"] == "benign"]


def find_bundle(sid):
    found = [p for p in sorted((ROOT / "runs/v10_batches").glob(
        f"benign_v10a_c*/{sid}/bundle.json")) if (p.parent / "result.json").exists()]
    return found[-1] if found else None


def run_mode(sid, mode, bundle, tmp):
    out = tmp / f"{sid}_{mode}.json"
    p = subprocess.run([JAVA, "-cp", CP, CLI, "--bundle", str(bundle),
                        "--g1-mode", mode, "--out", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode != 0:
        raise RuntimeError(f"{sid}/{mode}: {p.stderr[-800:]}")
    return json.loads(out.read_text(encoding="utf-8"))


def main():
    ids = benign_ids()
    tmp = Path(tempfile.mkdtemp(prefix="benign_fpr_"))
    rows = []
    for i, sid in enumerate(ids, 1):
        bundle = find_bundle(sid)
        if bundle is None:
            rows.append({"scenario": sid, "missing": True})
            continue
        v9 = run_mode(sid, "V9", bundle, tmp)
        va = run_mode(sid, "V10A", bundle, tmp)
        h9 = v9["verdicts"]["H_heap"]
        ha = va["verdicts"]["H_heap"]
        g9 = v9["channels"]["G1"]
        ga = va["channels"]["G1"]
        rows.append({
            "scenario": sid,
            "scenario_class": va.get("scenarioClass") or v9.get("scenarioClass"),
            "v9_verdict": h9["verdict"],
            "v10a_verdict": ha["verdict"],
            "v9_fp": h9["verdict"] in POSITIVE,
            "v10a_fp": ha["verdict"] in POSITIVE,
            "v9_S": g9.get("S_g1"),
            "v10a_S_ref": ga.get("S_g1_ref"),
            "v10a_S_obs": ga.get("S_g1_obs"),
            "tObs": ga.get("tObs"),
            "nGc": ga.get("nGc"),
            "exposure": ga.get("exposureStatus"),
            "g1_status": ga.get("status"),
            "v9_meta_fp": v9["verdicts"]["H_meta"]["verdict"] == "META_SUSPICION",
            "v10a_meta_fp": va["verdicts"]["H_meta"]["verdict"] == "META_SUSPICION",
            "labels": ha.get("labels") or [],
        })
        if i % 10 == 0:
            print(f"analyzed {i}/{len(ids)}", flush=True)

    valid = [r for r in rows if not r.get("missing")]
    n = len(valid)
    k9 = sum(1 for r in valid if r["v9_fp"])
    ka = sum(1 for r in valid if r["v10a_fp"])
    only9 = sum(1 for r in valid if r["v9_fp"] and not r["v10a_fp"])
    onlya = sum(1 for r in valid if r["v10a_fp"] and not r["v9_fp"])
    both = sum(1 for r in valid if r["v9_fp"] and r["v10a_fp"])
    meta9 = sum(1 for r in valid if r["v9_meta_fp"])
    metaa = sum(1 for r in valid if r["v10a_meta_fp"])
    by_class = defaultdict(lambda: {"n": 0, "v9": 0, "v10a": 0})
    for r in valid:
        d = by_class[r["scenario_class"]]
        d["n"] += 1
        d["v9"] += 1 if r["v9_fp"] else 0
        d["v10a"] += 1 if r["v10a_fp"] else 0
    top = sorted([r for r in valid if r["v10a_S_ref"] is not None],
                 key=lambda r: -r["v10a_S_ref"])[:10]
    near = [r for r in valid if r["v10a_S_ref"] is not None
            and abs(r["v10a_S_ref"] - 0.7) <= 0.05]

    out = {
        "n_expected": len(ids), "n_analyzed": n,
        "v9": {"k": k9, "fpr": k9 / n if n else None, "p_upper": p_upper(k9, n) if n else None},
        "v10a": {"k": ka, "fpr": ka / n if n else None, "p_upper": p_upper(ka, n) if n else None},
        "paired": {"both": both, "only_v9": only9, "only_v10a": onlya,
                   "mcnemar_b": only9, "mcnemar_c": onlya},
        "meta": {"v9": meta9, "v10a": metaa},
        "by_class": by_class,
        "near_threshold": near,
        "top_s_ref": top,
        "rows": rows,
        "benign_014": next((r for r in valid if r["scenario"] == "BENIGN_014"), None),
    }
    dst = ROOT / "reports/v10"
    (dst / "BENIGN-VALIDATION.json").write_text(
        json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")

    lines = ["# BENIGN-VALIDATION — paired v9 / v10-A", "",
             f"n={n}; v9 H_heap FP **{k9}/{n}** (p_U={p_upper(k9, n):.4f}); "
             f"v10-A H_heap FP **{ka}/{n}** (p_U={p_upper(ka, n):.4f}).", "",
             "| | v9 | v10-A |", "|---|---:|---:|",
             f"| H_heap FP | {k9}/{n} | {ka}/{n} |",
             f"| point FPR | {k9/n:.3f} | {ka/n:.3f} |" if n else "| point FPR | - | - |",
             f"| one-sided 95% upper | {p_upper(k9,n):.4f} | {p_upper(ka,n):.4f} |",
             f"| H_meta FP | {meta9}/{n} | {metaa}/{n} |", "",
             f"Paired: both={both}, only v9={only9}, only v10-A={onlya}.", "",
             "## By class", "", "| class | n | v9 FP | v10-A FP |", "|---|---:|---:|---:|"]
    for cls, d in sorted(by_class.items()):
        lines.append(f"| {cls} | {d['n']} | {d['v9']} | {d['v10a']} |")
    lines += ["", "## Near threshold (|S_ref-0.7|<=0.05)", "",
              "| scenario | class | S_ref | v9 | v10-A | exposure |", "|---|---|---:|---|---|---|"]
    for r in near:
        lines.append(f"| {r['scenario']} | {r['scenario_class']} | {r['v10a_S_ref']:.4f} | "
                     f"{r['v9_verdict']} | {r['v10a_verdict']} | {r['exposure']} |")
    lines += ["", "## Top S_ref", "",
              "| scenario | class | S_ref | v9 | v10-A |", "|---|---|---:|---|---|"]
    for r in top:
        lines.append(f"| {r['scenario']} | {r['scenario_class']} | {r['v10a_S_ref']:.4f} | "
                     f"{r['v9_verdict']} | {r['v10a_verdict']} |")
    if out["benign_014"] and out["benign_014"].get("v10a_S_ref") is not None:
        r = out["benign_014"]
        lines += ["", "## BENIGN_014 (fixed control)", "",
                  f"v9={r['v9_verdict']}, v10-A={r['v10a_verdict']}, "
                  f"S_ref={r['v10a_S_ref']:.4f}, exposure={r['exposure']}."]
    else:
        lines += ["", "## BENIGN_014", "", "not yet available in a completed chunk."]
    (dst / "BENIGN-VALIDATION.md").write_text("\n".join(lines), encoding="utf-8")

    print(f"n={n}; v9 FP={k9} ({k9/n:.4f}), p_U={p_upper(k9,n):.4f}; "
          f"v10-A FP={ka} ({ka/n:.4f}), p_U={p_upper(ka,n):.4f}")
    print(f"paired both={both}, only_v9={only9}, only_v10a={onlya}")
    print(f"wrote {dst / 'BENIGN-VALIDATION.md'} and .json")


if __name__ == "__main__":
    main()
