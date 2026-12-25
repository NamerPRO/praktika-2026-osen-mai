"""Complete DATASET_444_20261217_203129 with reviewer-requested sections.

Adds:
  raw_timeseries/  - all 444 Full-GC After-GC series (real 160 + LEAK_TESTS 84 + synthetic 200)
  TRAINING/        - self-contained src/, experiments/, data/corrected_444/, requirements.txt, README
  RESULTS/         - combined metrics, CI, OOF predictions, outer folds, model metadata
  DOCUMENTATION/   - feature_dictionary.md, scenario_catalog.md/csv, experiment_protocol.md
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
DS = PROJECT / "DATASET_444_20261217_203129"
CORR = ROOT / "data" / "corrected_444"
EVAL = ROOT / "reports" / "tables" / "corrected_444"


def copy_tree(src: Path, dst: Path, ignore_pycache=True):
    def ignore(d, names):
        return [n for n in names if n == "__pycache__" or n.endswith(".pyc")] if ignore_pycache else []
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)


def df_md(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in df.columns) + " |")
    return "\n".join(out)


def main():
    # ------------------------------------------------------------------ raw_timeseries
    raw = DS / "raw_timeseries"
    raw.mkdir(exist_ok=True)
    shutil.copy2(ROOT / "data" / "processed" / "windows_timeseries.parquet", raw / "real_160_windows_timeseries.parquet")
    # CSV copy of real series (read parquet -> csv)
    pd.read_parquet(ROOT / "data" / "processed" / "windows_timeseries.parquet").to_csv(
        raw / "real_160_windows_timeseries.csv", index=False
    )
    shutil.copy2(ROOT / "data" / "processed" / "windows_manifest.csv", raw / "real_160_windows_manifest.csv")
    for f in ["leak_tests_series.csv", "leak_tests_series.parquet"]:
        shutil.copy2(ROOT / "data" / "leak_tests" / f, raw / f"leak_tests_84_{f}")
    shutil.copy2(ROOT / "data" / "synthetic" / "synthetic_series.csv", raw / "synthetic_200_series.csv")
    (raw / "README.md").write_text(
        """# raw_timeseries — Full-GC After-GC ряды всех 444 окон

- `real_160_windows_timeseries.parquet/.csv` — 3054 точки 160 реальных окон (колонки: sample_id, scenario_id, run_id, label, point_index, t_abs, t_rel_s, t_rel_min, heap_mib, ...); метаданные — `real_160_windows_manifest.csv`.
- `leak_tests_84_leak_tests_series.csv/.parquet` — 8241 точка 84 LEAK_TESTS.
- `synthetic_200_series.csv` — точки 200 синтетических сценариев (t_rel_s, heap_true_mib, heap_mib — облако вокруг истинной линии).

`t_rel_s` — секунды от начала recording; `heap_mib` — heapUsedMiB после Full GC (G1Full After GC); синтетика: `heap_true_mib` — истинная траектория, `heap_mib` — наблюдение с разбросом.
Сопоставление с окнами/семействами — `DATA/dataset_444_service_fields.csv`.
""", encoding="utf-8")

    # ------------------------------------------------------------------ TRAINING
    tr = DS / "TRAINING"
    tr.mkdir(exist_ok=True)
    copy_tree(ROOT / "src", tr / "src")
    (tr / "experiments").mkdir(exist_ok=True)
    for f in ["corrected_444_eval.py", "corrected_444_final_models.py", "corrected_444_source_diagnostics.py",
              "corrected_444_postprocess.py", "corrected_444_dataset.py", "synthetic_analytic_features_v2.py"]:
        shutil.copy2(ROOT / "experiments" / f, tr / "experiments" / f)
    copy_tree(CORR, tr / "data" / "corrected_444")
    shutil.copy2(ROOT / "requirements.txt", tr / "requirements.txt")
    (tr / "train.py").write_text(
        '''"""Entry point for reviewer: train final CatBoost/RF models on corrected 444.

