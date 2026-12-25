# -*- coding: utf-8 -*-
"""Train RF/CatBoost on all 91 w01-w07 loadmatched scenarios (user exception),
evaluate on reverse90 and old228. Same features/hyperparameters/threshold as LM66.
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
from models import make_catboost  # noqa: E402
from load_correction_experiment_20261222 import (  # noqa: E402
    make_rf, fast_bootstrap_ci, CI_METRICS, THRESHOLD, SEED, N_BOOT,
)

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
ALL91 = DATA / "loadmatched_all91_20261223"
REVDATA = DATA / "absth_reverse_f6_stress_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
MODELS = ROOT / "models" / "loadmatched_all91_rf_cb_20261223"
TABLES = ROOT / "reports" / "tables" / "loadmatched_all91_rf_cb_20261223"
REPORT = ROOT / "reports" / "20261223-LOADMATCHED-ALL91-RF-CB-REPORT.md"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)
BASES = ["ALL", "NO_LOAD_GC", "RETENTION_STRICT", "RETENTION_STRICT_LIF"]
FOLDERS = ["benign", "leak", "metaspace", "nativemem", "newtests"]
DOMAINS = ["heap", "metaspace", "native"]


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


def add_metric_row(rows, model_id, base, kind, n_features, test_set, subset_type, subset_value,
                   y, p, n_boot):
    bm = binary_metrics(y, p, THRESHOLD)
    ci = fast_bootstrap_ci(y, p, n_boot=n_boot)
    row = {"model_id": model_id, "base_feature_set": base, "model_kind": kind,
           "n_features": n_features, "test_set": test_set, "subset_type": subset_type,
           "subset_value": subset_value, "n": int(len(y)),
           "n_leak": int(np.sum(y == 1)), "n_benign": int(np.sum(y == 0)),
           "threshold": THRESHOLD, **bm}
    for k in CI_METRICS:
        row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    rows.append(row)


def main():
    t0 = time.perf_counter()
    feat = pd.read_csv(ALL91 / "unified_features_loadmatched_all91.csv").set_index("sample_id")
    svc = pd.read_csv(ALL91 / "service_fields_all91.csv").set_index("sample_id").loc[feat.index]
    assert len(feat) == 91
    y_tr = svc["label"].astype(int).to_numpy()
    # reverse90
    rev = pd.read_csv(U / "unified_features_reverse.csv").set_index("sample_id")
    rev_svc = pd.read_csv(REVDATA / "dataset_90_service_fields.csv").set_index("sample_id")
    rev_ids = rev_svc.index.astype(str).tolist()
    rev = rev.loc[rev_ids]
    rev_svc = rev_svc.loc[rev_ids]
    y_rev = rev_svc["label"].astype(int).to_numpy()
    rev_dom = rev_svc["expected_memory_domain"].astype(str).to_numpy()
    # old228
    old = pd.read_csv(U / "unified_features_old.csv").set_index("sample_id")
    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    old_ids = old_svc.index.astype(str).tolist()
    old = old.loc[old_ids]; old_svc = old_svc.loc[old_ids]
    y_old = old_svc["label"].astype(int).to_numpy()
    old_folders = np.array([folder_of(s) for s in old_ids])
    old_tr = set(json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8")))
    old_te = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))
    old_split = np.array(["old_train153" if s in old_tr else ("old_test75" if s in old_te else "other") for s in old_ids])
    fs = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))["feature_sets"]
    print("train91 labels", pd.Series(y_tr).value_counts().to_dict(),
          "reverse90", len(y_rev), "old228", len(y_old), flush=True)

    rev_overall, rev_domain, old_overall, old_folder, old_split_rows = [], [], [], [], []
    rev_preds, old_preds, meta = [], [], {}

    for base in BASES:
        cols = fs[base]["columns"]
        assert set(cols) <= set(feat.columns) and set(cols) <= set(rev.columns) and set(cols) <= set(old.columns)
        Xtr = feat[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xrv = rev[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xold = old[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        for kind in ["catboost", "random_forest"]:
            t1 = time.perf_counter()
            mid = f"LM91__{base}__{kind}"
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
            prev = np.asarray(model.predict_proba(Xrv)[:, 1], dtype=float)
            pold = np.asarray(model.predict_proba(Xold)[:, 1], dtype=float)
            assert np.all(np.isfinite(prev)) and np.all(np.isfinite(pold))
            add_metric_row(rev_overall, mid, base, kind, len(cols), "reverse90", "overall", "all", y_rev, prev, N_BOOT)
            for dom in DOMAINS:
                m = rev_dom == dom
                add_metric_row(rev_domain, mid, base, kind, len(cols), "reverse90", "domain", dom, y_rev[m], prev[m], 1000)
            add_metric_row(old_overall, mid, base, kind, len(cols), "old228", "overall", "all", y_old, pold, N_BOOT)
            for f in FOLDERS:
                m = old_folders == f
                add_metric_row(old_folder, mid, base, kind, len(cols), "old228", "folder", f, y_old[m], pold[m], 1000)
            for sp in ["old_train153", "old_test75"]:
                m = old_split == sp
                add_metric_row(old_split_rows, mid, base, kind, len(cols), "old228", "old_split", sp, y_old[m], pold[m], 1000)
            for sid, yv, pv in zip(rev_ids, y_rev, prev):
                rev_preds.append({"model_id": mid, "base_feature_set": base, "model_kind": kind,
                                  "sample_id": sid, "domain": str(rev_svc.loc[sid, "expected_memory_domain"]),
                                  "label": int(yv), "prob": float(pv), "pred": int(pv >= THRESHOLD),
                                  "correct": int((pv >= THRESHOLD) == int(yv))})
            for sid, yv, pv in zip(old_ids, y_old, pold):
                old_preds.append({"model_id": mid, "base_feature_set": base, "model_kind": kind,
                                  "sample_id": sid, "folder": folder_of(sid),
                                  "label": int(yv), "prob": float(pv), "pred": int(pv >= THRESHOLD),
                                  "correct": int((pv >= THRESHOLD) == int(yv))})
            meta[mid] = {"model_id": mid, "base_feature_set": base, "model_kind": kind,
                         "n_features": len(cols), "n_train": 91, "n_train_leak": int(y_tr.sum()),
                         "n_train_benign": int((y_tr == 0).sum()), "threshold": THRESHOLD,
                         "model_path": str(path.relative_to(ROOT)).replace("\\", "/"),
                         "feature_columns": cols,
                         "train_ids": feat.index.astype(str).tolist(),
                         "training_note": "user-authorized exception: all 91 w01-w07 valid bundles, including 25 manifest-test scenarios"}
            print(f"[{len(rev_overall)}/{8}] {mid}: rev F1={binary_metrics(y_rev, prev, THRESHOLD)['F1']:.3f} "
                  f"ROC={binary_metrics(y_rev, prev, THRESHOLD)['ROC_AUC']:.3f} "
                  f"old F1={binary_metrics(y_old, pold, THRESHOLD)['F1']:.3f} "
                  f"ROC={binary_metrics(y_old, pold, THRESHOLD)['ROC_AUC']:.3f} ({time.perf_counter()-t1:.1f}s)", flush=True)
            # save progressively
            pd.DataFrame(rev_overall).to_csv(TABLES / "metrics_reverse90_overall.csv", index=False)
            pd.DataFrame(rev_domain).to_csv(TABLES / "metrics_reverse90_by_domain.csv", index=False)
            pd.DataFrame(old_overall).to_csv(TABLES / "metrics_old228_overall.csv", index=False)
            pd.DataFrame(old_folder).to_csv(TABLES / "metrics_old228_by_folder.csv", index=False)
            pd.DataFrame(old_split_rows).to_csv(TABLES / "metrics_old228_by_old_split.csv", index=False)
            pd.DataFrame(rev_preds).to_csv(TABLES / "predictions_reverse90.csv", index=False)
            pd.DataFrame(old_preds).to_csv(TABLES / "predictions_old228.csv", index=False)
            (MODELS / "model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    rv = pd.DataFrame(rev_overall); rvd = pd.DataFrame(rev_domain)
    ol = pd.DataFrame(old_overall); olf = pd.DataFrame(old_folder); ols = pd.DataFrame(old_split_rows)
    rv.to_csv(TABLES / "metrics_reverse90_overall.csv", index=False)
    rvd.to_csv(TABLES / "metrics_reverse90_by_domain.csv", index=False)
    ol.to_csv(TABLES / "metrics_old228_overall.csv", index=False)
    olf.to_csv(TABLES / "metrics_old228_by_folder.csv", index=False)
    ols.to_csv(TABLES / "metrics_old228_by_old_split.csv", index=False)
    summary = {
        "experiment": "loadmatched_all91_rf_cb",
        "train": {"corpus": "col_absth_loadmatched_20261222_w01-w07 all 91 valid",
                  "n": 91, "leak": int(y_tr.sum()), "benign": int((y_tr == 0).sum()),
                  "manifest_split_counts_in_training": svc["manifest_split"].value_counts().to_dict(),
                  "exception_note": "25 manifest test scenarios were included in training by explicit user authorization"},
        "tests": {"reverse90": 90, "old228": 228},
        "bases": {b: len(fs[b]["columns"]) for b in BASES},
        "models": ["catboost", "random_forest"], "threshold": THRESHOLD,
        "n_models": int(rv["model_id"].nunique()), "elapsed_sec": round(time.perf_counter() - t0, 1),
        "best_reverse90_F1": rv.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "ROC_AUC", "PR_AUC"]].to_dict(),
        "best_old228_F1": ol.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "ROC_AUC", "PR_AUC"]].to_dict(),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    def md_table(df, cols):
        out = ["| " + " | ".join(cols) + " |", "|" + "|".join(["---"] * len(cols)) + "|"]
        for r in df.itertuples():
            vals = []
            for c in cols:
                v = getattr(r, c)
                if isinstance(v, (float, np.floating)):
                    vals.append(f"{v:.3f}")
                else:
                    vals.append(str(v))
            out.append("| " + " | ".join(vals) + " |")
        return out

    # report
    lines = [
        "# RF/CatBoost на всех 91 load-matched сценариях (исключение): reverse90 и old228",
        "",
        "## Данные обучения",
        "- **Train:** все **91** валидный сценарий `col_absth_loadmatched_20261222_w01–w07` (44 benign / 47 leak), включая 25 сценариев из замороженного manifest-test — по прямому разрешению пользователя.",
        "- `w08` (13 новых бандлов, появившихся во время запуска) **не включён**: запрошен объём ровно 91 сценарий (w01–w07).",
        "- Модели и гиперпараметры те же, что у LM66: RF 400 деревьев/max_depth=4/class_weight=balanced_subsample; CatBoost 300 итераций/depth=2; порог 0.5.",
        "",
        "## Reverse90 (90 сценариев: 45 leak / 45 benign)",
        "",
        "| Модель | Признаков | F1 (95% ДИ) | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in rv.sort_values("F1", ascending=False).itertuples():
        lines.append(f"| {r.model_id} | {int(r.n_features)} | {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
                     f"| {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
                     f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines += ["", "### Reverse90 по доменам", "",
              "| Модель | Домен | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in rvd.sort_values(["model_id", "subset_value"]).itertuples():
        lines.append(f"| {r.model_id} | {r.subset_value} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
                     f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines += ["", "## Old228 (228 сценариев: 127 benign / 101 leak)", "",
              "| Модель | Признаков | F1 (95% ДИ) | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in ol.sort_values("F1", ascending=False).itertuples():
        lines.append(f"| {r.model_id} | {int(r.n_features)} | {r.F1:.3f} [{r.F1_ci_low:.3f}, {r.F1_ci_high:.3f}] "
                     f"| {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} | {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} "
                     f"| {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines += ["", "### Old228 по папкам", "",
              "| Модель | Папка | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in olf.sort_values(["model_id", "subset_value"]).itertuples():
        lines.append(f"| {r.model_id} | {r.subset_value} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
                     f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines += ["", "### Old228 по старому сплиту", "",
              "| Модель | Сплит | n | F1 | PR-AUC | ROC-AUC | TPR | FPR | Precision | Brier | TP/FP/TN/FN |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|"]
    for r in ols.sort_values(["model_id", "subset_value"]).itertuples():
        lines.append(f"| {r.model_id} | {r.subset_value} | {int(r.n)} | {r.F1:.3f} | {r.PR_AUC:.3f} | {r.ROC_AUC:.3f} "
                     f"| {r.TPR:.3f} | {r.FPR:.3f} | {r.Precision:.3f} | {r.Brier:.3f} | {int(r.TP)}/{int(r.FP)}/{int(r.TN)}/{int(r.FN)} |")
    lines += ["", "## Артефакты", "- Модели: `ml-research/models/loadmatched_all91_rf_cb_20261223/`",
              "- Таблицы: `ml-research/reports/tables/loadmatched_all91_rf_cb_20261223/`",
              "- Train-признаки: `ml-research/data/loadmatched_all91_20261223/`"]
    REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
