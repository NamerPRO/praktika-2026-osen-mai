# -*- coding: utf-8 -*-
"""Render report/tables for Precog experiment from saved CSVs."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "reports" / "tables" / "precog_20261222"
REPORT = ROOT / "reports" / "20261222-PRECOG-REPORT.md"
KIND = {"paper_population": "paper thresholds", "calibrated_old153": "trained thr (old153)"}


def order(df):
    d = df.copy()
    d["_m"] = d["mode"].map({"paper_population": 0, "calibrated_old153": 1})
    d["_id"] = d["model_id"]
    return d.sort_values(["_m", "_id"])


def detailed_lines(df):
    lines = [
        "| Режим | View | Config | Fit | F1 (95% ДИ) | TPR | FPR | Precision | ROC(score) (95% ДИ) | PR(score) (95% ДИ) | TP/FP/TN/FN |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in df.itertuples():
        lines.append(
            f"| {KIND.get(r.mode, r.mode)} | {r.view} | {r.config_name} | {r.fit_set} "
            f"| {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] | {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} "
            f"| {r.ROC_AUC_score:.3f} [{r.ROC_AUC_score_ci_low:.3f}, {r.ROC_AUC_score_ci_high:.3f}] "
            f"| {r.PR_AUC_score:.3f} [{r.PR_AUC_score_ci_low:.3f}, {r.PR_AUC_score_ci_high:.3f}] "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    return lines


def main():
    m = pd.read_csv(T / "metrics_all_models.csv")
    d = pd.read_csv(T / "metrics_by_domain.csv")
    s = json.loads((T / "summary.json").read_text(encoding="utf-8"))
    assert m["model_id"].nunique() == 24 and len(m) == 96
    assert m[["F1", "ROC_AUC_score", "PR_AUC_score"]].notna().all().all()
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        sub = order(m[m["test_set"] == ts])
        lines = [f"# Precog detailed metrics: {ts}", ""] + detailed_lines(sub)
        (T / f"detailed_{ts}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    cal = order(m[(m["mode"] == "calibrated_old153") & (m["test_set"].isin(["old75", "reverse90", "absth90"]))])
    # compact summary matrix for calibrated models
    lines = []
    lines.append("# Precog на наших данных: отчёт (2026-12-22)")
    lines.append("")
    lines.append("## Что сделано")
    lines.append("- Серии утилизации извлечены из bundle.json: `heap_pct = heapUsedMiB/heapMaxMiB*100`, "
                 "`container_pct = memCurMiB/memLimitMiB*100`, `oldgen_pct = oldGenUsedMiB/oldGenMaxMiB*100`; клиппинг в [0,100].")
    lines.append("- Окно каждого сценария 1800 с (~1798 точек, 1 Гц); обучение только на old153; тесты: old75, reverse90, ABSTH90, ABSTH30.")
    lines.append("- Реализация Precog по статье: CPD по |diff|/z-score (z>3), линейная регрессия, R²/slope/duration/exit_time, "
                 "исторические тренды и max slope/duration; два масштабированных под 30-мин окно конфига:")
    lines.append("  - `scaled_2520`: resample 2s, smoothing 15s, min_trend 120s, critical 2520s, R²≥0.75;")
    lines.append("  - `paperC_7d`: resample 5s, smoothing 30s, min_trend 180s, critical 7d, R²≥0.75.")
    lines.append("- Два режима:")
    lines.append("  1. `paper_population` — пороги paper-style (max slope/duration + historical trends), обучение на benign153 или all153 (без меток теста);")
    lines.append("  2. `calibrated_old153` — тот же Precog-скоринг, но порог severity-score обучен **только на old153** (F1-оптимальный или эмпирический FPR≤5%); тест не использовался.")
    lines.append("- Score = max(slope_per_min * (duration/60) * R²) по кандидатным трендам, прошедшим R²/exit_time/min_duration; ROC/PR посчитаны по score.")
    lines.append("")
    lines.append("## Главные результаты")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        b = s["best_by_test_set"][ts]["best_F1"]
        lines.append(f"- **{ts}**: лучший F1 = {b['F1']:.3f} (`{b['model_id']}`, TPR {b['TPR']:.3f}, FPR {b['FPR']:.3f}, ROC(score) {b['ROC_AUC_score']:.3f}).")
    lines.append("")
    lines.append("## Все Precog-модели: сводка по тестам (F1 / ROC(score) / TPR / FPR)")
    lines.append("")
    lines.append("| Модель | old75 | reverse90 | ABSTH90 | ABSTH30 |")
    lines.append("|---|---:|---:|---:|---:|")
    for mid in sorted(m["model_id"].unique()):
        sub = m[m["model_id"] == mid].set_index("test_set")
        vals = []
        for ts in ["old75", "reverse90", "absth90", "absth30"]:
            r = sub.loc[ts]
            vals.append(f"{r.F1:.3f}/{r.ROC_AUC_score:.3f}/{r.TPR:.3f}/{r.FPR:.3f}")
        lines.append(f"| {mid} | " + " | ".join(vals) + " |")
    lines.append("")
    lines.append("## Подробно: trained Precog (calibrated_old153) на всех тестах")
    lines.append("")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines.append(f"### {ts}")
        lines.append("")
        lines.extend(detailed_lines(order(m[(m["test_set"] == ts) & (m["mode"] == "calibrated_old153")])))
        lines.append("")
    lines.append("## Подробно: paper-style population Precog")
    lines.append("")
    for ts in ["old75", "reverse90", "absth90"]:
        lines.append(f"### {ts}")
        lines.append("")
        lines.extend(detailed_lines(order(m[(m["test_set"] == ts) & (m["mode"] == "paper_population")])))
        lines.append("")
    lines.append("## Per-domain (reverse90, trained Precog, первые строки)")
    lines.append("")
    subd = d[(d["test_set"] == "reverse90") & (d["mode"] == "calibrated_old153")].copy()
    subd["_m"] = subd["model_id"]
    lines.append("| Модель | Домен | F1 | TPR | FPR | Precision | ROC(score) | TP/FP/TN/FN |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---|")
    for r in subd.sort_values(["_m", "domain"]).itertuples():
        lines.append(f"| {r.model_id} | {r.domain} | {r.F1:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.ROC_AUC_score:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines.append("")
    lines.append("## Выводы")
    lines.append("- **Precog на наших 30-минутных данных работает слабо и нестабильно**: paper-style population-пороги (max по benign/all) почти всегда дают 0 детекций, кроме oldgen/all153 на old75 (F1 0.612).")
    lines.append("- **С обученным на old153 порогом** Precog даёт умеренный F1 на old75 (лучший 0.725, container/paperC_7d; FPR 0.262) и ABSTH90 (0.676, container/scaled_2520; FPR 0), но **на reverse90 почти везде F1=0**; только oldgen/paperC_7d даёт F1 0.548 (TPR 0.378, FP=0). Score-AUC на reverse90 для heap/container часто <0.5 (инвертирован).")
    lines.append("- Это ожидаемо: Precog видит только один ряд потребления памяти и ищет линейный тренд к 100%, поэтому на 30-мин окнах он не отделяет реальное удержание от рабочей нагрузки/шума GC; на перевёрнутой нагрузке тренды меняют направление и детектор ломается.")
    lines.append("- Для наших целей Precog **не заменяет** CatBoost/RF/LogReg на retention/LIF-признаках и load-коррекции; максимум — вспомогательный baseline. Замороженный load-matched test45 не тронут.")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", REPORT)
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        print("\n--- calibrated", ts)
        print(order(m[(m["test_set"] == ts) & (m["mode"] == "calibrated_old153")])[
            ["model_id", "F1", "TPR", "FPR", "Precision", "ROC_AUC_score", "PR_AUC_score", "TP", "FP", "TN", "FN"]
        ].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
