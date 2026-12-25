# -*- coding: utf-8 -*-
"""Final load-matched training/evaluation (run ONLY after 150/150 validation + features).

Uses pre-registered split: lm150 train105 / test45 (test locked before features).
Train setups:
  - old153: old 153 scenarios only
  - old153+lm105: old 153 + load-matched 105 (authorized after validation)
Tests:
  - old75
  - loadmatched_test45 (PRIMARY honest test)
  - reverse90
  - absth90 (secondary; load-confounded)
Feature sets from unified_features_20261222/feature_sets.json (10 sets).
Models: CatBoost, RF, L2 logistic regression. Threshold fixed 0.5, no test tuning.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.linear_model import LogisticRegression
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
LM = DATA / "loadmatched150_unified_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
LM_SPLIT = DATA / "loadmatched150_split_20261222"
MODELS = ROOT / "models" / "loadmatched_final_20261222"
TABLES = ROOT / "reports" / "tables" / "loadmatched_final_20261222"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
CI_METRICS = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
DOMAINS = ["heap", "metaspace", "native"]
BANDS = ["low", "medium", "high"]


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
    if picked is None:
        rng = np.random.default_rng(seed)
        idx = np.arange(len(y))
        for _ in range(100):
            rng.shuffle(idx)
            n_va = max(10, len(idx) // 5)
            iva, itr = idx[:n_va], idx[n_va:]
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


def eval_row(y, prob, base, test_set, do_ci=True, n_boot=N_BOOT):
    m = binary_metrics(y, prob, THRESHOLD)
    row = {**base, "test_set": test_set, **m}
    if do_ci:
        ci = fast_bootstrap_ci(np.asarray(y, int), np.asarray(prob, float), n_boot=n_boot)
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    return row


def main():
    t0 = time.perf_counter()
    # validation gate
    val_path = LM / "collection_validation.json"
    build_path = LM / "build_checks.json"
    if not val_path.exists() or not build_path.exists():
        print("NOT READY: loadmatched unified features not built yet (run process_loadmatched_20261222.py after 150/150).")
        sys.exit(2)
    val = json.loads(val_path.read_text(encoding="utf-8"))
    if val.get("n_valid") != 150 or val.get("n_invalid") != 0:
        print("NOT READY: loadmatched validation not 150/150.", val.get("n_valid"), val.get("n_invalid"))
        sys.exit(2)

    fs_info = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    feature_sets = {k: v["columns"] for k, v in fs_info["feature_sets"].items()}

    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")
    lm = pd.read_csv(LM / "unified_features_loadmatched150.csv", index_col="sample_id")
    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    lm_svc = pd.read_csv(LM / "service_fields_loadmatched150.csv").set_index("sample_id")

    ids_old_tr = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_old_te = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_lm_tr = json.loads((LM_SPLIT / "train_ids.json").read_text(encoding="utf-8"))
    ids_lm_te = json.loads((LM_SPLIT / "test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rev = rev_svc.index.astype(str).tolist()
    assert len(ids_lm_tr) == 105 and len(ids_lm_te) == 45
    assert set(ids_lm_tr) | set(ids_lm_te) == set(lm_svc.index.astype(str))
    assert not (set(ids_lm_tr) & set(ids_lm_te))
    assert lm_svc.loc[ids_lm_tr, "split"].eq("train").all() and lm_svc.loc[ids_lm_te, "split"].eq("test").all()

    y_old_tr = old_svc.loc[ids_old_tr, "label"].to_numpy(int)
    y_old_te = old_svc.loc[ids_old_te, "label"].to_numpy(int)
    y_lm_tr = lm_svc.loc[ids_lm_tr, "label"].to_numpy(int)
    y_lm_te = lm_svc.loc[ids_lm_te, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_rev = rev_svc.loc[ids_rev, "label"].to_numpy(int)
    g_old = old_svc.loc[ids_old_tr, "mechanism_id"].astype(str).to_numpy()
    g_lm = lm_svc.loc[ids_lm_tr, "mechanism_id"].astype(str).to_numpy()
    lm_dom = lm_svc.loc[ids_lm_te, "expected_memory_domain"].astype(str).to_numpy()
    lm_band = lm_svc.loc[ids_lm_te, "load_band"].astype(str).to_numpy()
    ab_dom = ab_svc.loc[ids_ab, "expected_memory_domain"].astype(str).to_numpy()
    rev_dom = rev_svc.loc[ids_rev, "expected_memory_domain"].astype(str).to_numpy()
    # check each band has both classes in lm_test45
    for b in BANDS:
        yy = y_lm_te[lm_band == b]
        assert len(set(yy.tolist())) == 2, (b, yy.tolist())

    train_sets = {
        "old153": (ids_old_tr, y_old_tr, g_old, old, old_svc),
        "old153+lm105": (ids_old_tr + ids_lm_tr, np.concatenate([y_old_tr, y_lm_tr]),
                         np.concatenate([g_old, g_lm]), pd.concat([old, lm], axis=0), pd.concat([old_svc, lm_svc], axis=0)),
    }
    # Ensure concat frames contain needed columns and unique ids
    assert train_sets["old153+lm105"][3].index.is_unique

    # test data bundles
    tests = {
        "old75": (ids_old_te, y_old_te, old, old_svc),
        "lm_test45": (ids_lm_te, y_lm_te, lm, lm_svc),
        "reverse90": (ids_rev, y_rev, rev, rev_svc),
        "absth90": (ids_ab, y_ab, ab, ab_svc),
    }

    metric_rows, domain_rows, band_rows, pred_rows, meta_rows = [], [], [], [], []
    model_meta = {}
    total_models = len(feature_sets) * 3 * len(train_sets)
    n_done = 0
    for train_name, (tr_ids, y_tr, groups, df_tr_all, svc_tr) in train_sets.items():
        for fset, cols in feature_sets.items():
            # build matrices once per train/feature set
            Xtr = df_tr_all.loc[tr_ids, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            test_X = {}
            for ts, (tids, yy, df_test_all, svc_test) in tests.items():
                test_X[ts] = df_test_all.loc[tids, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            for algo in ["catboost", "random_forest", "logistic"]:
                t1 = time.perf_counter()
                mid = f"{train_name}__{fset}__{algo}"
                extra = {}
                if algo == "catboost":
                    bi, n_it, n_iv = select_catboost_iterations(Xtr, y_tr, groups)
                    model = make_catboost(seed=SEED, iterations=int(bi))
                    model.fit(Xtr, y_tr, verbose=False)
                    path = MODELS / f"{mid}.cbm"
                    model.save_model(str(path))
                    extra = {"catboost_best_iteration": int(bi), "inner_train_n": n_it, "inner_val_n": n_iv}
                elif algo == "random_forest":
                    model = make_rf()
                    model.fit(Xtr, y_tr)
                    path = MODELS / f"{mid}.joblib"
                    joblib.dump(model, path)
                else:
                    model = make_logreg()
                    model.fit(Xtr, y_tr)
                    path = MODELS / f"{mid}.joblib"
                    joblib.dump(model, path)
                base = {"model_id": mid, "train_set": train_name, "feature_set": fset,
                        "model_kind": algo, "n_features": int(len(cols)), "threshold": THRESHOLD,
                        "model_path": str(path.relative_to(ROOT)).replace("\\", "/")}
                probs = {}
                for ts, (tids, yy, df_test_all, svc_test) in tests.items():
                    p = np.asarray(model.predict_proba(test_X[ts])[:, 1], dtype=float)
                    assert np.all(np.isfinite(p))
                    probs[ts] = p
                    r = eval_row(yy, p, base, ts)
                    r.update(extra)
                    r["elapsed_sec"] = round(time.perf_counter() - t1, 2)
                    metric_rows.append(r)
                # primary metric quick print
                lm_row = [r for r in metric_rows[-4:] if r["test_set"] == "lm_test45"][0]
                rev_row = [r for r in metric_rows[-4:] if r["test_set"] == "reverse90"][0]
                print(f"[{n_done+1:02d}/{total_models}] {mid} lm45_F1={lm_row['F1']:.3f} lm45_ROC={lm_row['ROC_AUC']:.3f} "
                      f"lm45_TPR={lm_row['TPR']:.3f} lm45_FPR={lm_row['FPR']:.3f} rev90_ROC={rev_row['ROC_AUC']:.3f} "
                      f"elapsed={time.perf_counter()-t1:.1f}s", flush=True)
                n_done += 1

                # per domain (lm_test45, reverse90, absth90) with 1000 bootstrap
                for ts, (tids, yy, df_test_all, svc_test), doms in [
                    ("lm_test45", tests["lm_test45"], lm_dom),
                    ("reverse90", tests["reverse90"], rev_dom),
                    ("absth90", tests["absth90"], ab_dom),
                ]:
                    p = probs[ts]
                    for dom in DOMAINS:
                        mask = doms == dom
                        dm = binary_metrics(yy[mask], p[mask], THRESHOLD)
                        dr = {**base, "test_set": ts, "domain": dom, **dm}
                        if len(set(yy[mask].tolist())) == 2:
                            ci = fast_bootstrap_ci(yy[mask], p[mask], n_boot=1000)
                            for k in CI_METRICS:
                                dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = ci[k]
                        domain_rows.append(dr)

                # load band metrics on lm_test45
                for band in BANDS:
                    mask = lm_band == band
                    yy_b = y_lm_te[mask]
                    p_b = probs["lm_test45"][mask]
                    bm = binary_metrics(yy_b, p_b, THRESHOLD)
                    br = {**base, "test_set": "lm_test45", "load_band": band, **bm}
                    if len(set(yy_b.tolist())) == 2:
                        ci = fast_bootstrap_ci(yy_b, p_b, n_boot=1000)
                        for k in CI_METRICS:
                            br[f"{k}_ci_low"], br[f"{k}_ci_high"] = ci[k]
                    band_rows.append(br)

                # predictions for primary test + others (all tests)
                for ts, (tids, yy, df_test_all, svc_test) in tests.items():
                    p = probs[ts]
                    for sid, yv, pv in zip(tids, yy, p):
                        rec = {
                            "model_id": mid, "train_set": train_name, "feature_set": fset,
                            "model_kind": algo, "test_set": ts, "sample_id": sid,
                            "label": int(yv), "prob": float(pv), "pred": int(pv >= THRESHOLD),
                            "correct": int((pv >= THRESHOLD) == int(yv)),
                            "domain": str(svc_test.at[sid, "expected_memory_domain"]),
                            "scenario_type": str(svc_test.at[sid, "scenario_type"]),
                        }
                        if ts == "lm_test45":
                            rec["load_band"] = str(svc_test.at[sid, "load_band"])
                        pred_rows.append(rec)

                # feature importance top-25 for each model
                if algo == "catboost":
                    imp = np.asarray(model.get_feature_importance(), dtype=float)
                elif algo == "random_forest":
                    est = model.named_steps["rf"]
                    imp = np.asarray(est.feature_importances_[:len(cols)], dtype=float)
                else:
                    imp = np.abs(np.asarray(model.named_steps["lr"].coef_[0], dtype=float))
                top_idx = np.argsort(-imp)[:25]
                for rank, i in enumerate(top_idx, 1):
                    meta_rows.append({"model_id": mid, "train_set": train_name, "feature_set": fset,
                                      "model_kind": algo, "rank": rank, "feature": cols[i],
                                      "importance": float(imp[i])})
                base.update(extra)
                model_meta[mid] = {**base, "feature_columns": cols}
                # incremental saves
                pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
                pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
                pd.DataFrame(band_rows).to_csv(TABLES / "metrics_by_load_band_lm_test45.csv", index=False)
                pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
                pd.DataFrame(meta_rows).to_csv(TABLES / "feature_importance_top25.csv", index=False)
                (MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics_df = pd.DataFrame(metric_rows)
    compact_cols = ["model_id", "train_set", "feature_set", "model_kind", "n_features", "test_set", "n",
                    "TP", "FP", "TN", "FN", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]
    metrics_df[compact_cols].to_csv(TABLES / "metrics_compact.csv", index=False)

    summary = {
        "experiment": "loadmatched_final_20261222",
        "validation": {"n_valid": val.get("n_valid"), "n_invalid": val.get("n_invalid")},
        "splits": {"old_train": len(ids_old_tr), "old_test": len(ids_old_te),
                   "lm_train": len(ids_lm_tr), "lm_test": len(ids_lm_te)},
        "test_balance_lm45": {"leak": int(y_lm_te.sum()), "benign": int((y_lm_te == 0).sum()),
                              "domains": {d: int((lm_dom == d).sum()) for d in DOMAINS},
                              "bands": {b: int((lm_band == b).sum()) for b in BANDS}},
        "feature_sets": {k: len(v) for k, v in feature_sets.items()},
        "n_models": int(metrics_df["model_id"].nunique()),
        "threshold": THRESHOLD, "n_boot": N_BOOT,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    for ts in ["old75", "lm_test45", "reverse90", "absth90"]:
        sub = metrics_df[metrics_df["test_set"] == ts]
        summary.setdefault("best_by_test_set", {})[ts] = {}
        for train_name in ["old153", "old153+lm105"]:
            s2 = sub[sub["train_set"] == train_name]
            summary["best_by_test_set"][ts][train_name] = {
                "best_F1": s2.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "TPR", "FPR", "Brier"]].to_dict(),
                "best_ROC_AUC": s2.sort_values("ROC_AUC", ascending=False).iloc[0][["model_id", "ROC_AUC"]].to_dict(),
                "best_PR_AUC": s2.sort_values("PR_AUC", ascending=False).iloc[0][["model_id", "PR_AUC"]].to_dict(),
                "best_Brier": s2.sort_values("Brier", ascending=True).iloc[0][["model_id", "Brier"]].to_dict(),
            }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t0, 1), "s", flush=True)


if __name__ == "__main__":
    main()
