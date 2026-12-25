# -*- coding: utf-8 -*-
"""Correct held-out evaluation of LOADPROOF V3 on the newly collected 150 corpus.

Training used real 91 scenarios = original w01..w07. Therefore the only clean
held-out part of the new 150 is the remaining 59 scenarios = w08..w12.
The 10 scenarios whose rerun is currently in progress are NOT all in held-out:
only HeapBenign03 (w08) and HeapBenign24 (w09) are in held-out; the other 8
belong to training waves w02..w07 and are excluded here. For the two held-out
scenarios we use their original completed runs, not partial/current rerun data.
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
from load_correction_experiment_20261222 import (  # noqa: E402
    fast_bootstrap_ci, CI_METRICS, THRESHOLD, N_BOOT,
)

DATA = ROOT / "data"
SRC = DATA / "loadmatched_all150_features_20261223"
OUT = DATA / "loadproof_v3_heldout59_20261223"
MODELS = ROOT / "models" / "loadproof_v3_20261223"
TABLES = ROOT / "reports" / "tables" / "loadproof_v3_on_heldout59_20261223"
REPORT = ROOT / "reports" / "20261223-LOADPROOF-V3-ON-HELDOUT59-REPORT.md"
OUT.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

HELDOUT_WAVES = {f"col_absth_loadmatched_20261222_w{i:02d}" for i in range(8, 13)}
HELDOUT_RERUN2 = {"ABSTH_TRAIN_HEAP_BENIGN_03", "ABSTH_TRAIN_HEAP_BENIGN_24"}


def add_row(rows, model_id, slice_name, y, p, extra=None, n_boot=1000):
    y = np.asarray(y, int)
    p = np.asarray(p, float)
    bm = binary_metrics(y, p, THRESHOLD)
    row = {
        "model_id": model_id, "slice": slice_name,
        "n": int(len(y)), "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()),
        "threshold": THRESHOLD, **bm,
        "Accuracy": float((bm["TP"] + bm["TN"]) / len(y)) if len(y) else float("nan"),
    }
    if extra:
        row.update(extra)
    if len(set(y.tolist())) == 2 and len(y) > 1:
        ci = fast_bootstrap_ci(y, p, n_boot=n_boot)
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    else:
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = float("nan"), float("nan")
    rows.append(row)


def main():
    t0 = time.perf_counter()
    feat = pd.read_csv(SRC / "unified_features_loadmatched_all150.csv").set_index("sample_id")
    svc = pd.read_csv(SRC / "service_fields_all150.csv").set_index("sample_id")
    feat = feat.loc[svc.index]
    meta = json.loads((MODELS / "model_metadata.json").read_text(encoding="utf-8"))
    # derive real training IDs from model metadata (LM91_<scenario_id>)
    train_ids = set()
    for m in meta.values():
        for rid in m.get("train_row_ids", []):
            if str(rid).startswith("LM91_"):
                train_ids.add(str(rid)[len("LM91_"):])
    assert len(train_ids) == 91, len(train_ids)

    held_mask = svc["wave"].isin(HELDOUT_WAVES) & (~svc.index.isin(train_ids))
    held = svc.loc[held_mask].copy()
    assert len(held) == 59, len(held)
    assert not (set(held.index) & train_ids)
    assert set(held["wave"].unique()) == HELDOUT_WAVES
    assert int(held["label"].sum()) == 28 and int((held["label"] == 0).sum()) == 31
    assert set(held.index) >= HELDOUT_RERUN2
    # confirm only 2 of the 10 currently rerun scenarios are in held-out
    rerun10 = {
        "ABSTH_TRAIN_HEAP_BENIGN_03", "ABSTH_TRAIN_HEAP_BENIGN_07",
        "ABSTH_TRAIN_HEAP_BENIGN_08", "ABSTH_TRAIN_HEAP_BENIGN_17",
        "ABSTH_TRAIN_HEAP_BENIGN_19", "ABSTH_TRAIN_HEAP_BENIGN_21",
        "ABSTH_TRAIN_HEAP_BENIGN_23", "ABSTH_TRAIN_HEAP_BENIGN_24",
        "ABSTH_TRAIN_HEAP_LEAK_11", "ABSTH_TRAIN_HEAP_LEAK_12",
    }
    assert set(held.index) & rerun10 == HELDOUT_RERUN2

    Xheld = feat.loc[held.index]
    Xheld.reset_index().to_csv(OUT / "unified_features_heldout59.csv", index=False)
    held.reset_index().to_csv(OUT / "service_fields_heldout59.csv", index=False)

    overall_rows, group_rows, pred_rows = [], [], []
    for mid, m in meta.items():
        cols = m["feature_columns"]
        assert len(cols) == 336
        X = Xheld[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        if m["model_kind"] == "catboost":
            model = CatBoostClassifier(); model.load_model(str(ROOT / m["model_path"]))
        else:
            model = joblib.load(ROOT / m["model_path"])
        prob = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
        assert np.all(np.isfinite(prob))
        y_all = held["label"].astype(int).to_numpy()

        add_row(overall_rows, mid, "heldout59_w08_w12", y_all, prob, n_boot=N_BOOT)
        mask57 = ~held.index.isin(HELDOUT_RERUN2)
        add_row(overall_rows, mid, "heldout57_excl_2rerun", y_all[mask57], prob[mask57], n_boot=1000)

        for dom in ["heap", "metaspace", "native"]:
            mask = (held["domain"] == dom).to_numpy()
            add_row(group_rows, mid, f"domain:{dom}", y_all[mask], prob[mask],
                    {"group_type": "domain", "group": dom}, n_boot=1000)
        for band in ["low", "medium", "high"]:
            mask = (held["load_band"] == band).to_numpy()
            add_row(group_rows, mid, f"load_band:{band}", y_all[mask], prob[mask],
                    {"group_type": "load_band", "group": band}, n_boot=1000)
        for wave in sorted(HELDOUT_WAVES):
            mask = (held["wave"] == wave).to_numpy()
            add_row(group_rows, mid, f"wave:{wave[-3:]}", y_all[mask], prob[mask],
                    {"group_type": "wave", "group": wave}, n_boot=1000)
        for sc_class in sorted(held["scenario_class"].dropna().unique()):
            mask = (held["scenario_class"] == sc_class).to_numpy()
            add_row(group_rows, mid, f"scenario_class:{sc_class}", y_all[mask], prob[mask],
                    {"group_type": "scenario_class", "group": sc_class}, n_boot=1000)
        for sid, yv, pv in zip(held.index, y_all, prob):
            pred_rows.append({
                "model_id": mid, "model_kind": m["model_kind"], "sample_id": sid,
                "class": held.loc[sid, "class"], "wave": held.loc[sid, "wave"],
                "domain": held.loc[sid, "domain"], "load_band": held.loc[sid, "load_band"],
                "scenario_class": held.loc[sid, "scenario_class"],
                "variant": held.loc[sid, "variant"], "label": int(yv),
                "prob": float(pv), "pred": int(pv >= THRESHOLD),
                "correct": int((pv >= THRESHOLD) == int(yv)),
            })

    overall = pd.DataFrame(overall_rows)
    groups = pd.DataFrame(group_rows)
    preds = pd.DataFrame(pred_rows)
    overall.to_csv(TABLES / "metrics_overall.csv", index=False)
    groups.to_csv(TABLES / "metrics_by_domain_band_wave_class.csv", index=False)
    preds.to_csv(TABLES / "predictions_heldout59.csv", index=False)

    summary = {
        "experiment": "loadproof_v3_on_heldout59_20261223",
        "n_eval": 59, "leak": 28, "benign": 31,
        "waves": "w08-w12 (not used in training)",
        "train_real91_waves": "w01-w07",
        "train_real91_ids": sorted(train_ids),
        "overlap_with_train": 0,
        "rerun10_in_heldout": sorted(HELDOUT_RERUN2),
        "rerun10_excluded_from_heldout_because_in_train": sorted(rerun10 - HELDOUT_RERUN2),
        "used_partial_rerun_data": False,
        "threshold": THRESHOLD,
        "models": list(meta.keys()),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    def fmt(v):
        return "" if not np.isfinite(float(v)) else f"{float(v):.3f}"
    def ci(r, k):
        s = fmt(r[k]); lo, hi = r.get(f"{k}_ci_low", np.nan), r.get(f"{k}_ci_high", np.nan)
        if s and np.isfinite(lo) and np.isfinite(hi):
            s += f" [{float(lo):.3f}, {float(hi):.3f}]"
        return s
    def counts(r):
        return f"{int(r['TP'])}/{int(r['FP'])}/{int(r['TN'])}/{int(r['FN'])}"

    lines = ["# LOADPROOF V3 на честном held-out: 59 новых сценариев w08–w12", ""]
    lines += [
        "- **Почему не 150:** в 91 обучающем наборе использованы все сценарии w01–w07 (включая 25 manifest-test по разрешению). Из новых 150 чистыми held-out являются только **59 сценариев w08–w12**; они не входили ни в real91, ни в синтетику old153.",
        "- **Rerun10:** из 10 пересчитываемых сценариев в held-out лежат только `HeapBenign03` (w08) и `HeapBenign24` (w09), оба benign; использованы их исходные завершённые прогоны. Остальные 8 относятся к w02–w07 и поэтому в held-out не входят.",
        "- Порог фиксированный **0.5**, признаки — те же 336 LOADPROOF-признаков, без дообучения/калибровки на новых данных.", "",
    ]
    for mid in meta:
        lines += [f"## {mid}", "",
                  "| Срез | n | leak | F1 (95% CI) | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | Accuracy | TP/FP/TN/FN |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
        for s in ["heldout59_w08_w12", "heldout57_excl_2rerun"]:
            r = overall[(overall.model_id == mid) & (overall.slice == s)].iloc[0]
            lines.append(f"| {s} | {int(r.n)} | {int(r.n_leak)} | {ci(r,'F1')} | {fmt(r.PR_AUC)} | {fmt(r.ROC_AUC)} | {fmt(r.TPR)} | {fmt(r.FPR)} | {fmt(r.Precision)} | {fmt(r.Brier)} | {fmt(r.Accuracy)} | {counts(r)} |")
        lines.append("")
        for gt, title in [("domain", "Домены"), ("load_band", "Страты нагрузки"), ("wave", "Волны")]:
            lines += [f"### {title}", "", "| Группа | n | leak | F1 (95% CI) | ROC-AUC | TPR | FPR | Precision | Brier | Accuracy | TP/FP/TN/FN |", "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
            g = groups[(groups.model_id == mid) & (groups.group_type == gt)]
            for _, r in g.iterrows():
                lines.append(f"| {r.group} | {int(r.n)} | {int(r.n_leak)} | {ci(r,'F1')} | {fmt(r.ROC_AUC)} | {fmt(r.TPR)} | {fmt(r.FPR)} | {fmt(r.Precision)} | {fmt(r.Brier)} | {fmt(r.Accuracy)} | {counts(r)} |")
            lines.append("")
    lines += ["## Артефакты", f"- Данные: `{OUT.relative_to(ROOT)}/`", f"- Таблицы: `{TABLES.relative_to(ROOT)}/`", f"- Модели: `{MODELS.relative_to(ROOT)}/`"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("DONE", round(time.perf_counter() - t0, 1))
    print(overall[["model_id", "slice", "n", "n_leak", "F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False))
    print("\nDOMAIN/BAND:")
    print(groups[groups.group_type.isin(["domain", "load_band"])][["model_id", "group", "n", "n_leak", "F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
