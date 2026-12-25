# -*- coding: utf-8 -*-
"""Retrain the 26 released model configurations on 153 old scenarios and test on:
  - old75  : mechanism-disjoint 75 held-out old scenarios
  - absth30: 30 metadata-selected ABSTH scenarios (test-only)
  - combined105 = old75 + absth30

No tuning/feature selection on test; threshold fixed at 0.5.
No ABSTH rows are used for training.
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
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXP_DIR))

from evaluation.metrics import binary_metrics  # noqa: E402
from models import make_catboost, make_random_forest  # noqa: E402

DATA = ROOT / "data"
OLD_DATA = DATA / "new_collection_20261220"
OLD_ABL = DATA / "new_collection_20261220_ablation_ygc_g1_f"
AB_DATA = DATA / "absth_controlling_stake_20261221"
SPLIT_DIR = DATA / "retrain_old153_absth30_20261222"
MODELS = ROOT / "models" / "retrain_old153_absth30_20261222"
TABLES = ROOT / "reports" / "tables" / "retrain_old153_absth30_20261222"
EXISTING_TABLES = ROOT / "reports" / "tables" / "absth_controlling_stake_20261222_models_eval"

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
ABC_ORDER = ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]
DOMAINS = ["heap", "metaspace", "native"]
CI_METRICS = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]


# ---------------- fast stratified sample-level bootstrap ----------------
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


def fast_bootstrap_ci(y, p, n_boot=N_BOOT, seed=BOOT_SEED):
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    vals = {k: [] for k in CI_METRICS}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos, size=len(pos), replace=True),
                              rng.choice(neg, size=len(neg), replace=True)])
        m = _fast_metrics(y[idx], p[idx])
        for k in CI_METRICS:
            if np.isfinite(m[k]):
                vals[k].append(float(m[k]))
    out = {}
    for k in CI_METRICS:
        arr = np.asarray(vals[k], dtype=float)
        out[k] = ((float(np.quantile(arr, 0.025)), float(np.quantile(arr, 0.975)))
                  if len(arr) else (float("nan"), float("nan")))
    return out


# ---------------- data loading ----------------
def load_tables():
    old_svc = pd.read_csv(OLD_DATA / "dataset_228_service_fields.csv")
    ab_svc = pd.read_csv(AB_DATA / "dataset_service_fields.csv")
    old_ids_train = json.loads((SPLIT_DIR / "old_train_ids.json").read_text(encoding="utf-8"))
    old_ids_test = json.loads((SPLIT_DIR / "old_test_ids.json").read_text(encoding="utf-8"))
    ab_ids_test = json.loads((SPLIT_DIR / "absth_test_ids.json").read_text(encoding="utf-8"))
    assert len(old_ids_train) == 153 and len(old_ids_test) == 75 and len(ab_ids_test) == 30
    assert set(old_ids_train) | set(old_ids_test) == set(old_svc["sample_id"].astype(str))
    assert not (set(old_ids_train) & set(old_ids_test))

    old_all = pd.read_csv(OLD_DATA / "dataset_228_all_features.csv").set_index("sample_id")
    old_abl = pd.read_csv(OLD_ABL / "dataset_ablation_features.csv").set_index("sample_id")
    ab_all = pd.read_csv(AB_DATA / "dataset_all_features.csv").set_index("sample_id")
    ab_raw = pd.read_csv(AB_DATA / "dataset_legacy_raw_features.csv").set_index("sample_id")
    # service ids must be present in feature tables
    for ids, df, name in [(old_ids_train + old_ids_test, old_all, "old_all"),
                          (old_ids_train + old_ids_test, old_abl, "old_abl"),
                          (ab_ids_test, ab_all, "ab_all"), (ab_ids_test, ab_raw, "ab_raw")]:
        miss = [s for s in ids if s not in df.index]
        assert not miss, (name, miss[:5])
    old_svc = old_svc.set_index("sample_id")
    ab_svc = ab_svc.set_index("sample_id")
    return old_svc, ab_svc, old_all, old_abl, ab_all, ab_raw, old_ids_train, old_ids_test, ab_ids_test


def model_specs():
    specs = []
    abc_meta = json.loads((ROOT / "models" / "younggc_abc_models_20261221" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid in ABC_ORDER:
        m = abc_meta["models"][mid]
        specs.append({
            "model_group": f"ABC_{mid}", "family": "younggc_abc_20261221",
            "feature_set": mid, "feature_name": m["feature_name"],
            "n_features": int(m["n_features"]), "columns": list(m["feature_columns"]),
            "table": "ablation", "rf_style": "abc_imputer_missing",
        })
    for rel, tag, disp in [
        ("models/new_collection_20261220", "ALL853", "All-feature 853 (incl. M1 slopes)"),
        ("models/new_collection_20261220_no_m1b", "ALL845", "All-feature 845 (no M1 slopes)"),
    ]:
        mm = json.loads((ROOT / rel / "model_metadata.json").read_text(encoding="utf-8"))
        specs.append({
            "model_group": f"BASE_{tag}", "family": "baseline_all_features",
            "feature_set": tag, "feature_name": disp,
            "n_features": int(mm["n_features"]), "columns": list(mm["feature_columns"]),
            "table": "raw", "rf_style": "imputer_only",
        })
    return specs


def make_rf_pipeline(style: str) -> Pipeline:
    if style == "abc_imputer_missing":
        prep = FeatureUnion([
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("missing", MissingIndicator(features="all")),
        ])
        return Pipeline([("prep", prep), ("rf", make_random_forest(seed=SEED))])
    if style == "imputer_only":
        return Pipeline([
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("rf", make_random_forest(seed=SEED)),
        ])
    raise ValueError(style)


def select_catboost_iterations(X: pd.DataFrame, y: np.ndarray, groups: np.ndarray, seed: int = SEED):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    picked = None
    for itr, iva in sgkf.split(X, y, groups):
        if len(np.unique(y[itr])) == 2 and len(np.unique(y[iva])) == 2:
            picked = (itr, iva)
            break
    assert picked is not None, "no class-balanced inner group split"
    itr, iva = picked
    m = make_catboost(seed=seed, iterations=300, early_stopping_rounds=40)
    m.fit(X.iloc[itr], y[itr], eval_set=(X.iloc[iva], y[iva]), verbose=False)
    bi = int(m.get_best_iteration() or 0)
    if bi <= 0:
        bi = 300
    bi = max(20, min(bi, 300))
    return bi, int(len(itr)), int(len(iva))


def eval_row(y, prob, ids, model_base, test_set):
    m = binary_metrics(y, prob, THRESHOLD)
    ci = fast_bootstrap_ci(np.asarray(y, int), np.asarray(prob, float))
    row = {**model_base, "test_set": test_set, **m}
    for k in CI_METRICS:
        row[f"{k}_ci_low"], row[f"{k}_ci_high"] = ci[k]
    return row


def main():
    t_start = time.perf_counter()
    MODELS.mkdir(parents=True, exist_ok=True)
    TABLES.mkdir(parents=True, exist_ok=True)
    old_svc, ab_svc, old_all, old_abl, ab_all, ab_raw, ids_train, ids_test, ids_ab = load_tables()
    ytr = old_svc.loc[ids_train, "label"].to_numpy(int)
    y_old = old_svc.loc[ids_test, "label"].to_numpy(int)
    y_ab = ab_svc.loc[ids_ab, "label"].to_numpy(int)
    y_comb = np.concatenate([y_old, y_ab])
    groups_train = old_svc.loc[ids_train, "mechanism_id"].astype(str).to_numpy()
    specs = model_specs()
    assert len(specs) == 13  # 11 ABC + 2 baseline; x2 algos = 26 models

    metric_rows, domain_rows, pred_rows = [], [], []
    model_meta = {
        "experiment": "retrain_old153_absth30_20261222",
        "train_n": len(ids_train), "train_leak": int(ytr.sum()), "train_benign": int((ytr == 0).sum()),
        "old_test_n": len(ids_test), "absth_test_n": len(ids_ab),
        "threshold": THRESHOLD, "seed": SEED,
        "note": "Trained only on old 153 (mechanism-disjoint holdout). ABSTH used test-only. No tuning on test.",
        "models": {},
    }
    jobs = ["catboost", "random_forest"]
    n_done = 0
    for spec in specs:
        cols = spec["columns"]
        df_train = old_abl if spec["table"] == "ablation" else old_all
        df_ab = ab_all if spec["table"] == "ablation" else ab_raw
        # Explicit column order / id alignment; verify no leakage of metadata columns.
        service_cols = set(old_svc.columns) | set(ab_svc.columns) | {"sample_id"}
        assert not (set(cols) & service_cols), (spec["model_group"], list(set(cols) & service_cols)[:5])
        miss_tr = [c for c in cols if c not in df_train.columns]
        miss_ab = [c for c in cols if c not in df_ab.columns]
        assert not miss_tr and not miss_ab, (spec["model_group"], miss_tr[:3], miss_ab[:3])
        Xtr = df_train.loc[ids_train, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xold = df_train.loc[ids_test, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xab = df_ab.loc[ids_ab, cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        Xcomb = pd.concat([Xold, Xab], axis=0, ignore_index=True)

        for kind in jobs:
            t0 = time.perf_counter()
            mid = f"{spec['model_group']}_{kind}"
            model_path = MODELS / f"{mid}_{'final.cbm' if kind == 'catboost' else 'final.joblib'}"
            extra = {}
            if kind == "catboost":
                best_iter, n_inner_tr, n_inner_va = select_catboost_iterations(Xtr, ytr, groups_train)
                model = make_catboost(seed=SEED, iterations=int(best_iter))
                model.fit(Xtr, ytr, verbose=False)
                model.save_model(str(model_path))
                p_old = np.asarray(model.predict_proba(Xold)[:, 1], dtype=float)
                p_ab = np.asarray(model.predict_proba(Xab)[:, 1], dtype=float)
                extra = {"catboost_best_iteration": int(best_iter),
                         "inner_train_n": n_inner_tr, "inner_val_n": n_inner_va}
            else:
                model = make_rf_pipeline(spec["rf_style"])
                model.fit(Xtr, ytr)
                joblib.dump(model, model_path)
                p_old = np.asarray(model.predict_proba(Xold)[:, 1], dtype=float)
                p_ab = np.asarray(model.predict_proba(Xab)[:, 1], dtype=float)
            p_comb = np.concatenate([p_old, p_ab])
            assert np.all(np.isfinite(p_old)) and np.all(np.isfinite(p_ab))
            model_base = {
                "model_id": mid, "family": spec["family"], "feature_set": spec["feature_set"],
                "feature_name": spec["feature_name"], "model_kind": kind,
                "n_features": spec["n_features"],
                "model_path": str(model_path.relative_to(ROOT)).replace("\\", "/"),
                "threshold": THRESHOLD,
            }
            for test_set, yy, pp, ids in [
                ("old75", y_old, p_old, ids_test),
                ("absth30", y_ab, p_ab, ids_ab),
                ("combined105", y_comb, p_comb, ids_test + ids_ab),
            ]:
                r = eval_row(yy, pp, ids, model_base, test_set)
                r.update(extra)
                r["elapsed_sec"] = round(time.perf_counter() - t0, 2)
                metric_rows.append(r)
            # per-domain on ABSTH30
            ab_dom = ab_svc.loc[ids_ab, "expected_memory_domain"].astype(str).to_numpy()
            for dom in DOMAINS:
                mask = ab_dom == dom
                dm = binary_metrics(y_ab[mask], p_ab[mask], THRESHOLD)
                ci = fast_bootstrap_ci(y_ab[mask], p_ab[mask])
                dr = {**model_base, "domain": dom, "test_set": "absth30", **dm}
                for k in CI_METRICS:
                    dr[f"{k}_ci_low"], dr[f"{k}_ci_high"] = ci[k]
                domain_rows.append(dr)
            # predictions per scenario
            for test_set, yy, pp, ids, svc in [
                ("old75", y_old, p_old, ids_test, old_svc),
                ("absth30", y_ab, p_ab, ids_ab, ab_svc),
            ]:
                for sid, yv, pv in zip(ids, yy, pp):
                    pred = int(pv >= THRESHOLD)
                    pred_rows.append({
                        "model_id": mid, "family": spec["family"], "feature_set": spec["feature_set"],
                        "feature_name": spec["feature_name"], "model_kind": kind,
                        "n_features": spec["n_features"], "test_set": test_set,
                        "sample_id": sid, "label": int(yv), "prob": float(pv), "pred": pred,
                        "correct": int(pred == int(yv)),
                        "wave": str(svc.at[sid, "wave"]),
                        "scenario_type": str(svc.at[sid, "scenario_type"]),
                        "expected_memory_domain": str(svc.at[sid, "expected_memory_domain"]),
                        "analysis_source": str(svc.at[sid, "analysis_source"]),
                        "family_id": str(svc.at[sid, "family_id"]),
                        "mechanism_id": str(svc.at[sid, "mechanism_id"]),
                    })
            model_meta["models"][mid] = {
                **model_base, "feature_columns": cols,
                "rf_style": spec["rf_style"] if kind == "random_forest" else None,
                **extra,
            }
            n_done += 1
            print(f"[{n_done:02d}/26] {mid} feats={spec['n_features']} "
                  f"old75 F1={metric_rows[-3]['F1']:.3f} absth30 F1={metric_rows[-2]['F1']:.3f} "
                  f"comb F1={metric_rows[-1]['F1']:.3f} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
            # incremental saves after every model
            pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
            pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain_absth.csv", index=False)
            pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)
            (MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # ---------------- data checks & univariate diagnostics ----------------
    old_f6 = old_abl.loc[ids_test, "f6_alloc_rate_over_xmx_per_s"].astype(float).to_numpy()
    ab_f6 = ab_all.loc[ids_ab, "f6_alloc_rate_over_xmx_per_s"].astype(float).to_numpy()
    old_ygc = old_abl.loc[ids_test, "ygc_d_1"].astype(float).to_numpy()
    ab_ygc = ab_all.loc[ids_ab, "ygc_d_1"].astype(float).to_numpy()
    uni = {
        "old75_F6": {"benign_median": float(np.median(old_f6[y_old == 0])),
                     "leak_median": float(np.median(old_f6[y_old == 1])),
                     "auc": float(roc_auc_score(y_old, old_f6))},
        "absth30_F6": {"benign_median": float(np.median(ab_f6[y_ab == 0])),
                       "leak_median": float(np.median(ab_f6[y_ab == 1])),
                       "auc": float(roc_auc_score(y_ab, ab_f6))},
        "old75_ygc_d_1_auc": float(roc_auc_score(y_old, old_ygc)),
        "absth30_ygc_d_1_auc": float(roc_auc_score(y_ab, ab_ygc)),
    }

    metrics_df = pd.DataFrame(metric_rows)
    metrics_df.to_csv(TABLES / "metrics_all_models.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain_absth.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    # ---------------- existing models on the same ABSTH30 (reference only) ----------------
    existing_full = pd.read_csv(EXISTING_TABLES / "metrics_all_models.csv")
    existing_pred = pd.read_csv(EXISTING_TABLES / "predictions_per_scenario.csv")
    existing_pred = existing_pred[existing_pred["sample_id"].isin(set(ids_ab))].copy()
    assert existing_pred.groupby("model_id")["sample_id"].nunique().eq(30).all(), existing_pred.groupby("model_id")["sample_id"].nunique().value_counts().to_dict()
    ex_rows = []
    for mid, g in existing_pred.groupby("model_id", sort=False):
        g = g.set_index("sample_id").loc[ids_ab]
        yy = g["label"].to_numpy(int)
        pp = g["prob"].to_numpy(float)
        meta0 = g.iloc[0]
        mrow = existing_full[existing_full["model_id"] == mid].iloc[0]
        base = {"model_id": mid, "family": mrow["family"], "feature_set": mrow["feature_set"],
                "feature_name": mrow["feature_name"], "model_kind": mrow["model_kind"],
                "n_features": int(mrow["n_features"]), "test_set": "absth30",
                "threshold": THRESHOLD}
        r = eval_row(yy, pp, ids_ab, base, "absth30")
        ex_rows.append(r)
    ex_df = pd.DataFrame(ex_rows)
    ex_df.to_csv(TABLES / "existing_models_on_absth30.csv", index=False)

    # matched comparison retrained vs existing on ABSTH30
    new_ab = metrics_df[metrics_df["test_set"] == "absth30"].copy()
    key = ["feature_set", "model_kind"]
    comp = new_ab.merge(
        ex_df, on=key, how="inner", suffixes=("_retrained", "_existing"),
    )
    assert len(comp) == 26, len(comp)
    comp["delta_F1"] = comp["F1_retrained"] - comp["F1_existing"]
    comp["delta_PR_AUC"] = comp["PR_AUC_retrained"] - comp["PR_AUC_existing"]
    comp["delta_ROC_AUC"] = comp["ROC_AUC_retrained"] - comp["ROC_AUC_existing"]
    comp["delta_Brier"] = comp["Brier_retrained"] - comp["Brier_existing"]
    comp.to_csv(TABLES / "compare_retrained_vs_existing_absth30.csv", index=False)

    summary = {
        "experiment": "retrain_old153_absth30_20261222",
        "n_models": int(metrics_df["model_id"].nunique()),
        "n_metric_rows": int(len(metrics_df)),
        "split_summary_path": str((SPLIT_DIR / "split_summary.json").relative_to(ROOT)).replace("\\", "/"),
        "test_sets": {"old75": int(len(ids_test)), "absth30": int(len(ids_ab)), "combined105": 105},
        "class_balance": {"old75": {"leak": int(y_old.sum()), "benign": int((y_old == 0).sum())},
                          "absth30": {"leak": int(y_ab.sum()), "benign": int((y_ab == 0).sum())}},
        "bootstrap": {"n_boot": N_BOOT, "seed": BOOT_SEED, "method": "stratified sample-level bootstrap"},
        "univariate_diagnostics": uni,
        "best_by_test_set": {},
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
    }
    for ts in ["old75", "absth30", "combined105"]:
        sub = metrics_df[metrics_df["test_set"] == ts]
        summary["best_by_test_set"][ts] = {
            "best_F1": sub.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "TPR", "FPR"]].to_dict(),
            "best_PR_AUC": sub.sort_values("PR_AUC", ascending=False).iloc[0][["model_id", "PR_AUC"]].to_dict(),
            "best_ROC_AUC": sub.sort_values("ROC_AUC", ascending=False).iloc[0][["model_id", "ROC_AUC"]].to_dict(),
            "best_Brier": sub.sort_values("Brier", ascending=True).iloc[0][["model_id", "Brier"]].to_dict(),
        }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    print("ALL DONE", round(time.perf_counter() - t_start, 1), "s", flush=True)


if __name__ == "__main__":
    main()
