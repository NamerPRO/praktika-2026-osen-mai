# -*- coding: utf-8 -*-
"""Evaluate the 36 load-correction models (trained on old153) on the frozen load-matched test45.

Runs only after process_loadmatched_20261222.py produced validated features/work descriptors.
No refitting on load-matched data: NORM/RESID transforms are old153-fitted exactly as in
the correction experiment; BASE/WEIGHT feature matrices are unchanged.
First validates that reproducing old75/reverse90 predictions from saved transforms matches
saved probabilities, then evaluates lm_test45 (held-out; never used before).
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
import load_correction_experiment_20261222 as lc  # noqa: E402

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
LM = DATA / "loadmatched150_unified_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
LM_SPLIT = DATA / "loadmatched150_split_20261222"
LC = DATA / "load_correction_20261222"
TABLES = ROOT / "reports" / "tables" / "loadmatched_correction_eval_20261222"
TABLES.mkdir(parents=True, exist_ok=True)
MODELS_META = ROOT / "models" / "load_correction_20261222" / "model_metadata.json"
SAVED_TABLES = ROOT / "reports" / "tables" / "load_correction_20261222"


def load_model(kind, path):
    if kind == "catboost":
        m = CatBoostClassifier()
        m.load_model(str(path))
        return m
    return joblib.load(path)


def build_transformed(base):
    fs = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))["feature_sets"]
    cols = fs[base]["columns"]
    scols = lc.scale_columns(cols)
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")
    lm = pd.read_csv(LM / "unified_features_loadmatched150.csv", index_col="sample_id")
    ids_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_te = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv")["sample_id"].astype(str).tolist()
    ids_rev = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv")["sample_id"].astype(str).tolist()
    work_old = pd.read_csv(LC / "work_descriptors_old228.csv").set_index("sample_id").loc[old.index.astype(str)]
    work_ab = pd.read_csv(LC / "work_descriptors_absth90.csv").set_index("sample_id").loc[ab.index.astype(str)]
    work_rev = pd.read_csv(LC / "work_descriptors_reverse90.csv").set_index("sample_id").loc[rev.index.astype(str)]
    work_lm = pd.read_csv(LM / "work_descriptors_loadmatched150.csv").set_index("sample_id").loc[lm.index.astype(str)]
    assert (work_lm[["total_alloc_mib", "total_requests_est"]] > 0).all().all()

    def numeric(df):
        return df[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)

    Xo, Xa, Xr, Xl = numeric(old), numeric(ab), numeric(rev), numeric(lm)
    resid_fn, resid_info, _ = lc.fit_residualizer(Xo.loc[ids_tr], work_old.loc[ids_tr])

    def make(method, X, work):
        if method in ("NORM_ALLOC", "NORM_ALLOC_WEIGHT"):
            Z = X.copy()
            Z[scols] = X[scols].div(work["total_alloc_mib"], axis=0) * 1000.0
            return Z
        if method == "NORM_RPS":
            Z = X.copy()
            Z[scols] = X[scols].div(work["total_requests_est"], axis=0) * 1000.0
            return Z
        if method == "RESID_LOAD":
            return resid_fn(X, work)
        return X.copy()

    out = {}
    for method in lc.METHODS:
        out[method] = {
            "old": make(method, Xo, work_old),
            "absth": make(method, Xa, work_ab),
            "reverse": make(method, Xr, work_rev),
            "loadmatched": make(method, Xl, work_lm),
        }
    return out, cols, ids_tr, ids_te, ids_ab, ids_rev


def main():
    t0 = time.perf_counter()
    val_p = LM / "collection_validation.json"
    build_p = LM / "build_checks.json"
    if not val_p.exists() or not build_p.exists() or not (LM / "unified_features_loadmatched150.csv").exists():
        print("NOT READY: load-matched unified features/work descriptors not built yet")
        sys.exit(2)
    val = json.loads(val_p.read_text(encoding="utf-8"))
    if val.get("n_valid") != 150 or val.get("n_invalid") != 0:
        print("NOT READY: load-matched validation not 150/150", val.get("n_valid"), val.get("n_invalid"))
        sys.exit(2)
    ids_test = json.loads((LM_SPLIT / "test_ids.json").read_text(encoding="utf-8"))
    ids_train = json.loads((LM_SPLIT / "train_ids.json").read_text(encoding="utf-8"))
    assert len(ids_test) == 45 and len(ids_train) == 105 and not (set(ids_test) & set(ids_train))
    lm_svc = pd.read_csv(LM / "service_fields_loadmatched150.csv").set_index("sample_id")
    assert lm_svc.loc[ids_test, "split"].eq("test").all()
    y_test = lm_svc.loc[ids_test, "label"].to_numpy(int)
    assert y_test.sum() == 22 and (y_test == 0).sum() == 23
    meta = json.loads(MODELS_META.read_text(encoding="utf-8"))
    assert len(meta) == 36
    saved_preds = pd.read_csv(SAVED_TABLES / "predictions_per_scenario.csv")

    # cache transformed matrices per base
    cache = {}
    for base in lc.BASES:
        print(f"transforming base {base} ...", flush=True)
        cache[base] = build_transformed(base)

    metric_rows, domain_rows, band_rows, pred_rows = [], [], [], []
    reproduced = []
    for mid, minfo in meta.items():
        base = minfo["base_feature_set"]
        method = minfo["method"]
        algo = minfo["model_kind"]
        transformed = cache[base][0][method]
        # 1) validate transform reproduction on old75 and reverse90 against saved probabilities
        for ts, key in [("old75", "old"), ("reverse90", "reverse")]:
            X = transformed[key].loc[ids_test if False else cache[base][3]] if key == "old" else transformed[key].loc[cache[base][5]]
            model = load_model(algo, ROOT / minfo["model_path"])
            p = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
            saved = saved_preds[(saved_preds["model_id"] == mid) & (saved_preds["test_set"] == ts)].set_index("sample_id").loc[list(X.index), "prob"].to_numpy(float)
            diff = float(np.max(np.abs(p - saved)))
            reproduced.append((mid, ts, diff))
            assert diff < 1e-6, (mid, ts, diff)
        # 2) predict frozen load-matched test45
        Xlm = transformed["loadmatched"].loc[ids_test]
        model = load_model(algo, ROOT / minfo["model_path"])
        prob = np.asarray(model.predict_proba(Xlm)[:, 1], dtype=float)
        base_info = {k: minfo[k] for k in ["model_id", "base_feature_set", "method", "model_kind", "n_features", "threshold", "model_path"]}
        m = binary_metrics(y_test, prob, lc.THRESHOLD)
        ci = lc.fast_bootstrap_ci(y_test, prob)
        row = {**base_info, "test_set": "lm_test45", **m}
        for k in lc.CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
        metric_rows.append(row)
        # domains
        dom = lm_svc.loc[ids_test, "expected_memory_domain"].astype(str).to_numpy()
        for d in lc.DOMAINS:
            mask = dom == d
            if mask.sum() == 0:
                continue
            dm = binary_metrics(y_test[mask], prob[mask], lc.THRESHOLD)
            dr = {**base_info, "test_set": "lm_test45", "domain": d, **dm}
            if len(set(y_test[mask].tolist())) == 2:
                dci = lc.fast_bootstrap_ci(y_test[mask], prob[mask], n_boot=1000)
                for k in lc.CI_METRICS:
                    dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = dci[k]
            domain_rows.append(dr)
        # load bands
        band = lm_svc.loc[ids_test, "load_band"].astype(str).to_numpy()
        for b in ["low", "medium", "high"]:
            mask = band == b
            bm_ = binary_metrics(y_test[mask], prob[mask], lc.THRESHOLD)
            br = {**base_info, "test_set": "lm_test45", "load_band": b, **bm_}
            if len(set(y_test[mask].tolist())) == 2:
                bci = lc.fast_bootstrap_ci(y_test[mask], prob[mask], n_boot=1000)
                for k in lc.CI_METRICS:
                    br[f"{k}_ci_low"], br[f"{k}_ci_high"] = bci[k]
            band_rows.append(br)
        for sid, yv, pv in zip(ids_test, y_test, prob):
            pred_rows.append({
                "model_id": mid, "base_feature_set": base, "method": method, "model_kind": algo,
                "test_set": "lm_test45", "sample_id": sid, "label": int(yv),
                "domain": str(lm_svc.at[sid, "expected_memory_domain"]),
                "load_band": str(lm_svc.at[sid, "load_band"]),
                "prob": float(pv), "pred": int(pv >= lc.THRESHOLD),
                "correct": int((pv >= lc.THRESHOLD) == int(yv)),
            })

    max_repro = max(x[2] for x in reproduced)
    assert len(metric_rows) == 36
    mdf = pd.DataFrame(metric_rows)
    mdf.to_csv(TABLES / "metrics_lm_test45.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_lm_test45_by_domain.csv", index=False)
    pd.DataFrame(band_rows).to_csv(TABLES / "metrics_lm_test45_by_load_band.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_lm_test45.csv", index=False)
    summary = {
        "experiment": "loadmatched_correction_eval_20261222",
        "n_models": int(len(mdf)),
        "test_set": "lm_test45", "n": 45, "leak": int(y_test.sum()), "benign": int((y_test == 0).sum()),
        "max_transform_reproduction_error": max_repro,
        "threshold": lc.THRESHOLD,
        "note": "Models and NORM/RESID transforms fitted on old153 only; lm_test45 untouched until this evaluation. No test tuning.",
        "best_by_F1": mdf.sort_values("F1", ascending=False).head(10)[["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier", "TP", "FP", "TN", "FN"]].to_dict("records"),
        "best_by_ROC_AUC": mdf.sort_values("ROC_AUC", ascending=False).head(10)[["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_dict("records"),
        "best_by_PR_AUC": mdf.sort_values("PR_AUC", ascending=False).head(10)[["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_dict("records"),
        "best_by_Brier": mdf.sort_values("Brier", ascending=True).head(10)[["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_dict("records"),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
