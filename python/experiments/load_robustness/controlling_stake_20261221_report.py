"""Render concise markdown tables for the controlling-stake evaluation."""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
TABLES = ROOT / "reports" / "tables" / "controlling_stake_20261221_eval"
ABC_ORDER = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]


def main():
    m = pd.read_csv(TABLES / "metrics_all_models.csv")
    p = pd.read_csv(TABLES / "predictions_per_scenario.csv")

    lines = []
    lines.append("### ABC models")
    lines.append("| Set | Feature set | Model | F1 (95% CI) | PR-AUC (95% CI) | ROC-AUC (95% CI) | TPR | FPR | Prec | Brier | TP/FP/TN/FN |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---|")
    for mid in ABC_ORDER:
        for algo in ["catboost", "random_forest"]:
            r = m[(m["model_id"] == f"ABC_{mid}_{algo}")].iloc[0]
            lines.append(
                "| {} | {} | {} | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | "
                "{:.3f} [{:.3f}, {:.3f}] | {:.3f} | {:.3f} | {:.3f} | {:.3f} | {}/{}/{}/{} |".format(
                    mid,
                    r.feature_name,
                    "CatBoost" if algo == "catboost" else "RF",
                    r.F1, r.F1_ci_low, r.F1_ci_high,
                    r.PR_AUC, r.PR_AUC_ci_low, r.PR_AUC_ci_high,
                    r.ROC_AUC, r.ROC_AUC_ci_low, r.ROC_AUC_ci_high,
                    r.TPR, r.FPR, r.Precision, r.Brier,
                    int(r.TP), int(r.FP), int(r.TN), int(r.FN),
                )
            )
    lines.append("")
    lines.append("### Baseline all-feature models")
    lines.append("| Feature set | Model | n feat | F1 (95% CI) | PR-AUC (95% CI) | ROC-AUC (95% CI) | TPR | FPR | Prec | Brier | TP/FP/TN/FN |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in m[m["family"] == "baseline_all_features"].itertuples():
        lines.append(
            "| {} | {} | {} | {:.3f} [{:.3f}, {:.3f}] | {:.3f} [{:.3f}, {:.3f}] | "
            "{:.3f} [{:.3f}, {:.3f}] | {:.3f} | {:.3f} | {:.3f} | {:.3f} | {}/{}/{}/{} |".format(
                r.feature_set,
                "CatBoost" if r.model_kind == "catboost" else "RF",
                int(r.n_features),
                r.F1, r.F1_ci_low, r.F1_ci_high,
                r.PR_AUC, r.PR_AUC_ci_low, r.PR_AUC_ci_high,
                r.ROC_AUC, r.ROC_AUC_ci_low, r.ROC_AUC_ci_high,
                r.TPR, r.FPR, r.Precision, r.Brier,
                int(r.TP), int(r.FP), int(r.TN), int(r.FN),
            )
        )
    out = TABLES / "chat_tables.md"
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))

    print("\n--- diagnostics ---")
    abc = m[m["family"] == "younggc_abc_20261221"]
    for algo in ["catboost", "random_forest"]:
        sub = abc[abc["model_kind"] == algo]
        print(algo, "n_models", len(sub))
        for metric, asc in [("F1", False), ("PR_AUC", False), ("ROC_AUC", False), ("BalancedAccuracy", False), ("Brier", True)]:
            rr = sub.sort_values(metric, ascending=asc).iloc[0]
            print(" ", metric, rr.model_id, round(float(rr[metric]), 4),
                  "CI", round(float(rr[f"{metric}_ci_low"]), 4), round(float(rr[f"{metric}_ci_high"]), 4))
        print("  predicted-positive range", int(sub.TP.min() + sub.FP.min()), int(sub.TP.max() + sub.FP.max()),
              "mean", round(float((sub.TP + sub.FP).mean()), 1))
    print("\nPredicted positives for key models:")
    for mid in ["ABC_A1_catboost", "ABC_A2_random_forest", "ABC_C2_random_forest", "BASE_ALL8_catboost", "BASE_ALL8_random_forest"]:
        s = p[p["model_id"] == mid]
        print(mid, "pos_pred", int(s.pred.sum()), "TP", int(((s.pred == 1) & (s.label == 1)).sum()),
              "FP", int(((s.pred == 1) & (s.label == 0)).sum()),
              "leak prob mean", round(float(s.loc[s.label == 1, "prob"].mean()), 3),
              "benign prob mean", round(float(s.loc[s.label == 0, "prob"].mean()), 3))
    s = p[p["model_id"] == "ABC_A1_catboost"]
    print("A1 CB TP ids:", sorted(s[(s.pred == 1) & (s.label == 1)]["sample_id"].tolist()))
    print("2-GC scenarios:", sorted(p[p.model_id == "ABC_A1_catboost"].sample_id.tolist())[:0])
    return out


if __name__ == "__main__":
    main()