Equivalent to ml-research/experiments/corrected_444_final_models.py.
Run from TRAINING/:  python experiments/corrected_444_final_models.py
"""
from __future__ import annotations
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "experiments" / "corrected_444_final_models.py"), run_name="__main__")
''', encoding="utf-8")
    (tr / "README.md").write_text(
        """# TRAINING — самодостаточный код обучения/оценки на corrected-444

Структура повторяет `ml-research/` в миниатюре:
- `src/` — весь Python-пакет (ingestion, preprocessing, segmentation, features, models, evaluation, visualization);
- `experiments/` — скрипты исправленного датасета и протоколов:
  - `corrected_444_dataset.py` — сборка corrected-444 (family/mechanism/source, v2 synthetic);
  - `corrected_444_eval.py --protocol {family,mechanism,loso} --model {catboost,rf}` — OOF/метрики;
  - `corrected_444_source_diagnostics.py` — классификатор источника;
  - `corrected_444_postprocess.py` — объединение/аудит;
  - `corrected_444_final_models.py` — финальные CatBoost/RF на всех 444;
- `data/corrected_444/` — входные таблицы (копия `DATA/` верхнего уровня);
- `train.py` — обёртка запуска финального обучения;
- `requirements.txt` — зависимости.

Запуск из этой папки (Windows):
```powershell
..\\..\\ml-research\\.venv\\Scripts\\python.exe -X utf8 experiments/corrected_444_final_models.py
..\\..\\ml-research\\.venv\\Scripts\\python.exe -X utf8 experiments/corrected_444_eval.py --protocol family --model catboost
```
Либо из любой среды с зависимостями из `requirements.txt`: `python experiments/...`.
Примечание: `synthetic_analytic_features_v2.py` требует существующий Java `DetectorCli` (`доказательство/build/classes`) и в 444 уже применён; для повторного обучения моделей он не нужен.
""", encoding="utf-8")

    # ------------------------------------------------------------------ RESULTS
    res = DS / "RESULTS"
    res.mkdir(exist_ok=True)
    shutil.copy2(EVAL / "corrected_444_metrics_all.csv", res / "metrics.csv")
    # combine CI files
    ci_frames = []
    for f in sorted(EVAL.glob("corrected_*_metrics_ci.csv")):
        d = pd.read_csv(f)
        ci_frames.append(d)
    if ci_frames:
        pd.concat(ci_frames, ignore_index=True).to_csv(res / "metrics_ci.csv", index=False)
    # combine OOF predictions (family/mechanism/loso x catboost/rf)
    oof_frames = []
    for prot in ["family", "mechanism", "loso"]:
        for mod in ["catboost", "rf"]:
            d = pd.read_csv(EVAL / f"corrected_{prot}_{mod}_oof_predictions.csv")
            d.insert(0, "protocol_grouping", prot)
            if "model_family" not in d.columns:
                d.insert(1, "model_family", "catboost" if mod == "catboost" else "random_forest")
            oof_frames.append(d)
    pd.concat(oof_frames, ignore_index=True).to_csv(res / "oof_predictions.csv", index=False)
    # outer folds combined + separate
    (res / "outer_folds").mkdir(exist_ok=True)
    fold_frames = []
    for prot in ["family", "mechanism", "loso"]:
        d = pd.read_csv(EVAL / f"{prot}_folds.csv")
        d.insert(0, "protocol_grouping", prot)
        fold_frames.append(d)
        shutil.copy2(EVAL / f"{prot}_folds.csv", res / "outer_folds" / f"{prot}_folds.csv")
    pd.concat(fold_frames, ignore_index=True).to_csv(res / "outer_folds.csv", index=False)
    shutil.copy2(DS / "MODELS" / "m1_corrected_444_metadata.json", res / "model_metadata.json")
    shutil.copy2(EVAL / "corrected_444_loso_by_source.csv", res / "loso_by_source.csv")
    shutil.copy2(EVAL / "source_classifier_diagnostics.csv", res / "source_classifier_diagnostics.csv")
    shutil.copy2(EVAL / "corrected_444_fold_audit.json", res / "fold_audit.json")
    (res / "README.md").write_text(
        """# RESULTS — OOF и метрики corrected-444

