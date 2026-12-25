# -*- coding: utf-8 -*-
"""Build corrected, auditable training-only load-even datasets from old153.

Important honesty point:
  old153 is NOT fully load-overlapping. We produce two corrected training-only
  datasets on the overlap/common-support region:
    1) OVERLAP_WEIGHTED: all 153 old153 scenarios with overlap weights on the
       9 pre-specified exogenous load covariates (common-support target).
    2) MATCHED_PAIR_SYNTHETIC: 68 leak scenarios + 68 nearest-neighbour matched
       benign copies (with replacement), equal synthetic row count per class.
  Every file is training-only and excludes old75/reverse90/ABSTH/test45 rows.
  The frozen load-matched 150 corpus is still incomplete and is not used here.

Also produces LOADSAFE feature lists (drop training features with |Spearman rho|
> 0.5 to any of the 9 workload covariates, computed on old153 only).
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist
from scipy.stats import spearmanr
from sklearn.linear_model import LogisticRegression
from sklearn.neighbors import NearestNeighbors
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
OUT = DATA / "load_even_20261223"
DS = OUT / "datasets"
DS.mkdir(parents=True, exist_ok=True)

# 9 pre-specified exogenous workload covariates (queue excluded: potential symptom)
W_RAW = [
    "total_alloc_mib", "total_requests_est",
    "alloc_rate_cv", "alloc_rate_peak_over_mean", "alloc_rate_late_early_ratio",
    "rps_cv", "rps_peak_over_mean", "rps_late_early_ratio", "conc_max",
]
W_COLS = [
    "w_log_alloc", "w_log_requests",
    "w_log_alloc_cv", "w_log_alloc_peak", "w_log_alloc_late_dev",
    "w_log_rps_cv", "w_log_rps_peak", "w_log_rps_late_dev", "w_conc_max",
]


def workload_matrix(prof: pd.DataFrame) -> pd.DataFrame:
    p = prof.copy()
    out = pd.DataFrame(index=p.index)
    out["w_log_alloc"] = np.log1p(p["total_alloc_mib"].astype(float))
    out["w_log_requests"] = np.log1p(p["total_requests_est"].astype(float))
    out["w_log_alloc_cv"] = np.log1p(p["alloc_rate_cv"].astype(float).clip(lower=0))
    out["w_log_alloc_peak"] = np.log1p(p["alloc_rate_peak_over_mean"].astype(float).clip(lower=0))
    out["w_log_alloc_late_dev"] = np.log1p(np.abs(p["alloc_rate_late_early_ratio"].astype(float) - 1.0))
    out["w_log_rps_cv"] = np.log1p(p["rps_cv"].astype(float).clip(lower=0))
    out["w_log_rps_peak"] = np.log1p(p["rps_peak_over_mean"].astype(float).clip(lower=0))
    out["w_log_rps_late_dev"] = np.log1p(np.abs(p["rps_late_early_ratio"].astype(float) - 1.0))
    out["w_conc_max"] = p["conc_max"].astype(float)
    return out[W_COLS]


def balance_metrics(W: pd.DataFrame, y: np.ndarray, w0: np.ndarray, w1: np.ndarray) -> dict:
    """Weighted balance metrics on standardized workload covariates."""
    mu = W.mean(0).to_numpy(float)
    sd = W.std(0).to_numpy(float) + 1e-12
    Z = (W.to_numpy(float) - mu) / sd
    w0 = np.asarray(w0, float); w1 = np.asarray(w1, float)
    A, B = Z[y == 0], Z[y == 1]
    e0, e1 = w0 / w0.sum(), w1 / w1.sum()
    m0, m1 = e0 @ A, e1 @ B
    v0 = e0 @ ((A - m0) ** 2)
    v1 = e1 @ ((B - m1) ** 2)
    smd = np.abs((m0 - m1) / np.sqrt((v0 + v1) / 2.0 + 1e-12))

    def wcdf(vals, ww, grid):
        order = np.argsort(vals)
        vals, ww = vals[order], ww[order]
        cw = np.cumsum(ww) / ww.sum()
        idx = np.searchsorted(vals, grid, side="right") - 1
        out = np.zeros(len(grid))
        m = idx >= 0
        out[m] = cw[idx[m]]
        return out

    ks = []
    for j in range(Z.shape[1]):
        grid = np.unique(np.r_[A[:, j], B[:, j]])
        ks.append(float(np.max(np.abs(wcdf(A[:, j], e0, grid) - wcdf(B[:, j], e1, grid)))))
    energy = (2.0 * (e0 @ cdist(A, B) @ e1)
              - (e0 @ cdist(A, A) @ e0) - (e1 @ cdist(B, B) @ e1))
    return {
        "n_benign": int(len(A)), "n_leak": int(len(B)),
        "ess_benign": float(w0.sum() ** 2 / (w0 ** 2).sum()),
        "ess_leak": float(w1.sum() ** 2 / (w1 ** 2).sum()),
        "weight_mean_benign": float(w0.mean()), "weight_mean_leak": float(w1.mean()),
        "weight_min_benign": float(w0.min()), "weight_max_benign": float(w0.max()),
        "weight_min_leak": float(w1.min()), "weight_max_leak": float(w1.max()),
        "max_abs_smd": float(np.max(smd)), "median_abs_smd": float(np.median(smd)),
        "max_ks": float(np.max(ks)), "median_ks": float(np.median(ks)),
        "energy_distance": float(energy),
        "smd": {c: float(v) for c, v in zip(W.columns, smd)},
        "ks": {c: float(v) for c, v in zip(W.columns, ks)},
    }


def main():
    t0 = time.perf_counter()
    prof_all = pd.read_csv(OUT / "workload_profiles_all_corpora.csv")
    prof_old = prof_all[prof_all["corpus"] == "old228"].set_index("sample_id")
    ids_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_te = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))
    assert not (set(ids_tr) & ids_te)
    prof = prof_old.loc[ids_tr].copy()
    y = prof["label"].astype(int).to_numpy()
    W = workload_matrix(prof)
    W.to_csv(OUT / "old153_workload_matrix_W9.csv")
    (OUT / "workload_spec.json").write_text(json.dumps({
        "raw_fields": W_RAW, "derived_columns": W_COLS,
        "excluded_symptom_fields": ["queue_mean", "queue_p90", "queue_max", "queue_cv", "queue_peak_over_mean", "queue_late_early_ratio"],
        "rationale": "queue can be affected by GC pauses/leak backlog; balance only exogenous workload and check queue as robustness audit",
        "train_ids_n": len(ids_tr), "test_ids_never_used": True,
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- raw balance ----
    raw_metrics = balance_metrics(W, y, np.ones((y == 0).sum()), np.ones((y == 1).sum()))

    # ---- overlap weights (logistic propensity on W9 degree-2, C=1) ----
    Xw = W.to_numpy(float)
    y_ben = (y == 0).astype(int)
    pipe = make_pipeline(PolynomialFeatures(2, include_bias=False), StandardScaler(),
                         LogisticRegression(C=1.0, max_iter=5000, class_weight="balanced"))
    pipe.fit(Xw, y)  # label=1 prevalence ~0.44; predict prob of leak
    e = pipe.predict_proba(Xw)[:, 1]
    # overlap weights: benign (label0) weight=e, leak (label1) weight=1-e
    ow = np.where(y == 1, 1.0 - e, e)
    w_ov = ow.copy()
    for c in (0, 1):
        m = y == c
        w_ov[m] = w_ov[m] / w_ov[m].mean()  # class mean 1; retains original class sizes
    ov_metrics = balance_metrics(W, y, w_ov[y == 0], w_ov[y == 1])
    weights_df = pd.DataFrame({
        "sample_id": prof.index.astype(str), "label": y,
        "propensity_leak_e": e, "overlap_raw_weight": ow, "sample_weight": w_ov,
        "source_split": "old_train153",
    })
    weights_df.to_csv(OUT / "overlap_weights_old153.csv", index=False)

    # ---- nearest-neighbour matched-pair synthetic dataset (W9) ----
    Z = (Xw - Xw.mean(0)) / (Xw.std(0) + 1e-12)
    ib = np.where(y == 0)[0]; il = np.where(y == 1)[0]
    nn = NearestNeighbors(n_neighbors=1).fit(Z[ib])
    dist, idx = nn.kneighbors(Z[il])
    matched_benign = ib[idx[:, 0]]
    match_rows = []
    for k, li in enumerate(il):
        bi = int(matched_benign[k])
        match_rows.append({
            "pair_id": f"match_{k:03d}",
            "leak_sample_id": str(prof.index[li]),
            "benign_source_id": str(prof.index[bi]),
            "workload_distance_W9": float(dist[k, 0]),
        })
    match_df = pd.DataFrame(match_rows)
    match_df.to_csv(OUT / "matched_pairs_old153_W9.csv", index=False)
    # compute actual balance: matched benign W vs leak W (equal row counts)
    Wm_ben = W.iloc[matched_benign].reset_index(drop=True)
    Wm_leak = W.iloc[il].reset_index(drop=True)
    Wm = pd.concat([Wm_ben, Wm_leak], ignore_index=True)
    ym = np.r_[np.zeros(len(Wm_ben), int), np.ones(len(Wm_leak), int)]
    matched_metrics = balance_metrics(Wm, ym, np.ones(len(Wm_ben)), np.ones(len(Wm_leak)))
    matched_metrics["match_distance_median"] = float(np.median(dist[:, 0]))
    matched_metrics["match_distance_p90"] = float(np.quantile(dist[:, 0], 0.9))
    matched_metrics["match_distance_max"] = float(np.max(dist[:, 0]))
    matched_metrics["n_unique_benign_sources"] = int(len(set(matched_benign.tolist())))

    # ---- feature matrices / load-safe filtering ----
    fs = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    bases = {
        "NO_LOAD_GC": fs["feature_sets"]["NO_LOAD_GC"]["columns"],
        "RETENTION_STRICT": fs["feature_sets"]["RETENTION_STRICT"]["columns"],
    }
    # verify direct load not in these bases
    direct_load = set(fs["blocks"]["direct_load"])
    for b, cols in bases.items():
        assert not (set(cols) & direct_load), (b, sorted(set(cols) & direct_load)[:5])

    # compute load correlation on old153 for each base column, each W9
    load_corr_rows = []
    for b, cols in bases.items():
        for c in cols:
            x = pd.to_numeric(old.loc[ids_tr, c], errors="coerce").to_numpy(float)
            vals = []
            for wc in W_COLS:
                ww = W[wc].to_numpy(float)
                m = np.isfinite(x)
                if m.sum() >= 10 and np.std(x[m]) > 0 and np.std(ww[m]) > 0:
                    vals.append((abs(float(spearmanr(x[m], ww[m]).statistic)), wc))
            if vals:
                mx, mw = max(vals, key=lambda z: z[0])
            else:
                mx, mw = np.nan, ""
            load_corr_rows.append({"base": b, "feature": c, "max_abs_spearman_W9": mx, "max_covariate": mw})
    lc = pd.DataFrame(load_corr_rows)
    lc.to_csv(OUT / "feature_load_correlations_old153.csv", index=False)
    loadsafe_bases = {}
    for b, cols in bases.items():
        sub = lc[lc["base"] == b]
        dropped = sorted(sub.loc[sub["max_abs_spearman_W9"] > 0.5, "feature"].tolist())
        kept = [c for c in cols if c not in set(dropped)]
        loadsafe_bases[b + "_LOADSAFE"] = kept
        print(f"{b}: {len(cols)} cols, drop>{0.5} = {len(dropped)}, kept {len(kept)}", flush=True)
    all_bases = {**bases, **loadsafe_bases}
    (OUT / "feature_sets_load_even.json").write_text(json.dumps({
        "threshold_note": "LOADSAFE drops base features with |Spearman rho| > 0.5 to any W9 workload covariate on old153 only (no labels/tests used).",
        "bases": {k: {"n_features": len(v), "columns": v} for k, v in all_bases.items()},
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- build datasets ----
    ids_all = old.index.astype(str).tolist()
    # mapping sid -> position in ids_all/order prof/old
    X_old = old.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    # ensure unified order matches prof order
    prof_ids = prof.index.astype(str).tolist()
    assert prof_ids == [i for i in ids_all if i in set(prof_ids)], "order mismatch"
    assert set(prof_ids) == set(ids_tr)
    label_map = prof["label"].astype(int).to_dict()

    # 1) OVERLAP_WEIGHTED: old153 rows
    for b, cols in all_bases.items():
        d = X_old.loc[prof_ids, cols].reset_index()
        d.rename(columns={d.columns[0]: "sample_id"}, inplace=True)
        d.insert(0, "corpus", "old_train153_overlap_weighted")
        d.insert(1, "split", "train_only")
        d.insert(2, "label", [int(label_map[s]) for s in prof_ids])
        d["sample_weight"] = weights_df.set_index("sample_id").loc[prof_ids, "sample_weight"].to_numpy(float)
        d["propensity_leak_e"] = weights_df.set_index("sample_id").loc[prof_ids, "propensity_leak_e"].to_numpy(float)
        path = DS / f"OVERLAP_WEIGHTED__{b}.csv.gz"
        d.to_csv(path, index=False, compression="gzip")

    # 2) MATCHED_PAIR_SYNTHETIC: 68 leak + 68 matched benign copies
    matched_rows = []
    for k, li in enumerate(il):
        bi = int(matched_benign[k])
        sid_l = prof_ids[li]; sid_b = prof_ids[bi]
        matched_rows.append((f"match_{k:03d}_leak", sid_l, f"match_{k:03d}", 1, float(dist[k, 0])))
        matched_rows.append((f"match_{k:03d}_benign", sid_b, f"match_{k:03d}", 0, float(dist[k, 0])))
    mdf = pd.DataFrame(matched_rows, columns=["synthetic_id", "source_sample_id", "pair_id", "label", "workload_distance_W9"])
    for b, cols in all_bases.items():
        Xs = X_old.loc[mdf["source_sample_id"], cols].reset_index(drop=True)
        d = pd.concat([mdf[["synthetic_id", "source_sample_id", "pair_id", "label", "workload_distance_W9"]].reset_index(drop=True), Xs], axis=1)
        d.insert(0, "corpus", "old_train153_matched_pair_synthetic")
        d.insert(1, "split", "train_only_synthetic")
        path = DS / f"MATCHED_PAIR_SYNTHETIC__{b}.csv.gz"
        d.to_csv(path, index=False, compression="gzip")

    # ---- manifest / audit ----
    manifest = {
        "created_utc": pd.Timestamp.utcnow().isoformat(),
        "source_train_ids": len(ids_tr),
        "old75_ids_excluded": True, "frozen_test45_excluded": True,
        "workload_covariates_W9": W_COLS,
        "raw_old153_balance": raw_metrics,
        "overlap_weighted_balance": ov_metrics,
        "matched_pair_synthetic_balance": matched_metrics,
        "weights_file": "overlap_weights_old153.csv",
        "matched_pairs_file": "matched_pairs_old153_W9.csv",
        "feature_bases": {k: len(v) for k, v in all_bases.items()},
        "loadsafe_dropped_features": {k.replace("_LOADSAFE", ""): sorted(set(bases[k.replace("_LOADSAFE", "")]) - set(v))
                                      for k, v in loadsafe_bases.items()},
        "datasets_are_provisional_common_support_only": True,
        "honesty_note": "old153 does not cover the full load space of both classes; exact full-distribution equality cannot be proven by reweighting/resampling old153. These datasets are training-only common-support corrections. Definitive load-matched training must use lm150_train105 after 150/150 validation (currently incomplete).",
    }
    (OUT / "dataset_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "balance_metrics.json").write_text(json.dumps({
        "raw_old153": raw_metrics, "overlap_weighted": ov_metrics, "matched_pair_synthetic": matched_metrics,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({
        "raw": {k: raw_metrics[k] for k in ["max_abs_smd", "max_ks", "energy_distance"]},
        "overlap": {k: ov_metrics[k] for k in ["ess_benign", "ess_leak", "max_abs_smd", "max_ks", "energy_distance"]},
        "matched": {k: matched_metrics[k] for k in ["n_benign", "n_leak", "max_abs_smd", "max_ks", "energy_distance", "match_distance_median", "match_distance_max", "n_unique_benign_sources"]},
    }, ensure_ascii=False, indent=2), flush=True)
    print("built datasets in", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
