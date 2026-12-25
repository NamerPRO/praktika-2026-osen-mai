# -*- coding: utf-8 -*-
"""Render tables/report for models evaluated on new ABSTH corpus (reads only saved CSVs)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NEW = ROOT / "reports" / "tables" / "absth_controlling_stake_20261222_models_eval"
OLD = ROOT / "reports" / "tables" / "controlling_stake_20261221_eval"
ABC_ORDER = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]


def fmt_table(df):
    lines = []
    for r in df.itertuples():
        lines.append(
            "| {} | {} | {} | {} | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | {:.3f} | {:.3f} | {:.3f} | {:.3f} | {}/{}/{}/{} |".format(
                r.feature_set,
                r.feature_name,
                "CatBoost" if r.model_kind == "catboost" else "RF",
                int(r.n_features),
                r.F1, r.F1_ci_low, r.F1_ci_high,
                r.PR_AUC, r.PR_AUC_ci_low, r.PR_AUC_ci_high,
                r.ROC_AUC, r.ROC_AUC_ci_low, r.ROC_AUC_ci_high,
                r.TPR, r.FPR, r.Precision, r.Brier,
                int(r.TP), int(r.FP), int(r.TN), int(r.FN),
            )
        )
    return lines


def main():
    m = pd.read_csv(NEW / "metrics_all_models.csv")
    d = pd.read_csv(NEW / "metrics_by_domain.csv")
    summ = json.loads((NEW / "summary.json").read_text(encoding="utf-8"))
    lines = []
    lines.append("# Модели на новом 90-сценарном ABSTH-корпусе (порог 0.5)")
    lines.append("")
    lines.append("| Набор | Признаки | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    abc = m[m["family"] == "younggc_abc_20261221"].copy()
    abc["ord"] = abc["feature_set"].map({k: i for i, k in enumerate(ABC_ORDER)})
    abc = abc.sort_values(["ord", "model_kind"])
    lines.extend(fmt_table(abc))
    lines.append("")
    lines.append("## All-feature baseline")
    lines.append("")
    lines.append("| Набор | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in m[m["family"] == "baseline_all_features"].itertuples():
        lines.append(
            "| {} | {} | {} | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | {:.3f} | {:.3f} | {:.3f} | {:.3f} | {}/{}/{}/{} |".format(
                r.feature_set, "CatBoost" if r.model_kind == "catboost" else "RF", int(r.n_features),
                r.F1, r.F1_ci_low, r.F1_ci_high,
                r.PR_AUC, r.PR_AUC_ci_low, r.PR_AUC_ci_high,
                r.ROC_AUC, r.ROC_AUC_ci_low, r.ROC_AUC_ci_high,
                r.TPR, r.FPR, r.Precision, r.Brier,
                int(r.TP), int(r.FP), int(r.TN), int(r.FN),
            )
        )
    # compact per-domain best table for each model
    lines.append("")
    lines.append("## Лучшие модели по доменам (общий F1 по 30 сценариям домена)")
    lines.append("")
    lines.append("| Домен | Лучший F1 | Лучший PR-AUC | Лучший ROC-AUC | Лучший Brier |")
    lines.append("|---|---|---|---|---|")
    for dom in ["heap", "metaspace", "native"]:
        sub = d[d["domain"] == dom]
        bf = sub.sort_values("F1", ascending=False).iloc[0]
        bp = sub.sort_values("PR_AUC", ascending=False).iloc[0]
        br = sub.sort_values("ROC_AUC", ascending=False).iloc[0]
        bb = sub.sort_values("Brier", ascending=True).iloc[0]
        lines.append(
            f"| {dom} | {bf.model_id} F1={bf.F1:.3f} (FPR={bf.FPR:.3f}) | "
            f"{bp.model_id} {bp.PR_AUC:.3f} | {br.model_id} {br.ROC_AUC:.3f} | "
            f"{bb.model_id} {bb.Brier:.3f} |"
        )
    lines.append("")
    lines.append("## Univariate association checks")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(summ.get("univariate_checks", {}), ensure_ascii=False, indent=2))
    lines.append("```")
    out = NEW / "chat_tables.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    print("\nSaved", out)

    # quick summary
    print("\nBest overall by F1:")
    print(m.sort_values("F1", ascending=False).head(8)[["model_id", "feature_name", "model_kind", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Brier"]].to_string(index=False))
    print("\nBest overall by PR_AUC:")
    print(m.sort_values("PR_AUC", ascending=False).head(6)[["model_id", "feature_name", "model_kind", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_string(index=False))
    print("\nBest overall by ROC_AUC:")
    print(m.sort_values("ROC_AUC", ascending=False).head(6)[["model_id", "feature_name", "model_kind", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_string(index=False))
    print("\nBest overall by Brier:")
    print(m.sort_values("Brier").head(6)[["model_id", "feature_name", "model_kind", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_string(index=False))

    # old vs new for matching ABC IDs
    old = pd.read_csv(OLD / "metrics_all_models.csv")
    old_abc = old[old["family"] == "younggc_abc_20261221"]
    j = old_abc.merge(m, on=["feature_set", "model_kind"], suffixes=("_old", "_new"))
    j.to_csv(NEW / "old_vs_new_matched.csv", index=False)
    print("\nOld vs new delta (best F1 new):")
    j["delta_F1"] = j["F1_new"] - j["F1_old"]
    j["delta_ROC_AUC"] = j["ROC_AUC_new"] - j["ROC_AUC_old"]
    j["delta_PR_AUC"] = j["PR_AUC_new"] - j["PR_AUC_old"]
    cols = ["feature_set", "model_kind", "F1_old", "F1_new", "delta_F1", "PR_AUC_old", "PR_AUC_new", "ROC_AUC_old", "ROC_AUC_new", "Brier_old", "Brier_new"]
    print(j.sort_values("F1_new", ascending=False)[cols].head(12).round(3).to_string(index=False))


if __name__ == "__main__":
    main()
