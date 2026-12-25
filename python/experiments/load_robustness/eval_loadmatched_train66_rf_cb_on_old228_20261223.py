# -*- coding: utf-8 -*-
"""Evaluate the 8 LM66 RF/CatBoost models on old228 (latest col_20261220_full).

Breakdowns: overall 228, source folders (benign/leak/metaspace/nativemem/newtests),
and old153/old75 split for reference. Threshold fixed 0.5. No training/tuning.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from evaluation.metrics import binary_metrics  # noqa: E402
from load_correction_experiment_20261222 import fast_bootstrap_ci, CI_METRICS, THRESHOLD  # noqa: E402

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
MODELS = ROOT / "models" / "loadmatched_train66_rf_cb_20261223"
TABLES = ROOT / "reports" / "tables" / "lm66_on_old228_20261223"
REPORT = ROOT / "reports" / "20261223-LM66-ON-OLD228-REPORT.md"
TABLES.mkdir(parents=True, exist_ok=True)
SPLIT = DATA / "retrain_old153_absth30_20261222"


def folder_of(sid: str) -> str:
    if sid.startswith("BENIGN_"):
        return "benign"
    if sid.startswith("LEAK_"):
        return "leak"
    if sid.startswith("MS_"):
        return "metaspace"
    if sid.startswith("NATIVE_"):
        return "nativemem"
    if sid.startswith("NT_"):
        return "newtests"
    return "other"


def main():
    t0 = time.perf_counter()
    old = pd.read_csv(U / "unified_features_old.csv").set_index("sample_id")
    svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    assert len(old) == 228 and set(old.index) == set(svc.index)
    ids = old.index.astype(str).tolist()
    old_svc = svc.loc[ids]
    y = old_svc["label"].astype(int).to_numpy()
    groups = np.array([folder_of(s) for s in ids])
    print("folder counts:", pd.Series(groups).value_counts().to_dict(),
          "labels:", pd.Series(y).value_counts().to_dict(), flush=True)
    print("labels by folder:\n", pd.crosstab(groups, y).to_string(), flush=True)
    old_tr = set(json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8")))
    old_te = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))
    split_arr = np.array(["old_train153" if s in old_tr else ("old_test75" if s in old_te else "other") for s in ids])
    print("old split:", pd.Series(split_arr).value_counts().to_dict(), flush=True)

    meta_all = json.loads((MODELS / "model_metadata.json").read_text(encoding="utf-8"))
    metric_rows, group_rows, split_rows, pred_rows = [], [], [], []

    def add_metrics(target_list, mid, base, kind, subset_name, yv, pv, n_boot):
        bm = binary_metrics(yv, pv, THRESHOLD)
        ci = fast_bootstrap_ci(yv, pv, n_boot=n_boot)
        row = {"model_id": mid, "base_feature_set": base, "model_kind": kind,
               "subset_type": subset_name, "n": int(len(yv)),
               "n_leak": int(np.sum(yv == 1)), "n_benign": int(np.sum(yv == 0)),
               "threshold": THRESHOLD, **bm}
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
        target_list.append(row)

    for mid, minfo in meta_all.items():
        cols = minfo["feature_columns"]
        missing = set(cols) - set(old.columns)
        assert not missing, (mid, list(missing)[:5])
        X = old[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        kind = minfo["model_kind"]
        path = ROOT / minfo["model_path"]
        if kind == "catboost":
            model = CatBoostClassifier()
            model.load_model(str(path))
        else:
            model = joblib.load(path)
        prob = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
        assert np.all(np.isfinite(prob))
        add_metrics(metric_rows, mid, minfo["base_feature_set"], kind, "all_old228", y, prob, 2000)
        for g in ["benign", "leak", "metaspace", "nativemem", "newtests"]:
            mask = groups == g
            add_metrics(group_rows, mid, minfo["base_feature_set"], kind, g, y[mask], prob[mask], 1000)
        for sp in ["old_train153", "old_test75"]:
            mask = split_arr == sp
            add_metrics(split_rows, mid, minfo["base_feature_set"], kind, sp, y[mask], prob[mask], 1000)
        for sid, yv, pv, g, sp in zip(ids, y, prob, groups, split_arr):
            pred_rows.append({"model_id": mid, "base_feature_set": minfo["base_feature_set"],
                              "model_kind": kind, "sample_id": sid, "folder": g,
                              "old_split": sp, "label": int(yv), "prob": float(pv),
                              "pred": int(pv >= THRESHOLD),
                              "correct": int((pv >= THRESHOLD) == int(yv))})
        mrow = [r for r in metric_rows if r["model_id"] == mid][0]
        print(f"{mid}: F1={mrow['F1']:.3f} ROC={mrow['ROC_AUC']:.3f} PR={mrow['PR_AUC']:.3f} "
              f"TPR={mrow['TPR']:.3f} FPR={mrow['FPR']:.3f}", flush=True)

    metrics = pd.DataFrame(metric_rows)
    # flatten subset labels for group/split files
    group_df = pd.DataFrame(group_rows).rename(columns={"subset_type": "folder"})
    split_df = pd.DataFrame(split_rows).rename(columns={"subset_type": "old_split"})
    metrics.to_csv(TABLES / "metrics_overall_old228.csv", index=False)
    group_df.to_csv(TABLES / "metrics_by_folder.csv", index=False)
    split_df.to_csv(TABLES / "metrics_by_old_split.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    # report
    lines = [
        "# LM66 RF/CatBoost на old228 (последний полный сбор col_20261220_full): отчёт (2026-12-23)",
        "",
        "## Данные",
        "- **Модели:** 8 моделей из `loadmatched_train66_rf_cb_20261223` (обучены на 66 train loadmatched, без frozen test25/test45).",
        "- **Тест:** `old228` — 228 сценариев из `col_20261220_full_w01..w18` (последний полный сбор для папок `benign`, `leak`, `metaspace`, `nativemem`, `newtests`): 100 benign, 100 leak, 9 metaspace (3 benign/6 leak), 9 nativemem (3/6), 10 newtests (5/5).",
        "- Порог 0.5 фиксирован; никакого обучения/калибровки на old228 не было.",
        "",
        "## Итог на всех 228",
        "",
        "| Модель | Признаков | F1 (95% ДИ) | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in metrics.sort_values("F1", ascending=False).itertuples():
        lines.append(
            f"| {r.model_id} | {int(json.loads((MODELS/'model_metadata.json').read_text(encoding='utf-8'))[r.model_id]['n_features'])} "
            f"| {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines += ["", "## По папкам-источникам", "",
              "| Модель | Папка | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    order = ["benign", "leak", "metaspace", "nativemem", "newtests"]
    for r in group_df.sort_values(["model_id", "folder"], key=lambda s: s.map(lambda x: order.index(x) if x in order else 99)).itertuples():
        lines.append(
            f"| {r.model_id} | {r.folder} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines += ["", "## По старому сплиту", "",
              "| Модель | Сплит | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in split_df.sort_values(["model_id", "old_split"]).itertuples():
        lines.append(
            f"| {r.model_id} | {r.old_split} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Brier:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines += ["", "## Артефакты", "- Таблицы: `ml-research/reports/tables/lm66_on_old228_20261223/`",
              "- Модели: `ml-research/models/loadmatched_train66_rf_cb_20261223/`"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    summary = {
        "experiment": "lm66_on_old228",
        "test_corpus": "col_20261220_full (old228)",
        "n": 228, "folder_counts": pd.Series(groups).value_counts().to_dict(),
        "label_counts": pd.Series(y).value_counts().to_dict(),
        "models": int(metrics["model_id"].nunique()),
        "threshold": THRESHOLD, "elapsed_sec": round(time.perf_counter() - t0, 1),
        "best_F1": metrics.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "ROC_AUC", "PR_AUC"]].to_dict(),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