- `metrics.csv` — все модели (CatBoost/RF) × эксперименты E1–E6/E5_F/E6_F × протоколы family/mechanism/loso × raw_05/inner_threshold/calibrated_05;
- `metrics_ci.csv` — 95% group-bootstrap CI;
- `oof_predictions.csv` — OOF-предсказания по каждому наблюдению (444 × 8 экспериментов × 3 протокола × 2 семейства моделей);
- `outer_folds.csv` и `outer_folds/*.csv` — train/test folds для family/mechanism/LOSO;
- `model_metadata.json` — признаки/параметры финальных corrected-моделей;
- `loso_by_source.csv`, `source_classifier_diagnostics.csv`, `fold_audit.json`.
Полные наборы с разбивкой по файлам — в `EVALUATION/`; старые v1 OOF — в `EVALUATION/original_v1_oof_evidence/`.
""", encoding="utf-8")

    # ------------------------------------------------------------------ DOCUMENTATION
    doc = DS / "DOCUMENTATION"
    doc.mkdir(exist_ok=True)
    svc = pd.read_csv(CORR / "dataset_444_service_fields.csv")
    an = pd.read_csv(CORR / "dataset_444_analytic_features.csv")
    # feature dictionary
    C2cols = [c for c in pd.read_csv(CORR / "dataset_444_C2_bdmask.csv").columns if c.startswith(("b_", "d_", "m_"))]
    Dcols = [c for c in pd.read_csv(CORR / "dataset_444_D_b_d_hs_he_mask.csv").columns if c.startswith(("b_", "d_", "m_", "hs_", "he_", "H_"))]
    an_groups = {p: [c for c in an.columns if c.startswith(p)] for p in ["g1_", "g2_", "g3_", "q_", "f_"]}
    lines = [
        "# Feature dictionary (corrected 444)",
        "",
        "- M1 A2 (8): `b_1..b_8` — Theil–Sen/OLS slope MiB/min сегмента (M1);",
        "- M1 B2 (16): `b_1..b_8`, `d_1..d_8` — наклон + нормированная длительность (Σd=1);",
        "- M1 C2 (24): `b`, `d`, `m_1..m_8` — маска реальных сегментов;",
        "- M1 D (42): `b,d,hs_1..8,he_1..8,m_1..8,H_window_start,H_window_end` — + heap на границах сегментов и окна;",
        f"- Analytic G1 ({len(an_groups['g1_'])}): " + ", ".join(an_groups["g1_"]),
        f"- Analytic G2 ({len(an_groups['g2_'])}): " + ", ".join(an_groups["g2_"]),
        f"- Analytic G3 ({len(an_groups['g3_'])}): " + ", ".join(an_groups["g3_"]),
        f"- Analytic Q ({len(an_groups['q_'])}): " + ", ".join(an_groups["q_"]),
        f"- Analytic F_i ({len(an_groups['f_'])}): " + ", ".join(an_groups["f_"]),
        "",
        "Service fields (`sample_id, scenario_id, run_id, family, label, group_key, provenance_source, analysis_source, family_id, mechanism_id, ...`) НЕ передаются классификатору; полный список — `DATA/DATA_FORMAT_CORRECTED_444.md`.",
        "Synthetic analytic features v2: G2/G3 посчитаны на синтетических ObjectCount/OldObjectSample; см. PROOF.md §3.",
    ]
    (doc / "feature_dictionary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    # scenario catalog
    cat_cols = ["sample_id", "scenario_id", "run_id", "label", "label_name", "provenance_source", "analysis_source",
                "family_id", "mechanism_id", "mechanism_tokens", "scenario_class", "n_points", "window_duration_s",
                "data_quality", "merge_count", "description", "memory_domain", "expected_growth_pattern", "leak_types"]
    catalog = svc[[c for c in cat_cols if c in svc.columns]].copy()
    catalog.to_csv(doc / "scenario_catalog.csv", index=False)
    lines = ["# Scenario catalog (444)", "",
             f"Всего: {len(catalog)}; benign={(catalog.label==0).sum()}, leak={(catalog.label==1).sum()}.", "",
             "## По provenance_source / analysis_source", "",
             df_md(svc.groupby(["provenance_source", "analysis_source"])["label"].agg(n="size", leak="sum").reset_index()),
             "", "## По family_id", "",
             df_md(svc.groupby("family_id").agg(n=("label", "size"), leak=("label", "sum"),
                                                 sources=("provenance_source", lambda x: ";".join(sorted(set(x))))).reset_index()),
             "", "## По mechanism_id", "",
             df_md(svc.groupby("mechanism_id").agg(n=("label", "size"), leak=("label", "sum"),
                                                   families=("family_id", lambda x: ";".join(sorted(set(x))))).reset_index()),
             "", "Полная таблица по 444 строкам: `scenario_catalog.csv`."]
    (doc / "scenario_catalog.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    protocol = """# Experiment protocol (corrected 444)

