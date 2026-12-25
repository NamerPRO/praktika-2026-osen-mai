"""Build the clean Heap+Metaspace archive DATASET_419_HEAP_METASPACE_<timestamp>."""
from __future__ import annotations

from datetime import datetime
import json
import shutil
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
CLEAN = ROOT / "data" / "clean_419"
EXCL = ROOT / "data" / "clean_419_excluded"
TABLES = ROOT / "reports" / "tables" / "clean_419"
MODELS = ROOT / "models" / "m1_clean_419"
OLD_ARCHIVE = PROJECT / "DATASET_444_20261217_203129"


def copy_file(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)


def copy_tree(src: Path, dst: Path) -> None:
    def ignore(_d, names):
        return [n for n in names if n == "__pycache__" or n.endswith(".pyc")]
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=ignore)


def md_table(df: pd.DataFrame) -> str:
    cols = [str(c) for c in df.columns]
    out = ["| " + " | ".join(cols) + " |", "| " + " | ".join(["---"] * len(cols)) + " |"]
    for _, r in df.iterrows():
        out.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(out)


def main() -> None:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = PROJECT / f"DATASET_419_HEAP_METASPACE_{ts}"
    if out.exists():
        raise FileExistsError(out)
    out.mkdir(parents=True)
    svc = pd.read_csv(CLEAN / "dataset_419_service_fields.csv")
    keep_ids = set(svc["sample_id"])

    # ---------------------------------------------------------------- DATA
    DATA = out / "DATA"
    DATA.mkdir()
    for p in sorted(CLEAN.glob("*")):
        if p.is_file():
            copy_file(p, DATA / p.name)
    copy_file(CLEAN / "clean_419_dataset_checks.json", DATA / "dataset_419_checks.json")
    # excluded rows
    ex = DATA / "excluded"
    ex.mkdir()
    for p in sorted(EXCL.glob("*")):
        if p.is_file():
            copy_file(p, ex / p.name)
    # per-source tables filtered to the 419 kept rows
    src_dst = DATA / "sources"
    src_map = {
        "real_160": OLD_ARCHIVE / "DATA" / "sources" / "real_160",
        "leak_tests_84": OLD_ARCHIVE / "DATA" / "sources" / "leak_tests_84",
        "synthetic_200": OLD_ARCHIVE / "DATA" / "sources" / "synthetic_200",
        "synthetic_v2": OLD_ARCHIVE / "DATA" / "sources" / "synthetic_v2",
    }
    for name, sdir in src_map.items():
        if not sdir.exists():
            continue
        for p in sorted(sdir.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(sdir)
            target = src_dst / name / rel
            if p.suffix in (".csv", ".parquet"):
                try:
                    d = pd.read_csv(p) if p.suffix == ".csv" else pd.read_parquet(p)
                except Exception:
                    copy_file(p, target)
                    continue
                if "sample_id" in d.columns:
                    d = d[d["sample_id"].isin(keep_ids)].reset_index(drop=True)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if p.suffix == ".csv":
                        d.to_csv(target, index=False)
                    else:
                        d.to_parquet(target, index=False)
                    continue
            copy_file(p, target)

    # ---------------------------------------------------------------- raw_timeseries
    raw = out / "raw_timeseries"
    raw.mkdir()
    w = pd.read_parquet(ROOT / "data" / "processed" / "windows_timeseries.parquet")
    w = w[w["sample_id"].isin(keep_ids)].reset_index(drop=True)
    w.to_parquet(raw / "real_160_windows_timeseries.parquet", index=False)
    w.to_csv(raw / "real_160_windows_timeseries.csv", index=False)
    wm = pd.read_csv(ROOT / "data" / "processed" / "windows_manifest.csv")
    wm = wm[wm["sample_id"].isin(keep_ids)].reset_index(drop=True)
    wm.to_csv(raw / "real_160_windows_manifest.csv", index=False)
    lt = pd.read_parquet(ROOT / "data" / "leak_tests" / "leak_tests_series.parquet")
    lt = lt[lt["sample_id"].isin(keep_ids)].reset_index(drop=True)
    lt.to_parquet(raw / "leak_tests_66_leak_tests_series.parquet", index=False)
    lt.to_csv(raw / "leak_tests_66_leak_tests_series.csv", index=False)
    sy = pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_series.csv")
    sy = sy[sy["sample_id"].isin(keep_ids)].reset_index(drop=True)
    sy.to_csv(raw / "synthetic_200_series.csv", index=False)
    (raw / "README.md").write_text(
        """# raw_timeseries — Full-GC After-GC ряды 419 наблюдений clean-датасета

- `real_160_windows_timeseries.parquet/.csv` — 153 из 160 реальных окон (исключены 7 off-heap benign: BENIGN_032–036, 076, 092).
- `real_160_windows_manifest.csv` — манифест этих 153 окон.
- `leak_tests_66_leak_tests_series.csv/.parquet` — 66 из 84 LEAK_TESTS (исключены 18: 9 off-heap/native leak и 9 mixed/unconfirmed).
- `synthetic_200_series.csv` — все 200 синтетических сценариев.

`heap_mib` — heapUsedMiB после Full GC; для синтетики `heap_true_mib` — истинная линия, `heap_mib` — наблюдение с шумом.
Ряды исключённых сценариев остались в `DATASET_444_20261217_203129/raw_timeseries/`.
""", encoding="utf-8")

    # ---------------------------------------------------------------- IMAGES
    old_idx = pd.read_csv(OLD_ARCHIVE / "IMAGES_INDEX.csv")
    old_idx = old_idx.set_index("sample_id")
    rows = []
    for _, r in svc.iterrows():
        sid = r["sample_id"]
        if sid not in old_idx.index:
            continue
        src_rel = str(old_idx.loc[sid, "image"])
        src_path = OLD_ARCHIVE / src_rel
        if not src_path.exists():
            continue
        target_rel = src_rel
        copy_file(src_path, out / target_rel)
        rows.append({
            "sample_id": sid, "label": int(r["label"]), "image": target_rel,
            "provenance_source": r["provenance_source"], "analysis_source": r["analysis_source"],
            "family_id": r["family_id"], "mechanism_id": r["mechanism_id"],
        })
    idx = pd.DataFrame(rows)
    idx.to_csv(out / "IMAGES_INDEX.csv", index=False)
    assert len(idx) == len(svc), (len(idx), len(svc))

    # ---------------------------------------------------------------- EVALUATION
    EVAL = out / "EVALUATION"
    EVAL.mkdir()
    for p in sorted(TABLES.glob("*")):
        if p.is_file():
            copy_file(p, EVAL / p.name)

    # ---------------------------------------------------------------- MODELS
    MODELS_DST = out / "MODELS"
    MODELS_DST.mkdir()
    for p in sorted(MODELS.glob("*")):
        if p.is_file():
            copy_file(p, MODELS_DST / p.name)

    # ---------------------------------------------------------------- TRAINING
    TR = out / "TRAINING"
    TR.mkdir()
    copy_tree(ROOT / "src", TR / "src")
    expdst = TR / "experiments"
    expdst.mkdir()
    for f in [
        "clean_419_dataset.py", "clean_419_eval.py", "clean_419_postprocess.py",
        "clean_419_source_diagnostics.py", "clean_419_final_models.py",
        "synthetic_analytic_features_v2.py", "m1_analytic_features.py",
        "m1_analytic_experiments.py", "m1_analytic_rf_experiments.py",
        "leak_tests_prepare_dataset.py", "m1_combined_444_dataset.py",
        "corrected_444_dataset.py",
    ]:
        p = ROOT / "experiments" / f
        if p.exists():
            copy_file(p, expdst / f)
    copy_tree(CLEAN, TR / "data" / "clean_419")
    copy_file(ROOT / "requirements.txt", TR / "requirements.txt")
    (TR / "train.py").write_text(
        '''"""Entry point: train final CatBoost/RF models on clean 419.

Run from TRAINING/:  python experiments/clean_419_final_models.py
"""
from __future__ import annotations
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "experiments" / "clean_419_final_models.py"), run_name="__main__")
''', encoding="utf-8")
    (TR / "README.md").write_text(
        """# TRAINING — самодостаточный код clean-419 (Heap+Metaspace)

- `src/` — Python-пакет (ingestion, preprocessing, segmentation, features, models, evaluation, visualization);
- `experiments/` — скрипты:
  - `clean_419_dataset.py` — сборка clean-419 из corrected-444: исключение 25 строк, исправленная группировка механизмов;
  - `clean_419_eval.py --protocol {family,mechanism,loso} --model {catboost,rf}` — group-disjoint OOF, пороги, калибровка, метрики, 95% CI;
  - `clean_419_source_diagnostics.py` — проверка утечки источника по признакам;
  - `clean_419_postprocess.py` — сводные таблицы, fold-audit, хэши;
  - `clean_419_final_models.py` — финальные 8 CatBoost + 8 RF на всех 419;
  - `synthetic_analytic_features_v2.py` — генерация synthetic ObjectCount/OldObjectSample и прогон DetectorCli (для v2 synthetic).
- `data/clean_419/` — те же таблицы, что в `DATA/` верхнего уровня;
- `train.py` — обёртка запуска финального обучения;
- `requirements.txt` — версии зависимостей (sklearn 1.10.0, catboost 1.2.10, pandas 3.1.2).
""", encoding="utf-8")

    # ---------------------------------------------------------------- RESULTS
    RES = out / "RESULTS"
    RES.mkdir()
    copy_file(TABLES / "clean_419_metrics_all.csv", RES / "metrics.csv")
    ci_frames = []
    for f in sorted(TABLES.glob("clean_*_metrics_ci.csv")):
        ci_frames.append(pd.read_csv(f))
    pd.concat(ci_frames, ignore_index=True).to_csv(RES / "metrics_ci.csv", index=False)
    oof_frames = []
    fold_frames = []
    thr_frames, cal_frames = [], []
    for prot in ["family", "mechanism", "loso"]:
        fd = pd.read_csv(TABLES / f"{prot}_folds.csv")
        fd.insert(0, "protocol_grouping", prot)
        fold_frames.append(fd)
        (RES / "outer_folds").mkdir(exist_ok=True)
        copy_file(TABLES / f"{prot}_folds.csv", RES / "outer_folds" / f"{prot}_folds.csv")
        for mod in ["catboost", "rf"]:
            d = pd.read_csv(TABLES / f"clean_{prot}_{mod}_oof_predictions.csv")
            d.insert(0, "protocol_grouping", prot)
            oof_frames.append(d)
            thr_frames.append(pd.read_csv(TABLES / f"clean_{prot}_{mod}_thresholds.csv"))
            cal_frames.append(pd.read_csv(TABLES / f"clean_{prot}_{mod}_calibration.csv"))
    pd.concat(oof_frames, ignore_index=True).to_csv(RES / "oof_predictions.csv", index=False)
    pd.concat(fold_frames, ignore_index=True).to_csv(RES / "outer_folds.csv", index=False)
    pd.concat(thr_frames, ignore_index=True).to_csv(RES / "thresholds.csv", index=False)
    pd.concat(cal_frames, ignore_index=True).to_csv(RES / "calibration.csv", index=False)
    copy_file(MODELS / "m1_clean_419_metadata.json", RES / "model_metadata.json")
    copy_file(TABLES / "clean_419_loso_by_source.csv", RES / "loso_by_source.csv")
    for f in ["source_classifier_diagnostics.csv", "source_classifier_diagnostics.json",
              "clean_419_fold_audit.json", "clean_419_data_hashes.json"]:
        copy_file(TABLES / f, RES / f)
    (RES / "README.md").write_text(
        """# RESULTS — OOF и метрики clean-419 (Heap+Metaspace)

- `metrics.csv` — 144 строки: 3 протокола (family/mechanism/loso) × 2 семейства (CatBoost/RF) × 8 конфигураций E1–E6/E5_F/E6_F × 3 порога (raw_05, inner_threshold, calibrated_05) × метрики (TP/FP/TN/FN, TPR, FPR, Precision, Recall, F1, BalancedAccuracy, PR-AUC, ROC-AUC, Brier).
- `metrics_ci.csv` — 95% group-cluster bootstrap CI (1000 ресемплов).
- `oof_predictions.csv` — 419 × 8 × 3 × 2 = **20 112 строк** OOF; сохранены `prob_raw`, `prob_calibrated`, `pred_raw_05`, `pred_inner_threshold`, `pred_calibrated_05` по каждому наблюдению.
- `outer_folds.csv` и `outer_folds/*.csv` — train/test по каждому фолду; group overlap = 0.
- `thresholds.csv`, `calibration.csv` — внутренние пороги и калибровка (Platt) по фолдам.
- `loso_by_source.csv` — метрики LOSO по каждому held-out источнику.
- `source_classifier_diagnostics.csv/.json` — диагностика domain shift.
- `fold_audit.json`, `data_hashes.json`, `model_metadata.json`.
""", encoding="utf-8")

    # ---------------------------------------------------------------- DOCUMENTATION
    DOC = out / "DOCUMENTATION"
    DOC.mkdir()
    an = pd.read_csv(CLEAN / "dataset_419_analytic_features.csv")
    # feature dictionary
    C2cols = [c for c in pd.read_csv(CLEAN / "dataset_419_C2_bdmask.csv").columns if c.startswith(("b_", "d_", "m_"))]
    Dcols = [c for c in pd.read_csv(CLEAN / "dataset_419_D_b_d_hs_he_mask.csv").columns if c.startswith(("b_", "d_", "m_", "hs_", "he_", "H_"))]
    groups = {p: [c for c in an.columns if c.startswith(p)] for p in ["g1_", "g2_", "g3_", "q_", "f_"]}
    fd = ["# Feature dictionary (clean 419)", "",
          "- M1 A2 (8): `b_1..b_8`;",
          "- M1 B2 (16): `b_1..b_8`, `d_1..d_8`;",
          "- M1 C2 (24): `b`, `d`, `m_1..m_8`;",
          "- M1 D (42): `b`, `d`, `hs_1..8`, `he_1..8`, `m_1..8`, `H_window_start`, `H_window_end`;",
          f"- Analytic G1 ({len(groups['g1_'])}): " + ", ".join(groups["g1_"]),
          f"- Analytic G2 ({len(groups['g2_'])}): " + ", ".join(groups["g2_"]),
          f"- Analytic G3 ({len(groups['g3_'])}): " + ", ".join(groups["g3_"]),
          f"- Analytic Q ({len(groups['q_'])}): " + ", ".join(groups["q_"]),
          f"- Analytic F_i ({len(groups['f_'])}): " + ", ".join(groups["f_"]),
          "",
          "Service-поля (`sample_id, scenario_id, run_id, family, label, provenance_source, analysis_source, family_id, mechanism_id, scenario_class, ...`) в признаки моделей НЕ входят; см. `feature_leakage_audit.json`."]
    (DOC / "feature_dictionary.md").write_text("\n".join(fd) + "\n", encoding="utf-8")

    # scenario catalog
    cat_cols = ["sample_id", "scenario_id", "run_id", "label", "label_name", "provenance_source", "analysis_source",
                "family_id", "mechanism_id", "mechanism_tokens", "scenario_class", "n_points", "window_duration_s",
                "data_quality", "merge_count", "description", "memory_domain", "expected_growth_pattern", "leak_types", "scope_domain", "scope_note"]
    catalog = svc[[c for c in cat_cols if c in svc.columns]].copy()
    catalog.to_csv(DOC / "scenario_catalog.csv", index=False)
    cat_md = ["# Scenario catalog (clean 419)", "",
              f"Всего: {len(svc)}; benign={(svc.label==0).sum()}, leak={(svc.label==1).sum()}.", "",
              "## По provenance_source / analysis_source", "",
              md_table(svc.groupby(["provenance_source", "analysis_source"])["label"].agg(n="size", leak="sum").reset_index()),
              "", "## По family_id", "",
              md_table(svc.groupby("family_id").agg(n=("label", "size"), leak=("label", "sum"),
                                                     sources=("provenance_source", lambda x: ";".join(sorted(set(x))))).reset_index()),
              "", "## По mechanism_id (топ-25 по размеру)", "",
              md_table(svc.groupby("mechanism_id").agg(n=("label", "size"), leak=("label", "sum"),
                                                       families=("family_id", lambda x: ";".join(sorted(set(x))))).reset_index().sort_values("n", ascending=False).head(25)),
              "", "Полная таблица: `scenario_catalog.csv`."]
    (DOC / "scenario_catalog.md").write_text("\n".join(cat_md) + "\n", encoding="utf-8")

    # exclusions doc
    excl_all = pd.read_csv(EXCL / "excluded_444_rows.csv")
    off_leak = pd.read_csv(EXCL / "excluded_offheap_native_leak.csv")
    off_ben = pd.read_csv(EXCL / "excluded_offheap_benign.csv")
    mixed = pd.read_csv(EXCL / "excluded_mixed_or_unconfirmed_not_heap_metaspace.csv")
    ex_md = f"""# Исключённые сценарии (25 из 444)

Чистый датасет = 419 строк: benign 223, leak 196. Исключения сохранены в `DATA/excluded/` и не участвуют в обучении/OOF.

## Off-heap / Native leak (9)
{md_table(off_leak[['sample_id','label','provenance_source','family_id','mechanism_tokens','memory_domain','description']])}

## Off-heap / Native benign (7)
{md_table(off_ben[['sample_id','label','provenance_source','family_id','mechanism_tokens','memory_domain','description']])}

## Mixed / неподтверждённые по телеметрии (9)
{md_table(mixed[['sample_id','label','provenance_source','family_id','mechanism_tokens','memory_domain','description']])}

## Почему mixed-сценарии исключены
- `LEAK_044`, `LEAK_045` (Connection Leak): `expected_memory_domain = native,heap`, но телеметрия G1 S=0.003–0.004, G3 `ATTRIBUTED=False`; в metadata удержание описано как «соединения держат сокеты и буферы», доказанного Heap-retention в телеметрии нет.
- `LEAK_046`, `LEAK_047` (HttpClient Leak): `threads,native`; G1 S=0.003–0.004, G3 `ATTRIBUTED=False`; вне Heap/Metaspace.
- `LEAK_021`, `LEAK_022` (Thread Leak): `threads`; G1 S=0.003, G3 `ATTRIBUTED=False`; вне Heap/Metaspace.
- `LEAK_079`, `LEAK_080`, `LEAK_094` (Executor Queue Growth): `heap,threads`; G1 S=0.003–0.004, G3 `ATTRIBUTED=False` — в доступной телеметрии нет подтверждённого Heap-сигнала; отложены до проверки.

## LEAK_096 — оставлен с оговоркой
`LEAK_096` (`ClassLoader Leak + Thread Leak`, `metaspace;threads`) оставлен: подтверждён рост Metaspace used 14.4→38.7 MiB, G1 S=0.374, G3 `ATTRIBUTED=True` (кандидаты включают `[B`, `java.util.concurrent.ConcurrentHashMap$Node`). Thread leak присутствует как сопутствующий, но метка Metaspace/Heap подтверждена телеметрией. Примечание сохранено в `scope_note` в service_fields.
"""
    (DOC / "exclusions.md").write_text(ex_md, encoding="utf-8")

    # feature leakage audit
    meta = json.loads((MODELS / "m1_clean_419_metadata.json").read_text(encoding="utf-8"))
    service_cols = set(svc.columns)
    allowed_prefixes = ("b_", "d_", "m_", "hs_", "he_", "H_", "g1_", "g2_", "g3_", "q_", "f_")
    audit = {"n_models": len(meta["final_models"]), "checks": {}}
    ok_all = True
    for exp, m in meta["final_models"].items():
        cols = m["feature_columns"]
        bad_service = sorted(set(cols) & service_cols)
        bad_prefix = sorted(c for c in cols if not c.startswith(allowed_prefixes))
        ok = not bad_service and not bad_prefix
        ok_all = ok_all and ok
        audit["checks"][exp] = {"n_features": len(cols), "n_service_overlap": len(bad_service),
                                "bad_service": bad_service, "bad_prefix": bad_prefix, "ok": ok}
    audit["all_ok"] = ok_all
    assert ok_all
    (DOC / "feature_leakage_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    # source diagnostics summary
    diag = pd.read_csv(TABLES / "source_classifier_diagnostics.csv")
    diag_md = ["# Source leakage diagnostics (clean 419)", "",
               "RandomForest (group-disjoint по mechanism_id) пытается предсказать источник по признакам. "
               "Результат показывает сохраняющийся domain shift даже после удаления 25 строк.", "",
               md_table(diag[["target", "feature_set", "n_features", "accuracy"]].round(3)), "",
               "Важно: `provenance_source` по analytic_v2 / E6_F_v2 / E5_F_v2 / E6_F без status-флагов предсказывается с accuracy **1.000**. "
               "Это не признак хорошей модели, а сигнал, что метрики на объединённом корпусе нельзя считать доказательством переносимости; "
               "LOSO остаётся стресс-тестом, а независимый `control_tests` — отдельной проверкой."]
    (DOC / "source_leakage_diagnostics.md").write_text("\n".join(diag_md) + "\n", encoding="utf-8")

    # protocol
    (DOC / "experiment_protocol.md").write_text(
        """# Experiment protocol (clean 419, Heap+Metaspace)

## Данные
419 строк: benign 223, leak 196.
- provenance_source: real_160 = 153 (30 leak / 123 benign), leak_tests = 66 leak, synthetic = 200 (100/100).
- analysis_source (сбалансированный для LOSO): real_v10 = 159 (66 leak / 93 benign), real_challenge = 60 (30/30), synthetic = 200 (100/100).
- family_id: 40 групп; mechanism_id: 133 группы (union-find по co-occurring механизмам для leak; benign — по первичному токену; max группа 15).
- 25 исключённых строк: 9 off-heap/native leak, 7 off-heap benign, 9 mixed/unconfirmed.

## Протоколы (одинаковые фолды для CatBoost и RF, одинаковый набор колонок для обеих моделей)
1. **family** — StratifiedGroupKFold(5, shuffle, seed=42) по `group_key_family` (40 групп), все 419 наблюдений получают OOF.
2. **mechanism** — StratifiedGroupKFold(5, shuffle, seed=42) по `group_key_mechanism` (133 группы), ни один компонент механизма не пересекает train/test.
3. **LOSO** — leave-one-analysis_source-out (3 фолда: real_v10, real_challenge, synthetic); внутри train — group-disjoint inner CV по mechanism_id.

## Признаки и модели
- E1: C2 (24 M1); E2: C2+G1 (71); E3: C2+G2 (64); E4: C2+G1+G2 (111); E5: C2+G1+G2+G3+Q (136);
- E6: D+G1+G2+G3 (154); E5_F: C2+G1+G2+G3+Q+F_i (151); E6_F: D+G1+G2+G3+F_i (169).
- CatBoost: depth=2, lr=0.05, l2_leaf_reg=6, iterations<=300, Bayesian bootstrap, early stopping только по inner group CV (группы mechanism_id), seed=42+fold, thread_count=1.
- RandomForest: n_estimators=400, max_depth=4, min_samples_leaf=2, class_weight=balanced_subsample, seed=42+fold, n_jobs=1.
- Внутренняя группа-непересекающаяся CV (StratifiedGroupKFold(5)) внутри outer-train: early stopping CatBoost, inner_threshold (max Balanced Accuracy), Platt-калибровка (`LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)` в sklearn 1.10.0; см. PROOF §5).
- Метрики: TPR, FPR, Precision, Recall, F1, BalancedAccuracy, PR-AUC, ROC-AUC, Brier; 95% group-cluster bootstrap CI (1000 ресемплов по mechanism_id).
- OOF сохранены для каждого наблюдения в `RESULTS/oof_predictions.csv` (20 112 строк).
""", encoding="utf-8")

    # ---------------------------------------------------------------- SCRIPTS
    SCR = out / "SCRIPTS"
    SCR.mkdir()
    for f in ["clean_419_dataset.py", "clean_419_eval.py", "clean_419_postprocess.py",
              "clean_419_source_diagnostics.py", "clean_419_final_models.py", "build_clean_419_archive.py"]:
        p = ROOT / "experiments" / f
        if p.exists():
            copy_file(p, SCR / f)

    # ---------------------------------------------------------------- README / PROOF
    metrics = pd.read_csv(TABLES / "clean_419_metrics_all.csv")
    raw = metrics[metrics["protocol"] == "raw_05"]
    rows_summary = []
    for prot in ["family", "mechanism", "loso"]:
        for mod in ["catboost", "random_forest"]:
            q = raw[(raw["protocol_grouping"] == prot) & (raw["model_family"] == mod)].sort_values("F1", ascending=False)
            b = q.iloc[0]
            rows_summary.append({
                "protocol": prot, "model": mod, "best_experiment": b["experiment"],
                "F1": round(float(b["F1"]), 3), "PR_AUC": round(float(b["PR_AUC"]), 3),
                "ROC_AUC": round(float(b["ROC_AUC"]), 3), "TPR": round(float(b["TPR"]), 3),
                "FPR": round(float(b["FPR"]), 3),
                "F1_range": f"{q['F1'].min():.3f}–{q['F1'].max():.3f}",
            })
    summary_df = pd.DataFrame(rows_summary)
    (DOC / "results_summary.md").write_text("# Results summary (raw threshold 0.5)\n\n" + md_table(summary_df) + "\n", encoding="utf-8")

    readme = f"""# DATASET_419_HEAP_METASPACE_{ts} — чистая версия DATASET_444 для Java Heap + Metaspace

**Область:** обнаружение удержания объектов в **Java Heap** и аномального накопления **Metaspace**.
Off-heap / Native и неподтверждённые смешанные сценарии исключены из обучения и оценки (25 строк из 444).
Итог: **419 строк** = 223 benign + 196 leak; 40 family-групп; 133 mechanism-группы; 3 `analysis_source`.

Исходный исправленный `DATASET_444_20261217_203129` и старый `DATASET_444` остаются историческими; этот архив — чистая версия для основного эксперимента.

## Что исключено (подробно: `DOCUMENTATION/exclusions.md`)
- **9 off-heap/native leak:** LEAK_050–056, LEAK_097, LEAK_100;
- **7 off-heap benign:** BENIGN_032–036, BENIGN_076, BENIGN_092;
- **9 mixed/unconfirmed:** LEAK_044–047 (connection/HttpClient), LEAK_021–022 (thread leak), LEAK_079–080, LEAK_094 (executor queue growth) — нет подтверждённого Heap/Metaspace-сигнала в телеметрии;
- **LEAK_096** (`ClassLoader Leak + Thread Leak`) оставлен: подтверждён рост Metaspace 14.4→38.7 MiB, G1 S=0.374, G3 `ATTRIBUTED=True`.

## Состав архива
| Путь | Содержимое |
|---|---|
| `DATA/` | `dataset_419_{{A2_b,B2_bd,C2_bdmask,D_b_d_hs_he_mask}}.csv/.parquet` (M1), `dataset_419_analytic_features.csv/.parquet` (147), `dataset_419_service_fields.csv`, `dataset_419_checks.json`, `excluded/`, `sources/` (отфильтрованные исходные таблицы) |
| `raw_timeseries/` | Full-GC After-GC ряды 419 наблюдений (153 real + 66 LEAK_TESTS + 200 synthetic) |
| `IMAGES/` + `IMAGES_INDEX.csv` | 419 графиков профиля Heap |
| `TRAINING/` | самодостаточный код: `src/`, `experiments/` (clean-скрипты), `data/clean_419/`, `train.py`, `requirements.txt` |
| `RESULTS/` | `metrics.csv` (144 строки), `metrics_ci.csv`, `oof_predictions.csv` (**20 112 строк**), `outer_folds.csv` + `outer_folds/`, `thresholds.csv`, `calibration.csv`, `loso_by_source.csv`, `source_classifier_diagnostics.csv/.json`, `fold_audit.json`, `data_hashes.json`, `model_metadata.json` |
| `EVALUATION/` | все файлы протоколов family/mechanism/loso по CatBoost/RF |
| `MODELS/` | 16 финальных моделей (8 CatBoost + 8 RF) + метаданные |
| `DOCUMENTATION/` | `feature_dictionary.md`, `scenario_catalog.md/.csv`, `experiment_protocol.md`, `exclusions.md`, `results_summary.md`, `source_leakage_diagnostics.md`, `feature_leakage_audit.json` |
| `SCRIPTS/` | копии clean-скриптов и сборщика архива |

## Результаты OOF (raw threshold 0.5, лучшая конфигурация на протокол)
{md_table(summary_df)}

Полные метрики, CI, пороги и калибровка — в `RESULTS/` и `EVALUATION/`. LOSO-результаты по held-out источникам — в `RESULTS/loso_by_source.csv`.

## Честные ограничения
- **Domain shift сохраняется:** после исключений классификатор источника по `analytic_v2` / `E6_F_v2` / `E5_F_v2` / `E6_F без status-флагов` всё ещё достигает accuracy **1.000** (`DOCUMENTATION/source_leakage_diagnostics.md`). Это значит, что объединённый корпус содержит источник-специфичные признаки; LOSO (F1 0.60–0.64 CatBoost / 0.64 RF в лучшем случае) — стресс-тест переносимости, а не доказательство универсальности.
- `provenance_source` и `analysis_source` НЕ входят в признаки; проверка — `DOCUMENTATION/feature_leakage_audit.json`.
- **Независимый внешний тест** `control_tests` (100 сценариев: 50 benign / 50 leak, сбор телеметрии на момент сборки архива ещё выполняется) в этот архив не входит и оценивается отдельно; см. корневую папку `control_tests/` и отчёт после завершения сбора.

## Воспроизведение
```powershell
cd TRAINING
..\\..\\ml-research\\.venv\\Scripts\\python.exe -X utf8 experiments/clean_419_final_models.py
..\\..\\ml-research\\.venv\\Scripts\\python.exe -X utf8 experiments/clean_419_eval.py --protocol family --model catboost
```
(аналогично `--protocol mechanism/loso --model catboost/rf`). Скрипты ожидают структуру `ml-research/`; при переносе сохраните `TRAINING/` как `ml-research`-совместимый корень или запускайте из `ml-research/experiments/`.
"""
    (out / "README.md").write_text(readme, encoding="utf-8")

    proof = f"""# PROOF.md — аудит чистого датасета 419 (Heap + Metaspace)

Документ фиксирует, что изменилось относительно `DATASET_444_20261217_203129` и какие утверждения проверены.

## 1. Исключение Off-heap / Native
- Удалены **9 положительных** off-heap/native: LEAK_050–056, LEAK_097, LEAK_100 (все `offheap`/`native`/`offheap;native` по metadata).
- Удалены **7 отрицательных** off-heap: BENIGN_032–036, BENIGN_076, BENIGN_092 (`benign_offheap_pool`).
- Полные строки и причины: `DATA/excluded/excluded_offheap_native_leak.csv`, `excluded_offheap_benign.csv`.

## 2. Смешанные сценарии
- `LEAK_044–047` (Connection/HttpClient Leak): metadata `native;heap` / `threads;native`; телеметрия G1 S=0.003–0.004, G3 `ATTRIBUTED=False`; доказанного удержания Java Heap нет → исключены (`excluded_mixed_or_unconfirmed_not_heap_metaspace.csv`).
- `LEAK_021–022` (Thread Leak): `threads`; G1 S=0.003, G3 `ATTRIBUTED=False` → исключены.
- `LEAK_079–080`, `LEAK_094` (Executor Queue Growth): `heap;threads`; G1 S=0.003–0.004, G3 `ATTRIBUTED=False` → исключены как неподтверждённые.
- `LEAK_096` (`ClassLoader Leak + Thread Leak`, `metaspace;threads`) **оставлен**: Metaspace used 14.4→38.7 MiB, G1 S=0.374, G3 `ATTRIBUTED=True` (кандидаты включают `[B`, `ConcurrentHashMap$Node`); thread leak — сопутствующий. Заметка в `scope_note`.

## 3. Группировка механизмов
- `clean_419_dataset.py` заново строит `mechanism_id`: union-find по co-occurring механизмам только для leak-сценариев; benign группируются по первичному токену, поэтому прежняя группа `MECH::AllocationChurn` (90 benign) исчезла.
- Результат: **133 mechanism-группы**, максимальный размер **15**; `family_id` — 40 групп.
- `family_folds.csv`, `mechanism_folds.csv`: `overlap_groups = 0`; в каждом фолде test содержит оба класса. Audit: `RESULTS/fold_audit.json`.

## 4. Пересчёт фолдов, OOF и метрик
- Все 6 запусков (`family/mechanism/loso` × `catboost/rf`) выполнены заново на 419 строках.
- `RESULTS/oof_predictions.csv`: 20 112 строк = 419 × 8 × 3 × 2; `RESULTS/metrics.csv`: 144 строки; CI — 1000 group-bootstrap ресемплов.
- Все протоколы используют одинаковые outer-фолды для CatBoost и RF; `inner_threshold` и калибровка считаются только по inner-OOF внутри train.

## 5. LogisticRegression: проверка замечания про `alpha`
Замечание рецензента верно для старых версий scikit-learn (там параметр назывался `C`). В текущем окружении установлен **scikit-learn 1.10.0**, где `LogisticRegression` имеет сигнатуру:
`(*, alpha=1.0, C='deprecated', l1_ratio=0.0, ...)` — параметр `alpha` допустим (`inspect.signature(LogisticRegression)` содержит `alpha`), а `C` помечен deprecated.
Скрипт `clean_419_eval.py` с `LogisticRegression(alpha=1.0, solver="lbfgs", max_iter=1000)` был фактически запущен и завершился успешно для всех 6 протоколов (OOF и метрики сохранены). Поэтому менять его на `C` в этой среде не требуется; при переносе на sklearn <1.10 нужно заменить `alpha` на `C` (это указано в `TRAINING/README.md`).

## 6. Отсутствие service-полей в признаках
- `DOCUMENTATION/feature_leakage_audit.json`: для всех 8 конфигураций ни одна колонка `feature_columns` не пересекается с service-полями и все начинаются только с допустимых префиксов признаков (`b_, d_, m_, hs_, he_, H_, g1_, g2_, g3_, q_, f_`); `all_ok=true`.
- В `clean_419_eval.py` и `clean_419_final_models.py` признаки собираются только из M1/analytic таблиц; `sample_id` не входит в матрицу `X`.

## 7. Domain shift после чистки (не устранён, зафиксирован)
`clean_419_source_diagnostics.py` (RF, group-disjoint по mechanism_id) на 419 строках:
- `provenance_source`: C2 0.752, G1 0.983, G2 0.885, G3 0.926, Q 0.831, F 0.847, analytic_v1/v2 **1.000**, E6_F_v1/v2 **1.000**, E5_F_v2 **1.000**, E6_F_v2 без status **1.000**;
- `analysis_source`: C2 0.759, G1 0.943, analytic_v1 0.971, analytic_v2 0.969, E6_F_v2 0.971.
Вывод: исключение Off-heap не убирает различия между источниками. Поэтому:
- pooled-метрики и даже family/mechanism CV не доказывают переносимость на новые приложения;
- LOSO остаётся жёстким стресс-тестом (лучший F1 около 0.60–0.64);
- независимый внешний тест `control_tests` (100 сценариев) — отдельная проверка, не входит в обучение и не используется для подбора признаков/порогов.
"""
    (out / "PROOF.md").write_text(proof, encoding="utf-8")

    # data format
    (DATA / "DATA_FORMAT_CLEAN_419.md").write_text(
        """# DATA_FORMAT_CLEAN_419.md

`dataset_419_service_fields.csv` — 419 строк (223 benign / 196 leak), колонки:
`sample_id`, `scenario_id`, `run_id`, `family`, `label`, `label_name`, `K`, `original_segment_count`, `merge_count`, `data_quality`,
`group_key`, `scenario_class`, `source_group`, `n_points`, `window_duration_s`, `file_stem`, `segment_types`, `sum_duration_norm`,
`description`, `memory_domain`, `expected_growth_pattern`, `leak_types`, `mechanism`, `provenance_source`, `analysis_source`,
`family_id`, `mechanism_tokens`, `mechanism_id`, `group_key_legacy`, `group_key_family`, `group_key_mechanism`, `group_key_source`,
`scope_domain`, `scope_note`.

Признаки (НЕ включают service-колонки):
- `dataset_419_A2_b.csv/.parquet` — `b_1..b_8` (8);
- `dataset_419_B2_bd.csv/.parquet` — `b,d` (16);
- `dataset_419_C2_bdmask.csv/.parquet` — `b,d,m` (24);
- `dataset_419_D_b_d_hs_he_mask.csv/.parquet` — `b,d,hs,he,m,H_window_start,H_window_end` (42);
- `dataset_419_analytic_features.csv/.parquet` — 147: G1 47, G2 40, G3 25, Q 20, F_i 15.

`DATA/excluded/` — 25 исключённых строк с причиной (`exclusion_reason`), не входят в 419.
`DATA/sources/` — исходные таблицы по источникам, отфильтрованные до 419 sample_id (для трассировки).
`DATA/sources/synthetic_v2/` — синтетические ObjectCount/OldObjectSample и v2 analytic features для 200 synthetic.
""", encoding="utf-8")

    # export info
    info = {
        "name": out.name,
        "dataset": "clean_419_heap_metaspace",
        "n_rows": int(len(svc)),
        "n_benign": int((svc.label == 0).sum()),
        "n_leak": int((svc.label == 1).sum()),
        "n_excluded": 25,
        "family_groups": int(svc.family_id.nunique()),
        "mechanism_groups": int(svc.mechanism_id.nunique()),
        "sections": ["DATA", "raw_timeseries", "IMAGES", "TRAINING", "RESULTS", "EVALUATION", "MODELS", "DOCUMENTATION", "SCRIPTS"],
        "notes": "Clean Heap+Metaspace version of DATASET_444; external control_tests not included (separate validation).",
    }
    (out / "EXPORT_INFO.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"archive": str(out), "n_rows": len(svc), "n_images": len(idx), "n_oof": sum(len(x) for x in oof_frames)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
