# -*- coding: utf-8 -*-
"""Generate markdown report for LOADPROOF V4 external evaluation from CSV outputs."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PACKAGE2 = WORKSPACE / "CANDIDATE_FINAL_MODEL_2"
TABLES = ROOT / "reports" / "tables" / "loadproof_v4_20261224"
REPORT = ROOT / "reports" / "20261224-LOADPROOF-V4-EXTERNAL-REPORT.md"


def f3(v):
    try:
        x = float(v)
    except Exception:
        return ""
    if pd.isna(x):
        return "—"
    return f"{x:.3f}"


def iconf(v):
    try:
        x = float(v)
    except Exception:
        return "—"
    if pd.isna(x):
        return "—"
    return str(int(x))


def raw_table(df, model_kind):
    sub = df[df["model_kind"] == model_kind]
    lines = [
        "| Тест | n (leak) | F1 | ROC-AUC | PR-AUC | TPR | FPR | Precision | Brier | Accuracy | TP/FP/TN/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for _, r in sub.iterrows():
        lines.append(
            f"| {r['test']} | {int(r['n'])} ({int(r['n_leak'])}) | {f3(r['raw_F1'])} | {f3(r['raw_ROC_AUC'])} | "
            f"{f3(r['raw_PR_AUC'])} | {f3(r['raw_TPR'])} | {f3(r['raw_FPR'])} | {f3(r['raw_Precision'])} | "
            f"{f3(r['raw_Brier'])} | {f3(r['raw_Accuracy'])} | "
            f"{int(r['raw_TP'])}/{int(r['raw_FP'])}/{int(r['raw_TN'])}/{int(r['raw_FN'])} |"
        )
    return "\n".join(lines)


def abst_table(df, model_kind):
    sub = df[df["model_kind"] == model_kind]
    lines = [
        "| Тест | Predict | Abstain | Coverage | Причины abstain | Covered F1 | Covered ROC | Covered PR | Covered TP/FP/TN/FN |",
        "|---|---:|---:|---:|---|---:|---:|---:|---|",
    ]
    for _, r in sub.iterrows():
        codes = json.loads(r["abstain_codes"]) if isinstance(r["abstain_codes"], str) else {}
        codes_s = ", ".join(f"{k}={v}" for k, v in sorted(codes.items())) if codes else "—"
        cov_conf = (
            f"{int(r['covered_TP'])}/{int(r['covered_FP'])}/{int(r['covered_TN'])}/{int(r['covered_FN'])}"
            if pd.notna(r["covered_TP"]) else "—"
        )
        lines.append(
            f"| {r['test']} | {int(r['predict_n'])} | {int(r['abstain_n'])} | {f3(r['coverage'])} | "
            f"{codes_s} | {f3(r['covered_F1'])} | {f3(r['covered_ROC_AUC'])} | {f3(r['covered_PR_AUC'])} | {cov_conf} |"
        )
    return "\n".join(lines)


def main():
    df = pd.read_csv(TABLES / "metrics_external_raw_and_abstention.csv")
    dd = pd.read_csv(TABLES / "metrics_external_by_domain.csv")
    policy = json.loads((PACKAGE2 / "config" / "abstention_loadproof_v4_20261224.json").read_text(encoding="utf-8"))
    summary = json.loads((TABLES / "summary.json").read_text(encoding="utf-8"))

    cal = policy["calibration"]
    lines = []
    lines.append("# LOADPROOF V4 — новый релиз двух моделей на load-matched training + extended (без синтетики): внешняя оценка\n")
    lines.append("**Дата:** 2026-12-24  ")
    lines.append("**Релиз:** `LOADPROOF_V4_20261224` (`LOADPROOF_V4__catboost`, `LOADPROOF_V4__random_forest`)  ")
    lines.append("**Порог:** фиксированный **0.5** для обеих моделей, без калибровки порога по тестам.  ")
    lines.append("**Одна модель на вердикт:** CatBoost и RandomForest не сравниваются и не объединяются в одном решении.\n")

    lines.append("## 1. Обучение\n")
    lines.append("- **Train:** 300 строк = **150 реальных load-matched** исходного корпуса `a_bullet_load_matched_train_20261222` (полные `w01–w12`: 75 leak / 75 benign; из них `w01–w07` = 91 и `w08–w12` = 59) + **150 extended load-matched** (75 leak / 75 non-leak: 45 benign, 15 resource_exhaustion, 9 non_leak_transient, 6 non_leak_bounded).")
    lines.append("- **Синтетики нет:** 0 synthetic old153; `w08–w12` больше не held-out, а входит в полный 150-корпус обучения. Внешними остаются old228/old75/old153, reverse90, ABSTH90/30 и controlling_stake new/legacy.")
    lines.append("- **Признаки:** тот же замороженный контракт **336 признаков**, что и в LOADPROOF V3 (без изменения признакового пространства; selected_features.json).")
    lines.append("- **Модели:** CatBoost (300 итераций, depth=2, lr=0.05, l2=6, Bayesian bootstrap) и RandomForest (400 деревьев, max_depth=4, min_samples_leaf=2, balanced_subsample; median imputer + MissingIndicator), seed 42.")
    lines.append(f"- **Итог по train:** 150 leak / 150 benign; NaN и флаги доступности сохранены (3 строки extended без `native_b_heap`/LIF не удалялись и не заполнялись нулями).\n")

    lines.append("## 2. Калибровка abstention (только train/CV)\n")
    models_cal = cal["models"]
    lines.append("| Модель | OOF AUC | OOF F1@0.5 | OOF accuracy | Выбранный margin | OOF abstain | Coverage accuracy |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for kind, label in [("catboost", "CatBoost"), ("random_forest", "RandomForest")]:
        m = models_cal[kind]
        lines.append(
            f"| {label} | {f3(m['auc'])} | {f3(m['f1_at_0_5'])} | {f3(m['accuracy_all'])} | "
            f"{m['chosen_margin']:.2f} | {m['chosen_abstain_fraction']:.3f} | {f3(m['chosen_covered_accuracy'])} |"
        )
    lines.append("")
    lines.append(f"- OOF: `{cal['oof_cv']}`, только train 300; внешние тесты не использовались.")
    lines.append(f"- Правила abstain: `INSUFFICIENT_DATA` (nan_fraction > {policy['nan_fraction_max']} или одновременно нет `native_b_heap` и `lif_live_yield_late_per_alloc`), `DEGENERATE_FEATURES` (batch ≥ {policy['min_batch_size_for_batch_gate']} и доля константных/все-NaN ≥ {policy['batch_constant_fraction_max']}), `LOW_CONFIDENCE` (|p−0.5| < margin модели), иначе `predict`.")
    lines.append(f"- Train reference: max nan_fraction по строке = {cal['train_reference']['nan_fraction_row_max']:.4f}; строк с одновременным отсутствием critical = {cal['train_reference']['critical_missing_both_rows_train']}.")
    lines.append("- Политика и пороги сохранены в `CANDIDATE_FINAL_MODEL_2/config/abstention_loadproof_v4_20261224.json`.\n")

    lines.append("## 3. Внешние тесты (ни один сценарий не входил в обучение)\n")
    lines.append("| Тест | n | leak | benign |")
    lines.append("|---|---:|---:|---:|")
    for t, info in summary["tests"].items():
        lines.append(f"| {t} | {info['n']} | {info['n_leak']} | {info['n'] - info['n_leak']} |")
    lines.append("")

    lines.append("## 4. Сырые метрики моделей (порог 0.5)\n")
    lines.append("### CatBoost — `LOADPROOF_V4__catboost`\n")
    lines.append(raw_table(df, "catboost"))
    lines.append("")
    lines.append("### RandomForest — `LOADPROOF_V4__random_forest`\n")
    lines.append(raw_table(df, "random_forest"))
    lines.append("")

    lines.append("## 5. Abstention-обёртка (predict / abstain)\n")
    lines.append("Covered-метрики считаются только по строкам, где модель выдала `predict` (порог 0.5).\n")
    lines.append("### CatBoost — `LOADPROOF_V4__catboost`\n")
    lines.append(abst_table(df, "catboost"))
    lines.append("")
    lines.append("### RandomForest — `LOADPROOF_V4__random_forest`\n")
    lines.append(abst_table(df, "random_forest"))
    lines.append("")

    lines.append("## 6. Детализация по доменам (raw + abstention)\n")
    for test in ["old75_clean", "old228_all", "old153_clean", "reverse90", "ABSTH90"]:
        sub = dd[dd["test"] == test]
        if sub.empty:
            continue
        lines.append(f"### {test}\n")
        lines.append("| Модель | Домен | n (leak) | Raw F1 | Raw ROC | Raw TP/FP/TN/FN | Predict/Abstain | Covered F1 | Covered TP/FP/TN/FN |")
        lines.append("|---|---|---:|---:|---:|---|---:|---:|---|")
        for _, r in sub.iterrows():
            cov_conf = (
                f"{int(r['covered_TP'])}/{int(r['covered_FP'])}/{int(r['covered_TN'])}/{int(r['covered_FN'])}"
                if pd.notna(r["covered_TP"]) else "—"
            )
            lines.append(
                f"| {r['model_kind']} | {r['domain']} | {int(r['n'])} ({int(r['n_leak'])}) | {f3(r['raw_F1'])} | "
                f"{f3(r['raw_ROC_AUC'])} | {iconf(r['raw_TP'])}/{iconf(r['raw_FP'])}/{iconf(r['raw_TN'])}/{iconf(r['raw_FN'])} | "
                f"{int(r['predict_n'])}/{int(r['abstain_n'])} | {f3(r['covered_F1'])} | {cov_conf} |"
            )
        lines.append("")

    lines.append("## 7. Сравнение с LOADPROOF V3 на общих внешних тестах (raw)\n")
    v3_path = ROOT / "reports" / "tables" / "all_external_tests_abstention_20261223" / "metrics_all_external_models_raw_and_abstention.csv"
    if v3_path.exists():
        v3 = pd.read_csv(v3_path)
        lines.append("| Тест | Модель | V3 F1 | V4 F1 | V3 ROC | V4 ROC | ΔF1 (V4−V3) |")
        lines.append("|---|---|---:|---:|---:|---:|---:|")
        for test in ["old75", "old75_clean", "reverse90", "ABSTH90", "ABSTH30",
                     "controlling_stake_new_schema2", "controlling_stake_legacy_16_12"]:
            for kind in ["catboost", "random_forest"]:
                a = v3[(v3["test"] == test) & (v3["model_kind"] == kind)]
                b = df[(df["test"] == test) & (df["model_kind"] == kind)]
                if len(a) and len(b):
                    a = a.iloc[0]; b = b.iloc[0]
                    lines.append(
                        f"| {test} | {kind} | {f3(a['raw_F1'])} | {f3(b['raw_F1'])} | "
                        f"{f3(a['raw_ROC_AUC'])} | {f3(b['raw_ROC_AUC'])} | {f3(b['raw_F1'] - a['raw_F1'])} |"
                    )
        lines.append("")
        lines.append("> `extended150` и `heldout59_w08_w12` в V3 были внешними тестами, а в V4 входят в полное обучение 300 строк, поэтому в сравнение не включены; `old153` в V3 был источником синтетики, в V4 не обучался и добавлен как внешний тест.")
        lines.append("")
    else:
        lines.append("_V3-таблица не найдена, сравнение пропущено._\n")

    def rv(test, kind, col):
        return float(df[(df["test"] == test) & (df["model_kind"] == kind)].iloc[0][col])

    lines.append("## 8. Ключевые выводы\n")
    lines.append(f"- **Сильные стороны V4-full:** на новых нагрузочных тестах качество высокое: `reverse90` CatBoost F1 {f3(rv('reverse90','catboost','raw_F1'))}/ROC {f3(rv('reverse90','catboost','raw_ROC_AUC'))} (RF {f3(rv('reverse90','random_forest','raw_F1'))}/{f3(rv('reverse90','random_forest','raw_ROC_AUC'))}); `ABSTH90` CatBoost {f3(rv('ABSTH90','catboost','raw_F1'))}/{f3(rv('ABSTH90','catboost','raw_ROC_AUC'))} (RF {f3(rv('ABSTH90','random_forest','raw_F1'))}/{f3(rv('ABSTH90','random_forest','raw_ROC_AUC'))}); `ABSTH30` CatBoost {f3(rv('ABSTH30','catboost','raw_F1'))}/{f3(rv('ABSTH30','catboost','raw_ROC_AUC'))} (RF {f3(rv('ABSTH30','random_forest','raw_F1'))}/{f3(rv('ABSTH30','random_forest','raw_ROC_AUC'))}).")
    lines.append(f"- **Старый корпус всё ещё слабый:** на `old75` CatBoost F1 {f3(rv('old75','catboost','raw_F1'))}/ROC {f3(rv('old75','catboost','raw_ROC_AUC'))}, RF F1 {f3(rv('old75','random_forest','raw_F1'))}/ROC {f3(rv('old75','random_forest','raw_ROC_AUC'))}; на `old75_clean` оба по-прежнему не находят heap-leak (TP=0, FN=23), хотя metaspace/native остаются точными. Без реальных old-данных в train старый legacy-домен не восстанавливается.")
    lines.append(f"- **Many abstains on old corpus:** 71/228 `INSUFFICIENT_DATA` на `old228_all` из-за отсутствия `native_b_heap`/LIF в старых бандлах (27/75 `native_b_heap` NaN в old75); abstention скрывает часть ошибок, но не лечит доменный сдвиг: covered F1 на old228_all {f3(rv('old228_all','catboost','covered_F1'))} CatBoost / {f3(rv('old228_all','random_forest','covered_F1'))} RF.")
    lines.append("- **controlling_stake:** новый schema2 — 50/50 `abstain / DEGENERATE_FEATURES` у обеих моделей; legacy — 50/50 `abstain / INSUFFICIENT_DATA`; сырые вероятности на этих вырожденных входах близки к случайным.")
    lines.append("- **Итог:** V4-full обучен на полном load-matched корпусе 150+150 (300 строк, без синтетики). Он улучшил новые load-matched стресс-тесты относительно V4-241, но старый legacy-домен всё ещё вне распределения обучения; выбор V3 vs V4 зависит от целевого распределения, отбор/калибровка по тестам не выполнялись.\n")

    lines.append("## 9. Где лежат артефакты\n")
    lines.append("- `CANDIDATE_FINAL_MODEL_2/models/loadproof_v4_20261224/` — две модели + `model_metadata.json`")
    lines.append("- `CANDIDATE_FINAL_MODEL_2/config/abstention_loadproof_v4_20261224.json` — политика abstain")
    lines.append("- `CANDIDATE_FINAL_MODEL_2/data/training/` — обучающая таблица 300 строк и манифест")
    lines.append("- `CANDIDATE_FINAL_MODEL_2/results/` — копия таблиц и JSON предсказаний")
    lines.append("- `ml-research/reports/tables/loadproof_v4_20261224/metrics_external_raw_and_abstention.csv` — полная сводная таблица raw + abstention")
    lines.append("- `ml-research/reports/tables/loadproof_v4_20261224/metrics_external_by_domain.csv` — доменная детализация")
    lines.append("- `ml-research/reports/tables/loadproof_v4_20261224/predictions/` — JSON abstention-предсказаний по тестам/моделям")
    lines.append("- `ml-research/reports/tables/loadproof_v4_20261224/predictions_all_tests.csv` — построчные raw/abstain предсказания")
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("saved", REPORT, REPORT.stat().st_size)


if __name__ == "__main__":
    main()
