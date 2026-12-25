# -*- coding: utf-8 -*-
"""Build corrected HEAPHERO.md (compact 2026-12-25 release)."""
from __future__ import annotations

import json
import math
import shutil
from pathlib import Path

import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ML = ROOT / "ml-research"
DATA = ML / "data" / "heaphero_compact_20261225"
TABLES = ML / "reports" / "tables" / "heaphero_compact_20261225"
PKG = ROOT / "HEAPHERO_MODEL_20261225"
PKG.mkdir(parents=True, exist_ok=True)

# catalog from the crawler cache or previous package
CAT_SRC_CANDIDATES = [
    Path(r"C:\Users\PeterA\AppData\Local\Temp\opencode\heaphero\heaphero_blog_catalog.csv"),
    ROOT / "HEAPHERO_MODEL_20261224" / "docs" / "heaphero_blog_catalog.csv",
]
cat_src = next((p for p in CAT_SRC_CANDIDATES if p.exists()), None)
if cat_src is not None:
    (PKG / "docs").mkdir(parents=True, exist_ok=True)
    shutil.copy2(cat_src, PKG / "docs" / "heaphero_blog_catalog.csv")
catalog = pd.read_csv(PKG / "docs" / "heaphero_blog_catalog.csv") if (PKG / "docs" / "heaphero_blog_catalog.csv").exists() else pd.DataFrame()


