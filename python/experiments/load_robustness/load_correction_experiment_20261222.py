# -*- coding: utf-8 -*-
"""Synthetic load-correction experiment (old153 train; tests old75/ABSTH90/ABSTH30/reverse90).

Methods (applied to base feature sets NO_LOAD_GC and RETENTION_STRICT):
  BASE                : no correction
  NORM_ALLOC          : row-wise / total_alloc_mib (per 1000 MiB) for scale-dependent series features only
  NORM_RPS            : row-wise / total_requests_est (per 1000 requests) for same scale-dependent features
  WEIGHT_LOAD         : entropy-balanced sample weights on old153 so benign/leak log(work) means match
  RESID_LOAD          : per-feature residual after Ridge(degree-2 polynomial of log work) fitted on old153 only
  NORM_ALLOC_WEIGHT   : NORM_ALLOC + WEIGHT_LOAD

No labels or test data used to compute transformations/weights. Frozen load-matched test45 untouched.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import logsumexp
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from evaluation.metrics import binary_metrics  # noqa: E402
from models import make_catboost, make_random_forest  # noqa: E402

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
LC = DATA / "load_correction_20261222"
DATASETS = LC / "datasets"
MODELS = ROOT / "models" / "load_correction_20261222"
TABLES = ROOT / "reports" / "tables" / "load_correction_20261222"
DATASETS.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
CI_METRICS = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
DOMAINS = ["heap", "metaspace", "native"]
BASES = ["NO_LOAD_GC", "RETENTION_STRICT"]
METHODS = ["BASE", "NORM_ALLOC", "NORM_RPS", "WEIGHT_LOAD", "RESID_LOAD", "NORM_ALLOC_WEIGHT"]
SCALE_PREFIXES = ("h_", "old_", "ms_", "cont_", "db_", "cls_")
SCALE_SUFFIXES = ("_start", "_end", "_min", "_max", "_delta", "_late_delta", "_range", "_std",
                  "_early_med", "_late_med", "_slope_per_min", "_slope_over_window", "_last")


def _fast_ap(yy, pp):
    order = np.argsort(-pp, kind="mergesort")
    ys, ps = yy[order], pp[order]
    n = len(ys)
    cuts = np.r_[np.flatnonzero(np.diff(ps) != 0), n - 1]
    tp = np.cumsum(ys)[cuts]
    n_pred = (cuts + 1).astype(float)
    prec = np.divide(tp, n_pred, out=np.zeros_like(tp, dtype=float), where=n_pred > 0)
    total_pos = float(ys.sum())
    if total_pos <= 0:
        return float("nan")
    rec = tp / total_pos
    prev = np.r_[0.0, rec[:-1]]
    return float(np.sum((rec - prev) * prec))


def _fast_metrics(yy, pp, threshold=0.5):
    pred = pp >= threshold
    pos = yy == 1
    neg = ~pos
    tp = int(np.sum(pred & pos))
    fp = int(np.sum(pred & neg))
    fn = int(np.sum(~pred & pos))
    tn = int(np.sum(~pred & neg))
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) > 0 else 0.0
    npos, nneg = int(pos.sum()), int(neg.sum())
    order = np.argsort(pp, kind="mergesort")
    ranks = np.empty(len(pp), dtype=float)
    s = pp[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    auc = (ranks[pos].sum() - npos * (npos + 1) / 2.0) / (npos * nneg) if npos and nneg else float("nan")
    brier = float(np.mean((pp - yy) ** 2))
    return {"F1": float(f1), "PR_AUC": float(_fast_ap(yy, pp)), "ROC_AUC": float(auc),
            "TPR": float(tpr), "FPR": float(fpr), "Precision": float(prec),
            "Recall": float(tpr), "Brier": float(brier)}


def fast_bootstrap_ci(y, p, n_boot=N_BOOT, seed=BOOT_SEED, metrics=None):
    wanted = metrics or CI_METRICS
    if len(set(np.asarray(y).tolist())) < 2:
        return {k: (float("nan"), float("nan")) for k in wanted}
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    vals = {k: [] for k in wanted}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos, size=len(pos), replace=True),
                              rng.choice(neg, size=len(neg), replace=True)])
        m = _fast_metrics(y[idx], p[idx])
        for k in wanted:
            if np.isfinite(m[k]):
                vals[k].append(float(m[k]))
    out = {}
    for k in wanted:
        arr = np.asarray(vals[k], dtype=float)
        out[k] = ((float(np.quantile(arr, 0.025)), float(np.quantile(arr, 0.975)))
                  if len(arr) else (float("nan"), float("nan")))
    return out


def select_catboost_iterations(X, y, groups, seed=SEED):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    picked = None
    for itr, iva in sgkf.split(X, y, groups):
        if len(np.unique(y[itr])) == 2 and len(np.unique(y[iva])) == 2:
            picked = (itr, iva)
            break
    assert picked is not None
    itr, iva = picked
    m = make_catboost(seed=seed, iterations=300, early_stopping_rounds=40)
    m.fit(X.iloc[itr], y[itr], eval_set=(X.iloc[iva], y[iva]), verbose=False)
    bi = int(m.get_best_iteration() or 0)
    if bi <= 0:
        bi = 300
    return max(20, min(bi, 300)), int(len(itr)), int(len(iva))


def make_rf():
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([("prep", prep), ("rf", make_random_forest(seed=SEED))])


def make_logreg():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
        ("lr", LogisticRegression(C=0.1, max_iter=3000, class_weight="balanced", random_state=SEED)),
    ])


def eval_row(y, prob, base, test_set):
    m = binary_metrics(y, prob, THRESHOLD)
    ci = fast_bootstrap_ci(np.asarray(y, int), np.asarray(prob, float))
    row = {**base, "test_set": test_set, **m}
    for k in CI_METRICS:
        row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    return row


def scale_columns(cols):
    out = []
    for c in cols:
        if not c.startswith(SCALE_PREFIXES):
            continue
        if not any(c.endswith(s) for s in SCALE_SUFFIXES):
            continue
        if any(x in c for x in ("old_samples_", "_share", "_frac", "_rel", "_ratio", "_pct")):
            continue
        out.append(c)
    return out


def load_design(work: pd.DataFrame) -> np.ndarray:
    z1 = np.log1p(work["total_alloc_mib"].to_numpy(float))
    z2 = np.log1p(work["total_requests_est"].to_numpy(float))
    return np.column_stack([z1, z2, z1 * z1, z1 * z2, z2 * z2])


def entropy_weights_on_train(work_tr: pd.DataFrame, y_tr: np.ndarray):
    """Match class weighted means of log(work) to the midpoint of class means; minimal KL weights."""
    Z = np.column_stack([np.log1p(work_tr["total_alloc_mib"].to_numpy(float)),
                         np.log1p(work_tr["total_requests_est"].to_numpy(float))])
    target = 0.5 * (Z[y_tr == 0].mean(0) + Z[y_tr == 1].mean(0))
    weights = np.ones(len(y_tr), dtype=float)

    def solve(Zc, t):
        def obj(lam):
            return logsumexp(Zc @ lam) - lam @ t
        def grad(lam):
            s = Zc @ lam
            p = np.exp(s - logsumexp(s))
            return p @ Zc - t
        res = minimize(obj, np.zeros(Zc.shape[1]), jac=grad, method="L-BFGS-B",
                       options={"maxiter": 2000, "ftol": 1e-14, "gtol": 1e-10})
        s = Zc @ res.x
        p = np.exp(s - logsumexp(s))
        wc = p * len(Zc)
        achieved = p @ Zc
        return wc, res.success, achieved

    for c in (0, 1):
        wc, ok, achieved = solve(Z[y_tr == c], target)
        assert ok
        weights[y_tr == c] = wc
    # per-class mean 1 (keeps original class ratio as in old153)
    for c in (0, 1):
        weights[y_tr == c] /= weights[y_tr == c].mean()
    diag = {
        "n": int(len(y_tr)), "ess": float(weights.sum() ** 2 / (weights ** 2).sum()),
        "weight_min": float(weights.min()), "weight_median": float(np.median(weights)),
        "weight_max": float(weights.max()),
        "target_log_alloc_mean": float(target[0]), "target_log_requests_mean": float(target[1]),
        "unweighted_log_alloc_b/l": [float(Z[y_tr == 0, 0].mean()), float(Z[y_tr == 1, 0].mean())],
        "weighted_log_alloc_b/l": [float(np.average(Z[y_tr == 0, 0], weights=weights[y_tr == 0])),
                                    float(np.average(Z[y_tr == 1, 0], weights=weights[y_tr == 1]))],
        "unweighted_log_requests_b/l": [float(Z[y_tr == 0, 1].mean()), float(Z[y_tr == 1, 1].mean())],
        "weighted_log_requests_b/l": [float(np.average(Z[y_tr == 0, 1], weights=weights[y_tr == 0])),
                                       float(np.average(Z[y_tr == 1, 1], weights=weights[y_tr == 1]))],
    }
    return weights, diag


def fit_residualizer(Xtr: pd.DataFrame, work_tr: pd.DataFrame):
    """Fit per-feature Ridge on degree-2 log-work design (old153 only); return transformer function + info."""
    D = load_design(work_tr)
    scaler = StandardScaler().fit(D)
    Ds = scaler.transform(D)
    params = []
    for j, c in enumerate(Xtr.columns):
        y = pd.to_numeric(Xtr[c], errors="coerce").to_numpy(float)
        m = np.isfinite(y)
        if m.sum() >= 20:
            ym, ys = float(y[m].mean()), float(y[m].std())
            if ys > 1e-12:
                yy = (y[m] - ym) / ys
                ridge = Ridge(alpha=1.0, fit_intercept=True).fit(Ds[m], yy)
                params.append({"col": c, "mean": ym, "std": ys, "coef": ridge.coef_.tolist(),
                               "intercept": float(ridge.intercept_), "n_fit": int(m.sum())})
            else:
                params.append({"col": c, "mean": ym, "std": ys, "coef": [0.0] * Ds.shape[1],
                               "intercept": 0.0, "n_fit": int(m.sum())})
        else:
            finite = y[m]
            med = float(np.median(finite)) if len(finite) else 0.0
            params.append({"col": c, "mean": med, "std": 1.0, "coef": [0.0] * Ds.shape[1],
                           "intercept": 0.0, "n_fit": int(m.sum()), "fallback_center": True})

    def transform(X: pd.DataFrame, work: pd.DataFrame) -> pd.DataFrame:
        Dn = scaler.transform(load_design(work))
        out = pd.DataFrame(index=X.index, columns=X.columns, dtype=float)
        for j, p in enumerate(params):
            y = pd.to_numeric(X[p["col"]], errors="coerce").to_numpy(float)
            pred = p["intercept"] + Dn @ np.asarray(p["coef"], dtype=float)
            res = (y - p["mean"]) / (p["std"] if p["std"] > 1e-12 else 1.0) - pred
            res[~np.isfinite(y)] = np.nan
            out.iloc[:, j] = res
        return out
    return transform, {
        "model": "per-feature Ridge(alpha=1.0) on standardized degree-2 poly of log1p(total_alloc_mib), log1p(total_requests_est)",
        "fit_rows": "old153 only", "n_features": len(params),
        "n_fit_min": int(min(p["n_fit"] for p in params)),
        "n_features_below_20_fit": int(sum(1 for p in params if p["n_fit"] < 20)),
        "design_scaler_mean": scaler.mean_.tolist(), "design_scaler_scale": scaler.scale_.tolist(),
        "params_file": str((LC / "residualizer_params.json").relative_to(ROOT)).replace("\\", "/"),
    }, params


def main():
    t0 = time.perf_counter()
    fs_info = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    bases = {b: fs_info["feature_sets"][b]["columns"] for b in BASES}
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")
    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    ids_old_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_old_te = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab30 = json.loads((SPLIT / "absth_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rev = rev_svc.index.astype(str).tolist()

    work_files = {
        "old": LC / "work_descriptors_old228.csv",
        "absth": LC / "work_descriptors_absth90.csv",
        "reverse": LC / "work_descriptors_reverse90.csv",
    }
    work_old = pd.read_csv(work_files["old"]).set_index("sample_id").loc[old.index.astype(str)]
    work_ab = pd.read_csv(work_files["absth"]).set_index("sample_id").loc[ab.index.astype(str)]
    work_rev = pd.read_csv(work_files["reverse"]).set_index("sample_id").loc[rev.index.astype(str)]
    assert (work_old[["total_alloc_mib", "total_requests_est"]] > 0).all().all()
    assert (work_ab[["total_alloc_mib", "total_requests_est"]] > 0).all().all()
    assert (work_rev[["total_alloc_mib", "total_requests_est"]] > 0).all().all()

    y_old_tr = old_svc.loc[ids_old_tr, "label"].to_numpy(int)
    y_old_te = old_svc.loc[ids_old_te, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_rev = rev_svc.loc[ids_rev, "label"].to_numpy(int)
    groups_tr = old_svc.loc[ids_old_tr, "mechanism_id"].astype(str).to_numpy()
    ab_dom = ab_svc.loc[ids_ab, "expected_memory_domain"].astype(str).to_numpy()
    rev_dom = rev_svc.loc[ids_rev, "expected_memory_domain"].astype(str).to_numpy()

    # labels/dataset metadata (no feature-label mixing)
    labels_parts = []
    for corpus, svc, ids in [("old228", old_svc, list(old.index.astype(str))),
                             ("absth90", ab_svc, ids_ab), ("reverse90", rev_svc, ids_rev)]:
        d = pd.DataFrame({"sample_id": ids, "corpus": corpus})
        d["label"] = svc.loc[ids, "label"].astype(int).to_numpy()
        d["scenario_type"] = svc.loc[ids, "scenario_type"].astype(str).to_numpy()
        d["domain"] = svc.loc[ids, "expected_memory_domain"].astype(str).to_numpy()
        if corpus == "old228":
            d["split"] = np.where(d["sample_id"].isin(set(ids_old_tr)), "old_train153",
                                  np.where(d["sample_id"].isin(set(ids_old_te)), "old_test75", "other"))
        else:
            d["split"] = corpus
        labels_parts.append(d)
    labels = pd.concat(labels_parts, ignore_index=True)
    labels.to_csv(LC / "labels_all_corpora.csv", index=False)

    # entropy weights fitted ONLY on old153
    weights_vec, weight_diag = entropy_weights_on_train(work_old.loc[ids_old_tr], y_old_tr)
    weights_df = pd.DataFrame({"sample_id": ids_old_tr, "label": y_old_tr, "weight": weights_vec})
    weights_df.to_csv(LC / "weights_old153.csv", index=False)
    (LC / "weight_diagnostics.json").write_text(json.dumps(weight_diag, ensure_ascii=False, indent=2), encoding="utf-8")
    print("weight diagnostics:", json.dumps(weight_diag, ensure_ascii=False), flush=True)

    metric_rows, domain_rows, pred_rows = [], [], []
    model_meta, dataset_manifest = {}, {}
    n_done = 0
    total_models = len(BASES) * len(METHODS) * 3

    for base in BASES:
        cols = bases[base]
        scols = scale_columns(cols)
        Xo = old[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xa = ab[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xr = rev[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)

        transform_resid, resid_info, resid_params = fit_residualizer(Xo.loc[ids_old_tr], work_old.loc[ids_old_tr])
        (LC / f"residualizer_params_{base}.json").write_text(json.dumps(resid_params, ensure_ascii=False, indent=2), encoding="utf-8")
        dataset_manifest[base] = {"n_features": len(cols), "scale_columns_n": len(scols),
                                  "scale_columns": scols, "residualizer_info": resid_info, "methods": {}}

        for method in METHODS:
            t_m = time.perf_counter()
            if method in ("NORM_ALLOC", "NORM_ALLOC_WEIGHT"):
                Xo_t = Xo.copy(); Xa_t = Xa.copy(); Xr_t = Xr.copy()
                Xo_t[scols] = Xo[scols].div(work_old["total_alloc_mib"], axis=0) * 1000.0
                Xa_t[scols] = Xa[scols].div(work_ab["total_alloc_mib"], axis=0) * 1000.0
                Xr_t[scols] = Xr[scols].div(work_rev["total_alloc_mib"], axis=0) * 1000.0
                transform_desc = "scale-dependent series features / total_alloc_mib * 1000; ratios/flags untouched"
            elif method == "NORM_RPS":
                Xo_t = Xo.copy(); Xa_t = Xa.copy(); Xr_t = Xr.copy()
                Xo_t[scols] = Xo[scols].div(work_old["total_requests_est"], axis=0) * 1000.0
                Xa_t[scols] = Xa[scols].div(work_ab["total_requests_est"], axis=0) * 1000.0
                Xr_t[scols] = Xr[scols].div(work_rev["total_requests_est"], axis=0) * 1000.0
                transform_desc = "scale-dependent series features / total_requests_est * 1000; ratios/flags untouched"
            elif method == "RESID_LOAD":
                Xo_t = transform_resid(Xo, work_old)
                Xa_t = transform_resid(Xa, work_ab)
                Xr_t = transform_resid(Xr, work_rev)
                transform_desc = "per-feature residual after Ridge on degree-2 log-work design fit on old153"
            else:
                Xo_t, Xa_t, Xr_t = Xo.copy(), Xa.copy(), Xr.copy()
                transform_desc = "no feature transform"
            use_weights = method in ("WEIGHT_LOAD", "NORM_ALLOC_WEIGHT")
            w_fit = weights_vec if use_weights else None

            # save prepared dataset (features + corpus/split/sample_id; labels separate in labels_all_corpora.csv)
            parts = []
            for corpus, df_t, ids in [("old228", Xo_t, list(Xo_t.index.astype(str))),
                                      ("absth90", Xa_t, ids_ab), ("reverse90", Xr_t, ids_rev)]:
                d = df_t.reset_index().rename(columns={"index": "sample_id"})
                if "sample_id" not in d.columns:
                    d.insert(0, "sample_id", ids)
                d.insert(0, "corpus", corpus)
                if corpus == "old228":
                    d.insert(1, "split", np.where(d["sample_id"].isin(set(ids_old_tr)), "old_train153", "old_test75"))
                else:
                    d.insert(1, "split", corpus)
                parts.append(d)
            ds = pd.concat(parts, axis=0, ignore_index=True)
            ds_path = DATASETS / f"{base}__{method}.csv.gz"
            ds.to_csv(ds_path, index=False, compression="gzip")
            dataset_manifest[base]["methods"][method] = {
                "transform": transform_desc, "uses_weights": use_weights,
                "dataset_path": str(ds_path.relative_to(ROOT)).replace("\\", "/"),
                "n_rows": int(len(ds)), "n_features": int(len(cols)),
                "weights_file": str((LC / "weights_old153.csv").relative_to(ROOT)).replace("\\", "/") if use_weights else None,
            }

            for algo in ["catboost", "random_forest", "logistic"]:
                t1 = time.perf_counter()
                mid = f"{base}__{method}__{algo}"
                Xtr = Xo_t.loc[ids_old_tr]
                Xot = Xo_t.loc[ids_old_te]
                Xab = Xa_t.loc[ids_ab]
                Xrv = Xr_t.loc[ids_rev]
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
                             "model_kind": algo, "n_features": int(len(cols)),
                             "threshold": THRESHOLD,
                             "model_path": str(path.relative_to(ROOT)).replace("\\", "/")}
                probs = {
                    "old75": np.asarray(model.predict_proba(Xot)[:, 1], dtype=float),
                    "absth90": np.asarray(model.predict_proba(Xab)[:, 1], dtype=float),
                    "reverse90": np.asarray(model.predict_proba(Xrv)[:, 1], dtype=float),
                }
                pos30 = [ids_ab.index(s) for s in ids_ab30]
                probs["absth30"] = probs["absth90"][pos30]
                assert all(np.all(np.isfinite(p)) for p in probs.values())
                for ts, yy, ids in [("old75", y_old_te, ids_old_te), ("absth90", y_ab, ids_ab),
                                    ("absth30", y_ab[pos30], ids_ab30), ("reverse90", y_rev, ids_rev)]:
                    r = eval_row(yy, probs[ts], base_info, ts)
                    r.update(extra)
                    r["elapsed_sec"] = round(time.perf_counter() - t1, 2)
                    metric_rows.append(r)
                # per-domain on absth90 and reverse90
                for ts, yy, pp, doms, ids in [
                    ("absth90", y_ab, probs["absth90"], ab_dom, ids_ab),
                    ("reverse90", y_rev, probs["reverse90"], rev_dom, ids_rev),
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
                # predictions
                for ts, yy, pp, ids in [("old75", y_old_te, probs["old75"], ids_old_te),
                                        ("absth90", y_ab, probs["absth90"], ids_ab),
                                        ("reverse90", y_rev, probs["reverse90"], ids_rev)]:
                    for sid, yv, pv in zip(ids, yy, pp):
                        pred_rows.append({
                            "model_id": mid, "base_feature_set": base, "method": method,
                            "model_kind": algo, "test_set": ts, "sample_id": sid,
                            "label": int(yv), "prob": float(pv), "pred": int(pv >= THRESHOLD),
                            "correct": int((pv >= THRESHOLD) == int(yv)),
                        })
                model_meta[mid] = {**base_info, "feature_columns": cols, "scale_columns_n": len(scols),
                                   "uses_weights": use_weights, **extra}
                n_done += 1
                recent = [r for r in metric_rows if r["model_id"] == mid]
                by_ts = {r["test_set"]: r for r in recent}
                print(f"[{n_done:02d}/{total_models}] {mid} "
                      f"old75_F1={by_ts['old75']['F1']:.3f} "
                      f"rev90_F1={by_ts['reverse90']['F1']:.3f} rev90_ROC={by_ts['reverse90']['ROC_AUC']:.3f} "
                      f"absth90_F1={by_ts['absth90']['F1']:.3f} elapsed={time.perf_counter()-t1:.1f}s", flush=True)
                pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
                pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
                pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
                (MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")
                (DATASETS / "dataset_manifest.json").write_text(json.dumps(dataset_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
            print(f"  method {base}__{method} done in {time.perf_counter()-t_m:.1f}s", flush=True)

    metrics_df = pd.DataFrame(metric_rows)
    compact_cols = ["model_id", "base_feature_set", "method", "model_kind", "n_features", "test_set",
                    "n", "TP", "FP", "TN", "FN", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]
    metrics_df[compact_cols].to_csv(TABLES / "metrics_compact.csv", index=False)

    summary = {
        "experiment": "load_correction_20261222",
        "train": {"n": len(ids_old_tr), "leak": int(y_old_tr.sum()), "benign": int((y_old_tr == 0).sum())},
        "tests": {"old75": len(ids_old_te), "absth90": len(ids_ab), "absth30": len(ids_ab30), "reverse90": len(ids_rev)},
        "bases": {b: len(cols) for b, cols in bases.items()},
        "methods": METHODS,
        "n_models": int(metrics_df["model_id"].nunique()),
        "threshold": THRESHOLD, "n_boot": N_BOOT, "seed": SEED,
        "weight_diagnostics": weight_diag,
        "frozen_loadmatched_test45_untouched": True,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    for ts in ["old75", "absth90", "absth30", "reverse90"]:
        sub = metrics_df[metrics_df["test_set"] == ts]
        summary.setdefault("best_by_test_set", {})[ts] = {
            "best_F1": sub.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "TPR", "FPR", "Brier"]].to_dict(),
            "best_ROC_AUC": sub.sort_values("ROC_AUC", ascending=False).iloc[0][["model_id", "ROC_AUC"]].to_dict(),
            "best_PR_AUC": sub.sort_values("PR_AUC", ascending=False).iloc[0][["model_id", "PR_AUC"]].to_dict(),
            "best_Brier": sub.sort_values("Brier", ascending=True).iloc[0][["model_id", "Brier"]].to_dict(),
        }
    summary["elapsed_sec"] = round(time.perf_counter() - t0, 1)
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
