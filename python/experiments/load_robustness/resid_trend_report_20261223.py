# -*- coding: utf-8 -*-
"""Render the residual-trend (+RT) ablation report from saved CSVs only."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
T = ROOT / "reports" / "tables" / "resid_trend_20261223"
REPORT = ROOT / "reports" / "20261223-RESID-TREND-REPORT.md"
RT = ROOT / "data" / "resid_trend_20261223"

BASES = ["NO_LOAD_GC", "RETENTION_STRICT"]
METHODS = ["BASE", "NORM_ALLOC", "NORM_RPS", "WEIGHT_LOAD", "RESID_LOAD", "NORM_ALLOC_WEIGHT"]
VARIANTS = ["NO_RT", "RT"]
KIND_ORDER = {"catboost": 0, "random_forest": 1, "logistic": 2}
KIND_LABEL = {"catboost": "CatBoost", "random_forest": "RF", "logistic": "LogReg"}


def ordered(df):
    d = df.copy()
    d["_b"] = d["base_feature_set"].map({b: i for i, b in enumerate(BASES)})
    d["_m"] = d["method"].map({m: i for i, m in enumerate(METHODS)})
    d["_v"] = d["variant"].map({v: i for i, v in enumerate(VARIANTS)})
    d["_k"] = d["model_kind"].map(KIND_ORDER)
    return d.sort_values(["_b", "_m", "_k", "_v"])


def detailed_lines(df):
    lines = [
        "| База | Метод | Вариант | Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in ordered(df).itertuples():
        lines.append(
            f"| {r.base_feature_set} | {r.method} | {r.variant} | {KIND_LABEL[r.model_kind]} "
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
        "| База | Метод | Вариант | Модель | F1 | PR-AUC | ROC-AUC | TPR | FPR | Brier |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in ordered(s).itertuples():
        lines.append(
            f"| {r.base_feature_set} | {r.method} | {r.variant} | {KIND_LABEL[r.model_kind]} "
            f"| {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Brier:.3f} |"
        )
    return lines


def main():
    m = pd.read_csv(T / "metrics_all_models.csv")
    d = pd.read_csv(T / "metrics_by_domain.csv")
    s = json.loads((T / "summary.json").read_text(encoding="utf-8"))
    assert m["model_id"].nunique() == 72 and len(m) == 288
    assert set(m["variant"].unique()) == set(VARIANTS)
    assert m[["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier", "F1_ci_low", "F1_ci_high"]].notna().all().all()

    # cross-check NO_RT against previous load-correction run
    old = pd.read_csv(ROOT / "reports/tables/load_correction_20261222/metrics_all_models.csv")
    no = m[m["variant"] == "NO_RT"].copy()
    no["old_id"] = no["base_feature_set"] + "__" + no["method"] + "__" + no["model_kind"]
    chk = old.merge(no, left_on=["model_id", "test_set"], right_on=["old_id", "test_set"],
                    suffixes=("_old", "_new"))
    maxdiff = 0.0
    for c in ["F1", "PR_AUC", "ROC_AUC", "Brier", "TP", "FP", "TN", "FN"]:
        maxdiff = max(maxdiff, float(np.max(np.abs(chk[f"{c}_old"] - chk[f"{c}_new"]))))
    assert len(chk) == 144 and maxdiff == 0.0, (len(chk), maxdiff)

    # paired deltas: RT - NO_RT (positive = RT better for F1/ROC/PR; Brier uses lower-is-better)
    wide = m.pivot_table(index=["base_feature_set", "method", "model_kind", "test_set"],
                         columns="variant", values=["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier", "Precision"],
                         aggfunc="first")
    paired_rows = []
    summary_rows = []
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        sub = wide.xs(ts, level="test_set")
        for idx, r in sub.iterrows():
            base, method, kind = idx
            row = {"base_feature_set": base, "method": method, "model_kind": kind, "test_set": ts}
            for met in ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier", "Precision"]:
                row[f"{met}_NO_RT"] = float(r[(met, "NO_RT")])
                row[f"{met}_RT"] = float(r[(met, "RT")])
                row[f"{met}_delta"] = float(r[(met, "RT")] - r[(met, "NO_RT")])
            row["F1_better"] = int(row["F1_RT"] > row["F1_NO_RT"]) - int(row["F1_RT"] < row["F1_NO_RT"])
            row["ROC_better"] = int(row["ROC_AUC_RT"] > row["ROC_AUC_NO_RT"]) - int(row["ROC_AUC_RT"] < row["ROC_AUC_NO_RT"])
            row["Brier_better"] = int(row["Brier_RT"] < row["Brier_NO_RT"]) - int(row["Brier_RT"] > row["Brier_NO_RT"])
            paired_rows.append(row)
        pdf = pd.DataFrame([r for r in paired_rows if r["test_set"] == ts])
        entry = {"n_pairs": int(len(pdf)), "wins_losses_ties": {}}
        for met, better in [("F1", "gt"), ("ROC_AUC", "gt"), ("PR_AUC", "gt"), ("Brier", "lt")]:
            delta = (pdf[f"{met}_RT"] - pdf[f"{met}_NO_RT"]) if better == "gt" else (pdf[f"{met}_NO_RT"] - pdf[f"{met}_RT"])
            entry["wins_losses_ties"][met] = {
                "mean_gain": float(delta.mean()), "median_gain": float(delta.median()),
                "wins": int((delta > 1e-12).sum()), "losses": int((delta < -1e-12).sum()),
                "ties": int((np.abs(delta) <= 1e-12).sum()),
            }
        # best model per variant
        for v in VARIANTS:
            sv = m[(m["test_set"] == ts) & (m["variant"] == v)].sort_values("F1", ascending=False)
            best = sv.iloc[0]
            entry[f"best_F1_{v}"] = {
                "model_id": best["model_id"], "F1": float(best["F1"]), "ROC_AUC": float(best["ROC_AUC"]),
                "PR_AUC": float(best["PR_AUC"]), "TPR": float(best["TPR"]),
                "FPR": float(best["FPR"]), "Brier": float(best["Brier"]),
            }
        summary_rows.append({"test_set": ts, **entry})
    paired = pd.DataFrame(paired_rows)
    paired.to_csv(T / "paired_deltas.csv", index=False)
    (T / "paired_summary.json").write_text(json.dumps(summary_rows, ensure_ascii=False, indent=2), encoding="utf-8")

    # domain paired summary
    dw = d.pivot_table(index=["base_feature_set", "method", "model_kind", "test_set", "domain"],
                       columns="variant", values=["F1", "ROC_AUC", "PR_AUC", "Brier"], aggfunc="first")
    dom_rows = []
    for ts in ["reverse90", "absth90"]:
        for dom in ["heap", "metaspace", "native"]:
            sub = dw.xs((ts, dom), level=("test_set", "domain"))
            for met in ["F1", "ROC_AUC", "PR_AUC", "Brier"]:
                if met == "Brier":
                    delta = sub[(met, "NO_RT")] - sub[(met, "RT")]  # positive = RT better
                else:
                    delta = sub[(met, "RT")] - sub[(met, "NO_RT")]
                dom_rows.append({
                    "test_set": ts, "domain": dom, "metric": met, "n_pairs": int(len(delta)),
                    "mean_gain_RT_minus_NO": float(delta.mean()), "median_gain": float(delta.median()),
                    "wins": int((delta > 1e-12).sum()), "losses": int((delta < -1e-12).sum()),
                    "ties": int((np.abs(delta) <= 1e-12).sum()),
                })
    dom_sum = pd.DataFrame(dom_rows)
    dom_sum.to_csv(T / "domain_paired_summary.csv", index=False)

    # markdown tables
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        (T / f"detailed_{ts}.md").write_text(
            f"# Detailed metrics on {ts}\n\n" + "\n".join(detailed_lines(m[m["test_set"] == ts])) + "\n",
            encoding="utf-8")
        (T / f"compact_{ts}.md").write_text(
            f"# Compact metrics on {ts}\n\n" + "\n".join(compact_lines(m, ts)) + "\n",
            encoding="utf-8")

    # key pair rows
    key_specs = [
        ("RETENTION_STRICT", "WEIGHT_LOAD", "catboost"),
        ("NO_LOAD_GC", "RESID_LOAD", "logistic"),
        ("NO_LOAD_GC", "NORM_ALLOC_WEIGHT", "catboost"),
        ("RETENTION_STRICT", "WEIGHT_LOAD", "random_forest"),
        ("RETENTION_STRICT", "RESID_LOAD", "random_forest"),
        ("RETENTION_STRICT", "BASE", "catboost"),
    ]
    def get_row(base, method, kind, variant, ts):
        x = m[(m["base_feature_set"] == base) & (m["method"] == method) &
              (m["model_kind"] == kind) & (m["variant"] == variant) & (m["test_set"] == ts)]
        return x.iloc[0]

    lines = []
    lines.append("# Residual-trend (+RT) ablation: отчёт (2026-12-23)")
    lines.append("")
    lines.append("## Что сделано")
    lines.append("- Проверялась гипотеза №1: **добавить к load-corrected моделям признаки остаточного тренда после вычитания нагрузки** (идеи Wang et al. 2021 + PrecogMF).")
    lines.append("- Обучение: только `old153`; тесты: `old75`, `reverse90`, `ABSTH90`, `ABSTH30`; порог 0.5 фиксирован; 2000 bootstrap-повторов для 95% ДИ.")
    lines.append("- `load-matched test45` не читался и не использовался; метки тестов не использовались для построения признаков или выбора моделей.")
    lines.append("- 2 базовых набора (`NO_LOAD_GC` 708, `RETENTION_STRICT` 429) × 6 методов коррекции × 2 варианта (`NO_RT`, `RT`) × 3 алгоритма = **72 модели**.")
    lines.append("- `NO_RT` — точная перепроверка прошлого эксперимента: все 144 метрики (36 моделей × 4 теста) совпали с `load_correction_20261222` до 0.0 (F1/PR/ROC/Brier/TP/FP/TN/FN).")
    lines.append("")
    lines.append("## Как считались RT-признаки")
    lines.append("- Ряды из `bundle.json`: `heap_pct = heapUsedMiB / heapMaxMiB × 100`, `oldgen_pct = oldGenUsedMiB / oldGenMaxMiB × 100`, `meta_pct = metaspace.usedMiB / heapMaxMiB × 100`; 228/90/90 сценариев, 0 пропусков, медиана ~1798 точек/сценарий.")
    lines.append("- Модель нагрузки: `log1p(rps)`, `log1p(conc)`, `log1p(queue)`, `log1p(allocRate)`, `log1p(cum_alloc_mib)`, `log1p(cum_requests)` → degree-2 полином (27 признаков) → StandardScaler → Ridge(alpha=1.0). Для каждого из трёх рядов памяти отдельная Ridge-модель; обучение **только на таймстемпах old153** (274 450 строк, 153 сценария).")
    lines.append("- Качество load-модели на old153 (R² по таймстемпам): heap 0.275, oldgen 0.177, meta 0.319. Остаток = факт − прогноз нагрузки.")
    lines.append("- Для каждого из 3 остаточных рядов посчитано по 14 признаков (итого **42 RT-признака**): Spearman/Pearson с временем, late-slope и R², `delta_late20_early20`, `delta_over_early_std`, `pos_diff_frac`, `trend_efficiency`, `max_drawdown_pp/ratio`, `breakout_late_vs_early_max`, `frac_above_early_max`, корреляции со step и sawtooth шаблонами.")
    lines.append("- Пропусков среди 42 RT-признаков нет ни в одном корпусе; NaN не заполнялись.")
    lines.append("")
    lines.append("## Главный результат: устойчивого прироста нет")
    lines.append("")
    lines.append("| Тест | Лучший NO_RT F1 | Лучший RT F1 | ΔF1 RT−NO_RT: среднее / медиана | Побед/поражений/ничьих по F1 | ΔROC: среднее, побед/поражений | ΔBrier: среднее (лучше=больше) |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for row in summary_rows:
        ts = row["test_set"]
        w = row["wins_losses_ties"]
        lines.append(
            f"| {ts} | {row['best_F1_NO_RT']['F1']:.3f} ({row['best_F1_NO_RT']['model_id']}) "
            f"| {row['best_F1_RT']['F1']:.3f} ({row['best_F1_RT']['model_id']}) "
            f"| {w['F1']['mean_gain']:+.3f} / {w['F1']['median_gain']:+.3f} "
            f"| {w['F1']['wins']}/{w['F1']['losses']}/{w['F1']['ties']} "
            f"| {w['ROC_AUC']['mean_gain']:+.3f}, {w['ROC_AUC']['wins']}/{w['ROC_AUC']['losses']} "
            f"| {w['Brier']['mean_gain']:+.3f} |"
        )
    lines.append("")
    lines.append("- **reverse90 — главный стресс-тест — ухудшился:** средний ΔF1 = −0.085 (4 победы / 22 поражения / 10 ничьих), ΔROC = −0.080, ΔPR = −0.052; Brier хуже в 31 из 36 пар. Лучший RT F1 на reverse90 = **0.571** против **0.750** у `NO_LOAD_GC__RESID_LOAD__logistic` без RT (и 0.732 у сбалансированного `RETENTION_STRICT__WEIGHT_LOAD__catboost`).")
    lines.append("- **old75:** средний ΔF1 +0.007 (14/11/11), но ROC/PR немного лучше (26 побед / 9 поражений по ROC, среднее +0.009) — RT-признаки в основном помогают ранжированию внутри старого корпуса, но не дают устойчивого F1-выигрыша и не переносятся на reverse90.")
    lines.append("- **ABSTH90/ABSTH30:** почти нейтрально по F1 (+/− в пределах 1–2%, много ничьих), средний ΔROC +0.003 / 0.000; отдельные домены: на ABSTH90 native немного лучше (+0.016 F1 в среднем), heap хуже (−0.053); на reverse90 хуже все три домена: heap −0.016 (0 побед/3 поражения), metaspace −0.094 (3/17), native −0.109 (1/19).")
    lines.append("- **Ключевой кандидат `RETENTION_STRICT__WEIGHT_LOAD__catboost`:** old75 0.903→0.881, reverse90 **0.732→0.302**, ABSTH90 0.816→0.658, ABSTH30 0.812→0.593. Добавление RT ломает сильную модель.")
    lines.append("- **Лучший RT-результат на reverse90 (F1 0.571):** `RETENTION_STRICT__WEIGHT_LOAD__RT__random_forest`; он же остаётся слабее baseline `WEIGHT_LOAD__random_forest` (0.571) и baseline CatBoost (0.732). `NO_LOAD_GC__NORM_ALLOC_WEIGHT__RT__catboost` даёт 0.571 при ROC 0.937/PR 0.943, но baseline без RT имеет ROC 0.994/PR 0.995 и F1 0.333 (калибровка); то есть RT не улучшает ранжирование, а лишь сдвигает вероятности через порог.")
    lines.append("")
    lines.append("## Почему гипотеза не сработала (диагностика)")
    lines.append("- Остаточный ряд **не стал load-инвариантным**: на reverse90 17 из 41 RT-признака имеют |Spearman ρ| > 0.5 с `total_alloc_mib` (максимум 0.824), тогда как на old153 — 5 из 42 (максимум 0.865), на ABSTH90 — 5 из 41. Средняя |ρ| на reverse90 = 0.449 против 0.266 на old153.")
    lines.append("- Причина: Ridge-модель нагрузки обучена на old153, где распределение нагрузки и памяти другое; при перевёрнутой нагрузке (reverse90) остаток снова содержит масштаб нагрузки. Это ровно тот confound, от которого мы хотели избавиться; в итоге 42 новых признака частично возвращают его в модель и смещают вероятности.")
    lines.append("- Порог 0.5 не калибровался (по протоколу), а RT меняет распределение score: некоторые модели улучшают ROC/PR, но теряют F1 при 0.5. Это не спасает общую картину: даже ROC на reverse90 у RT ниже в среднем (−0.080).")
    lines.append("")
    lines.append("## Ключевые пары NO_RT → RT (F1 / ROC-AUC / PR-AUC)")
    lines.append("")
    lines.append("| База + метод + модель | old75 | reverse90 | ABSTH90 | ABSTH30 |")
    lines.append("|---|---:|---:|---:|---:|")
    for base, method, kind in key_specs:
        cells = []
        for ts in ["old75", "reverse90", "absth90", "absth30"]:
            a = get_row(base, method, kind, "NO_RT", ts)
            b = get_row(base, method, kind, "RT", ts)
            cells.append(f"{a.F1:.3f}→{b.F1:.3f} / {a.ROC_AUC:.3f}→{b.ROC_AUC:.3f} / {a.PR_AUC:.3f}→{b.PR_AUC:.3f}")
        lines.append(f"| {base} + {method} + {KIND_LABEL[kind]} | " + " | ".join(cells) + " |")
    lines.append("")
    lines.append("## Доменный разрез (средние Δ по 36 парам, RT − NO_RT; для Brier знак инвертирован: + = RT лучше)")
    lines.append("")
    lines.append("| Тест | Домен | ΔF1 среднее | F1 побед/поражений/ничьих | ΔROC среднее | ROC побед/поражений | ΔPR среднее | Brier gain среднее |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for ts in ["reverse90", "absth90"]:
        for dom in ["heap", "metaspace", "native"]:
            z = dom_sum[(dom_sum["test_set"] == ts) & (dom_sum["domain"] == dom)]
            def get(met, col):
                return float(z[z["metric"] == met][col].iloc[0])
            f1w = z[z["metric"] == "F1"].iloc[0]
            rcw = z[z["metric"] == "ROC_AUC"].iloc[0]
            lines.append(
                f"| {ts} | {dom} | {get('F1','mean_gain_RT_minus_NO'):+.3f} | {int(f1w.wins)}/{int(f1w.losses)}/{int(f1w.ties)} "
                f"| {get('ROC_AUC','mean_gain_RT_minus_NO'):+.3f} | {int(rcw.wins)}/{int(rcw.losses)} "
                f"| {get('PR_AUC','mean_gain_RT_minus_NO'):+.3f} | {get('Brier','mean_gain_RT_minus_NO'):+.3f} |"
            )
    lines.append("")
    lines.append("## Полные подробные таблицы (все 72 модели, 95% ДИ)")
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        lines.append("")
        lines.append(f"### {ts}")
        lines.append("")
        lines.extend(detailed_lines(m[m["test_set"] == ts]))
    lines.append("")
    lines.append("## Выводы")
    lines.append("- **Гипотеза №1 в текущем виде не подтвердилась:** добавление 42 residual-trend признаков не даёт устойчивого улучшения; на ключевом reverse90 средний F1 падает на 0.085, а лучший RT-результат (0.571) хуже текущего лучшего baseline (0.750) и сбалансированного кандидата (0.732).")
    lines.append("- **Внедрять RT-блок в прод/финальные модели не нужно.** 42 признака не прошли ablation: нет выигрыша одновременно на old75, reverse90 и ABSTH90; на reverse90 деградация систематическая (22 поражения против 4 побед по F1).")
    lines.append("- **Возможное будущее направление (не заявляется как улучшение):** переформулировать снятие нагрузки так, чтобы residual-модель сама была load-инвариантной (например, обучать/калибровать её с учётом распределения нагрузки или использовать внутрисценарную нормировку), и проверить отдельно. Сейчас оснований для этого больше, чем для повторения того же RT-блока.")
    lines.append("- Замороженный `test45` остаётся нетронутым; вывод об отсутствии пользы RT сделан без него и не требует его открытия.")
    lines.append("")
    lines.append("## Артефакты")
    lines.append("- Признаки и residualizer: `ml-research/data/resid_trend_20261223/` (`resid_trend_features_all_corpora.csv.gz`, `residualizer_state.json`, `residualizer_diagnostics.json`, `feature_manifest.json`).")
    lines.append("- Модели и метаданные: `ml-research/models/resid_trend_20261223/`.")
    lines.append("- Таблицы: `ml-research/reports/tables/resid_trend_20261223/` (`metrics_all_models.csv`, `metrics_by_domain.csv`, `paired_deltas.csv`, `domain_paired_summary.csv`, `detailed_*.md`, `compact_*.md`, `summary.json`).")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("wrote", REPORT)
    print(pd.DataFrame(summary_rows)[["test_set"]].assign(
        f1_wlt=[f"{r['wins_losses_ties']['F1']['wins']}/{r['wins_losses_ties']['F1']['losses']}/{r['wins_losses_ties']['F1']['ties']}" for r in summary_rows],
        dF1=[round(r['wins_losses_ties']['F1']['mean_gain'], 3) for r in summary_rows],
        dROC=[round(r['wins_losses_ties']['ROC_AUC']['mean_gain'], 3) for r in summary_rows],
    ).to_string(index=False))


if __name__ == "__main__":
    main()
