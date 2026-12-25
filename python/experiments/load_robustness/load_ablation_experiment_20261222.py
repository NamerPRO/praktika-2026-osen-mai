# -*- coding: utf-8 -*-
"""Ablation experiment: train on old153, evaluate honest feature sets on old75/absth90/reverse90.

Feature sets (pre-registered in 20261222-LOAD-INVARIANT-PROTOCOL.md):
  ALL, NO_LOAD, NO_LOAD_GC, RETENTION, RETENTION_LIF, RETENTION_LIF_MAIN, LIF_ONLY, LIF_MAIN_ONLY
Models: CatBoost, RandomForest, L2 LogisticRegression.
No tuning on test; threshold fixed 0.5.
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
from sklearn.metrics import roc_auc_score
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
LM_SPLIT = DATA / "loadmatched150_split_20261222"
MODELS = ROOT / "models" / "load_ablation_20261222"
TABLES = ROOT / "reports" / "tables" / "load_ablation_20261222"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
CI_METRICS = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
DOMAINS = ["heap", "metaspace", "native"]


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
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    wanted = metrics or CI_METRICS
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
        # fallback group split
        rng = np.random.default_rng(seed)
        idx = np.arange(len(y))
        for _ in range(50):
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


def eval_row(y, prob, model_base, test_set, do_ci=True):
    m = binary_metrics(y, prob, THRESHOLD)
    row = {**model_base, "test_set": test_set, **m}
    if do_ci:
        ci = fast_bootstrap_ci(np.asarray(y, int), np.asarray(prob, float))
        for k in CI_METRICS:
            row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    return row


def main():
    t0 = time.perf_counter()
    fs_info = json.loads((U / "feature_sets.json").read_text(encoding="utf-8"))
    feature_sets = {k: v["columns"] for k, v in fs_info["feature_sets"].items()}
    old = pd.read_csv(U / "unified_features_old.csv", index_col="sample_id")
    ab = pd.read_csv(U / "unified_features_absth.csv", index_col="sample_id")
    rev = pd.read_csv(U / "unified_features_reverse.csv", index_col="sample_id")

    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    ids_train = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_old_test = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab30 = json.loads((SPLIT / "absth_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rev = rev_svc.index.astype(str).tolist()
    assert set(ids_ab30) <= set(ids_ab)
    y_train = old_svc.loc[ids_train, "label"].to_numpy(int)
    y_old = old_svc.loc[ids_old_test, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_rev = rev_svc.loc[ids_rev, "label"].to_numpy(int)
    groups_train = old_svc.loc[ids_train, "mechanism_id"].astype(str).to_numpy()
    ab_dom = ab_svc.loc[ids_ab, "expected_memory_domain"].astype(str).to_numpy()
    rev_dom = rev_svc.loc[ids_rev, "expected_memory_domain"].astype(str).to_numpy()

    # input matrices per feature set
    X_old_tr = {k: old.loc[ids_train, cols] for k, cols in feature_sets.items()}
    X_old_te = {k: old.loc[ids_old_test, cols] for k, cols in feature_sets.items()}
    X_ab = {k: ab.loc[ids_ab, cols] for k, cols in feature_sets.items()}
    X_rev = {k: rev.loc[ids_rev, cols] for k, cols in feature_sets.items()}
    for c in ["f6_alloc_rate_over_xmx_per_s", "ygc_d_1", "lif_live_yield_late_per_alloc"]:
        assert c in old.columns and c in ab.columns and c in rev.columns, c

    metric_rows, domain_rows, pred_rows, model_meta = [], [], [], {}
    n_done = 0
    n_total = len(feature_sets) * 3
    for fset, cols in feature_sets.items():
        for algo in ["catboost", "random_forest", "logistic"]:
            t1 = time.perf_counter()
            mid = f"{fset}_{algo}"
            Xtr = X_old_tr[fset].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            Xot = X_old_te[fset].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            Xab = X_ab[fset].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            Xrv = X_rev[fset].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
            extra = {}
            if algo == "catboost":
                bi, n_in_tr, n_in_va = select_catboost_iterations(Xtr, y_train, groups_train)
                model = make_catboost(seed=SEED, iterations=int(bi))
                model.fit(Xtr, y_train, verbose=False)
                path = MODELS / f"{mid}.cbm"
                model.save_model(str(path))
                extra = {"catboost_best_iteration": int(bi), "inner_train_n": n_in_tr, "inner_val_n": n_in_va}
            elif algo == "random_forest":
                model = make_rf()
                model.fit(Xtr, y_train)
                path = MODELS / f"{mid}.joblib"
                joblib.dump(model, path)
            else:
                model = make_logreg()
                model.fit(Xtr, y_train)
                path = MODELS / f"{mid}.joblib"
                joblib.dump(model, path)
            p_old = np.asarray(model.predict_proba(Xot)[:, 1], dtype=float)
            p_ab = np.asarray(model.predict_proba(Xab)[:, 1], dtype=float)
            p_rev = np.asarray(model.predict_proba(Xrv)[:, 1], dtype=float)
            base = {"model_id": mid, "feature_set": fset, "model_kind": algo,
                    "n_features": int(len(cols)), "threshold": THRESHOLD,
                    "model_path": str(path.relative_to(ROOT)).replace("\\", "/")}
            for ts, yy, pp, ids in [
                ("old75", y_old, p_old, ids_old_test),
                ("absth90", y_ab, p_ab, ids_ab),
                ("reverse90", y_rev, p_rev, ids_rev),
            ]:
                r = eval_row(yy, pp, base, ts)
                r.update(extra)
                r["elapsed_sec"] = round(time.perf_counter() - t1, 2)
                metric_rows.append(r)
            # absth30 subset of absth90 probabilities
            pos30 = [ids_ab.index(s) for s in ids_ab30]
            r30 = eval_row(y_ab[pos30], p_ab[pos30], base, "absth30")
            r30.update(extra)
            r30["elapsed_sec"] = round(time.perf_counter() - t1, 2)
            metric_rows.append(r30)
            # per domain on absth90 and reverse90
            for ts, yy, pp, doms in [("absth90", y_ab, p_ab, ab_dom), ("reverse90", y_rev, p_rev, rev_dom)]:
                for dom in DOMAINS:
                    mask = doms == dom
                    if mask.sum() == 0:
                        continue
                    dm = binary_metrics(yy[mask], pp[mask], THRESHOLD)
                    dr = {**base, "test_set": ts, "domain": dom, **dm}
                    ci = fast_bootstrap_ci(yy[mask], pp[mask], n_boot=1000)
                    for k in CI_METRICS:
                        dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = ci[k]
                    domain_rows.append(dr)
            # predictions
            for ts, yy, pp, ids, svc in [
                ("old75", y_old, p_old, ids_old_test, old_svc),
                ("absth90", y_ab, p_ab, ids_ab, ab_svc),
                ("reverse90", y_rev, p_rev, ids_rev, rev_svc),
            ]:
                for sid, yv, pv in zip(ids, yy, pp):
                    pred_rows.append({
                        "model_id": mid, "feature_set": fset, "model_kind": algo,
                        "test_set": ts, "sample_id": sid, "label": int(yv),
                        "prob": float(pv), "pred": int(pv >= THRESHOLD),
                        "correct": int((pv >= THRESHOLD) == int(yv)),
                        "domain": str(svc.at[sid, "expected_memory_domain"]),
                        "scenario_type": str(svc.at[sid, "scenario_type"]),
                    })
            model_meta[mid] = {**base, "feature_columns": cols, **extra}
            n_done += 1
            recent = [r for r in metric_rows if r["model_id"] == mid]
            print(f"[{n_done:02d}/{n_total}] {mid} old75_F1={recent[0]['F1']:.3f} absth90_F1={recent[1]['F1']:.3f} "
                  f"absth30_F1={recent[3]['F1']:.3f} rev90_F1={recent[2]['F1']:.3f} "
                  f"rev90_AUC={recent[2]['ROC_AUC']:.3f} elapsed={time.perf_counter()-t1:.1f}s", flush=True)
            # incremental saves
            pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
            pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
            pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
            (MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    metrics_df = pd.DataFrame(metric_rows)
    # compact pivot summary
    compact_cols = ["model_id", "feature_set", "model_kind", "n_features", "test_set", "n",
                    "TP", "FP", "TN", "FN", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Brier"]
    metrics_df[compact_cols].to_csv(TABLES / "metrics_compact.csv", index=False)

    summary = {
        "experiment": "load_ablation_20261222",
        "train": {"n": len(ids_train), "leak": int(y_train.sum()), "benign": int((y_train == 0).sum())},
        "tests": {"old75": len(ids_old_test), "absth90": len(ids_ab), "absth30": len(ids_ab30), "reverse90": len(ids_rev)},
        "feature_sets": {k: len(v) for k, v in feature_sets.items()},
        "n_models": int(len(model_meta)),
        "threshold": THRESHOLD, "n_boot": N_BOOT, "seed": SEED,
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
