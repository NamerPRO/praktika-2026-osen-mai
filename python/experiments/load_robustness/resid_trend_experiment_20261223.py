# -*- coding: utf-8 -*-
"""Residual-trend (+RT) ablation on top of the load-correction experiment.

Train: old153 only. Tests: old75, reverse90, ABSTH90, ABSTH30.
Frozen load-matched test45 is never read.

Reference conditions (NO_RT) are re-trained in this run with the same definitions
as `load_correction_experiment_20261222.py` (imported helpers), so every +RT model
has an exact same-run NO_RT counterpart.
"""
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
from models import make_catboost  # noqa: E402
from load_correction_experiment_20261222 import (  # noqa: E402
    BASES, METHODS, DOMAINS, SEED, THRESHOLD, N_BOOT, CI_METRICS,
    scale_columns, entropy_weights_on_train, fit_residualizer,
    select_catboost_iterations, make_rf, make_logreg, fast_bootstrap_ci,
)

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
LC = DATA / "load_correction_20261222"
RT = DATA / "resid_trend_20261223"
MODELS = ROOT / "models" / "resid_trend_20261223"
TABLES = ROOT / "reports" / "tables" / "resid_trend_20261223"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

VARIANTS = ["NO_RT", "RT"]


def make_metric_row(y, prob, base, test_set, extra=None):
    m = binary_metrics(y, prob, THRESHOLD)
    ci = fast_bootstrap_ci(np.asarray(y, int), np.asarray(prob, float), n_boot=N_BOOT)
    row = {**base, "test_set": test_set, **m}
    for k in CI_METRICS:
        row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    if extra:
        row.update(extra)
    return row


