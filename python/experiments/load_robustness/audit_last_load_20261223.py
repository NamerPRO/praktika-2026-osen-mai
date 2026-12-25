# -*- coding: utf-8 -*-
"""Audit workload balance of the 72-model resid_trend_20261223 experiment.

Recomputes which datasets actually used load balancing, balance metrics on the
9 predefined exogenous workload covariates, and feature-level load correlations
on old153. Also audits the new load_even_20261223 datasets.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import rankdata

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT / "src"))

from load_correction_experiment_20261222 import (  # noqa: E402
    BASES, METHODS, scale_columns, fit_residualizer, SEED,
)

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
LC = DATA / "load_correction_20261222"
RT = DATA / "resid_trend_20261223"
LE = DATA / "load_even_20261223"
OUT = ROOT / "reports" / "tables" / "load_even_audit_20261223"
OUT.mkdir(parents=True, exist_ok=True)


def _rank_valid(x: np.ndarray, y: np.ndarray):
    m = np.isfinite(x) & np.isfinite(y)
    if m.sum() < 10 or np.std(x[m]) < 1e-12 or np.std(y[m]) < 1e-12:
        return np.nan
    rx = rankdata(x[m]); ry = rankdata(y[m])
    return float(np.corrcoef(rx, ry)[0, 1])


def feature_load_summary(X: pd.DataFrame, W: pd.DataFrame, load_cols: list[str]):
    """For each feature, max |Spearman| with load covariates; return summary + rows."""
    n = len(X)
    corr_mat = np.full((X.shape[1], len(load_cols)), np.nan)
    for j, c in enumerate(X.columns):
        x = pd.to_numeric(X[c], errors="coerce").to_numpy(float)
        for k, lc in enumerate(load_cols):
            corr_mat[j, k] = _rank_valid(x, W[lc].to_numpy(float))
    maxabs = np.nanmax(np.abs(corr_mat), axis=1)
    finite = np.isfinite(maxabs)
    arg = []
    for j in range(X.shape[1]):
        if not finite[j]:
            arg.append("")
        else:
            arg.append(load_cols[int(np.nanargmax(np.abs(corr_mat[j])))])
    rows = pd.DataFrame({"feature": X.columns, "max_abs_spearman_load": maxabs, "argmax_load_col": arg})
    summary = {
        "n_features": int(X.shape[1]),
        "n_with_finite_corr": int(finite.sum()),
        "n_gt_0.5": int((maxabs > 0.5).sum()),
        "n_gt_0.7": int((maxabs > 0.7).sum()),
        "frac_gt_0.5": float((maxabs > 0.5).mean()),
        "median_abs_rho": float(np.nanmedian(maxabs)),
        "p90_abs_rho": float(np.nanquantile(maxabs, 0.9)),
        "max_abs_rho": float(np.nanmax(maxabs)),
    }
    return summary, rows


def main():
    t0 = time.perf_counter()
    prof_all = pd.read_csv(LE / "workload_profiles_all_corpora.csv")
    prof = prof_all[(prof_all.corpus == "old228") & (prof_all.split == "old_train153")].set_index("sample_id")
    ids_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_te = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))
    prof = prof.loc[ids_tr]
    y = prof["label"].astype(int).to_numpy()
    W = pd.read_csv(LE / "old153_workload_matrix_W9.csv", index_col=0).loc[ids_tr]
    W_COLS = list(W.columns)

    # reuse balance metrics from builder
    from build_load_even_datasets_20261223 import balance_metrics  # noqa: E402
    raw_metrics = balance_metrics(W, y, np.ones((y == 0).sum()), np.ones((y == 1).sum()))

    # previous weights
    pw = pd.read_csv(LC / "weights_old153.csv").set_index("sample_id").loc[ids_tr]
    w_prev = pw["weight"].to_numpy(float)
    prev_metrics = balance_metrics(W, y, w_prev[y == 0], w_prev[y == 1])

    # metadata from last experiment
    meta = json.loads((ROOT / "models/resid_trend_20261223/model_metadata.json").read_text(encoding="utf-8"))
    m = pd.read_csv(ROOT / "reports/tables/resid_trend_20261223/metrics_all_models.csv")

    fs = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    work_old = pd.read_csv(LC / "work_descriptors_old228.csv").set_index("sample_id").loc[ids_tr]
    rt = pd.read_csv(RT / "resid_trend_features_all_corpora.csv.gz").set_index("sample_id").loc[ids_tr]
    rt_cols = [c for c in rt.columns if c.startswith("rt_")]

    audit_cfg_rows = []
    feature_rows = []
    for base in BASES:
        cols = fs["feature_sets"][base]["columns"]
        scols = scale_columns(cols)
        Xo = old.loc[ids_tr, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        transform_resid, resid_info, resid_params = fit_residualizer(Xo, work_old)
        for method in METHODS:
            if method in ("NORM_ALLOC", "NORM_ALLOC_WEIGHT"):
                Xt = Xo.copy(); Xt[scols] = Xo[scols].div(work_old["total_alloc_mib"], axis=0) * 1000.0
            elif method == "NORM_RPS":
                Xt = Xo.copy(); Xt[scols] = Xo[scols].div(work_old["total_requests_est"], axis=0) * 1000.0
            elif method == "RESID_LOAD":
                Xt = transform_resid(Xo, work_old)
            else:
                Xt = Xo.copy()
            use_w = method in ("WEIGHT_LOAD", "NORM_ALLOC_WEIGHT")
            for variant in ("NO_RT", "RT"):
                Xv = pd.concat([Xt.reset_index(drop=True), rt[rt_cols].reset_index(drop=True)], axis=1) if variant == "RT" else Xt.copy()
                Xv.index = ids_tr
                assert len(Xv.columns) == len(set(Xv.columns))
                # direct load check: base columns vs direct_load block
                direct_in = sorted(set(cols) & set(fs["blocks"]["direct_load"]))
                fsum, frows = feature_load_summary(Xv, W, W_COLS)
                frows["base"] = base; frows["method"] = method; frows["variant"] = variant
                feature_rows.append(frows)
                sub = m[(m.base_feature_set == base) & (m.method == method) & (m.variant == variant)]
                cfg = {
                    "base": base, "method": method, "variant": variant,
                    "n_models": int(sub.model_id.nunique()),
                    "n_features": int(Xv.shape[1]),
                    "uses_weights": bool(use_w),
                    "direct_load_features_in_matrix": int(len(direct_in)),
                    "weight_type": "previous entropy weights on log(total_alloc,total_requests)" if use_w else "none",
                }
                bm = prev_metrics if use_w else raw_metrics
                cfg.update({
                    "balance_max_abs_smd_W9": bm["max_abs_smd"],
                    "balance_max_ks_W9": bm["max_ks"],
                    "balance_energy_W9": bm["energy_distance"],
                    "ess_benign": bm["ess_benign"], "ess_leak": bm["ess_leak"],
                })
                cfg.update({f"feat_{k}": v for k, v in fsum.items() if k != "n_features"})
                audit_cfg_rows.append(cfg)
                print(f"{base} {method} {variant}: models={cfg['n_models']} weights={use_w} "
                      f"feat_rho>.5={fsum['n_gt_0.5']}/{fsum['n_features']} max={fsum['max_abs_rho']:.2f}", flush=True)

    cfgdf = pd.DataFrame(audit_cfg_rows)
    cfgdf.to_csv(OUT / "audit_last_72_configs.csv", index=False)
    feat_df = pd.concat(feature_rows, ignore_index=True)
    feat_df.to_csv(OUT / "feature_load_correlations_by_config.csv", index=False)
    # model-level audit merged
    mod = m.merge(cfgdf[["base", "method", "variant", "uses_weights", "weight_type",
                         "balance_max_abs_smd_W9", "balance_max_ks_W9", "balance_energy_W9",
                         "feat_n_gt_0.5", "feat_max_abs_rho"]],
                  left_on=["base_feature_set", "method", "variant"], right_on=["base", "method", "variant"], how="left")
    mod.to_csv(OUT / "audit_last_72_models_with_load_per_test.csv", index=False)
    mod.drop_duplicates("model_id").to_csv(OUT / "audit_last_72_models_with_load.csv", index=False)

    # new datasets audit
    ov_w = pd.read_csv(LE / "overlap_weights_old153.csv").set_index("sample_id").loc[ids_tr]
    w_ov = ov_w["sample_weight"].to_numpy(float)
    new_ov = balance_metrics(W, y, w_ov[y == 0], w_ov[y == 1])
    mp = pd.read_csv(LE / "matched_pairs_old153_W9.csv")
    # reconstruct matched W balance using mapping
    W_leak = W.loc[mp["leak_sample_id"]].reset_index(drop=True)
    W_ben = W.loc[mp["benign_source_id"]].reset_index(drop=True)
    Wm = pd.concat([W_ben, W_leak], ignore_index=True)
    ym = np.r_[np.zeros(len(W_ben), int), np.ones(len(W_leak), int)]
    new_mp = balance_metrics(Wm, ym, np.ones(len(W_ben)), np.ones(len(W_leak)))

    # loadmatched status counts (no test features read)
    manifest = pd.read_csv(DATA / "loadmatched150_split_20261222/split_manifest_150.csv")
    proof = next(p for p in ROOT.parent.parent.iterdir() if p.is_dir() and (p / "runs" / "v10_batches").exists())
    found = set()
    for d in sorted((proof / "runs/v10_batches").iterdir()):
        if d.is_dir() and d.name.startswith("col_absth_loadmatched_20261222_w"):
            for p in d.iterdir():
                if p.is_dir() and (p / "bundle.json").exists():
                    try:
                        b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
                        found.add(str(b.get("scenarioId")))
                    except Exception:
                        pass
    finished_ids = set(manifest.loc[manifest.scenario_id.astype(str).isin(found), "scenario_id"].astype(str))
    lm_status = {
        "manifest_n": int(len(manifest)),
        "bundles_found_total": int(len(found)),
        "train_completed": int((manifest.split == "train").astype(int).mul(manifest.scenario_id.astype(str).isin(found)).sum()),
        "train_total": int((manifest.split == "train").sum()),
        "test_completed_count_not_used": int((manifest.split == "test").astype(int).mul(manifest.scenario_id.astype(str).isin(found)).sum()),
        "test_total": int((manifest.split == "test").sum()),
        "gate_150_150_passed": bool(len(found) >= 150 and (manifest.scenario_id.astype(str).isin(found)).all()),
        "training_dataset_built": False,
        "reason": "150/150 validation gate not passed; frozen test45 not used.",
    }
    (LE / "loadmatched150_status.json").write_text(json.dumps(lm_status, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "audit_datetime_utc": pd.Timestamp.now("UTC").isoformat(),
        "last_experiment": "resid_trend_20261223",
        "last_experiment_models": int(m.model_id.nunique()),
        "weighted_models": int(cfgdf.loc[cfgdf.uses_weights, "n_models"].sum()),
        "unweighted_models": int(cfgdf.loc[~cfgdf.uses_weights, "n_models"].sum()),
        "configs_n": int(len(cfgdf)),
        "weighted_configs_n": int(cfgdf.uses_weights.sum()),
        "unweighted_configs_n": int((~cfgdf.uses_weights).sum()),
        "raw_old153_balance_W9": raw_metrics,
        "previous_WEIGHT_LOAD_balance_W9": prev_metrics,
        "new_OVERLAP_WEIGHTED_balance_W9": new_ov,
        "new_MATCHED_PAIR_SYNTHETIC_balance_W9": new_mp,
        "loadmatched150_status": lm_status,
        "conclusion_cannot_prove": True,
    }
    (OUT / "audit_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ["last_experiment_models", "weighted_models", "unweighted_models",
                                               "weighted_configs_n", "unweighted_configs_n", "loadmatched150_status"]}, ensure_ascii=False, indent=2))
    print("raw", {k: round(raw_metrics[k], 3) for k in ["max_abs_smd", "max_ks", "energy_distance"]})
    print("prev_weights", {k: round(prev_metrics[k], 3) for k in ["ess_benign", "ess_leak", "max_abs_smd", "max_ks", "energy_distance"]})
    print("new_overlap", {k: round(new_ov[k], 3) for k in ["ess_benign", "ess_leak", "max_abs_smd", "max_ks", "energy_distance"]})
    print("new_matched", {k: round(new_mp[k], 3) for k in ["max_abs_smd", "max_ks", "energy_distance"]})
    print("audit done", round(time.perf_counter() - t0, 1), "s")


if __name__ == "__main__":
    main()
