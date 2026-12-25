# -*- coding: utf-8 -*-
"""Train RF/CatBoost on load-matched train66 and evaluate on reverse90."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from evaluation.metrics import binary_metrics  # noqa: E402
from models import make_catboost, make_random_forest  # noqa: E402
from load_correction_experiment_20261222 import (  # noqa: E402
    make_rf, fast_bootstrap_ci, CI_METRICS, THRESHOLD, SEED, N_BOOT,
)

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
LMDATA = DATA / "loadmatched_train66_20261223"
REVDATA = DATA / "absth_reverse_f6_stress_20261222"
MODELS = ROOT / "models" / "loadmatched_train66_rf_cb_20261223"
TABLES = ROOT / "reports" / "tables" / "loadmatched_train66_rf_cb_20261223"
REPORT = ROOT / "reports" / "20261223-LOADMATCHED-TRAIN66-RF-CB-REPORT.md"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)
BASES = ["ALL", "NO_LOAD_GC", "RETENTION_STRICT", "RETENTION_STRICT_LIF"]
KIND_LABEL = {"catboost": "CatBoost", "random_forest": "RF"}


def main():
    t0 = time.perf_counter()
    feat = pd.read_csv(LMDATA / "unified_features_loadmatched_train66.csv").set_index("sample_id")
    svc = pd.read_csv(LMDATA / "service_fields_train66.csv").set_index("sample_id").loc[feat.index]
    rev = pd.read_csv(U / "unified_features_reverse.csv").set_index("sample_id")
    rev_svc = pd.read_csv(REVDATA / "dataset_90_service_fields.csv").set_index("sample_id")
    assert len(feat) == 66 and len(rev) == 90
    assert set(feat.index) == set(svc.index)
    rev_ids = rev_svc.index.astype(str).tolist()
    assert set(rev_ids) == set(rev.index.astype(str))
    rev = rev.loc[rev_ids]
    rev_svc = rev_svc.loc[rev_ids]
    y_tr = svc["label"].astype(int).to_numpy()
    y_rev = rev_svc["label"].astype(int).to_numpy()
    rev_dom = rev_svc["expected_memory_domain"].astype(str).to_numpy()
    fs = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))["feature_sets"]
    print("train66:", len(feat), "labels", pd.Series(y_tr).value_counts().to_dict(), "reverse90:", len(rev),
          "labels", pd.Series(y_rev).value_counts().to_dict(), flush=True)

    metric_rows, domain_rows, pred_rows, meta = [], [], [], {}
    for base in BASES:
        cols = fs[base]["columns"]
        assert set(cols) <= set(feat.columns), (base, sorted(set(cols) - set(feat.columns))[:5])
        assert set(cols) <= set(rev.columns)
        Xtr = feat[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xrv = rev[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        for kind in ["catboost", "random_forest"]:
            t1 = time.perf_counter()
            mid = f"LM66__{base}__{kind}"
            if kind == "catboost":
                model = make_catboost(seed=SEED, iterations=300)
                model.fit(Xtr, y_tr, verbose=False)
                path = MODELS / f"{mid}.cbm"
                model.save_model(str(path))
            else:
                model = make_rf()
                model.fit(Xtr, y_tr)
                path = MODELS / f"{mid}.joblib"
                joblib.dump(model, path)
            prob = np.asarray(model.predict_proba(Xrv)[:, 1], dtype=float)
            assert np.all(np.isfinite(prob))
            bm = binary_metrics(y_rev, prob, THRESHOLD)
            ci = fast_bootstrap_ci(y_rev, prob, n_boot=N_BOOT)
            row = {"model_id": mid, "base_feature_set": base, "model_kind": kind,
                   "n_features": len(cols), "n_train": len(feat), "n_train_leak": int(y_tr.sum()),
                   "n_train_benign": int((y_tr == 0).sum()), "threshold": THRESHOLD,
                   "test_set": "reverse90", **bm}
            for k in CI_METRICS:
                row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
            row["model_path"] = str(path.relative_to(ROOT)).replace("\\", "/")
            row["elapsed_sec"] = round(time.perf_counter() - t1, 2)
            metric_rows.append(row)
            for dom in ["heap", "metaspace", "native"]:
                mask = rev_dom == dom
                dm = binary_metrics(y_rev[mask], prob[mask], THRESHOLD)
                dci = fast_bootstrap_ci(y_rev[mask], prob[mask], n_boot=1000)
                dr = {"model_id": mid, "base_feature_set": base, "model_kind": kind,
                      "test_set": "reverse90", "domain": dom, "n": int(mask.sum()), **dm}
                for k in CI_METRICS:
                    dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = dci[k]
                domain_rows.append(dr)
            for sid, yv, pv in zip(rev_ids, y_rev, prob):
                pred_rows.append({"model_id": mid, "base_feature_set": base, "model_kind": kind,
                                  "test_set": "reverse90", "sample_id": sid,
                                  "domain": str(rev_svc.loc[sid, "expected_memory_domain"]),
                                  "label": int(yv), "prob": float(pv),
                                  "pred": int(pv >= THRESHOLD),
                                  "correct": int((pv >= THRESHOLD) == int(yv))})
            meta[mid] = {"model_id": mid, "base_feature_set": base, "model_kind": kind,
                         "n_features": len(cols), "n_train": len(feat), "threshold": THRESHOLD,
                         "model_path": str(path.relative_to(ROOT)).replace("\\", "/"),
                         "feature_columns": cols, "train_ids": feat.index.astype(str).tolist(),
                         "test_corpus": "absth_reverse_f6_stress_20261222 (reverse90)"}
            print(f"[{len(metric_rows)}/8] {mid}: F1={bm['F1']:.3f} ROC={bm['ROC_AUC']:.3f} "
                  f"PR={bm['PR_AUC']:.3f} ({time.perf_counter()-t1:.1f}s)", flush=True)
            pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
            pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
            pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
            (MODELS / "model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    m = pd.DataFrame(metric_rows)
    d = pd.DataFrame(domain_rows)
    m.to_csv(TABLES / "metrics_all_models.csv", index=False)
    d.to_csv(TABLES / "metrics_by_domain.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
    summary = {
        "experiment": "loadmatched_train66_rf_cb_reverse90",
        "train": {"corpus": "col_absth_loadmatched_20261222_w01-w07 train split only",
                  "n": 66, "leak": int(y_tr.sum()), "benign": int((y_tr == 0).sum()),
                  "frozen_test25_used": False},
        "test": {"corpus": "absth_reverse_f6_stress_20261222", "n": 90,
                 "leak": int(y_rev.sum()), "benign": int((y_rev == 0).sum()),
                 "domain_counts": rev_svc["expected_memory_domain"].value_counts().to_dict()},
        "bases": {b: len(fs[b]["columns"]) for b in BASES},
        "models": ["catboost", "random_forest"], "threshold": THRESHOLD,
        "n_models": int(m["model_id"].nunique()), "elapsed_sec": round(time.perf_counter() - t0, 1),
        "best_F1": m.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "ROC_AUC", "PR_AUC"]].to_dict(),
        "best_ROC_AUC": m.sort_values("ROC_AUC", ascending=False).iloc[0][["model_id", "ROC_AUC"]].to_dict(),
        "best_PR_AUC": m.sort_values("PR_AUC", ascending=False).iloc[0][["model_id", "PR_AUC"]].to_dict(),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # markdown report
    lines = [
        "# RF/CatBoost на load-matched train66: проверка на reverse90 (2026-12-23)",
        "",
        "## Данные",
        "- **Train:** только `train`-часть замороженного сплита load-matched 150: собрано **66/105 train** из `w01–w07` (32 benign / 34 leak).",
        "- **Замороженные 25 test45 не использовались** (ни признаки, ни метки); всего в `w01–w07` 91 валидный бандл = 66 train + 25 test.",
        "- **Тест:** `absth_reverse_f6_stress_20261222` (reverse90): 90 сценариев, 45 leak / 45 benign, 30 heap / 30 metaspace / 30 native.",
        "- Модели: RF (`make_random_forest`, 400 деревьев, max_depth=4, class_weight=balanced_subsample) и CatBoost (`make_catboost`, 300 итераций, depth=2); порог 0.5 фиксирован; без подбора по reverse90.",
        "",
        "## Итоговая таблица на reverse90",
        "",
        "| Модель | Признаков | F1 (95% ДИ) | PR-AUC (95% ДИ) | ROC-AUC (95% ДИ) | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in m.sort_values("F1", ascending=False).itertuples():
        lines.append(
            f"| {r.model_id} | {int(r.n_features)} | {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
            f"| {r.PR_AUC:.3f} [{r.PR_AUC_ci_low:.3f}, {r.PR_AUC_ci_high:.3f}] "
            f"| {r.ROC_AUC:.3f} [{r.ROC_AUC_ci_low:.3f}, {r.ROC_AUC_ci_high:.3f}] "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines += ["", "## По доменам reverse90", "",
              "| Модель | Домен | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in d.sort_values(["model_id", "domain"]).itertuples():
        lines.append(
            f"| {r.model_id} | {r.domain} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
            f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
            f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |"
        )
    lines += ["", "## Артефакты", "- Модели: `ml-research/models/loadmatched_train66_rf_cb_20261223/`",
              "- Таблицы: `ml-research/reports/tables/loadmatched_train66_rf_cb_20261223/`",
              "- Train-фичи: `ml-research/data/loadmatched_train66_20261223/`"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
