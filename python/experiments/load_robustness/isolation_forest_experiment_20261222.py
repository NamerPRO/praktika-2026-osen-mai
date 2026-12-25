# -*- coding: utf-8 -*-
"""Isolation Forest (benign-only) + combination with RF/CatBoost.

Train IF only on benign scenarios available without contaminating held-out tests:
  old153 benign = 85 scenarios (old75/reverse90/ABSTH/loadmatched test are NOT used for IF fitting).
IF is evaluated on old75/reverse90/ABSTH90/ABSTH30; frozen loadmatched test45 untouched.
For combination: append IF anomaly scores (OOF for train benign) to supervised feature matrices
and retrain CatBoost/RF under the same settings as the load-correction experiment.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.impute import SimpleImputer
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold, KFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from evaluation.metrics import binary_metrics  # noqa: E402
from models import make_catboost, make_random_forest  # noqa: E402
from sklearn.impute import MissingIndicator
from sklearn.pipeline import FeatureUnion, Pipeline

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
LC = DATA / "load_correction_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
OUT_DATA = DATA / "isolation_forest_20261222"
MODELS = ROOT / "models" / "isolation_forest_20261222"
TABLES = ROOT / "reports" / "tables" / "isolation_forest_20261222"
OUT_DATA.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
IF_FEATURE_SETS = ["ALL", "NO_LOAD", "NO_LOAD_GC", "RETENTION_STRICT", "RETENTION_STRICT_LIF"]
IF_N_ESTIMATORS = 500
DOMAINS = ["heap", "metaspace", "native"]
BASE_CONFIGS = [
    ("RETENTION_STRICT__WEIGHT_LOAD", "RETENTION_STRICT", "WEIGHT_LOAD"),
    ("NO_LOAD_GC__BASE", "NO_LOAD_GC", "BASE"),
    ("NO_LOAD_GC__RESID_LOAD", "NO_LOAD_GC", "RESID_LOAD"),
]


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


def fast_metrics(yy, pred, score):
    pos = yy == 1
    neg = ~pos
    tp = int(np.sum((pred == 1) & pos)); fp = int(np.sum((pred == 1) & neg))
    fn = int(np.sum((pred == 0) & pos)); tn = int(np.sum((pred == 0) & neg))
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) > 0 else 0.0
    npos, nneg = int(pos.sum()), int(neg.sum())
    order = np.argsort(score, kind="mergesort"); s = score[order]
    ranks = np.empty(len(score), dtype=float)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    auc = (ranks[pos].sum() - npos * (npos + 1) / 2.0) / (npos * nneg) if npos and nneg else float("nan")
    ap = _fast_ap(yy, score)
    return {"F1": float(f1), "TPR": float(tpr), "FPR": float(fpr), "Precision": float(prec),
            "Recall": float(tpr), "ROC_AUC": float(auc), "PR_AUC": float(ap)}


def bootstrap_ci(y, pred, score, n_boot=N_BOOT, seed=BOOT_SEED):
    wanted = ["F1", "TPR", "FPR", "Precision", "ROC_AUC", "PR_AUC"]
    if len(set(y.tolist())) < 2:
        return {k: (float("nan"), float("nan")) for k in wanted}
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]; neg = np.where(y == 0)[0]
    vals = {k: [] for k in wanted}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos, len(pos), True), rng.choice(neg, len(neg), True)])
        m = fast_metrics(y[idx], pred[idx], score[idx])
        for k in wanted:
            if np.isfinite(m[k]):
                vals[k].append(m[k])
    return {k: (float(np.quantile(vals[k], 0.025)), float(np.quantile(vals[k], 0.975))) if vals[k] else (float("nan"), float("nan")) for k in wanted}


def make_metrics_row(y, pred, score, base, test_set, compute_ci=True):
    m = binary_metrics(y, pred.astype(float), 0.5)
    auc = float(roc_auc_score(y, score)) if len(set(y.tolist())) == 2 else float("nan")
    ap = float(average_precision_score(y, score)) if len(set(y.tolist())) == 2 else float("nan")
    row = {**base, "test_set": test_set, "n": int(len(y)), "n_pos": int(y.sum()),
           "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
           "TPR": float(m["TPR"]), "Recall": float(m["Recall"]), "FPR": float(m["FPR"]),
           "Precision": float(m["Precision"]), "F1": float(m["F1"]),
           "BalancedAccuracy": float(m["BalancedAccuracy"]),
           "ROC_AUC_score": auc, "PR_AUC_score": ap}
    if compute_ci:
        ci = bootstrap_ci(y, pred, score)
        for k in ["F1", "TPR", "FPR", "Precision", "ROC_AUC", "PR_AUC"]:
            lo, hi = ci[k]
            out_k = "ROC_AUC_score" if k == "ROC_AUC" else ("PR_AUC_score" if k == "PR_AUC" else k)
            row[f"{out_k}_ci_low"] = lo; row[f"{out_k}_ci_high"] = hi
    return row


def make_rf():
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([("prep", prep), ("rf", make_random_forest(seed=SEED))])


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
    return max(20, min(bi, 300))


def fit_predict_model(kind, Xtr, ytr, groups, w, Xtest_list):
    if kind == "catboost":
        bi = select_catboost_iterations(Xtr, ytr, groups)
        model = make_catboost(seed=SEED, iterations=int(bi))
        if w is not None:
            model.fit(Xtr, ytr, sample_weight=w, verbose=False)
        else:
            model.fit(Xtr, ytr, verbose=False)
        preds = [np.asarray(model.predict_proba(X)[:, 1], dtype=float) for X in Xtest_list]
        return model, preds, {"catboost_best_iteration": int(bi)}
    model = make_rf()
    if w is not None:
        model.fit(Xtr, ytr, rf__sample_weight=w)
    else:
        model.fit(Xtr, ytr)
    preds = [np.asarray(model.predict_proba(X)[:, 1], dtype=float) for X in Xtest_list]
    return model, preds, {}


def main():
    t0 = time.perf_counter()
    fs_info = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))["feature_sets"]
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")
    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    ids_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_ot = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab30 = json.loads((SPLIT / "absth_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rv = rev_svc.index.astype(str).tolist()
    y_tr = old_svc.loc[ids_tr, "label"].to_numpy(int)
    y_ot = old_svc.loc[ids_ot, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_rv = rev_svc.loc[ids_rv, "label"].to_numpy(int)
    benign_tr = [s for s in ids_tr if int(old_svc.at[s, "label"]) == 0]
    assert len(benign_tr) == 85
    tests = {
        "old75": (ids_ot, y_ot, old, old_svc),
        "reverse90": (ids_rv, y_rv, rev, rev_svc),
        "absth90": (ids_ab, y_ab, ab, ab_svc),
        "absth30": (ids_ab30, y_ab[[ids_ab.index(s) for s in ids_ab30]], ab, ab_svc),
    }
    print(f"IF training benign (old153): n={len(benign_tr)}", flush=True)

    # ---------- 1. Isolation Forests (benign-only) + OOF benign train scores ----------
    if_score_cols = [f"if_score_{fs}" for fs in IF_FEATURE_SETS]
    all_ids = list(old.index.astype(str)) + ids_ab + ids_rv
    all_ids = list(dict.fromkeys(all_ids))
    score_df = pd.DataFrame(index=all_ids)
    pred_df = pd.DataFrame(index=all_ids)
    if_models_meta = {}
    kf = KFold(n_splits=5, shuffle=True, random_state=SEED)
    for fs_name in IF_FEATURE_SETS:
        cols = fs_info[fs_name]["columns"]
        Xb = old.loc[benign_tr, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        # OOF benign train scores
        oof = pd.Series(index=benign_tr, dtype=float)
        for tr_idx, va_idx in kf.split(np.arange(len(benign_tr))):
            im = SimpleImputer(strategy="median", keep_empty_features=True).fit(Xb.iloc[tr_idx])
            ifm = IsolationForest(n_estimators=IF_N_ESTIMATORS, max_samples="auto", max_features=1.0,
                                  random_state=SEED, n_jobs=1)
            ifm.fit(im.transform(Xb.iloc[tr_idx]))
            va_ids = [benign_tr[i] for i in va_idx]
            Xva = old.loc[va_ids, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            oof.loc[va_ids] = -ifm.decision_function(im.transform(Xva))
        im_full = SimpleImputer(strategy="median", keep_empty_features=True).fit(Xb)
        if_full = IsolationForest(n_estimators=IF_N_ESTIMATORS, max_samples="auto", max_features=1.0,
                                  random_state=SEED, n_jobs=1)
        if_full.fit(im_full.transform(Xb))
        mp = MODELS / f"IF_{fs_name}.joblib"
        joblib.dump({"imputer": im_full, "iforest": if_full, "feature_set": fs_name, "columns": cols,
                     "train_benign_ids": benign_tr}, mp)
        if_models_meta[f"IF_{fs_name}"] = {
            "feature_set": fs_name, "n_features": len(cols), "n_train_benign": len(benign_tr),
            "n_estimators": IF_N_ESTIMATORS, "threshold": 0.0, "score": "-decision_function (higher=more anomalous)",
            "model_path": str(mp.relative_to(ROOT)).replace("\\", "/"),
        }
        # scores for all scenarios: benign train use OOF; others full model
        for corpus, df in [("old", old), ("absth", ab), ("reverse", rev)]:
            ids = df.index.astype(str).tolist()
            X = df.loc[ids, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            sc = -if_full.decision_function(im_full.transform(X))
            s = pd.Series(sc, index=ids, dtype=float)
            if corpus == "old":
                s.loc[benign_tr] = oof.loc[benign_tr].to_numpy()
            score_df.loc[ids, f"if_score_{fs_name}"] = s.loc[ids].to_numpy()
            # binary native prediction: canonical IF threshold 0 on decision_function -> anomaly if score > 0
            pred_df.loc[ids, f"if_pred_{fs_name}"] = (score_df.loc[ids, f"if_score_{fs_name}"].to_numpy() > 0.0).astype(int)
        print(f"IF fitted {fs_name}", flush=True)
    score_df.index.name = "sample_id"
    score_df.to_csv(OUT_DATA / "if_scores_all.csv")
    pred_df.to_csv(OUT_DATA / "if_predictions_native_all.csv")
    (MODELS / "if_models_metadata.json").write_text(json.dumps(if_models_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    metric_rows, pred_rows = [], []
    # ---------- 2. IF-only evaluation ----------
    for fs_name in IF_FEATURE_SETS:
        mid = f"IF__{fs_name}"
        base = {"model_id": mid, "model_group": "IF_only", "feature_set": fs_name, "model_kind": "isolation_forest",
                "n_features": int(len(fs_info[fs_name]["columns"])), "threshold": 0.0,
                "note": "trained benign old153 only (85)"}
        for ts, (ids, y, df, svc) in tests.items():
            sc = score_df.loc[ids, f"if_score_{fs_name}"].to_numpy(float)
            pred = pred_df.loc[ids, f"if_pred_{fs_name}"].to_numpy(int)
            r = make_metrics_row(y, pred, sc, base, ts)
            metric_rows.append(r)
        for ts in ["reverse90", "absth90"]:
            ids, y, df, svc = tests[ts]
            sc = score_df.loc[ids, f"if_score_{fs_name}"].to_numpy(float)
            pred = pred_df.loc[ids, f"if_pred_{fs_name}"].to_numpy(int)
            doms = svc.loc[ids, "expected_memory_domain"].astype(str).to_numpy()
            for d in DOMAINS:
                mask = doms == d
                if not mask.any():
                    continue
                dm = binary_metrics(y[mask], pred[mask].astype(float), 0.5)
                metric_rows.append({**base, "test_set": ts, "domain": d, "n": int(mask.sum()), "n_pos": int(y[mask].sum()),
                                    "TP": int(dm["TP"]), "FP": int(dm["FP"]), "TN": int(dm["TN"]), "FN": int(dm["FN"]),
                                    "TPR": float(dm["TPR"]), "FPR": float(dm["FPR"]), "Precision": float(dm["Precision"]),
                                    "F1": float(dm["F1"]),
                                    "ROC_AUC_score": float(roc_auc_score(y[mask], sc[mask])) if len(set(y[mask].tolist())) == 2 else float("nan")})
        for ts, (ids, y, df, svc) in tests.items():
            sc = score_df.loc[ids, f"if_score_{fs_name}"].to_numpy(float)
            pred = pred_df.loc[ids, f"if_pred_{fs_name}"].to_numpy(int)
            for sid, yv, pv, sv in zip(ids, y, pred, sc):
                pred_rows.append({"model_id": mid, "model_group": "IF_only", "feature_set": fs_name,
                                  "test_set": ts, "sample_id": sid, "label": int(yv), "pred": int(pv),
                                  "score": float(sv), "correct": int(pv == int(yv))})
        print(f"IF-only done {mid}", flush=True)

    # ---------- 3. Supervised base vs + IF scores ----------
    # Load residualized dataset for NO_LOAD_GC__RESID_LOAD
    resid_ds = pd.read_csv(LC / "datasets/NO_LOAD_GC__RESID_LOAD.csv.gz")
    resid_old = resid_ds[resid_ds["corpus"] == "old228"].set_index("sample_id")
    resid_ab = resid_ds[resid_ds["corpus"] == "absth90"].set_index("sample_id")
    resid_rev = resid_ds[resid_ds["corpus"] == "reverse90"].set_index("sample_id")
    weights_df = pd.read_csv(LC / "weights_old153.csv").set_index("sample_id")
    w_tr = weights_df.loc[ids_tr, "weight"].to_numpy(float)
    groups_tr = old_svc.loc[ids_tr, "mechanism_id"].astype(str).to_numpy()

    def get_matrices(base_fs, method):
        cols = fs_info[base_fs]["columns"]
        if method == "RESID_LOAD":
            Xo = resid_old.loc[ids_tr + ids_ot, cols]
            Xa = resid_ab.loc[ids_ab, cols]
            Xr = resid_rev.loc[ids_rv, cols]
        else:
            Xo = old.loc[ids_tr + ids_ot, cols]
            Xa = ab.loc[ids_ab, cols]
            Xr = rev.loc[ids_rv, cols]
        Xtr = Xo.loc[ids_tr].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xot = Xo.loc[ids_ot]
        Xab = Xa.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xrv = Xr.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        return Xtr, Xot, Xab, Xrv

    for cfg_name, base_fs, method in BASE_CONFIGS:
        Xtr, Xot, Xab, Xrv = get_matrices(base_fs, method)
        w = w_tr if method == "WEIGHT_LOAD" else None
        # IF scores appended: all 5 scores
        if_feat = score_df[if_score_cols]
        for use_if in [False, True]:
            if use_if:
                Xtr_u = pd.concat([Xtr, if_feat.loc[Xtr.index]], axis=1)
                Xot_u = pd.concat([Xot, if_feat.loc[Xot.index]], axis=1)
                Xab_u = pd.concat([Xab, if_feat.loc[Xab.index]], axis=1)
                Xrv_u = pd.concat([Xrv, if_feat.loc[Xrv.index]], axis=1)
            else:
                Xtr_u, Xot_u, Xab_u, Xrv_u = Xtr, Xot, Xab, Xrv
            for algo in ["catboost", "random_forest"]:
                t1 = time.perf_counter()
                mid = f"{'PLUSIF' if use_if else 'BASE'}__{cfg_name}__{algo}"
                model, probs, extra = fit_predict_model(algo, Xtr_u, y_tr, groups_tr, w, [Xot_u, Xab_u, Xrv_u])
                p_ot, p_ab, p_rv = probs
                p_ab30 = p_ab[[ids_ab.index(s) for s in ids_ab30]]
                model_path = MODELS / f"{mid}.{'cbm' if algo == 'catboost' else 'joblib'}"
                if algo == "catboost":
                    model.save_model(str(model_path))
                else:
                    joblib.dump(model, model_path)
                base = {"model_id": mid, "model_group": "supervised_plus_IF" if use_if else "supervised_base",
                        "base_config": cfg_name, "base_feature_set": base_fs, "method": method,
                        "adds_if_scores": bool(use_if), "feature_set": base_fs + ("+IF5" if use_if else ""),
                        "model_kind": algo, "n_features": int(Xtr_u.shape[1]),
                        "threshold": THRESHOLD,
                        "model_path": str(model_path.relative_to(ROOT)).replace("\\", "/"), **extra}
                for ts, y, pred_prob, ids, svc in [
                    ("old75", y_ot, p_ot, ids_ot, old_svc),
                    ("reverse90", y_rv, p_rv, ids_rv, rev_svc),
                    ("absth90", y_ab, p_ab, ids_ab, ab_svc),
                    ("absth30", y_ab[[ids_ab.index(s) for s in ids_ab30]], p_ab30, ids_ab30, ab_svc),
                ]:
                    pred = (pred_prob >= THRESHOLD).astype(int)
                    metric_rows.append(make_metrics_row(y, pred, pred_prob, base, ts))
                for ts, y, pp, ids, svc in [("reverse90", y_rv, p_rv, ids_rv, rev_svc),
                                             ("absth90", y_ab, p_ab, ids_ab, ab_svc)]:
                    doms = svc.loc[ids, "expected_memory_domain"].astype(str).to_numpy()
                    pred = (pp >= THRESHOLD).astype(int)
                    for d in DOMAINS:
                        mask = doms == d
                        if not mask.any():
                            continue
                        dm = binary_metrics(y[mask], pred[mask].astype(float), 0.5)
                        metric_rows.append({**base, "test_set": ts, "domain": d, "n": int(mask.sum()), "n_pos": int(y[mask].sum()),
                                            "TP": int(dm["TP"]), "FP": int(dm["FP"]), "TN": int(dm["TN"]), "FN": int(dm["FN"]),
                                            "TPR": float(dm["TPR"]), "FPR": float(dm["FPR"]), "Precision": float(dm["Precision"]),
                                            "F1": float(dm["F1"]),
                                            "ROC_AUC_score": float(roc_auc_score(y[mask], pp[mask])) if len(set(y[mask].tolist())) == 2 else float("nan")})
                for ts, y, pp, ids in [("old75", y_ot, p_ot, ids_ot), ("reverse90", y_rv, p_rv, ids_rv),
                                       ("absth90", y_ab, p_ab, ids_ab), ("absth30", y_ab[[ids_ab.index(s) for s in ids_ab30]], p_ab30, ids_ab30)]:
                    for sid, yv, pv in zip(ids, y, pp):
                        pred_rows.append({"model_id": mid, "model_group": base["model_group"],
                                          "feature_set": base["feature_set"], "test_set": ts,
                                          "sample_id": sid, "label": int(yv),
                                          "pred": int(pv >= THRESHOLD), "score": float(pv),
                                          "correct": int((pv >= THRESHOLD) == int(yv))})
                print(f"done {mid} features={Xtr_u.shape[1]} old75_F1={[r for r in metric_rows if r['model_id']==mid and r.get('test_set')=='old75' and 'domain' not in r][0]['F1']:.3f} "
                      f"rev_F1={[r for r in metric_rows if r['model_id']==mid and r.get('test_set')=='reverse90' and 'domain' not in r][0]['F1']:.3f} "
                      f"elapsed={time.perf_counter()-t1:.1f}s", flush=True)
                pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
                pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    mdf = pd.DataFrame(metric_rows)
    mdf.to_csv(TABLES / "metrics_all_models.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
    # compact main table (overall only)
    overall = mdf[mdf["domain"].isna()] if "domain" in mdf.columns else mdf
    compact_cols = ["model_id", "model_group", "model_kind", "feature_set", "n_features", "test_set", "n",
                    "TP", "FP", "TN", "FN", "F1", "PR_AUC_score", "ROC_AUC_score", "TPR", "FPR", "Precision"]
    overall[compact_cols].to_csv(TABLES / "metrics_compact.csv", index=False)

    summary = {
        "experiment": "isolation_forest_20261222",
        "if_training": {"n_benign": len(benign_tr), "source": "old153 benign only; held-out benign excluded",
                        "if_feature_sets": IF_FEATURE_SETS, "n_estimators": IF_N_ESTIMATORS},
        "tests": {"old75": 75, "reverse90": 90, "absth90": 90, "absth30": 30},
        "n_models": int(mdf["model_id"].nunique()),
        "threshold": {"supervised": 0.5, "IF_native": "score=-decision_function > 0"},
        "n_boot": N_BOOT,
        "best_by_test_set": {},
        "if_combo_deltas": [],
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        s = overall[overall["test_set"] == ts]
        summary["best_by_test_set"][ts] = {
            "best_F1": s.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "TPR", "FPR", "ROC_AUC_score"]].to_dict(),
            "best_ROC": s.sort_values("ROC_AUC_score", ascending=False).iloc[0][["model_id", "ROC_AUC_score", "F1"]].to_dict(),
        }
    # deltas base vs plusIF for matching config/algo/test
    for cfg_name, base_fs, method in BASE_CONFIGS:
        for algo in ["catboost", "random_forest"]:
            for ts in ["old75", "reverse90", "absth90", "absth30"]:
                b = overall[(overall["model_id"] == f"BASE__{cfg_name}__{algo}") & (overall["test_set"] == ts)].iloc[0]
                p = overall[(overall["model_id"] == f"PLUSIF__{cfg_name}__{algo}") & (overall["test_set"] == ts)].iloc[0]
                summary["if_combo_deltas"].append({
                    "config": cfg_name, "algo": algo, "test_set": ts,
                    "F1_base": float(b.F1), "F1_plusIF": float(p.F1), "dF1": float(p.F1 - b.F1),
                    "ROC_base": float(b.ROC_AUC_score), "ROC_plusIF": float(p.ROC_AUC_score),
                    "dROC": float(p.ROC_AUC_score - b.ROC_AUC_score),
                    "TPR_base": float(b.TPR), "TPR_plusIF": float(p.TPR),
                    "FPR_base": float(b.FPR), "FPR_plusIF": float(p.FPR),
                })
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