def main():
    t0 = time.perf_counter()
    fs_info = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    bases = {b: fs_info["feature_sets"][b]["columns"] for b in BASES}
    rt_df = pd.read_csv(RT / "resid_trend_features_all_corpora.csv.gz")
    rt_cols = [c for c in rt_df.columns if c.startswith("rt_")]
    assert len(rt_cols) == 42, len(rt_cols)
    rt = rt_df.set_index("sample_id")[rt_cols]

    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")
    for df in (old, ab, rev):
        miss = set(df.index.astype(str)) - set(rt.index.astype(str))
        assert not miss, list(miss)[:5]
    assert not (set(rt_cols) & set(old.columns))

    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    ids_old_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_old_te = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab30 = json.loads((SPLIT / "absth_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rev = rev_svc.index.astype(str).tolist()
    ids_old = old.index.astype(str).tolist()

    work_files = {
        "old": LC / "work_descriptors_old228.csv",
        "absth": LC / "work_descriptors_absth90.csv",
        "reverse": LC / "work_descriptors_reverse90.csv",
    }
    work_old = pd.read_csv(work_files["old"]).set_index("sample_id").loc[ids_old]
    work_ab = pd.read_csv(work_files["absth"]).set_index("sample_id").loc[ids_ab]
    work_rev = pd.read_csv(work_files["reverse"]).set_index("sample_id").loc[ids_rev]

    y_old_tr = old_svc.loc[ids_old_tr, "label"].to_numpy(int)
    y_old_te = old_svc.loc[ids_old_te, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_rev = rev_svc.loc[ids_rev, "label"].to_numpy(int)
    groups_tr = old_svc.loc[ids_old_tr, "mechanism_id"].astype(str).to_numpy()
    ab_dom = ab_svc.loc[ids_ab, "expected_memory_domain"].astype(str).to_numpy()
    rev_dom = rev_svc.loc[ids_rev, "expected_memory_domain"].astype(str).to_numpy()
    pos30 = [ids_ab.index(s) for s in ids_ab30]
    weights_vec, weight_diag = entropy_weights_on_train(work_old.loc[ids_old_tr], y_old_tr)

    # pre-align RT blocks
    rto = rt.loc[ids_old].reset_index(drop=True)
    rta = rt.loc[ids_ab].reset_index(drop=True)
    rtr = rt.loc[ids_rev].reset_index(drop=True)

    metric_rows, domain_rows, pred_rows = [], [], []
    model_meta, feature_manifest = {}, {}
    n_done = 0
    total_models = len(BASES) * len(METHODS) * len(VARIANTS) * 3

    for base in BASES:
        cols = bases[base]
        scols = scale_columns(cols)
        Xo = old[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xa = ab[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xr = rev[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)

        transform_resid, resid_info, resid_params = fit_residualizer(Xo.loc[ids_old_tr], work_old.loc[ids_old_tr])
        feature_manifest[base] = {
            "base_columns": cols, "n_base": len(cols), "n_scale_columns": len(scols),
            "residualizer_info": resid_info, "methods": {},
        }

        for method in METHODS:
            if method in ("NORM_ALLOC", "NORM_ALLOC_WEIGHT"):
                Xo_t = Xo.copy(); Xa_t = Xa.copy(); Xr_t = Xr.copy()
                Xo_t[scols] = Xo[scols].div(work_old["total_alloc_mib"], axis=0) * 1000.0
                Xa_t[scols] = Xa[scols].div(work_ab["total_alloc_mib"], axis=0) * 1000.0
                Xr_t[scols] = Xr[scols].div(work_rev["total_alloc_mib"], axis=0) * 1000.0
                tdesc = "scale-dependent series / total_alloc_mib * 1000"
            elif method == "NORM_RPS":
                Xo_t = Xo.copy(); Xa_t = Xa.copy(); Xr_t = Xr.copy()
                Xo_t[scols] = Xo[scols].div(work_old["total_requests_est"], axis=0) * 1000.0
                Xa_t[scols] = Xa[scols].div(work_ab["total_requests_est"], axis=0) * 1000.0
                Xr_t[scols] = Xr[scols].div(work_rev["total_requests_est"], axis=0) * 1000.0
                tdesc = "scale-dependent series / total_requests_est * 1000"
            elif method == "RESID_LOAD":
                Xo_t = transform_resid(Xo, work_old)
                Xa_t = transform_resid(Xa, work_ab)
                Xr_t = transform_resid(Xr, work_rev)
                tdesc = "per-feature Ridge residual on degree-2 log-work design fit old153"
            else:
                Xo_t, Xa_t, Xr_t = Xo.copy(), Xa.copy(), Xr.copy()
                tdesc = "no feature transform"
            use_weights = method in ("WEIGHT_LOAD", "NORM_ALLOC_WEIGHT")
            w_fit = weights_vec if use_weights else None

            for variant in VARIANTS:
                if variant == "RT":
                    Xo_v = pd.concat([Xo_t.reset_index(drop=True), rto], axis=1)
                    Xa_v = pd.concat([Xa_t.reset_index(drop=True), rta], axis=1)
                    Xr_v = pd.concat([Xr_t.reset_index(drop=True), rtr], axis=1)
                else:
                    Xo_v, Xa_v, Xr_v = Xo_t, Xa_t, Xr_t
                # restore sample-id index
                Xo_v.index = Xo.index
                Xa_v.index = Xa.index
                Xr_v.index = Xr.index
                assert len(Xo_v.columns) == len(set(Xo_v.columns))
                assert len(Xa_v.columns) == len(set(Xa_v.columns))
                assert len(Xr_v.columns) == len(set(Xr_v.columns))
                feature_manifest[base]["methods"].setdefault(method, {})[variant] = {
                    "n_features": int(Xo_v.shape[1]), "transform": tdesc,
                    "uses_weights": use_weights,
                    "added_rt_features": len(rt_cols) if variant == "RT" else 0,
                }
                for algo in ["catboost", "random_forest", "logistic"]:
                    t1 = time.perf_counter()
                    mid = f"{base}__{method}__{variant}__{algo}"
                    Xtr = Xo_v.loc[ids_old_tr]
                    Xot = Xo_v.loc[ids_old_te]
                    Xab = Xa_v.loc[ids_ab]
                    Xrv = Xr_v.loc[ids_rev]
                    extra = {}
                    if algo == "catboost":
                        bi, n_it, n_iv = select_catboost_iterations(Xtr, y_old_tr, groups_tr)
                        model = make_catboost(seed=SEED, iterations=int(bi))
                        if use_weights:
                            model.fit(Xtr, y_old_tr, sample_weight=w_fit, verbose=False)
                        else:
                            model.fit(Xtr, y_old_tr, verbose=False)
                        path = MODELS / f"{mid}.cbm"
                        model.save_model(str(path))
                        extra = {"catboost_best_iteration": int(bi)}
                    elif algo == "random_forest":
                        model = make_rf()
                        if use_weights:
                            model.fit(Xtr, y_old_tr, rf__sample_weight=w_fit)
                        else:
                            model.fit(Xtr, y_old_tr)
                        path = MODELS / f"{mid}.joblib"
                        joblib.dump(model, path)
                    else:
                        model = make_logreg()
                        if use_weights:
                            model.fit(Xtr, y_old_tr, lr__sample_weight=w_fit)
                        else:
                            model.fit(Xtr, y_old_tr)
                        path = MODELS / f"{mid}.joblib"
                        joblib.dump(model, path)
                    base_info = {"model_id": mid, "base_feature_set": base, "method": method,
                                 "variant": variant, "model_kind": algo,
                                 "n_features": int(Xo_v.shape[1]), "threshold": THRESHOLD,
                                 "model_path": str(path.relative_to(ROOT)).replace("\\", "/")}
                    probs = {
                        "old75": np.asarray(model.predict_proba(Xot)[:, 1], dtype=float),
                        "absth90": np.asarray(model.predict_proba(Xab)[:, 1], dtype=float),
                        "reverse90": np.asarray(model.predict_proba(Xrv)[:, 1], dtype=float),
                    }
                    probs["absth30"] = probs["absth90"][pos30]
                    assert all(np.all(np.isfinite(p)) for p in probs.values())
                    for ts, yy in [("old75", y_old_te), ("absth90", y_ab),
                                   ("absth30", y_ab[pos30]), ("reverse90", y_rev)]:
                        r = make_metric_row(yy, probs[ts], base_info, ts)
                        r.update(extra)
                        r["elapsed_sec"] = round(time.perf_counter() - t1, 2)
                        metric_rows.append(r)
                    for ts, yy, pp, doms in [
                        ("absth90", y_ab, probs["absth90"], ab_dom),
                        ("reverse90", y_rev, probs["reverse90"], rev_dom),
                    ]:
                        for dom in DOMAINS:
                            mask = doms == dom
                            dm = binary_metrics(yy[mask], pp[mask], THRESHOLD)
                            dr = {**base_info, "test_set": ts, "domain": dom, **dm}
                            if len(set(yy[mask].tolist())) == 2:
                                ci = fast_bootstrap_ci(yy[mask], pp[mask], n_boot=1000)
                                for k in CI_METRICS:
                                    dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = ci[k]
                            domain_rows.append(dr)
                    for ts, yy, pp, ids in [("old75", y_old_te, probs["old75"], ids_old_te),
                                            ("absth90", y_ab, probs["absth90"], ids_ab),
                                            ("reverse90", y_rev, probs["reverse90"], ids_rev)]:
                        for sid, yv, pv in zip(ids, yy, pp):
                            pred_rows.append({
                                "model_id": mid, "base_feature_set": base, "method": method,
                                "variant": variant, "model_kind": algo, "test_set": ts,
                                "sample_id": sid, "label": int(yv), "prob": float(pv),
                                "pred": int(pv >= THRESHOLD),
                                "correct": int((pv >= THRESHOLD) == int(yv)),
                            })
                    model_meta[mid] = {**base_info, "feature_columns": list(Xo_v.columns),
                                       "uses_weights": use_weights, **extra}
                    n_done += 1
                    rec = [r for r in metric_rows if r["model_id"] == mid]
                    by = {r["test_set"]: r for r in rec}
                    print(f"[{n_done:02d}/{total_models}] {mid} "
                          f"old75={by['old75']['F1']:.3f} rev={by['reverse90']['F1']:.3f}/"
                          f"{by['reverse90']['ROC_AUC']:.3f} absth={by['absth90']['F1']:.3f} "
                          f"({time.perf_counter()-t1:.1f}s)", flush=True)
                    pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
                    pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
                    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
                    (MODELS / "model_metadata.json").write_text(
                        json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")
                    (RT / "feature_manifest.json").write_text(
                        json.dumps(feature_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics_df = pd.DataFrame(metric_rows)
    compact_cols = ["model_id", "base_feature_set", "method", "variant", "model_kind",
                    "n_features", "test_set", "n", "TP", "FP", "TN", "FN",
                    "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Brier"]
    metrics_df[compact_cols].to_csv(TABLES / "metrics_compact.csv", index=False)

    summary = {
        "experiment": "resid_trend_20261223",
        "train": {"n": len(ids_old_tr), "leak": int(y_old_tr.sum()), "benign": int((y_old_tr == 0).sum())},
        "tests": {"old75": len(ids_old_te), "absth90": len(ids_ab), "absth30": len(ids_ab30), "reverse90": len(ids_rev)},
        "variants": VARIANTS, "methods": METHODS,
        "bases": {b: len(cols) for b, cols in bases.items()},
        "rt_features": len(rt_cols),
        "n_models": int(metrics_df["model_id"].nunique()),
        "threshold": THRESHOLD, "n_boot": N_BOOT, "seed": SEED,
        "weight_diagnostics": weight_diag,
        "frozen_loadmatched_test45_untouched": True,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    for ts in ["old75", "absth90", "absth30", "reverse90"]:
        sub = metrics_df[metrics_df["test_set"] == ts]
        summary.setdefault("best_by_test_set", {})[ts] = {
            "best_F1": sub.sort_values("F1", ascending=False).iloc[0][
                ["model_id", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]].to_dict(),
            "best_ROC_AUC": sub.sort_values("ROC_AUC", ascending=False).iloc[0][
                ["model_id", "ROC_AUC"]].to_dict(),
            "best_PR_AUC": sub.sort_values("PR_AUC", ascending=False).iloc[0][
                ["model_id", "PR_AUC"]].to_dict(),
        }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
