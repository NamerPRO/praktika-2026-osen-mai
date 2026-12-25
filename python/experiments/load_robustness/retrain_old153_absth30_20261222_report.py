# -*- coding: utf-8 -*-
"""Render markdown tables/report from saved retrain-old153 + ABSTH30 CSV artifacts."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "reports" / "tables" / "retrain_old153_absth30_20261222"
REPORT = ROOT / "reports" / "20261222-RETRAIN-OLD153-ABSTH30.md"
ABC_ORDER = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]


def fmt_detailed(df, include_set=False):
    lines = []
    if include_set:
        lines.append("| Тест | Набор | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |")
        lines.append("|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    else:
        lines.append("| Набор | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |")
        lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for r in df.itertuples():
        prefix = f"| {r.test_set} " if include_set else ""
        lines.append(
            f"{prefix}| {r.feature_set} ({r.feature_name}) | {'CatBoost' if r.model_kind == 'catboost' else 'RF'} | {int(r.n_features)} "
            f"| {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
            f"| {r.PR_AUC:.3f} [{r.PR_AUC_ci_low:.3f}, {r.PR_AUC_ci_high:.3f}] "
            f"| {r.ROC_AUC:.3f} [{r.ROC_AUC_ci_low:.3f}, {r.ROC_AUC_ci_high:.3f}] "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    return lines


def order_df(df):
    df = df.copy()
    df["_fam"] = df["family"].map({"younggc_abc_20261221": 0, "baseline_all_features": 1})
    df["_set"] = df["feature_set"].map({**{k: i for i, k in enumerate(ABC_ORDER)}, "ALL853": 100, "ALL845": 101})
    df["_kind"] = df["model_kind"].map({"catboost": 0, "random_forest": 1})
    return df.sort_values(["_fam", "_set", "_kind"])


def main():
    m = pd.read_csv(T / "metrics_all_models.csv")
    d = pd.read_csv(T / "metrics_by_domain_absth.csv")
    s = json.loads((T / "summary.json").read_text(encoding="utf-8"))
    comp = pd.read_csv(T / "compare_retrained_vs_existing_absth30.csv")
    ex = pd.read_csv(T / "existing_models_on_absth30.csv")

    lines = []
    lines.append("# Переобучение на 153 старых сценариях: 75 старых + 30 ABSTH в тесте")
    lines.append("")
    lines.append("**Дата:** 2026-12-22  ")
    lines.append("**Протокол:** train = 153 старых (`dataset_228` минус mechanism-disjoint holdout 75); "
                 "ABSTH в обучении не участвует; порог 0.5 фиксирован; 2000 bootstrap-рессэмплов (stratified sample-level, seed 2026).")
    lines.append("")
    lines.append("## Сплит")
    lines.append("- Train: 153 = 68 leak + 85 benign (90 механизмов, 24 семейства); "
                 "Test old75: 75 = 33 leak + 42 benign (44 механизма, 19 семейств); пересечение механизмов train/test = 0.")
    lines.append("- ABSTH30: 30 = 15 leak + 15 benign; по 5 benign + 5 leak в каждом домене; "
                 "30 разных scenario_class, 25 механизмов, все 7 волн; отбор только по метаданным (seed 20261222).")
    lines.append("- Модели: 26 = 22 ABC (11 наборов × CatBoost/RF) + 4 all-feature baseline (ALL853/ALL845 × CatBoost/RF).")
    lines.append("")
    lines.append("## 1. old75: 75 mechanism-disjoint старых сценариев")
    lines.append("")
    lines.extend(fmt_detailed(order_df(m[m["test_set"] == "old75"])))
    lines.append("")
    lines.append("## 2. ABSTH30: 30 новых сценариев (5 benign + 5 leak в каждом домене)")
    lines.append("")
    lines.extend(fmt_detailed(order_df(m[m["test_set"] == "absth30"])))
    lines.append("")
    lines.append("## 3. combined105 = old75 + ABSTH30")
    lines.append("")
    lines.extend(fmt_detailed(order_df(m[m["test_set"] == "combined105"])))
    lines.append("")
    lines.append("## 4. ABSTH30 по доменам (10 сценариев = 5 benign + 5 leak на домен)")
    lines.append("")
    lines.append("| Модель | Домен | F1 | PR-AUC | ROC-AUC | TPR | FPR | TP/FP/TN/FN |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|")
    for r in d.itertuples():
        lines.append(
            f"| {r.model_id} | {r.domain} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines.append("")
    lines.append("## 5. Сравнение с существующими моделями (обучены на всех 228) на тех же ABSTH30")
    lines.append("")
    lines.append("Существующие модели нельзя оценивать на old75 (они видели эти строки при обучении); "
                 "сравнение на ABSTH30 корректно. Таблица — только сводка по F1/ROC-AUC/Brier.")
    lines.append("")
    lines.append("| Набор | Модель | F1 retrained | F1 existing | ΔF1 | ROC-AUC retrained | ROC-AUC existing | Brier retrained | Brier existing |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
    for r in comp.sort_values(["feature_set", "model_kind"]).itertuples():
        lines.append(
            f"| {r.feature_set} | {'CatBoost' if r.model_kind == 'catboost' else 'RF'} | {r.F1_retrained:.3f} | {r.F1_existing:.3f} "
            f"| {r.delta_F1:+.3f} | {r.ROC_AUC_retrained:.3f} | {r.ROC_AUC_existing:.3f} "
            f"| {r.Brier_retrained:.3f} | {r.Brier_existing:.3f} |"
        )
    lines.append("")
    lines.append("## 6. Диагностика shortcut на тестовых подвыборках")
    lines.append("")
    lines.append("```json")
    lines.append(json.dumps(s["univariate_diagnostics"], ensure_ascii=False, indent=2))
    lines.append("```")
    lines.append("")
    lines.append("- `F6` на ABSTH30: AUC=0.000 (benign медиана 0.00979 vs leak 0.00141), т.е. один load-признак идеально ранжирует 30 сценариев.")
    lines.append("- `ygc_d_1` на ABSTH30: AUC=1.000; на old75: 0.824.")
    lines.append("- Корреляция вероятностей с `ygc_d_1` на ABSTH30 у ключевых моделей +0.75…+0.80 (Spearman), с `F6` −0.68…−0.80.")
    lines.append("- У ABC CatBoost главные важности — `ygc_b_rel_1`, `ygc_d_1`; в B5/C1 есть `F6`. У ALL853/ALL845 — alloc/container/GC-производные.")
    lines.append("")
    lines.append("## Выводы")
    lines.append("")
    lines.append("- На old75 все 26 моделей переносятся нормально: ABC F1 0.750–0.814 (ROC-AUC 0.877–0.941), "
                 "all-feature F1 0.862–0.921 (ROC-AUC 0.928–0.953). Это сопоставимо со старыми mechanism/family OOF-результатами.")
    lines.append("- На ABSTH30 ABC-модели имеют почти идеальное ранжирование (ROC-AUC/PR-AUC 0.92–1.00), но при пороге 0.5 "
                 "ловят только 4–7 leak из 15 (F1 0.42–0.64) и ни одного ложного срабатывания; по доменам они ловят heap-leak, "
                 "но пропускают metaspace/native (нет native-признаков в ABC).")
    lines.append("- All-feature на ABSTH30: F1 0.769–0.857, ROC-AUC 0.893–0.960; на old75 — 0.862–0.921. "
                 "На ABSTH30 они по-прежнему сильнее ABC, но немного ниже существующих моделей (обученных на 228).")
    lines.append("- Переобучение на 153 не открыло новых закономерностей: F6/ygc_d_1-подобный shortcut сохраняется и на ABSTH30 "
                 "даёт идеальное ранжирование; 30 новых примеров — малая выборка (широкие ДИ), а old75 — честный тест обобщения на старых механизмах.")
    lines.append("- Нужны load-invariant/load-matched тесты и признаки удержания, не зависящие от нагрузки; высокий ROC-AUC на ABSTH30 "
                 "сам по себе не доказывает детекцию утечки.")
    lines.append("")
    lines.append("## Артефакты")
    lines.append("- `ml-research/data/retrain_old153_absth30_20261222/` — split manifests, IDs, summary")
    lines.append("- `ml-research/models/retrain_old153_absth30_20261222/` — 26 сохранённых моделей + metadata")
    lines.append("- `ml-research/reports/tables/retrain_old153_absth30_20261222/` — metrics/predictions/compare tables")
    lines.append("- `ml-research/experiments/retrain_old153_absth30_20261222.py` — обучение и оценка")
    lines.append("- `ml-research/experiments/prepare_retrain_old153_absth30_20261222.py` — сплит")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", REPORT)

    # also write per-test detailed markdown for chat reuse
    for ts in ["old75", "absth30", "combined105"]:
        sub = order_df(m[m["test_set"] == ts])
        out = T / f"chat_table_{ts}.md"
        out.write_text("\n".join(fmt_detailed(sub)) + "\n", encoding="utf-8")
        print("wrote", out)


if __name__ == "__main__":
    main()
