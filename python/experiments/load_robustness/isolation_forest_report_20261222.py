# -*- coding: utf-8 -*-
"""Render report/tables for Isolation Forest + RF/CatBoost combination."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "reports" / "tables" / "isolation_forest_20261222"
REPORT = ROOT / "reports" / "20261222-ISOLATION-FOREST-REPORT.md"


def fmt_if(df):
    lines = [
        "| Модель (IF feature set) | Признаков | F1 (95% ДИ) | ROC(score) (95% ДИ) | PR(score) (95% ДИ) | TPR | FPR | Precision | TP/FP/TN/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in df.sort_values("model_id").itertuples():
        lines.append(
            f"| {r.model_id.replace('IF__','')} | {int(r.n_features)} "
            f"| {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
            f"| {r.ROC_AUC_score:.3f} [{r.ROC_AUC_score_ci_low:.3f}, {r.ROC_AUC_score_ci_high:.3f}] "
            f"| {r.PR_AUC_score:.3f} [{r.PR_AUC_score_ci_low:.3f}, {r.PR_AUC_score_ci_high:.3f}] "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    return lines


def main():
    m = pd.read_csv(T / "metrics_all_models.csv")
    s = json.loads((T / "summary.json").read_text(encoding="utf-8"))
    ov = m[m["domain"].isna()].copy() if "domain" in m.columns else m
    assert ov["model_id"].nunique() == 17 and len(ov) == 68  # 17 models * 4 tests
    # detailed all models per test
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        sub = ov[ov["test_set"] == ts]
        lines = [f"# Detailed metrics on {ts}", "",
                 "| Модель | Группа | Признаков | F1 (95% ДИ) | ROC(score) (95% ДИ) | PR(score) (95% ДИ) | TPR | FPR | Precision | TP/FP/TN/FN |",
                 "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
        for r in sub.sort_values(["model_group", "model_id"]).itertuples():
            lines.append(
                f"| {r.model_id} | {r.model_group} | {int(r.n_features)} "
                f"| {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
                f"| {r.ROC_AUC_score:.3f} [{r.ROC_AUC_score_ci_low:.3f}, {r.ROC_AUC_score_ci_high:.3f}] "
                f"| {r.PR_AUC_score:.3f} [{r.PR_AUC_score_ci_low:.3f}, {r.PR_AUC_score_ci_high:.3f}] "
                f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
            )
        (T / f"detailed_all_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        ifrows = sub[sub["model_group"] == "IF_only"]
        lines = [f"# IF-only detailed metrics on {ts}", ""] + fmt_if(ifrows)
        (T / f"detailed_IF_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # combo compact table
    lines = []
    lines.append("# Isolation Forest + RF/CatBoost: отчёт (2026-12-22)")
    lines.append("")
    lines.append("## Протокол")
    lines.append("- IF обучался **только на benign** из old153: 85 сценариев (old75/reverse90/ABSTH/loadmatched-test не использованы).")
    lines.append("- IF: `IsolationForest(n_estimators=500, max_samples='auto', max_features=1.0, random_state=42)`; "
                 "anomaly score = `-decision_function` (больше = аномальнее); native threshold 0; OOF-скоры для benign train (5-fold), "
                 "full-модель для leak train и всех тестов.")
    lines.append("- Тесты: old75, reverse90 (главный стресс-тест), ABSTH90, ABSTH30. Замороженный loadmatched_test45 не тронут.")
    lines.append("- Feature sets IF: " + ", ".join(s["if_training"]["if_feature_sets"]) + ".")
    lines.append("")
    lines.append("## 1. IF-only: подробно по тестам")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines.append("")
        lines.append(f"### {ts}")
        lines.append("")
        lines.extend(fmt_if(ov[(ov["test_set"] == ts) & (ov["model_group"] == "IF_only")]))
    lines.append("")
    lines.append("## 2. Комбинация: Base -> Base + IF scores (Δ)")
    lines.append("")
    lines.append("| Base config | Алгоритм | Тест | F1 base -> +IF (Δ) | ROC base -> +IF (Δ) | TPR base -> +IF | FPR base -> +IF |")
    lines.append("|---|---|---|---:|---:|---:|---:|")
    for d in s["if_combo_deltas"]:
        lines.append(
            f"| {d['config']} | {d['algo']} | {d['test_set']} "
            f"| {d['F1_base']:.3f} -> {d['F1_plusIF']:.3f} ({d['dF1']:+.3f}) "
            f"| {d['ROC_base']:.3f} -> {d['ROC_plusIF']:.3f} ({d['dROC']:+.3f}) "
            f"| {d['TPR_base']:.3f} -> {d['TPR_plusIF']:.3f} "
            f"| {d['FPR_base']:.3f} -> {d['FPR_plusIF']:.3f} |"
        )
    lines.append("")
    lines.append("## 3. Выводы")
    lines.append("- **IF-only слабее supervised RF/CatBoost**: лучший F1 на reverse90 = 0.610 (`IF__RETENTION_STRICT`), на old75 0.449, на ABSTH90 0.600 (при FPR 0.556). ROC(score) IF 0.66–0.74, т.е. сигнал есть, но слабый и шумный.")
    lines.append("- **Комбинация IF с RF/CatBoost даёт неоднородный эффект**:")
    lines.append("  - `NO_LOAD_GC__RESID_LOAD__random_forest` + IF: old75 F1 0.879→0.892, ABSTH90 0.966→1.000, ABSTH30 0.966→1.000, но reverse90 остаётся 0;")
    lines.append("  - `NO_LOAD_GC__RESID_LOAD__catboost` + IF: old75 0.839→0.875, ABSTH90 0.732→0.800, ABSTH30 0.750→0.889, reverse90 остаётся 0;")
    lines.append("  - `RETENTION_STRICT__WEIGHT_LOAD__random_forest` + IF: old75 0.921→0.921, reverse90 0.571→0.525, ABSTH90 0.761→0.791;")
    lines.append("  - `RETENTION_STRICT__WEIGHT_LOAD__catboost` + IF: **ухудшение** на reverse90 (F1 0.732→0.302), old75 0.903→0.885, ABSTH90 0.816→0.776 — лучший сбалансированный кандидат от IF не выиграл;")
    lines.append("  - `NO_LOAD_GC__BASE__catboost` + IF: old75 0.852→0.862, reverse90 0.327→0.386, но ABSTH90 0.763→0.676.")
    lines.append("- **Итог:** IF как независимый детектор не лучше RF/CatBoost; как дополнительный признак он иногда улучшает RF/остаточные модели на ABSTH и old75, но не даёт стабильного выигрыша на reverse90 и может ухудшать лучший CatBoost. Замороженный loadmatched test45 остаётся главным арбитром.")
    lines.append("")
    lines.append("Полные подробные таблицы: `ml-research/reports/tables/isolation_forest_20261222/detailed_all_{old75,reverse90,absth90,absth30}.md`; "
                 "IF-only: `detailed_IF_*.md`; метрики/предсказания: `metrics_all_models.csv`, `predictions_per_scenario.csv`, `summary.json`.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", REPORT)


if __name__ == "__main__":
    main()