## Data
444 rows = real_160 (130 benign/30 leak) + leak_tests_84 (84 leak) + synthetic_200 (100/100).
`analysis_source` (both classes): real_v10=184 (100 benign_v10a+84 LEAK_TESTS), real_challenge=60 (30/30), synthetic=200 (100/100).
Grouping: family_id (44), mechanism_id (113 components of co-occurring mechanisms).

## Evaluation protocols
1. **family**: StratifiedGroupKFold(5, shuffle=True, random_state=42), groups=group_key_family; all rows OOF.
2. **mechanism**: StratifiedGroupKFold(5, shuffle=True, random_state=42), groups=group_key_mechanism; no mechanism component crosses train/test.
3. **LOSO**: leave-one-analysis_source-out (3 folds: real_v10, real_challenge, synthetic); each source has both classes.

## Models
Experiments E1 C2; E2 C2+G1; E3 C2+G2; E4 C2+G1+G2; E5 C2+G1+G2+G3+Q; E6 D+G1+G2+G3; E5_F +F_i; E6_F +F_i.
CatBoost: iterations<=300, depth=2, lr=0.05, l2_leaf_reg=6.0, Bayesian bootstrap, Logloss/AUC, seed=42+fold, thread_count=1.
Random Forest: n_estimators=400, max_depth=4, min_samples_leaf=2, class_weight=balanced_subsample, random_state=42+fold, n_jobs=1.
Inner group-disjoint CV (StratifiedGroupKFold(5)) inside outer-train for CatBoost early stopping, inner_threshold (max Balanced Accuracy) and Platt calibration; outer test never used.
Protocols reported: raw_05, inner_threshold, calibrated_05. Metrics: TPR, FPR, Precision, Recall, F1, BalancedAccuracy, PR-AUC, ROC-AUC, Brier; 95% group-cluster bootstrap CI (1000 resamples).

## Results and reproducibility
- `RESULTS/metrics.csv`, `RESULTS/metrics_ci.csv`, `RESULTS/oof_predictions.csv`, `RESULTS/outer_folds.csv`;
- scripts: `TRAINING/experiments/corrected_444_eval.py`, `corrected_444_final_models.py`, `corrected_444_source_diagnostics.py`;
- honest notes: source classifier still identifies provenance (accuracy 0.989 E6_F v2), LOSO quality drops; see `PROOF.md`.
"""
    (doc / "experiment_protocol.md").write_text(protocol, encoding="utf-8")

    # update EXPORT_INFO
    info_path = DS / "EXPORT_INFO.json"
    info = json.loads(info_path.read_text(encoding="utf-8"))
    info.update({
        "raw_timeseries_added": True,
        "training_package_added": True,
        "results_package_added": True,
        "documentation_added": True,
        "reviewer_sections": ["raw_timeseries", "TRAINING", "RESULTS", "DOCUMENTATION", "EVALUATION", "MODELS", "DATA", "IMAGES"],
    })
    info_path.write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
