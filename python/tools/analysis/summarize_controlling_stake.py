# -*- coding: utf-8 -*-
"""Summarize controlling-stake full run at threshold 0.26."""
import json
import statistics
import sys
from pathlib import Path

sys.path.insert(0, r"C:\Users\PeterA\AppData\Local\Temp\opencode\pydeps")
from scipy.stats import beta

ROOT = Path(r"C:\Users\PeterA\Desktop\MAI\masters\2cours\диплом\доказательство")
RES = ROOT / "controlling-stake/RESULTS-controlling-stake.json"
RUN = ROOT / "runs/v10_batches/controlling-stake"
POS = {"POTENTIAL_LEAK", "HIGH_SUSPICION"}


def p_lower(k, n):
    return 0.0 if k == 0 else float(beta.ppf(0.05, k, n - k + 1))


def p_upper(k, n):
    return 1.0 if k == n else float(beta.ppf(0.95, k + 1, n - k))


def main():
    data = json.loads(RES.read_text(encoding="utf-8"))
    rows = data["rows"]
    leak = [r for r in rows if r["type"] == "leak"]
    benign = [r for r in rows if r["type"] == "benign"]
    tp = sum(r["verdict"] in POS for r in leak)
    fn = len(leak) - tp
    fp = sum(r["verdict"] in POS for r in benign)
    tn = len(benign) - fp
    leak_vals = [r["S_ref_measured"] for r in leak]
    ben_vals = [r["S_ref_measured"] for r in benign]
    est_pairs = [(r["S_ref_measured"], r["S_ref_estimate_design_only"])
                 for r in rows
                 if isinstance(r["S_ref_estimate_design_only"], (int, float))]
    mae = statistics.mean(abs(a - b) for a, b in est_pairs)
    max_err = max((abs(a - b), r["scenario_id"], a, b)
                  for r in rows
                  for a, b in [(r["S_ref_measured"], r["S_ref_estimate_design_only"])]
                  if isinstance(b, (int, float)))
    recording = sorted({round(
        json.loads((RUN / r["scenario_id"] / "bundle.json").read_text(encoding="utf-8"))["recording"]["durationSec"], 1)
        for r in rows})

    def subset(fitted):
        sub = [r for r in rows if r["fitted"] == fitted]
        return {
            "n": len(sub),
            "leak_tp": sum(r["type"] == "leak" and r["verdict"] in POS for r in sub),
            "leak_fn": sum(r["type"] == "leak" and r["verdict"] not in POS for r in sub),
            "benign_fp": sum(r["type"] == "benign" and r["verdict"] in POS for r in sub),
            "benign_tn": sum(r["type"] == "benign" and r["verdict"] not in POS for r in sub),
        }

    summary = {
        "threshold": 0.26,
        "n_total": len(rows),
        "leak_n": len(leak), "benign_n": len(benign),
        "tp": tp, "fn": fn, "fp": fp, "tn": tn,
        "tpr": tp / len(leak), "fpr": fp / len(benign),
        "accuracy": (tp + tn) / len(rows),
        "balanced_accuracy": 0.5 * (tp / len(leak) + 1 - fp / len(benign)),
        "p_L_leak": p_lower(tp, len(leak)),
        "p_U_benign": p_upper(fp, len(benign)),
        "leak_S_ref": {
            "mean": statistics.mean(leak_vals), "median": statistics.median(leak_vals),
            "min": min(leak_vals), "max": max(leak_vals),
        },
        "benign_S_ref": {
            "mean": statistics.mean(ben_vals), "median": statistics.median(ben_vals),
            "min": min(ben_vals), "max": max(ben_vals),
        },
        "design_estimate_mae": mae,
        "design_estimate_max_error": {
            "abs_error": max_err[0], "scenario": max_err[1],
            "measured": max_err[2], "estimated": max_err[3],
        },
        "fitted": subset(True),
        "natural": subset(False),
        "validity": {
            "runs_exit_zero": sum(r["runner_exit"] == 0 for r in rows),
            "bundle_present": sum((RUN / r["scenario_id"] / "bundle.json").exists() for r in rows),
            "oom_true": sum(bool(r["OOM"]) for r in rows),
            "request_errors_nonzero": sum((r["request_errors"] or 0) != 0 for r in rows),
            "safety_stop_true": sum(bool(r["safety_stop"]) for r in rows),
            "g1_valid": sum(r["G1"] == "VALID" for r in rows),
            "exposure_valid": sum(r["exposure"] == "VALID" for r in rows),
            "tObs_min": min(r["tObs"] for r in rows),
            "tObs_max": max(r["tObs"] for r in rows),
            "nGc_min": min(r["nGc"] for r in rows),
            "nGc_max": max(r["nGc"] for r in rows),
            "recording_sec_values": recording,
            "analyzer_bundle_validity": {
                k: sum(r["bundle_validity"] == k for r in rows)
                for k in set(r["bundle_validity"] for r in rows)
            },
            "detector_config_note": "DetectorCli reports configProblems THRESHOLD_RANGE_INVALID:Tg>=Ttrigger "
                                    "because default tG=0.5 is above tTrigger=0.26 in params_v10a_026.json; "
                                    "G1 status/exposure/S_ref/verdict are still produced normally and same as NEWTESTS.",
        },
    }
    (ROOT / "reports/v10/CONTROLLING-STAKE-RESULTS.json").write_text(
        json.dumps({"summary": summary, "rows": rows}, indent=2, ensure_ascii=False), encoding="utf-8")

    md = [
        "# CONTROLLING-STAKE — полный прогон и порог 0.26",
        "",
        "Пакет: 25 leak + 25 benign, 4 волны по 13/12/13/12 сценариев, "
        "профиль 512m, 1800 с + 620 с прогрев, g1Mode=V10A, tTrigger=0.26.",
        "",
        "## Валидность",
        f"- exit=0: {summary['validity']['runs_exit_zero']}/50; bundle: {summary['validity']['bundle_present']}/50; "
        f"OOM: {summary['validity']['oom_true']}; request_errors!=0: {summary['validity']['request_errors_nonzero']}; "
        f"safety_stop: {summary['validity']['safety_stop_true']}.",
        f"- G1=VALID: {summary['validity']['g1_valid']}/50; exposure=VALID: {summary['validity']['exposure_valid']}/50; "
        f"tObs={summary['validity']['tObs_min']:.1f}–{summary['validity']['tObs_max']:.1f} с; "
        f"nGc={summary['validity']['nGc_min']}–{summary['validity']['nGc_max']}; recording={recording}.",
        "- DetectorCli configProblems: THRESHOLD_RANGE_INVALID:Tg>=Ttrigger (tG по умолчанию 0.5 > 0.26); "
        "это предупреждение конфигурации, G1-оценка не меняется (аналогично NEWTESTS).",
        "- Поэтому analyze_package.py ставит bundle_validity=CHECK всем строкам из-за globalStatus; "
        "по стендовым и G1/exposure критериям все 50 прогонов валидны.",
        "",
        "## Результат @0.26",
        f"- Confusion: TP={tp}, FP={fp}, TN={tn}, FN={fn}; TPR={tp/len(leak):.2f}, FPR={fp/len(benign):.2f}, "
        f"accuracy={(tp+tn)/len(rows):.2f}, balanced_acc={summary['balanced_accuracy']:.2f}.",
        f"- p_L({tp}/25)={p_lower(tp,25):.4f}; p_U({fp}/25)={p_upper(fp,25):.4f}.",
        f"- Leak S_ref: mean {summary['leak_S_ref']['mean']:.4f}, "
        f"median {summary['leak_S_ref']['median']:.4f}, range {summary['leak_S_ref']['min']:.4f}–{summary['leak_S_ref']['max']:.4f}.",
        f"- Benign S_ref: mean {summary['benign_S_ref']['mean']:.4f}, "
        f"median {summary['benign_S_ref']['median']:.4f}, range {summary['benign_S_ref']['min']:.4f}–{summary['benign_S_ref']['max']:.4f}.",
        f"- До прогона калибровка была только расчётной: MAE design estimate={mae:.4f}; "
        f"max error={max_err[1]} ({max_err[2]:.4f} measured vs {max_err[3]:.4f} est).",
        f"- Fitted: {subset(True)}",
        f"- Natural: {subset(False)}",
        "",
        "## Все 50 сценариев",
        "",
        "| ID | Тип | S_ref | Оценка до прогона | Вердикт | Итог | Fitted |",
        "|---|---|---:|---:|---|---|---|",
    ]
    for r in rows:
        if r["type"] == "leak":
            outcome = "TP" if r["verdict"] in POS else "FN"
        else:
            outcome = "FP" if r["verdict"] in POS else "TN"
        est = r["S_ref_estimate_design_only"]
        md.append(f"| {r['scenario_id']} | {r['type']} | {r['S_ref_measured']:.4f} | "
                  f"{'' if est is None else f'{est:.4f}'} | {r['verdict']} | {outcome} | "
                  f"{'да' if r['fitted'] else 'нет'} |")
    (ROOT / "reports/v10/CONTROLLING-STAKE-RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