def md_table(headers, rows):
    out = ["| " + " | ".join(map(str, headers)) + " |",
           "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        out.append("| " + " | ".join("" if v is None else str(v) for v in row) + " |")
    return "\n".join(out)


def f3(x):
    try:
        x = float(x)
    except Exception:
        return "—"
    return "—" if not math.isfinite(x) else f"{x:.3f}"


def f2(x):
    try:
        x = float(x)
    except Exception:
        return "—"
    return "—" if not math.isfinite(x) else f"{x:.2f}"


fcols = json.loads((DATA / "feature_columns.json").read_text(encoding="utf-8"))
CORE10, ANALOGY2, ALL12 = fcols["core10"], fcols["analogy2"], fcols["columns"]
val = json.loads((DATA / "extraction_validation.json").read_text(encoding="utf-8"))
oof = pd.read_csv(TABLES / "metrics_oof_train300.csv")
ext = pd.read_csv(TABLES / "metrics_external_all.csv")
imp = pd.read_csv(TABLES / "feature_importance.csv")
uni = pd.read_csv(TABLES / "feature_univariate_auc.csv")
pred = pd.read_csv(TABLES / "predictions_all.csv")

MODEL_LABEL = {"catboost": "CatBoost", "random_forest": "Random Forest", "xgboost": "XGBoost"}
TESTS = ["old228_all", "old75", "old75_clean", "old153_all", "old153_clean",
         "reverse90", "ABSTH90", "ABSTH30", "controlling_stake_new", "controlling_stake_legacy"]
TEST_DESC = {
    "old228_all": "Old-коллекция, все 228 (old101 leak / 127 benign)",
    "old75": "Old-тестовая часть 75 (33 leak / 42 benign)",
    "old75_clean": "Old-тестовая clean-подвыборка 59 (30 leak / 29 benign)",
    "old153_all": "Old-обучающая часть 153 (68 leak / 85 benign)",
    "old153_clean": "Old-153 clean-подвыборка 109 (54 leak / 55 benign)",
    "reverse90": "Reverse-F6 stress 90 (45 leak / 45 benign)",
    "ABSTH90": "Controlling-stake external 90 (45 leak / 45 benign)",
    "ABSTH30": "Controlling-stake подвыборка 30 (15 leak / 15 benign)",
    "controlling_stake_new": "Controlling-stake new schema2, 50 (25 leak / 25 benign)",
    "controlling_stake_legacy": "Controlling-stake legacy (старый сборщик), 50 (25 leak / 25 benign)",
}

FORMULAS = [
    ("hh_heap_velocity_norm_per_min", "CORE10", r"$\hat\beta_t(H/H_{\max})$", "Heap usage trend / Heap Velocity Vector: OLS-наклон доли heap, Xmx/мин."),
    ("hh_heap_stochastic_dev_frac", "CORE10", r"$\sigma(H/H_{\max})$", "Stochastic Deviation: std активной heap-занятости (ddof=0)."),
    ("hh_alloc_rate_mean_norm_per_min", "CORE10", r"$\overline{A}\cdot 60/(H_{\max}+\epsilon)$", "Allocation Rate: средняя аллокация в долях Xmx/мин."),
    ("hh_alloc_spike_ratio_q99_q50", "CORE10", r"$Q_{0.99}(A)/(\mathrm{med}(A)+\epsilon)$", "Allocation Spikes: устойчивый коэффициент всплесков (буквальный счёт >p95 даёт ~5% окна всегда)."),
    ("hh_gc_pause_max_ms", "CORE10", r"$10^3\max_g \ell_g$", "GC pause time / Peak Latency ms: максимальная пауза GC."),
    ("hh_gc_pause_share", "CORE10", r"$\sum_g p_g/T$", "Доля времени в GC-паузах; complement — GC throughput."),
    ("hh_gc_recovery_efficiency_mean", "CORE10", r"$\overline{\eta}$, $\eta_i=(H_i^- - H_i^+)/(H_i^-+\epsilon)$", "GC recovery efficiency: средняя доля heap, освобождённая за GC-цикл."),
    ("hh_postgc_old_baseline_slope_mib_per_cycle", "CORE10", r"$\hat\beta_i(O_i^+)$", "Old Gen occupancy / post-GC baseline: наклон old-gen baseline после GC, MiB/цикл."),
    ("hh_oldgen_promotion_velocity_mean_mib_per_min", "CORE10", r"$\overline P$, $P_i=(O_i^--O_{i-1}^+)/((t_i^--t_{i-1}^+)/60)$", "Old Gen Promotion Velocity: средняя скорость прироста old-gen между GC, MiB/мин."),
    ("hh_thread_count_slope_per_min", "CORE10", r"$\hat\beta_t(TT)$", "Thread count: тренд числа потоков, шт/мин."),
    ("hh_metaspace_velocity_mib_per_min", "ANALOGY2", r"$\hat\beta_t(MS)$", "Аналогия для Metaspace: скорость роста metaspace.usedMiB, MiB/мин."),
    ("hh_offheap_residual_slope_mib_per_min", "ANALOGY2", r"$\hat\beta_t(Off)$, $Off(t)=R(t)-H(t)-NH(t)$", "Аналогия для native/direct/thread stacks: тренд RSS−heap−nonheap, MiB/мин."),
]

# OOF HH12 table
oof_rows = []
for _, r in oof[oof.feature_set == "HH12"].iterrows():
    oof_rows.append([
        r.split, MODEL_LABEL[r.model], int(r.n), f3(r.F1), f3(r.ROC_AUC), f3(r.PR_AUC),
        f3(r.Accuracy), f3(r.TPR), f3(r.FPR), f"{int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)}",
    ])
t_oof = md_table(["OOF-разрез", "Модель", "n", "F1", "ROC-AUC", "PR-AUC", "Accuracy", "TPR", "FPR", "TP/FP/TN/FN"], oof_rows)

# HH10 vs HH12 OOF ablation
ab_rows = []
for model in ["catboost", "random_forest", "xgboost"]:
    row = [MODEL_LABEL[model]]
    for fs in ["HH10", "HH12"]:
        r = oof[(oof.feature_set == fs) & (oof.model == model) & (oof.split == "train300_oof")].iloc[0]
        row += [f3(r.F1), f3(r.ROC_AUC)]
    ab_rows.append(row)
t_ablation = md_table(["Модель", "HH10 F1", "HH10 ROC-AUC", "HH12 F1", "HH12 ROC-AUC"], ab_rows)

# External full HH12 table
ext_rows = []
for t in TESTS:
    sub = ext[(ext.feature_set == "HH12") & (ext.test == t)]
    for _, r in sub.iterrows():
        ext_rows.append([
            t, MODEL_LABEL[r.model], int(r.n), int(r.n_pos), f3(r.F1), f3(r.ROC_AUC), f3(r.PR_AUC),
            f3(r.Accuracy), f3(r.TPR), f3(r.FPR), f"{int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)}",
        ])
t_ext = md_table(["Тест", "Модель", "n", "leak", "F1", "ROC-AUC", "PR-AUC", "Accuracy", "TPR", "FPR", "TP/FP/TN/FN"], ext_rows)

# external test set summary
meta_train = pd.read_csv(DATA / "service_fields_train300.csv")
meta_ext_rows = []
for t in TESTS:
    corpus = {"old228_all": "old228", "old75": "old228", "old75_clean": "old228", "old153_all": "old228",
              "old153_clean": "old228", "reverse90": "reverse90", "ABSTH90": "absth90", "ABSTH30": "absth90",
              "controlling_stake_new": "controlling_stake_new", "controlling_stake_legacy": "controlling_stake_legacy"}[t]
    if t in ("old75", "old75_clean", "old153_all", "old153_clean", "ABSTH30"):
        n = int(ext[(ext.test == t) & (ext.model == "catboost") & (ext.feature_set == "HH12")].n.iloc[0])
        leak = int(ext[(ext.test == t) & (ext.model == "catboost") & (ext.feature_set == "HH12")].n_pos.iloc[0])
        benign = n - leak
        nn = val["nan_summary"][corpus]
        nan_txt = "подвыборка; NaN как в родительском корпусе"
    else:
        s = pd.read_csv(DATA / f"service_fields_{corpus}.csv")
        n = len(s); leak = int(s.label.sum()); benign = n - leak
        nn = val["nan_summary"][corpus]
        nan_txt = f"{nn['nan_total']} ({nn['nan_fraction']:.4f})"
    meta_ext_rows.append([t, TEST_DESC[t], n, leak, benign, nan_txt])
t_tests = md_table(["Тест", "Описание", "n", "leak", "benign", "NaN-ячейки (12 призн.)"], meta_ext_rows)

# old228 by domain table
old_meta = pd.read_csv(DATA / "service_fields_old228.csv").set_index("sample_id")
sub = pred[(pred.feature_set == "HH12") & (pred.split == "old228_all")]
dom_rows = []
for dom in sorted(old_meta["domain"].astype(str).unique()):
    ids = old_meta.index[old_meta["domain"].astype(str) == dom]
    n = len(ids)
    leak = int(old_meta.loc[ids, "label"].sum())
    benign = n - leak
    cells = [dom, str(n), str(leak)]
    for model in ["catboost", "random_forest", "xgboost"]:
        g = sub[(sub.model == model) & (sub.sample_id.isin(ids))]
        y = g["label"].astype(int).to_numpy()
        pr = g["prediction"].astype(int).to_numpy()
        tp = int(((y == 1) & (pr == 1)).sum())
        fp = int(((y == 0) & (pr == 1)).sum())
        cells.append(f"{tp}/{leak}; FP {fp}/{benign}" if leak or benign else "—")
    dom_rows.append(cells)
t_domains = md_table(["Домен old228", "n", "leak", "CatBoost TP/leak; FP/benign", "RF TP/leak; FP/benign", "XGBoost TP/leak; FP/benign"], dom_rows)

# feature importance HH12 pivot
imp_rows = []
for feat in ALL12:
    row = [f"`{feat}`"]
    vals = []
    for model in ["catboost", "random_forest", "xgboost"]:
        s = imp[(imp.feature_set == "HH12") & (imp.model == model) & (imp.feature == feat)]
        v = float(s.norm_importance.iloc[0]) if len(s) else float("nan")
        vals.append(v)
        row.append(f3(v))
    row.append(f3(float(np.nanmean(vals))))
    imp_rows.append(row)
imp_rows.sort(key=lambda r: -float(r[-1]) if r[-1] not in ("—", "nan") else 1)
t_imp = md_table(["Признак", "CatBoost", "Random Forest", "XGBoost", "Среднее"], imp_rows)

# univariate AUC table
uni_rows = []
for _, r in uni.iterrows():
    uni_rows.append([
        f"`{r.feature}`", r.set, f3(r.auc_train300), f3(r.auc_old228_all), f3(r.auc_old75_clean),
        f3(r.auc_reverse90), f3(r.auc_ABSTH90), f3(r.auc_controlling_stake_new), f3(r.auc_controlling_stake_legacy),
    ])
t_uni = md_table(["Признак", "Блок", "Train300", "Old228", "Old75 clean", "Reverse90", "ABSTH90", "CS new", "CS legacy"], uni_rows)

# old heap vs train heap medians for explanation
Xest = pd.read_csv(DATA / "features_train300.csv").set_index("sample_id")
mtr = pd.read_csv(DATA / "service_fields_train300.csv").set_index("sample_id")
Xold = pd.read_csv(DATA / "features_old228.csv").set_index("sample_id")
mold = pd.read_csv(DATA / "service_fields_old228.csv").set_index("sample_id")
tr_heap = mtr["domain"].astype(str).str.fullmatch("heap")
old_heap = mold["domain"].astype(str) == "heap"
expl_rows = []
for feat in ["hh_heap_velocity_norm_per_min", "hh_gc_recovery_efficiency_mean", "hh_postgc_old_baseline_slope_mib_per_cycle",
             "hh_oldgen_promotion_velocity_mean_mib_per_min", "hh_offheap_residual_slope_mib_per_min"]:
    def med(X, meta, mask, y):
        s = X.loc[mask, feat]
        m2 = (mask & (meta["label"].astype(int) == y))
        return float(X.loc[m2, feat].median())
    expl_rows.append([
        f"`{feat}`",
        f"{f3(med(Xest, mtr, tr_heap, 0))} / {f3(med(Xest, mtr, tr_heap, 1))}",
        f"{f3(med(Xold, mold, old_heap, 0))} / {f3(med(Xold, mold, old_heap, 1))}",
    ])
t_expl = md_table(["Признак", "Train heap: benign / leak (медианы)", "Old228 heap: benign / leak (медианы)"], expl_rows)

# block importance? Not split blocks; skip.

cat_note = ("Каталог всех 171 статьи блога HeapHero (post-sitemap; главная страница не считается статьёй) с категориями "
            "и пометками использования — `docs/heaphero_blog_catalog.csv`.") if len(catalog) else "Каталог статей — `docs/heaphero_blog_catalog.csv`."

doc = []
doc.append("# HEAPHERO.md — компактные ML-модели на 12 признаках (исправленный релиз 2026-12-25)\n")
doc.append("**Релиз:** `HEAPHERO_COMPACT_20261225`  \n**Дата:** 2026-12-25  \n**Модели:** CatBoost, RandomForest, XGBoost  \n**Обучение:** оба load-matched корпуса, **150 + 150 = 300** сценариев  \n**Внешние тесты:** old228 (и подвыборки), reverse90, ABSTH90/30, controlling-stake new/legacy  \n**Порог:** 0.5, без подбора на внешних тестах\n")
doc.append("> **Что исправлено относительно версии 24.12.2026.** В прошлой версии было 90 производных `hh_*` признаков; это была моя интерпретация/размножение статистик, а не список из статей (на сайте в первой статье перечислены 10 смысловых сигналов). Для 300 строк 90 признаков — переобучение; кроме того, прошлый протокол обучал только на 150 и тестировал на extended150, не проверяя остальные корпуса. Здесь: **10 признаков из статей + 2 аналогии для non-heap зон = 12**, обучение на **300**, внешние тесты на всех остальных доступных корпусах, старый 90-признаковый пакет удалён как ошибочный.\n")
doc.append("---\n")
doc.append("## 1. Короткий ответ: что получилось\n")
doc.append("- **На 300 примерах (150 loadmatched + 150 extended) HH12 работает на OOF:** F1 **0.856–0.890**, ROC-AUC **0.947–0.955**; на подвыборке extended OOF выше (F1 0.968–0.993), на loadmatched OOF ниже (F1 0.726–0.797).\n- **Чистые 10 признаков из статей (HH10) без двух non-heap аналогий слабы:** OOF F1 0.674–0.737, ROC-AUC 0.753–0.770; на old228 ROC-AUC 0.23–0.37 (хуже случайного). Значит, 10 статейных сигналов в наших корпусах недостаточно: нужны метаспейс/native-аналогии.\n- **На внешних корпусах HH12 переносится неравномерно (это и есть ответ «работает или нет»):**\n  - `reverse90`: F1 **0.889–0.941**, ROC-AUC **1.000** — работает;\n  - `ABSTH90`: F1 **0.774–0.851**, ROC-AUC **0.846–0.872** — работает умеренно, много ложных тревог (9–12 FP);\n  - `old228`: F1 **0.422–0.460**, ROC-AUC **0.774–0.788**, recall **0.27–0.32** — **плохо по F1**; модели ловят только 27–32 из 101 old-утечки; проблема — старые heap-утечки (2–3 из 66), тогда как metaspace/native/offheap/threads ловятся лучше;\n  - `controlling_stake_new`: F1 0.000–0.214 при ROC-AUC 0.617–0.750; `controlling_stake_legacy`: F1 0 при ROC-AUC 0.792–0.931 — сильный сдвиг калибровки/threshold, все/почти все уходят в benign при пороге 0.5 (в legacy к тому же нет oldGenJmx/gcCollections).\n- **Потоки:** в `extended150` сценарии и метрики потоков **есть** (60 threads-сценариев в 4 группах, `threadSupport=true` 150/150). В обучавшем loadmatched150 потоков не было (там heap/metaspace/native), поэтому в прошлом эксперименте thread-slope был константой. Теперь при обучении на 300 `hh_thread_count_slope_per_min` получает важность (RF 0.105, XGBoost 0.298, CatBoost 0.007), а в old228 все leak-сценарии с `threads` в домене ловятся (threads 2/2, heap;threads 2/2, threads;native 2/2, metaspace;threads 1/1).\n")
doc.append("**Вывод:** компактная модель не «захардкодила» 90 зависимостей, но 12 признаков тоже не универсальны: на новых корпусах с другим механизмом (old heap-утечки, controlling-stake) она опирается на `offheap_residual_slope` (46.9% важности CatBoost) и пропускает heap-утечки без роста RSS/off-heap. Это честный domain shift, а не «работает везде».\n")
doc.append("---\n")
doc.append("## 2. Статьи HeapHero: что там реально написано и что взято\n")
doc.append("В первой статье («AI-Driven OOM Prediction & Auto-Remediation») перечислены ровно **10 смысловых сигналов**: 5 ключевых метрик (heap usage trend, GC pause time, allocation rate, old-gen occupancy, thread count) + 5 шагов feature extraction (Heap Velocity Vector, Stochastic Deviation, Allocation Spikes, Peak Latency ms, Old Gen Promotion Velocity). Вторая статья («Predicting OutOfMemoryErrors: Using GC Trends…») добавляет GC recovery efficiency, частоту Full GC, post-GC baseline, pause/throughput и контекст контейнера/коллектора. Никаких «90 признаков» на сайте нет — это была моя ошибка.\n")
doc.append("Как 10 сигналов и 2 аналогии сведены в 12 признаков:\n")
doc.append(md_table(["Признак", "Блок", "Сигнал статьи / аналог", "Что это"], [
    ["`hh_heap_velocity_norm_per_min`", "CORE10", "Heap usage trend / Heap Velocity Vector", "OLS-наклон доли heap (Xmx/мин)."],
    ["`hh_heap_stochastic_dev_frac`", "CORE10", "Stochastic Deviation", "std доли heap по окну."],
    ["`hh_alloc_rate_mean_norm_per_min`", "CORE10", "Allocation rate", "Средняя аллокация в долях Xmx/мин."],
    ["`hh_alloc_spike_ratio_q99_q50`", "CORE10", "Allocation Spikes", "Q99/median — всплески аллокаций."],
    ["`hh_gc_pause_max_ms`", "CORE10", "GC pause time / Peak Latency ms", "Максимальная пауза GC, мс."],
    ["`hh_gc_pause_share`", "CORE10", "GC pause time / throughput", "Доля времени в GC-паузах."],
    ["`hh_gc_recovery_efficiency_mean`", "CORE10", "GC recovery efficiency", "Средняя доля heap, освобождённая за GC."],
    ["`hh_postgc_old_baseline_slope_mib_per_cycle`", "CORE10", "Old Gen occupancy / post-GC baseline", "Наклон old-gen baseline после GC."],
    ["`hh_oldgen_promotion_velocity_mean_mib_per_min`", "CORE10", "Old Gen Promotion Velocity", "Скорость прироста old-gen между GC."],
    ["`hh_thread_count_slope_per_min`", "CORE10", "Thread count", "Тренд числа потоков."],
    ["`hh_metaspace_velocity_mib_per_min`", "ANALOGY2", "Аналогия Metaspace", "Тренд metaspace.usedMiB."],
    ["`hh_offheap_residual_slope_mib_per_min`", "ANALOGY2", "Аналогия native/direct/threads", "Тренд RSS−heap−nonheap."],
]) + "\n")
doc.append("Просмотрено 171 статья блога HeapHero (post-sitemap; главная страница не статья), 25 статей использованы для признаков/контекста; остальные — диагностические руководства (heap dump/JFR/OQL/Jenkins), не дающие telemetry-признаков для онлайн-модели. Полный каталог с категориями и пометками использования — `docs/heaphero_blog_catalog.csv`.\n")
doc.append("---\n")
doc.append("## 3. Формулы всех 12 признаков\n")
doc.append("Обозначения: $H(t)$ — `heap.heapUsedMiB`, $H_{\\max}=\\mathrm{med}(\\text{heapMaxMiB})$ (512 MiB); $A(t)$ — `allocRate.mibps`; $T$ — `recording.durationSec` (≈1800 с); $R(t)$ — `container.rssMiB`; $NH(t)$ — `heap.nonHeapUsedMiB`; $MS(t)$ — `metaspace.usedMiB`.  \n"
           "Для GC: $p_g$ — `sumOfPausesSec` (fallback `durationSec`), $\\ell_g$ — `longestPauseSec`; если `gcCollections` нет (legacy controlling-stake), используются события `pauses.durationSec`.  \n"
           "Пары Before/After GC по `gcId`: $H_i^-,H_i^+,O_i^-,O_i^+$ — heap/old-gen used до/после; $\\eta_i=(H_i^--H_i^+)/(H_i^-+\\epsilon)$; $P_i=(O_i^--O_{i-1}^+)/((t_i^--t_{i-1}^+)/60)$; $\\hat\\beta_t(y)$ — OLS-наклон по времени в минутах, $\\hat\\beta_i(y)$ — OLS-наклон по номеру цикла; $\\sigma$ — std ddof=0; $\\epsilon=10^{-9}$.\n")
doc.append(md_table(["Признак", "Блок", "Формула", "Смысл"], [[f"`{f}`", b, formula, meaning] for f, b, formula, meaning in FORMULAS]) + "\n")
doc.append("**Почему Allocation Spikes заменены на Q99/median:** буквальное «число точек выше p95 внутри того же 30-минутного окна» при ~1800 точках почти всегда равно ~90 (5% окна) и не различает сценарии; Q99/median измеряет ту же всплесковость, но не вырождается. Это единственная адаптация формулировки; в таблице выше она указана явно.\n")
doc.append("Пропуски не заполняются вручную: CatBoost/XGBoost обрабатывают NaN нативно, RandomForest использует сохранённый `SimpleImputer(median)` (обучен на train300, где NaN нет в HH12; в legacy controlling-stake две old-gen фичи отсутствуют по природе сборщика и получают NaN).\n")
doc.append("---\n")
doc.append("## 4. Данные и протокол\n")
doc.append(f"**Обучение (300):** loadmatched training 150 (`a_bullet_load_matched_train_20261222`, 75 leak / 75 benign; heap 50, metaspace 50, native 50) + extended150 (`a_bullet_load_matched_extended_20261223`, 75 leak / 75 non-leak; 60 threads-сценариев в 4 группах, threads-телеметрия 150/150) = **300 (150 leak / 150 benign)**.  \n"
           "**Валидация:** StratifiedKFold(5, shuffle=True, seed 2026) только по train300 (OOF).  \n"
           "**Внешние тесты (обучение/подбор по ним не ведётся, порог 0.5):**\n")
doc.append(t_tests + "\n")
doc.append("- Внешние тесты дизъюнктны train300 по `sample_id`; проверено `assert not overlap` в скрипте.\n- Load-дескрипторы (`rps`, `conc`, `queue`), `stateStats`, scenario metadata и ID сценариев в признаки не входят.\n- `old75` / `old75_clean` / `old153_all` / `old153_clean` — подвыборки old228; `ABSTH30` — подвыборка ABSTH90; они включены, чтобы показать разброс по old-сплитам.\n- В `old228` 12 NaN-ячеек (6 сценариев × 2 old-gen фичи), в `controlling_stake_new` 90 NaN (45×2), в `controlling_stake_legacy` 100 NaN (50×2: oldGen/gcCollections отсутствуют в legacy-сборщике), в остальных — 0.\n")
doc.append("### 4.1. Конфигурации моделей\n")
doc.append(md_table(["Параметр", "CatBoost", "RandomForest", "XGBoost"], [
    ["Версия", "catboost 1.2.10", "scikit-learn 1.10.0", "xgboost 3.5.0"],
    ["Деревья / итерации", "300", "400", "300"],
    ["Глубина", "2", "max_depth=4", "3"],
    ["LR / регуляризация", "lr=0.05, l2=6, Bayesian bootstrap", "min_samples_leaf=2, class_weight=balanced_subsample", "lr=0.05, subsample=0.8, colsample=0.8, lambda=2"],
    ["NaN", "нативно", "median imputer (в pipeline)", "нативно"],
    ["Seed / порог", "42 / 0.5", "42 / 0.5", "42 / 0.5"],
]) + "\n")
doc.append("---\n")
doc.append("## 5. Таблицы производительности\n")
doc.append("### 5.1. OOF на train300 (HH12, 5-fold stratified, seed 2026)\n")
doc.append(t_oof + "\n")
doc.append("### 5.2. Абляция: чистые 10 статейных признаков (HH10) против 12 (HH12), OOF train300\n")
doc.append(t_ablation + "\n")
doc.append("Без двух non-heap аналогий (метаспейс, native/offheap residual) HH10 не различает leak/benign в наших корпусах; это объясняет, почему 10 «как на сайте» недостаточно. При этом HH12 всё ещё использует offheap residual как сильный общий признак — см. §6.\n")
doc.append("### 5.3. Внешние тесты HH12 (все корпуса, порог 0.5, без подбора)\n")
doc.append(t_ext + "\n")
doc.append("### 5.4. old228 по доменам: где модель работает и где ломается\n")
doc.append("Формат ячейки: `TP/leak; FP/benign`. Видно, что провал old228 — это почти целиком домен `heap` (CatBoost 2/66, RF 3/66, XGBoost 2/66 TP), тогда как `offheap`, `threads`, `native`, `metaspace` и их комбинации ловятся существенно лучше.\n")
doc.append(t_domains + "\n")
doc.append("### 5.5. Важность признаков HH12 (нормированная, сумма=1 внутри модели)\n")
doc.append("CatBoost — `PredictionValuesChange`, RF — impurity, XGBoost — gain. Это объяснение конкретной обученной модели, не причинность.\n")
doc.append(t_imp + "\n")
doc.append("### 5.6. Одномерный ROC-AUC признаков (направление и перенос по корпусам)\n")
doc.append(t_uni + "\n")
doc.append("Обратите внимание на смену знака/силы: `hh_heap_stochastic_dev_frac` и `hh_alloc_rate_mean_norm_per_min` имеют AUC < 0.5 на old228/old75 (обратная связь с меткой по сравнению с train300), а `hh_offheap_residual_slope` на old228 почти не разделяет (0.51), хотя в train300 0.73. Это прямое проявление Domain Shift, а не «выученной универсальной формулы».\n")
doc.append("### 5.7. Почему old heap-утечки пропускаются (медианы)\n")
doc.append(t_expl + "\n")
doc.append("Old heap-утечки имеют более сильные классические признаки (выше heap velocity, ниже recovery efficiency, круче post-GC old baseline), но **offheap residual slope у них около нуля/отрицательный** (нет роста RSS вне heap), тогда как в train300 большинство leak-примеров — offheap/threads/metaspace/native с положительным offheap residual. Модель с важностью 47% (CatBoost) у offheap residual выбирает ветку «offheap не растёт → benign» и пропускает старые heap-утечки. Это ограничение признака/корпуса, а не доказательство универсальности.\n")
doc.append("---\n")
doc.append("## 6. Итог: работает или нет\n")
doc.append("**На своей задаче (обучение на 300 loadmatched+extended, OOF) HH12 работает: F1 0.856–0.890, ROC-AUC 0.947–0.955.** На внешних корпусах ответ разный:\n- **reverse90 — да:** F1 0.889–0.941, ROC-AUC 1.000; **ABSTH90 — умеренно:** F1 0.774–0.851, ROC-AUC 0.846–0.872 (9–12 FP);\n- **old228 — нет по F1:** F1 0.422–0.460, ROC-AUC 0.774–0.788; recall 27–32% из-за old heap-утечек (2–3/66 TP), при этом метаспейс/native/offheap/threads ловятся хорошо;\n- **controlling-stake new/legacy — нет по порогу 0.5:** F1 0–0.214, хотя ROC-AUC 0.62–0.93 (сдвиг калибровки; в legacy отсутствуют oldGen/gcCollections).\n")
doc.append("**Что это значит:** 90-признаковая версия была переобучена/неверно протестирована; 12-признаковая компактная версия честнее, но **не является универсальным детектором**. 10 признаков из статей без non-heap аналогий не работают на наших корпусах; 12 работают на reverse90/ABSTH90/большей части old228 (meta/native/offheap/threads), но ломаются на old heap и controlling-stake из-за Domain Shift и опоры на offheap-residual. Для улучшения нужны: группо-сбалансированное обучение/веса по механизмам, domain-invariant/group-DRO подход, отдельные признаки/калибровка для heap-утечек, проверка на old и controlling-stake без подгонки порога под тест.\n")
doc.append("---\n")
doc.append("## 7. Как воспроизвести и где артефакты\n")
doc.append("```powershell\n# из корня рабочей папки\nml-research\\.venv\\Scripts\\python.exe -X utf8 ml-research\\experiments\\heaphero_compact_features_20261225.py\nml-research\\.venv\\Scripts\\python.exe -X utf8 ml-research\\experiments\\heaphero_compact_train_eval_20261225.py\nml-research\\.venv\\Scripts\\python.exe -X utf8 ml-research\\experiments\\build_heaphero_compact_doc_20261225.py\n```\n")
doc.append("Артефакты (копии в `HEAPHERO_MODEL_20261225/`):\n- `models/HH12/` — 3 финальные модели (`HEAPHERO_HH_CATBOOST__HH12.cbm`, `..._RANDOM_FOREST__HH12.joblib`, `..._XGBOOST__HH12.json`); `models/HH10/` — абляция чистых 10 признаков; `models/model_metadata.json`.\n- `config/feature_columns.json`, `config/training_manifest.json`.\n- `data/` — features и service_fields для train300 и всех внешних корпусов, diagnostics, extraction_validation.\n- `results/tables/` — `metrics_oof_train300.csv`, `metrics_external_all.csv`, `predictions_all.csv`, `feature_importance.csv`, `feature_univariate_auc.csv`, `summary.json`.\n- `docs/heaphero_blog_catalog.csv`, `scripts/`, `HEAPHERO.md`, `README.md`, `CHECKSUMS_SHA256.txt`, `verify_checksums.py`, `MANIFEST.json`.\n")
doc.append("---\n")
doc.append("## 8. Ограничения\n")
doc.append("- Компактный набор всё ещё имеет 12 признаков на 300 строк (25 строк/признак) — риск переобучения ниже, чем у 90, но не исчез; OOF (0.856–0.890) и провал на old heap (F1 0.42–0.46) показывают, что модель не выучила универсальный механизм.\n- В старых/legacy-корпусах отсутствует часть телеметрии (oldGenJmx/gcCollections/classLoading в legacy controlling-stake); 2 old-gen признака = NaN, это дополнительный domain shift.\n- `old153_clean`/`old75_clean` — подвыборки old228, не независимые корпуса; включены для полноты, а не как независимое подтверждение.\n- Статьи HeapHero — вендорский блог; мы используем только измеримые telemetry-сигналы, а не маркетинговые обещания.\n")
text = "\n".join(doc)
(ROOT / "HEAPHERO.md").write_text(text, encoding="utf-8")
(PKG / "HEAPHERO.md").write_text(text, encoding="utf-8")
print("wrote HEAPHERO.md", len(text), "chars", text.count("\n") + 1, "lines")
