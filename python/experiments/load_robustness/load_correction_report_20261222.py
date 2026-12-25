# -*- coding: utf-8 -*-
"""Render detailed tables/report for the load-correction experiment (reads saved CSVs only)."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "reports" / "tables" / "load_correction_20261222"
REPORT = ROOT / "reports" / "20261222-LOAD-CORRECTION-REPORT.md"
LC = ROOT / "data" / "load_correction_20261222"

BASES = ["NO_LOAD_GC", "RETENTION_STRICT"]
METHODS = ["BASE", "NORM_ALLOC", "NORM_RPS", "WEIGHT_LOAD", "RESID_LOAD", "NORM_ALLOC_WEIGHT"]
KIND_ORDER = {"catboost": 0, "random_forest": 1, "logistic": 2}


def ordered(df):
    d = df.copy()
    d["_b"] = d["base_feature_set"].map({b: i for i, b in enumerate(BASES)})
    d["_m"] = d["method"].map({m: i for i, m in enumerate(METHODS)})
    d["_k"] = d["model_kind"].map(KIND_ORDER)
    return d.sort_values(["_b", "_m", "_k"])


def detailed_lines(df):
    lines = [
        "| База | Метод | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in df.itertuples():
        lines.append(
            f"| {r.base_feature_set} | {r.method} | {'CatBoost' if r.model_kind == 'catboost' else ('RF' if r.model_kind == 'random_forest' else 'LogReg')} "
            f"| {int(r.n_features)} | {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
            f"| {r.PR_AUC:.3f} [{r.PR_AUC_ci_low:.3f}, {r.PR_AUC_ci_high:.3f}] "
            f"| {r.ROC_AUC:.3f} [{r.ROC_AUC_ci_low:.3f}, {r.ROC_AUC_ci_high:.3f}] "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    return lines


def compact_lines(df, test):
    s = df[df["test_set"] == test]
    lines = [
        "| База | Метод | Модель | F1 | PR-AUC | ROC-AUC | TPR | FPR | Brier |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in ordered(s).itertuples():
        lines.append(
            f"| {r.base_feature_set} | {r.method} | {'CatBoost' if r.model_kind == 'catboost' else ('RF' if r.model_kind == 'random_forest' else 'LogReg')} "
            f"| {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Brier:.3f} |"
        )
    return lines


def main():
    m = pd.read_csv(T / "metrics_all_models.csv")
    d = pd.read_csv(T / "metrics_by_domain.csv")
    s = json.loads((T / "summary.json").read_text(encoding="utf-8"))
    wd = json.loads((LC / "weight_diagnostics.json").read_text(encoding="utf-8"))
    dsman = json.loads((LC / "datasets/dataset_manifest.json").read_text(encoding="utf-8"))

    # sanity checks
    assert m["model_id"].nunique() == 36 and len(m) == 144
    assert m[["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier", "F1_ci_low", "F1_ci_high"]].notna().all().all()
    labels = pd.read_csv(LC / "labels_all_corpora.csv")
    assert set(labels.columns) >= {"sample_id", "corpus", "split", "label", "domain"}
    for base in BASES:
        for method in METHODS:
            path = LC / "datasets" / f"{base}__{method}.csv.gz"
            assert path.exists(), path
            # only header read check
            cols = pd.read_csv(path, nrows=1).columns.tolist()
            assert set(["corpus", "split", "sample_id"]).issubset(cols)
            assert not (set(cols) & {"label", "label_name", "scenario_type", "y"}), (base, method)
    # save markdown tables
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines = [f"# Detailed metrics on {ts}", ""] + detailed_lines(ordered(m[m["test_set"] == ts]))
        (T / f"detailed_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines = [f"# Compact metrics on {ts}", ""] + compact_lines(m, ts)
        (T / f"compact_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # key comparison for report
    key_ids = [
        "NO_LOAD_GC__BASE__catboost", "NO_LOAD_GC__BASE__random_forest", "NO_LOAD_GC__BASE__logistic",
        "RETENTION_STRICT__BASE__catboost", "RETENTION_STRICT__BASE__random_forest", "RETENTION_STRICT__BASE__logistic",
        "RETENTION_STRICT__WEIGHT_LOAD__catboost", "RETENTION_STRICT__WEIGHT_LOAD__random_forest",
        "RETENTION_STRICT__WEIGHT_LOAD__logistic",
        "NO_LOAD_GC__RESID_LOAD__logistic", "RETENTION_STRICT__RESID_LOAD__random_forest",
        "NO_LOAD_GC__NORM_ALLOC_WEIGHT__catboost", "RETENTION_STRICT__NORM_ALLOC_WEIGHT__catboost",
        "RETENTION_STRICT__NORM_ALLOC_WEIGHT__random_forest",
    ]
    key = m[m["model_id"].isin(key_ids)].copy()
    lines = []
    lines.append("# Синтетическая коррекция нагрузки: отчёт (2026-12-22)")
    lines.append("")
    lines.append("## Что сделано")
    lines.append("- Принята идея нормировки/коррекции нагрузки; НЕ использованы метки тестов и замороженный load-matched test45.")
    lines.append("- Рабочие дескрипторы из телеметрии: `total_alloc_mib = ∫allocRate dt`, `total_requests_est = ∫RPS dt` (old228/ABSTH90/reverse90; 0 пропусков).")
    lines.append("- Two base feature sets: `NO_LOAD_GC` (708) и `RETENTION_STRICT` (429); direct load and GC-density/M1 features исключены.")
    lines.append("- 6 methods × 2 bases × 3 algos = 36 моделей; train old153; threshold 0.5 fixed; 2000 bootstrap CI.")
    lines.append("- Prepared datasets: `ml-research/data/load_correction_20261222/datasets/{base}__{method}.csv.gz` (features + corpus/split/sample_id; labels separately in `labels_all_corpora.csv`).")
    lines.append("")
    lines.append("## Методы")
    lines.append("- `BASE`: без коррекции.")
    lines.append("- `NORM_ALLOC`: row-wise деление 376/302 масштабно-зависимых признаков (`h_/old_/ms_/cont_/db_/cls_` с suffixes start/end/min/max/delta/late_delta/range/std/early_med/late_med/slope_per_min/slope_over_window/last, без долей/флагов) на `total_alloc_mib` ×1000.")
    lines.append("- `NORM_RPS`: то же деление на `total_requests_est` ×1000.")
    lines.append("- `WEIGHT_LOAD`: entropy balancing весов на old153 по log(total_alloc), log(total_requests); целевые средние = середина средних классов; ESS=%.1f/153, веса %.2f..%.2f." % (wd["ess"], wd["weight_min"], wd["weight_max"]))
    lines.append("- `RESID_LOAD`: для каждого признака Ridge(alpha=1.0) по degree-2 полиному log(total_alloc), log(total_requests), обученный только на old153; признаки заменены остатками (NaN сохранены).")
    lines.append("- `NORM_ALLOC_WEIGHT`: NORM_ALLOC + WEIGHT_LOAD.")
    lines.append("")
    lines.append("## Главный результат: reverse90 (честный стресс-тест с перевёрнутой нагрузкой)")
    lines.append("")
    lines.append("| Модель | F1 | PR-AUC | ROC-AUC | TPR | FPR | Brier | TP/FP/TN/FN |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---|")
    for r in ordered(key[key["test_set"] == "reverse90"]).itertuples():
        lines.append(f"| {r.model_id} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Brier:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines.append("")
    lines.append("## Ключевые модели на всех тестах")
    lines.append("")
    lines.append("| Модель | old75 F1/ROC | reverse90 F1/ROC/PR | ABSTH90 F1/ROC/PR | ABSTH30 F1/ROC |")
    lines.append("|---|---:|---:|---:|---:|")
    for mid in key_ids:
        sub = m[m["model_id"] == mid].set_index("test_set")
        if not set(["old75", "reverse90", "absth90", "absth30"]).issubset(sub.index):
            continue
        lines.append(
            f"| {mid} | {sub.at['old75','F1']:.3f}/{sub.at['old75','ROC_AUC']:.3f} "
            f"| {sub.at['reverse90','F1']:.3f}/{sub.at['reverse90','ROC_AUC']:.3f}/{sub.at['reverse90','PR_AUC']:.3f} "
            f"| {sub.at['absth90','F1']:.3f}/{sub.at['absth90','ROC_AUC']:.3f}/{sub.at['absth90','PR_AUC']:.3f} "
            f"| {sub.at['absth30','F1']:.3f}/{sub.at['absth30','ROC_AUC']:.3f} |"
        )
    lines.append("")
    lines.append("## Полные подробные таблицы (все 36 моделей, 95% ДИ)")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines.append("")
        lines.append(f"### {ts}")
        lines.append("")
        lines.extend(detailed_lines(ordered(m[m["test_set"] == ts])))
    lines.append("")
    lines.append("## Выводы")
    lines.append("- **Синтетическая коррекция сработала частично и существенно** на reverse90: лучший F1 вырос с 0.516 (BASE) до 0.750 (`NO_LOAD_GC__RESID_LOAD__logistic`), а `RETENTION_STRICT__WEIGHT_LOAD__catboost` даёт F1 0.732, ROC 0.988, PR 0.991 при FP=0 и остаётся сильной на old75 (F1 0.903) и ABSTH90 (F1 0.816).")
    lines.append("- **Простого деления на работу недостаточно:** NORM_ALLOC/NORM_RPS сами по себе не дали стабильного выигрыша, а местами ухудшили BASE; `NORM_ALLOC_WEIGHT` CatBoost на reverse90 даёт почти идеальное ранжирование (ROC 0.994, PR 0.995), но при пороге 0.5 ловит только 9 leak — калибровка порога остаётся отдельной задачей.")
    lines.append("- **RESID_LOAD нестабилен между моделями:** `NO_LOAD_GC__RESID_LOAD__logistic` — лучший F1 на reverse90 (0.750), но на ABSTH90 F1 0.333; `RETENTION_STRICT__RESID_LOAD__random_forest` даёт F1 0.977 на ABSTH90, но 0 на reverse90. Это указывает на чувствительность остатков к домену/модели.")
    lines.append("- **Наиболее сбалансированный кандидат сейчас:** `RETENTION_STRICT__WEIGHT_LOAD__catboost` (entropy-взвешивание по нагрузке, без деления признаков): old75 F1 0.903, reverse90 F1 0.732 / ROC 0.988 / PR 0.991, ABSTH90 F1 0.816. На reverse90 по всем трём доменам ROC-AUC 1.000 (но при пороге 0.5 heap/meta recall ограничен).")
    lines.append("- **Что дальше:** замороженный load-matched test45 не тронут; именно он проверит, является ли выигрыш настоящим load-invariant эффектом. После 150/150 watcher запустит финальное обучение/оценку. Кандидаты для финального теста: `RETENTION_STRICT__WEIGHT_LOAD__catboost`, `NO_LOAD_GC__RESID_LOAD__logistic`, `RETENTION_STRICT__BASE__catboost/logistic`, `NO_LOAD_GC__BASE__random_forest`; порог/калибровку выбирать только по train/validation.")
    lines.append("")
    lines.append("Артефакты: `ml-research/data/load_correction_20261222/` (datasets, work descriptors, weights, labels, residualizer params), `ml-research/models/load_correction_20261222/`, `ml-research/reports/tables/load_correction_20261222/`.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", REPORT)
    print("\nKey reverse90:")
    print(key[key["test_set"] == "reverse90"][["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
