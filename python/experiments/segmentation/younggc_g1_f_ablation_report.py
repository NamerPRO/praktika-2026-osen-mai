"""Generate 21-12-2026-MODLES-experiment-1.md from experiment result tables."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
TABLES = ROOT / "reports" / "tables" / "younggc_g1_f_ablation_20261221"
MODELS = ROOT / "models" / "younggc_g1_f_ablation_20261221"
OUT_MD = WORKSPACE / "21-12-2026-MODLES-experiment-1.md"

main = pd.read_csv(TABLES / "metrics_main.csv")
loso_src = pd.read_csv(TABLES / "metrics_loso_by_source.csv")
deltas = pd.read_csv(TABLES / "ablation_deltas_vs_core.csv")
fold_best = pd.read_csv(TABLES / "fold_best_iterations.csv")
summary = json.loads((TABLES / "training_summary.json").read_text(encoding="utf-8"))
sets_info = json.loads((TABLES / "feature_sets.json").read_text(encoding="utf-8"))
model_meta = json.loads((MODELS / "model_metadata.json").read_text(encoding="utf-8"))
checks = json.loads((ROOT / "data" / "new_collection_20261220_ablation_ygc_g1_f" / "build_checks.json").read_text(encoding="utf-8"))
feat = pd.read_csv(ROOT / "data" / "new_collection_20261220_ablation_ygc_g1_f" / "dataset_ablation_features.csv")
meta = pd.read_csv(ROOT / "data" / "new_collection_20261220" / "dataset_228_service_fields.csv")

SET_ORDER = [
    "G1_only", "YG_M1_only", "G1+YG_M1",
    "core+F1", "core+F1_last", "core+F1_last+median",
    "core+F3_window", "core+F3_per_ygc",
    "core+F5", "core+F5_uptime", "core+F6", "G1+YG_M1+F_all",
]
MODEL_RU = {"catboost": "CatBoost", "random_forest": "RandomForest"}
PROTO_RU = {"family": "family (5-fold group CV по family_id)", "mechanism": "mechanism (5-fold group CV по mechanism_id)", "loso": "LOSO (leave-one-analysis_source-out)"}


def fmt(x, nd=3):
    if pd.isna(x):
        return "—"
    return f"{float(x):.{nd}f}"


def fmt_ci(row, col, nd=3):
    lo, hi = row.get(f"{col}_ci_low", float("nan")), row.get(f"{col}_ci_high", float("nan"))
    if pd.isna(lo) or pd.isna(hi):
        return fmt(row.get(col), nd)
    return f"{fmt(row.get(col), nd)} [{fmt(lo, nd)}, {fmt(hi, nd)}]"


def ordered_sets(series):
    present = [s for s in SET_ORDER if s in set(series)]
    rest = [s for s in sorted(set(series)) if s not in present]
    return present + rest


def main_table(protocol: str) -> str:
    sub = main[main["protocol"] == protocol].copy()
    lines = []
    lines.append("| Набор признаков | Модель | TP | FP | TN | FN | F1 (95% CI) | PR-AUC (95% CI) | ROC-AUC (95% CI) | TPR | FPR | Precision | Recall | BalancedAccuracy | Brier |")
    lines.append("|---|---|---:|---:|---:|---:|---|---|---|---:|---:|---:|---:|---:|---:|")
    for s in ordered_sets(sub["feature_set"]):
        for model in ["catboost", "random_forest"]:
            rows = sub[(sub["feature_set"] == s) & (sub["model"] == model)]
            if rows.empty:
                continue
            r = rows.iloc[0]
            lines.append(
                f"| `{s}` | {MODEL_RU[model]} | {int(r.TP)} | {int(r.FP)} | {int(r.TN)} | {int(r.FN)} | "
                f"{fmt_ci(r, 'F1')} | {fmt_ci(r, 'PR_AUC')} | {fmt_ci(r, 'ROC_AUC')} | "
                f"{fmt(r.TPR)} | {fmt(r.FPR)} | {fmt(r.Precision)} | {fmt(r.Recall)} | {fmt(r.BalancedAccuracy)} | {fmt(r.Brier)} |"
            )
    return "\n".join(lines)


def feature_sets_table() -> str:
    lines = ["| Набор | Признаков | Доля NaN | Строк с NaN | Комментарий |", "|---|---:|---:|---:|---|"]
    descriptions = {
        "G1_only": "47 G1 (B0_new_nan policy)",
        "YG_M1_only": "42 относительных YoungGC M1",
        "G1+YG_M1": "core = G1 + YoungGC M1 (89)",
        "core+F1": "+3 F1 occupancy (last, median, trend)",
        "core+F1_last": "+ F1 occupancy_last",
        "core+F1_last+median": "+ F1 occupancy_last + occupancy_median",
        "core+F3_window": "+ F3 primary proxy (window share Xmx)",
        "core+F3_per_ygc": "+ F3 альтернатива per-YGC share Xmx",
        "core+F5": "+ F5 log1p(P95), log1p(median); n>=20, иначе NaN",
        "core+F5_uptime": "+ F5 P95/T_JVM_uptime (альтернативная нормировка)",
        "core+F6": "+ F6 alloc_rate/Xmx (1/s)",
        "G1+YG_M1+F_all": "core + F1(3)+F3(1)+F5(2)+F6(1) = 96",
    }
    for s in ordered_sets(sets_info.keys()):
        v = sets_info[s]
        lines.append(f"| `{s}` | {v['n_features']} | {v['nan_fraction']:.4f} | {v['any_nan_rows']} | {descriptions.get(s, '')} |")
    return "\n".join(lines)


def ablation_delta_table() -> str:
    wanted = ["core+F1", "core+F1_last", "core+F1_last+median", "core+F3_window", "core+F3_per_ygc",
              "core+F5", "core+F5_uptime", "core+F6", "G1+YG_M1+F_all"]
    lines = ["| Набор | Протокол | Модель | ΔF1 | ΔPR-AUC | ΔROC-AUC |", "|---|---|---|---:|---:|---:|"]
    for s in wanted:
        for proto in ["family", "mechanism", "loso"]:
            for model in ["catboost", "random_forest"]:
                rows = deltas[(deltas["feature_set"] == s) & (deltas["protocol"] == proto) & (deltas["model"] == model)]
                if rows.empty:
                    continue
                r = rows.iloc[0]
                lines.append(f"| `{s}` | {proto} | {MODEL_RU[model]} | {r.delta_F1:+.3f} | {r.delta_PR_AUC:+.3f} | {r.delta_ROC_AUC:+.3f} |")
    return "\n".join(lines)


def loso_source_table(feature_sets: list[str]) -> str:
    lines = ["| Набор | Модель | Held-out source | n | n_pos | TP | FP | TN | FN | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Recall |",
             "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for s in feature_sets:
        for model in ["catboost", "random_forest"]:
            sub = loso_src[(loso_src["feature_set"] == s) & (loso_src["model"] == model)]
            for _, r in sub.iterrows():
                lines.append(
                    f"| `{s}` | {MODEL_RU[model]} | `{r.held_out_source}` | {int(r.n)} | {int(r.n_pos)} | "
                    f"{int(r.TP)} | {int(r.FP)} | {int(r.TN)} | {int(r.FN)} | {fmt(r.F1)} | {fmt(r.PR_AUC)} | "
                    f"{fmt(r.ROC_AUC)} | {fmt(r.TPR)} | {fmt(r.FPR)} | {fmt(r.Precision)} | {fmt(r.Recall)} |"
                )
    return "\n".join(lines)


def f4_table() -> str:
    svc = meta[["sample_id", "label", "scenario_class", "source_group"]].copy()
    d = svc.merge(feat[["sample_id", "f4_fullgc_retention_ratio", "f4_fullgc_events_n", "f4_fullgc_available"]], on="sample_id", how="left")
    f4 = d[d["f4_fullgc_available"] == 1].sort_values("f4_fullgc_retention_ratio")
    lines = ["| sample_id | label | scenario_class | FullGC events | f4_fullgc_retention_ratio |", "|---|---:|---|---:|---:|"]
    for _, r in f4.iterrows():
        lines.append(f"| `{r.sample_id}` | {int(r.label)} | {scenario_class_fix(r.scenario_class)} | {int(r.f4_fullgc_events_n)} | {fmt(r.f4_fullgc_retention_ratio, 4)} |")
    return "\n".join(lines)


def scenario_class_fix(x):
    return str(x)


def best_rows_table() -> str:
    lines = ["| Протокол | Модель | Лучший по F1 набор | F1 | PR-AUC | ROC-AUC | Лучший по PR-AUC набор | PR-AUC | F1 | ROC-AUC |", "|---|---|---|---:|---:|---:|---|---:|---:|---:|"]
    for proto in ["family", "mechanism", "loso"]:
        for model in ["catboost", "random_forest"]:
            sub = main[(main["protocol"] == proto) & (main["model"] == model)]
            bf1 = sub.sort_values("F1", ascending=False).iloc[0]
            bpr = sub.sort_values("PR_AUC", ascending=False).iloc[0]
            lines.append(
                f"| {proto} | {MODEL_RU[model]} | `{bf1.feature_set}` | {fmt(bf1.F1)} | {fmt(bf1.PR_AUC)} | {fmt(bf1.ROC_AUC)} | "
                f"`{bpr.feature_set}` | {fmt(bpr.PR_AUC)} | {fmt(bpr.F1)} | {fmt(bpr.ROC_AUC)} |"
            )
    return "\n".join(lines)


def build_report() -> str:
    f4 = feat[feat["f4_fullgc_available"] == 1]
    f4m = meta.set_index("sample_id").loc[f4["sample_id"]]
    f4_pos = f4[f4["sample_id"].isin(f4m.index[f4m["label"] == 1])]
    f4_neg = f4[f4["sample_id"].isin(f4m.index[f4m["label"] == 0])]
    lines = []
    lines.append("# 21-12-2026-MODLES-experiment-1 — абляция YoungGC M1 + G1 + F_i (CatBoost / RandomForest, LOSO)\n")
    lines.append("**Дата эксперимента:** 2026-12-21  \n"
                 "**Корпус:** 228 сценариев `col_20261220_full_w01..w18` (101 leak / 127 non-leak); `controlling_stake` не использовался.  \n"
                 "**Задача:** проверить, можно ли обучить CatBoost и RandomForest на корректной кусочно-линейной функции YoungGC (`YOUNG_GC_SEGMENTS_FIX_1`), существующем G1 и доступных F_i признаках; выполнить абляцию наборов и LOSO.  \n"
                 "**Статус:** эксперимент выполнен; признаки/модели/датасеты предыдущих релизов не изменялись. Все числа ниже — OOF при пороге 0.5, если не указано иное.\n")

    lines.append("---\n\n## 1. Что именно подавалось в модели\n")
    lines.append("### 1.1. Блоки признаков\n")
    lines.append("- **G1 (47 колонок)** — существующие `g1_*` из `new_collection_20261220`, с политикой `B0_new_nan`: 12 score-полей (`g1_f1`, `g1_S_g1`, `g1_e_g1`, `g1_S_g1_v2`, `g1_verdictScore`, `g1_S_g1_obs`, `g1_S_g1_ref`, `g1_S_g1_ref_lo`, `g1_S_g1_ref_hi`, `g1_S_ref_width`, `g1_deltaHatRef`, `g1_e_g1_ref`) заменены на `NaN`, когда знаменатель/score недоступен. `g1_score_available=1` только в **14/228** окнах (MAJOR_HEAP); в 214 окнах score-поля — `NaN`, а остальные G1-поля (количество точек, длительность, серия, статусы, диагностика) сохранены. `g1_hMaxR`, `g1_deltaHMin`, `g1_hFreeE` также `NaN` при отсутствии исходного значения. Доля `NaN` в G1-блоке — **0.2999**; 218/228 строк содержат хотя бы один `NaN`.\n")
    lines.append("- **YG_M1 (42 колонки)** — правильная M1-сегментация YoungGC (`G1New`, `After GC`, `heapUsedMiB`) из `YOUNG_GC_SEGMENTS_FIX_1`: все точки входят ровно в один сегмент, K=8, σ0=0.05 MiB, γ=0.5, min_size=3, при N>8 — жадное слияние; N<3 — один OLS-сегмент. Признаки: `ygc_b_rel_1..8` (нормированные наклоны), `ygc_d_1..8` (доли длительности окна, сумма=1), `ygc_m_1..8` (маска), `ygc_hs_frac_1..8`, `ygc_he_frac_1..8` (уровни OLS-прямой на границах сегмента / Xmx), `ygc_h_window_start_frac`, `ygc_h_window_end_frac`. Покрытие 228/228, `NaN=0`; методы сегментации: M1_DP_OLS 127, greedy_merge_to_K8 39, short N<3 62.\n")
    lines.append("- **F1 (3 колонки)** — `f1_oldgen_occupancy_last`, `f1_oldgen_occupancy_median`, `f1_oldgen_occupancy_trend` из `heap[]` (JMX 1 Гц): `OldGenUsed/Xmx`, медиана и Theil–Sen тренд за окно (`slope*T/Xmx`). Покрытие 228/228, `NaN=0`. `utilization_*` не включались: в 228/228 `OldGenMax==Xmx`, это точный дубль.\n")
    lines.append("- **F3 (прокси, 1 основная колонка)** — `f3_positive_oldgen_delta_over_window_share_xmx` = \(D^+/Xmx\), где \(D^+\) — сумма \(\max(0,\Delta oldUsed)\) по валидным парам Before/After `G1New` с одним `gcId` (неполные пары исключены, дубликаты не суммируются). Это **не точный PromotionBytes** и не чистый прирост Old Gen. Покрытие 228/228, `NaN=0`; 38 660 валидных пар, 2 767 отрицательных Δ (7.2%). Альтернатива `f3_positive_oldgen_delta_per_ygc_share_xmx` использована только в отдельной абляции.\n")
    lines.append("- **F5 (2 колонки в основной матрице)** — `f5_object_age_p95_log1p = ln(1 + P95(age_sec))`, `f5_object_age_median_log1p = ln(1 + median(age_sec))` из `oldSamples[].objectAgeSec` (секунды, фиксированная единица). Порог \(n\ge20\): значения есть в **205/228** окнах, в 23 окнах `NaN` (мало сэмплов, источник при этом собирался); `f5_old_samples_n` сохранён в диагностике. Альтернативная нормировка `f5_object_age_p95_over_jvm_uptime` — только отдельная абляция.\n")
    lines.append("- **F6 (1 колонка)** — `f6_alloc_rate_over_xmx_per_s` = `mean(allocRate[].mibps)/Xmx` [1/с], JMX-прокси `ThreadMXBean.getThreadAllocatedBytes`; покрытие 228/228, `NaN=0`. Это относительная интенсивность, не строго безразмерная; не точный JFR-учёт аллокаций.\n")
    lines.append("- **F4 (не в основной матрице)** — `f4_fullgc_retention_ratio` (медиана `H_after/H_before` по естественным FullGC) есть только в **15/228** окнах (13 benign, 2 leak: `LEAK_081`, `LEAK_082`). Обучение и LOSO на таком подмножестве не проводились: 2 положительных окна и 9 групп механизмов не дают устойчивой оценки; только описательная статистика (§3.7).\n")
    lines.append("- **Не включались:** F2/F7 (полнота `ObjectCountAfterGC` не подтверждена; сырые срезы только 53/228, post-Full 15/228), точный PromotionBytes, точный JFR allocation accounting, полный LiveCount/LiveSize. Они не заменялись `NaN`-колонками.\n")
    lines.append("- **Дополнительно:** G2/G3/Q/F aggregation из старого E6_F в этой матрице не использовались — эксперимент проверяет именно `G1 + YoungGC M1 + F_i`; G2/Q в `PRIZNAKI-2.md` имеют статус Deprecated, G3 имеет низкое покрытие, старый F-блок — производные G1/G2.\n")

    lines.append("\n### 1.2. Итоговые наборы признаков\n")
    lines.append(feature_sets_table() + "\n")

    lines.append("### 1.3. Пропуски, NaN и RF pipeline\n")
    lines.append("- **CatBoost:** `NaN` обрабатывается нативно; `feature_weights` не использовались (от идеи весов признаков отказались). Параметры: `iterations<=300`, `depth=2`, `learning_rate=0.05`, `l2_leaf_reg=6`, `bootstrap_type=Bayesian`, early stopping 40 по inner `StratifiedGroupKFold(5)` по `mechanism_id`; outer test не использовался для early stopping/настройки.\n")
    lines.append("- **RandomForest:** внутри каждого outer train-фолда `FeatureUnion` из `SimpleImputer(strategy='median', keep_empty_features=True)` (только импутация) и `MissingIndicator(features='all')` (фиксированный индикатор для каждого исходного столбца) + `RandomForestClassifier(n_estimators=400, max_depth=4, min_samples_leaf=2, class_weight='balanced_subsample', random_state=42+fold, n_jobs=1)`. `SimpleImputer(add_indicator=True)` не использовался. Глобальной импутации до split нет; схема колонок на выходе фиксирована (2×n_features после преобразования), проверялась на одинаковость между фолдами.\n")

    lines.append("---\n\n## 2. Протокол оценки\n")
    lines.append("- **family:** `StratifiedGroupKFold(5, shuffle=True, random_state=42)` по `family_id` (`scenario_class`), 26 групп.\n"
                 "- **mechanism:** `StratifiedGroupKFold(5, shuffle=True, random_state=42)` по `mechanism_id` (`combination`), 134 группы.\n"
                 "- **LOSO:** leave-one-`analysis_source`-out: `old_catalog` (200 строк), `metaspace_pkg` (9), `nativemem_pkg` (9), `newtests_pkg` (10); вся группа источника исключается целиком. В `old_catalog` доминирующая часть корпуса; группы `metaspace_pkg`/`nativemem_pkg` малы (n=9) — их результаты нестабильны и приведены описательно.\n"
                 "- **Метрики:** TP/FP/TN/FN, TPR/Recall, FPR, Precision, F1, BalancedAccuracy, PR-AUC, ROC-AUC, Brier при threshold 0.5; 95% CI — кластерный bootstrap по `mechanism_id` (1000 ресемплов, seed 2026); число кластеров = **134** (строк 228). Для LOSO по источникам CI не считались (4 источника — слишком мало кластеров для надёжного bootstrap).\n"
                 "- Все наборы и обе модели используют одни и те же outer folds; OOF-предсказания и фолды сохранены.\n")

    lines.append("---\n\n## 3. Результаты\n")
    lines.append("### 3.1. Сводка лучших наборов\n")
    lines.append("Важно: «лучший» здесь — только описательный выбор по OOF на одном корпусе; это не подтверждение полезности на независимом контроле. Разные протоколы дают разных лидеров.\n")
    lines.append(best_rows_table() + "\n")

    for proto in ["family", "mechanism", "loso"]:
        lines.append(f"### 3.{2 + ['family','mechanism','loso'].index(proto)}. {PROTO_RU[proto]}\n")
        lines.append(main_table(proto) + "\n")

    lines.append("### 3.5. LOSO по удержанному источнику (детально: core и полный набор)\n")
    lines.append("Полная таблица по всем 12 наборам и 2 моделям — `ml-research/reports/tables/younggc_g1_f_ablation_20261221/metrics_loso_by_source.csv`. Ниже показаны `G1+YG_M1`, `G1+YG_M1+F_all`, а также лучшие по LOSO наборы (`YG_M1_only`, `core+F6`).\n")
    lines.append(loso_source_table(["G1+YG_M1", "G1+YG_M1+F_all", "YG_M1_only", "core+F6"]) + "\n")

    lines.append("### 3.6. Абляция относительно core = G1+YG_M1\n")
    lines.append("Δ = метрика(набор) − метрика(`G1+YG_M1`) внутри одного протокола и одной модели; положительное значение — лучше. Полная таблица — `ablation_deltas_vs_core.csv`.\n")
    lines.append(ablation_delta_table() + "\n")

    lines.append("### 3.7. F4: описательная статистика на 15 окнах (не обучалась)\n")
    lines.append(f"В 15/228 окнах есть естественный Full GC; из них **13 benign и 2 leak** (`LEAK_081`, `LEAK_082`). Медиана `f4_fullgc_retention_ratio`: benign — {f4_neg['f4_fullgc_retention_ratio'].median():.4f} (n={len(f4_neg)}), leak — {f4_pos['f4_fullgc_retention_ratio'].median():.4f} (n={len(f4_pos)}). Различие не интерпретируется как эффект F4: 2 положительных окна, 9 механизмов, LOSO/group-CV невозможны; F4 оставлен отложенным/exploratory.\n")
    lines.append(f4_table() + "\n")

    lines.append("---\n\n## 4. Подробные пояснения к результатам\n")
    lines.append("1. **G1 в одиночку слабее YoungGC M1.** `G1_only` показывает F1 0.582/0.657 (family CatBoost/RF), 0.682/0.761 (mechanism), 0.563/0.631 (LOSO). Причина видна по данным: score-поля G1 доступны только в 14/228 окнах (MAJOR_HEAP); в 214 окнах они переведены в `NaN` по корректной политике, а оставшиеся G1-поля в основном несут статусы/диагностику/сырые наклоны, но не полный score. Это не делает G1 бесполезным, но объясняет, почему один G1 не является достаточным базовым представлением на новом корпусе.\n")
    lines.append("2. **YG_M1 — сильный самостоятельный блок.** Уже 42 относительных признака YoungGC M1 дают family F1 0.728/0.733, mechanism 0.776/0.781, LOSO 0.577/0.643 (CatBoost/RF) и заметно превосходят `G1_only` по большинству метрик, особенно по PR-AUC/ROC-AUC на mechanism/LOSO. Это подтверждает, что корректная M1-сегментация YoungGC несёт полезную форму динамики; но 42 признака — это относительный профиль без абсолютной скорости, поэтому часть информации о масштабе остаётся в G1/других блоках.\n")
    lines.append("3. **G1 + YG_M1 (core, 89 признаков).** Добавление G1 к YG_M1 слегка улучшает mechanism (CatBoost F1 0.772 vs 0.776; RF 0.794 vs 0.781; PR-AUC 0.865/0.875 vs 0.828/0.863) и LOSO (CatBoost F1 0.621 vs 0.577; RF 0.630 vs 0.643 по F1, но PR-AUC 0.690 vs 0.709), но на family F1 немного ниже, чем у одного YG_M1. Итог: G1 добавляет информацию нестабильно и зависит от протокола; на 228 строках и 134 механизмах отличия в пределах широких доверительных интервалов.\n")
    lines.append("4. **F1 (OldGen occupancy).** В family CatBoost `core+F1` повышает F1 до 0.735 и PR-AUC до 0.756 vs core 0.717/0.692; при этом RF PR-AUC 0.790 vs 0.784. В mechanism и LOSO прирост скромный/неоднородный (механизм RF F1 0.787 vs 0.794; LOSO CatBoost F1 0.628 vs 0.621). Абляция F1 показывает, что один `occupancy_last` уже даёт family CatBoost F1 0.723/PR-AUC 0.792 (выше, чем полные 3 в family CatBoost по PR-AUC), а `last+median` ухудшает family CatBoost; в mechanism `last+median` и `last` немного лучше/сопоставимы, в LOSO `last` даёт лучший F1 CatBoost 0.631, но PR-AUC падает. Нет устойчивого превосходства полной тройки; это ожидаемо при 228 наблюдениях и высокой корреляции трёх форм.\n")
    lines.append("5. **F3 (прокси положительного ΔOldGen).** `core+F3_window` в mechanism CatBoost даёт F1 0.791 и PR-AUC 0.853 (core 0.772/0.865); RF почти без изменений. В family CatBoost F1 0.742/PR-AUC 0.788 — лучше core по F1, но PR-AUC ниже core+F1/F6. Альтернатива `core+F3_per_ygc` в mechanism CatBoost даёт лучший PR-AUC среди F3-вариантов (0.879) и ROC-AUC 0.885, а в family CatBoost F1 0.751 — лучший F1 среди F3, но LOSO PR-AUC 0.725. Это согласуется с ограничением: \(D^+\) — прокси, зависящий от числа Young GC и нагрузки; ни `window`, ни `per_ygc` не являются точным promotion, и выбор между ними нестабилен между протоколами.\n")
    lines.append("6. **F5 (ObjectAge log1p) и альтернатива uptime.** `core+F5` в family CatBoost F1 0.712/PR-AUC 0.714 (хуже core), в mechanism F1 0.787/PR-AUC 0.850 (около core), в LOSO F1 CatBoost 0.644 (выше core 0.621, но PR-AUC 0.645 ниже 0.669); RF на LOSO чуть ниже core. `core+F5_uptime` даёт лучший family CatBoost F1 0.758/PR-AUC 0.796 и лучший mechanism RF F1 0.804/PR-AUC 0.873, но LOSO CatBoost F1 0.638/PR-AUC 0.720; опять же лидер зависит от протокола. 23 окна с n<20 дают `NaN` в F5; их обработка в CatBoost/RF корректна, но F5 не является универсальным улучшением.\n")
    lines.append("7. **F6 (относительная аллокация).** `core+F6` — лучший family CatBoost по PR-AUC (0.815) и ROC-AUC (0.814), лучший LOSO RF по F1 (0.669; PR-AUC 0.697/ROC-AUC 0.707), но в mechanism CatBoost F1 0.776/PR-AUC 0.860 (ниже core по F1/PR-AUC). В family RF `core+F6` даёт F1 0.722/PR-AUC 0.782/ROC-AUC 0.788 (около core). F6 несёт контекст интенсивности аллокаций; его вклад неодинаков между семействами/механизмами/источниками.\n")
    lines.append("8. **Полный набор `G1+YG_M1+F_all` (96 признаков).** Не является лучшим ни в одном протоколе по F1/PR-AUC одновременно: family CatBoost F1 0.720/PR-AUC 0.691 (ниже core+отдельные F), mechanism CatBoost F1 0.787/PR-AUC 0.865 (≈core 0.772/0.865), LOSO CatBoost F1 0.672 (лучший F1 в LOSO CatBoost) но PR-AUC 0.631/ROC-AUC 0.672 (ниже YG_M1_only по PR-AUC 0.742); LOSO RF F1 0.658/PR-AUC 0.660. Это показывает, что простое объединение всех доступных F_i не гарантирует равномерного улучшения: при 228 строках и коррелированных блоках важны выбор нормировки и протокол; необходима внешняя проверка и/или отбор признаков.\n")
    lines.append("9. **LOSO — самый трудный протокол.** Все модели имеют LOSO F1 ≤0.672 (CatBoost) / ≤0.669 (RF), что существенно ниже family/mechanism; precision низкая (FPR 0.37–0.66 у catboost/RF в LOSO). Основная причина — перенос на `old_catalog` (200/228 строк, 84 положительных) и крошечные `metaspace_pkg`/`nativemem_pkg` (n=9, 6 leak), где CatBoost часто даёт 0 TP. Например, `G1+YG_M1+F_all` LOSO по источникам: см. таблицу §3.5; на `metaspace_pkg` и `nativemem_pkg` TP=0, на `newtests_pkg` TP=5 из 5 (F1 0.833), но n=10. Нельзя делать вывод по этим малым источникам; LOSO остаётся стресс-тестом переносимости.\n")
    lines.append("10. **Что это значит для PRIZNAKI-2.** Эксперимент показывает, что YoungGC M1 (правильная версия FIX_1) и F1/F3/F5/F6 можно вычислить и обучить на 228 окнах; CatBoost/RF работают с `NaN` по спецификации, G1 missing policy применяется. Но ни один из F_i не даёт статистически устойчивого прироста поверх core одновременно на family/mechanism/LOSO; отдельные наборы дают локальные улучшения (F6 family PR-AUC, F3_per_ygc mechanism PR-AUC, F5_uptime family/mechanism, F1_last family PR-AUC). Нужны независимый контроль и проверка на новых приложениях; текущие результаты — OOF-исследование, а не доказательство полезности.\n")

    lines.append("---\n\n## 5. Ограничения\n")
    lines.append("- 228 окон, 101 положительное; 134 механизма, 26 семейств; 4 источника в LOSO (`old_catalog` — 200/228; `metaspace_pkg`/`nativemem_pkg` по 9). Метрики family/mechanism — оптимистичнее LOSO; LOSO по источникам с малыми n нестабилен.\n"
                 "- 95% CI — кластерный bootstrap по `mechanism_id`; это не интервал переноса на новые приложения. Для 4 источников bootstrap на уровне источников не показателен; source-level выводы ограничены.\n"
                 "- G1 score-поля доступны только в 14/228 окнах; 214 окон имеют `NaN` в score-полях, остальные G1-поля сохранены согласно `B0_new_nan`. G1-блок в этом эксперименте не проверялся как самостоятельный «полный» G1 старого типа.\n"
                 "- YG_M1 — относительный профиль (b_rel/d/m/relative levels) без абсолютной скорости; абсолютная скорость/ёмкость не входили в YG_M1.\n"
                 "- F4 не обучался (15 окон: 13 benign/2 leak); F2/F7 не включены (полнота ObjectCountAfterGC не подтверждена); точный PromotionBytes и точный JFR allocation accounting отсутствуют в собранных данных.\n"
                 "- Не использовались G2/G3/Q/F aggregation старого E6_F; не применялись Platt-калибровка/подбор порога по OOF — фиксирован raw threshold 0.5; не проверялись availability-флаги как отдельные признаки; не запускался независимый контроль `controlling_stake`.\n"
                 "- `feature_weights` CatBoost не использовались; RF — только фиксированная схема `SimpleImputer(keep_empty_features=True)` + `MissingIndicator(features='all')` внутри train-фолда.\n")

    lines.append("---\n\n## 6. Артефакты и пути\n")
    lines.append("**Скрипты:**\n"
                 "- `ml-research/experiments/younggc_g1_f_ablation_features.py` — сборка `dataset_ablation_features.csv` из 228 bundle/result.\n"
                 "- `ml-research/experiments/younggc_g1_f_ablation.py` — обучение/абляция/LOSO и сохранение таблиц/моделей.\n"
                 "- `ml-research/experiments/younggc_g1_f_ablation_report.py` — генерация этого отчёта.\n\n"
                 "**Данные/признаки:**\n"
                 "- `ml-research/data/new_collection_20261220_ablation_ygc_g1_f/dataset_ablation_features.csv` (228 × 110 включая service-диагностику)\n"
                 "- `ml-research/data/new_collection_20261220_ablation_ygc_g1_f/feature_columns.json`\n"
                 "- `ml-research/data/new_collection_20261220_ablation_ygc_g1_f/build_checks.json`\n\n"
                 "**Метрики/OOF:**\n"
                 "- `ml-research/reports/tables/younggc_g1_f_ablation_20261221/metrics_main.csv` — все 72 строки (12 наборов × 3 протокола × 2 модели) со всеми метриками и CI.\n"
                 "- `ml-research/reports/tables/younggc_g1_f_ablation_20261221/metrics_loso_by_source.csv` — LOSO по источникам для всех наборов/моделей.\n"
                 "- `ml-research/reports/tables/younggc_g1_f_ablation_20261221/ablation_deltas_vs_core.csv` — Δ относительно `G1+YG_M1`.\n"
                 "- `ml-research/reports/tables/younggc_g1_f_ablation_20261221/oof_predictions.csv`, `outer_folds_family.csv`, `outer_folds_mechanism.csv`, `outer_folds_loso.csv`, `fold_best_iterations.csv`, `feature_sets.json`, `training_summary.json`.\n\n"
                 "**Финальные модели (fit на всех 228 строках, `G1+YG_M1+F_all`, 96 признаков):**\n"
                 f"- `{model_meta['catboost']['file']}` (CatBoost, iterations={model_meta['catboost']['iterations']}, feature_weights не использованы)\n"
                 f"- `{model_meta['random_forest']['file']}` (RF pipeline)\n"
                 "- `ml-research/models/younggc_g1_f_ablation_20261221/model_metadata.json`, `feature_columns.json`\n\n"
                 "**Важно:** это in-sample финальные модели для воспроизводимости/инференса; оценки качества — только OOF-таблицы выше; независимый контроль не запускался.\n")
    return "\n\n".join(lines) + "\n"


if __name__ == "__main__":
    text = build_report()
    OUT_MD.write_text(text, encoding="utf-8")
    print("written", OUT_MD, "chars", len(text), "lines", text.count("\n") + 1)
