# -*- coding: utf-8 -*-
"""Train and evaluate the four final HEAPHERO-12 models of CANDIDATE_FINAL_MODEL_3.

Author: Avdiyants Petr Stanislavovich, group M8O-206SV-25.

Models:
  1. HEAPHERO_LOGREG__HH12
  2. HEAPHERO_LOGREG_XGBOOST_50_50__HH12
  3. HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12
  4. HEAPHERO_LOGREG_CATBOOST_50_50__HH12

Training data: loadmatched150 + extended150 = 300 rows.
External tests: old228 (and registered subsets), reverse90, ABSTH90/30,
controlling_stake_new, controlling_stake_legacy.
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
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

PKG = Path(__file__).resolve().parents[2]
DATA = PKG / "data"
MODELS = PKG / "models"
RESULTS = PKG / "results" / "tables"
RESULTS.mkdir(parents=True, exist_ok=True)
MODELS.mkdir(parents=True, exist_ok=True)

SEED = 42
CV_SEED = 2026
THRESHOLD = 0.5
N_BOOT = 1000
BOOT_SEED = 2026
AUTHOR = "Авдиянц Петр Станиславович"

MODEL_IDS = {
    "logreg": "HEAPHERO_LOGREG__HH12",
    "logreg_xgboost": "HEAPHERO_LOGREG_XGBOOST_50_50__HH12",
    "logreg_random_forest": "HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12",
    "logreg_catboost": "HEAPHERO_LOGREG_CATBOOST_50_50__HH12",
}
MODEL_FOLDERS = {
    "logreg": "HEAPHERO_LOGREG__HH12",
    "logreg_xgboost": "HEAPHERO_LOGREG_XGBOOST_50_50__HH12",
    "logreg_random_forest": "HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12",
    "logreg_catboost": "HEAPHERO_LOGREG_CATBOOST_50_50__HH12",
}


def make_logreg():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
        ("lr", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
    ])


def make_rf():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("rf", RandomForestClassifier(
            n_estimators=400, max_depth=4, min_samples_leaf=2,
            class_weight="balanced_subsample", random_state=SEED, n_jobs=1,
        )),
    ])


def make_catboost():
    return CatBoostClassifier(
        iterations=300, depth=2, learning_rate=0.05, l2_leaf_reg=6.0,
        loss_function="Logloss", eval_metric="AUC", bootstrap_type="Bayesian",
        bagging_temperature=1.0, random_seed=SEED, thread_count=1,
        allow_writing_files=False, verbose=False, boosting_type="Plain",
    )


def make_xgboost():
    return XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=2.0, min_child_weight=1.0,
        objective="binary:logistic", eval_metric="logloss", tree_method="hist",
        random_state=SEED, n_jobs=1,
    )


def proba(model, X):
    p = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
    if not np.all(np.isfinite(p)):
        raise RuntimeError("non-finite probability")
    return p


def point_metrics(y, p, threshold=THRESHOLD):
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    tnr = tn / (tn + fp) if (tn + fp) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) else 0.0
    both = len(set(y.tolist())) == 2
    return {
        "n": int(len(y)), "n_pos": int(y.sum()), "threshold": float(threshold),
        "TP": int(tp), "FP": int(fp), "TN": int(tn), "FN": int(fn),
        "TPR": float(tpr), "Recall": float(tpr), "FPR": float(fpr), "TNR": float(tnr),
        "Precision": float(prec), "F1": float(f1),
        "BalancedAccuracy": float(0.5 * (tpr + tnr)) if np.isfinite(tpr) and np.isfinite(tnr) else float("nan"),
        "ROC_AUC": float(roc_auc_score(y, p)) if both else float("nan"),
        "PR_AUC": float(average_precision_score(y, p)) if both else float("nan"),
        "Brier": float(brier_score_loss(y, p)) if len(y) else float("nan"),
        "Accuracy": float((tp + tn) / len(y)) if len(y) else float("nan"),
    }


def bootstrap_ci(y, p, n_boot=N_BOOT, seed=BOOT_SEED):
    rng = np.random.default_rng(seed)
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    if len(set(y.tolist())) != 2:
        return {}
    by_class = [np.where(y == c)[0] for c in (0, 1)]
    vals = {k: [] for k in ["F1", "ROC_AUC", "PR_AUC", "Accuracy"]}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(ix, size=len(ix), replace=True) for ix in by_class])
        m = point_metrics(y[idx], p[idx])
        for k in vals:
            if np.isfinite(m[k]):
                vals[k].append(m[k])
    out = {}
    for k, v in vals.items():
        out[f"{k}_lo95"] = float(np.percentile(v, 2.5)) if v else float("nan")
        out[f"{k}_hi95"] = float(np.percentile(v, 97.5)) if v else float("nan")
    return out


def load_corpus(prefix, main_data=True):
    if main_data:
        fx = DATA / "training" / f"features_{prefix}.csv"
        fm = DATA / "training" / f"service_fields_{prefix}.csv"
    else:
        fx = DATA / "evaluation" / f"features_{prefix}.csv"
        fm = DATA / "evaluation" / f"service_fields_{prefix}.csv"
    X = pd.read_csv(fx).set_index("sample_id")
    meta = pd.read_csv(fm).set_index("sample_id").loc[X.index]
    return X, meta


def main():
    t0 = time.perf_counter()
    fdoc = json.loads((PKG / "config" / "feature_columns.json").read_text(encoding="utf-8"))
    cols = fdoc["columns"]
    assert len(cols) == 12

    # train 300
    X_lm, m_lm = load_corpus("loadmatched150", True)
    X_ext, m_ext = load_corpus("extended150", True)
    Xtr = pd.concat([X_lm, X_ext], axis=0)
    mtr = pd.concat([m_lm, m_ext], axis=0)
    ytr = mtr["label"].astype(int).to_numpy()
    assert len(Xtr) == 300 and int(ytr.sum()) == 150
    assert Xtr.index.is_unique
    Xtr = Xtr[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)

    # external corpora
    X_old, m_old = load_corpus("old228", False)
    X_rev, m_rev = load_corpus("reverse90", False)
    X_ab, m_ab = load_corpus("absth90", False)
    X_csn, m_csn = load_corpus("controlling_stake_new", False)
    X_csl, m_csl = load_corpus("controlling_stake_legacy", False)
    subset_ids = json.loads((PKG / "config" / "evaluation_subset_ids.json").read_text(encoding="utf-8"))["subsets"]
    test_frames = {
        "old228_all": (X_old, m_old),
        "old75": (X_old.loc[subset_ids["old75"]], m_old.loc[subset_ids["old75"]]),
        "old75_clean": (X_old.loc[subset_ids["old75_clean"]], m_old.loc[subset_ids["old75_clean"]]),
        "old153_all": (X_old.loc[subset_ids["old153_all"]], m_old.loc[subset_ids["old153_all"]]),
        "old153_clean": (X_old.loc[subset_ids["old153_clean"]], m_old.loc[subset_ids["old153_clean"]]),
        "reverse90": (X_rev, m_rev),
        "ABSTH90": (X_ab, m_ab),
        "ABSTH30": (X_ab.loc[subset_ids["ABSTH30"]], m_ab.loc[subset_ids["ABSTH30"]]),
        "controlling_stake_new": (X_csn, m_csn),
        "controlling_stake_legacy": (X_csl, m_csl),
    }
    train_ids = set(Xtr.index.astype(str))
    for name, (X, m) in test_frames.items():
        Xx = X[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        assert set(Xx.index.astype(str)).isdisjoint(train_ids), name
        assert len(Xx) == len(m) and len(set(m["label"].astype(int))) == 2, name
        test_frames[name] = (Xx, m)

    # OOF 5-fold
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)
    oof_comp = {k: np.zeros(len(Xtr), dtype=float) for k in ["logreg", "catboost", "random_forest", "xgboost"]}
    for fold, (tr_idx, va_idx) in enumerate(skf.split(Xtr, ytr), 1):
        Xa, Xb = Xtr.iloc[tr_idx], Xtr.iloc[va_idx]
        ya = ytr[tr_idx]
        for kind, maker in [
            ("logreg", make_logreg), ("catboost", make_catboost),
            ("random_forest", make_rf), ("xgboost", make_xgboost),
        ]:
            m = maker()
            m.fit(Xa, ya)
            oof_comp[kind][va_idx] = proba(m, Xb)
        print("oof fold", fold, "done", flush=True)

    oof_models = {
        "logreg": oof_comp["logreg"],
        "logreg_xgboost": 0.5 * (oof_comp["logreg"] + oof_comp["xgboost"]),
        "logreg_random_forest": 0.5 * (oof_comp["logreg"] + oof_comp["random_forest"]),
        "logreg_catboost": 0.5 * (oof_comp["logreg"] + oof_comp["catboost"]),
    }

    # final fit on all 300
    fitted = {
        "logreg": make_logreg().fit(Xtr, ytr),
        "catboost": make_catboost().fit(Xtr, ytr),
        "random_forest": make_rf().fit(Xtr, ytr),
        "xgboost": make_xgboost().fit(Xtr, ytr),
    }

    # save models: each final model has its own folder and all needed artifacts
    for model_key, folder in MODEL_FOLDERS.items():
        d = MODELS / folder
        if d.exists():
            for p in d.iterdir():
                if p.is_file():
                    p.unlink()
        d.mkdir(parents=True, exist_ok=True)
        mid = MODEL_IDS[model_key]
        if model_key == "logreg":
            joblib.dump(fitted["logreg"], d / "model.joblib")
            components = ["model.joblib"]
            weights = {"logreg": 1.0}
        else:
            tree_kind = model_key.replace("logreg_", "")
            joblib.dump(fitted["logreg"], d / "logreg.joblib")
            if tree_kind == "xgboost":
                fitted["xgboost"].get_booster().save_model(str(d / "xgboost.json"))
                tree_file = "xgboost.json"
            elif tree_kind == "random_forest":
                joblib.dump(fitted["random_forest"], d / "random_forest.joblib")
                tree_file = "random_forest.joblib"
            elif tree_kind == "catboost":
                fitted["catboost"].save_model(str(d / "catboost.cbm"))
                tree_file = "catboost.cbm"
            components = ["logreg.joblib", tree_file]
            weights = {"logreg": 0.5, tree_kind: 0.5}
        meta = {
            "model_id": mid,
            "release": "CANDIDATE_FINAL_MODEL_3",
            "date": "2026-12-25",
            "author": AUTHOR,
            "feature_set": "HH12",
            "features": cols,
            "n_features": len(cols),
            "train_corpus": "loadmatched150 + extended150 (300 rows: 150 leak / 150 benign)",
            "n_train": 300,
            "threshold": THRESHOLD,
            "seed": SEED,
            "cv_seed": CV_SEED,
            "components": components,
            "weights": weights,
            "folder": folder,
            "model_relpath": f"models/{folder}",
            "logreg_params": {"penalty": "l2", "C": 1.0, "solver": "lbfgs", "max_iter": 2000,
                              "class_weight": "balanced", "imputer": "median", "scaler": "standard"},
            "tree_params": {"catboost": {"iterations": 300, "depth": 2, "learning_rate": 0.05,
                                         "l2_leaf_reg": 6.0, "bootstrap_type": "Bayesian",
                                         "bagging_temperature": 1.0},
                            "random_forest": {"n_estimators": 400, "max_depth": 4,
                                              "min_samples_leaf": 2, "class_weight": "balanced_subsample"},
                            "xgboost": {"n_estimators": 300, "max_depth": 3, "learning_rate": 0.05,
                                        "subsample": 0.8, "colsample_bytree": 0.8, "reg_lambda": 2.0}},
        }
        (d / "model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    # OOF metrics / predictions
    oof_rows, oof_pred_rows = [], []
    for model_key, p in oof_models.items():
        mid = MODEL_IDS[model_key]
        for split_name, mask in [
            ("train300_oof", np.ones(len(Xtr), dtype=bool)),
            ("oof_loadmatched150", (mtr["corpus"].astype(str).to_numpy() == "loadmatched150")),
            ("oof_extended150", (mtr["corpus"].astype(str).to_numpy() == "extended150")),
        ]:
            m = point_metrics(ytr[mask], p[mask])
            oof_rows.append({"model": model_key, "model_id": mid, "split": split_name, **m})
        for sid, yi, pi in zip(Xtr.index.astype(str), ytr, p):
            oof_pred_rows.append({"model": model_key, "model_id": mid, "split": "train300_oof",
                                  "sample_id": sid, "label": int(yi), "probability": float(pi),
                                  "prediction": int(pi >= THRESHOLD),
                                  "correct": int((pi >= THRESHOLD) == yi)})
            subcorpus = "loadmatched150" if sid in set(X_lm.index.astype(str)) else "extended150"
            oof_pred_rows[-1]["train_corpus"] = subcorpus
    pd.DataFrame(oof_rows).to_csv(RESULTS / "metrics_oof_train300.csv", index=False)
    pd.DataFrame(oof_pred_rows).to_csv(RESULTS / "predictions_oof_train300.csv", index=False)

    # external predictions/metrics
    for model_key, folder in MODEL_FOLDERS.items():
        d = MODELS / folder
        if model_key == "logreg":
            fitted_models = {"logreg": fitted["logreg"]}
        else:
            tree_kind = model_key.replace("logreg_", "")
            fitted_models = {"logreg": fitted["logreg"], tree_kind: fitted[tree_kind]}
        # keep references for evaluation below
    ext_rows, ext_pred_rows = [], []
    for model_key, folder in MODEL_FOLDERS.items():
        mid = MODEL_IDS[model_key]
        if model_key == "logreg":
            components = {"logreg": fitted["logreg"]}
        else:
            tree_kind = model_key.replace("logreg_", "")
            components = {"logreg": fitted["logreg"], tree_kind: fitted[tree_kind]}
        for tname, (Xt, mt) in test_frames.items():
            yt = mt["label"].astype(int).to_numpy()
            ps = [proba(model, Xt) for model in components.values()]
            p = np.mean(ps, axis=0)
            m = point_metrics(yt, p)
            ci = bootstrap_ci(yt, p)
            ext_rows.append({
                "model": model_key, "model_id": mid, "test": tname,
                "n": len(yt), **m, **ci,
                "nan_input_cells": int(Xt.isna().sum().sum()),
                "mean_prob_benign": float(np.mean(p[yt == 0])),
                "mean_prob_leak": float(np.mean(p[yt == 1])),
            })
            for sid, yi, pi in zip(Xt.index.astype(str), yt, p):
                ext_pred_rows.append({"model": model_key, "model_id": mid, "test": tname,
                                      "sample_id": sid, "label": int(yi),
                                      "probability": float(pi), "prediction": int(pi >= THRESHOLD),
                                      "correct": int((pi >= THRESHOLD) == yi)})
    ext_df = pd.DataFrame(ext_rows)
    ext_df.to_csv(RESULTS / "metrics_external_all.csv", index=False)
    pd.DataFrame(ext_pred_rows).to_csv(RESULTS / "predictions_external_all.csv", index=False)

    # old228 by domain
    dom_rows = []
    for model_key in MODEL_FOLDERS:
        sub = pd.DataFrame(ext_pred_rows)
        sub = sub[(sub.model == model_key) & (sub.test == "old228_all")]
        for dom in sorted(m_old["domain"].astype(str).unique()):
            ids = m_old.index[m_old["domain"].astype(str) == dom].astype(str)
            g = sub[sub["sample_id"].isin(ids)]
            if len(g) == 0:
                continue
            y = g["label"].astype(int).to_numpy()
            p = g["probability"].astype(float).to_numpy()
            m = point_metrics(y, p) if len(set(y.tolist())) == 2 else {
                **point_metrics(y, p),
                "ROC_AUC": float("nan"), "PR_AUC": float("nan")}
            dom_rows.append({"model": model_key, "model_id": MODEL_IDS[model_key], "domain": dom, **m})
    pd.DataFrame(dom_rows).to_csv(RESULTS / "old228_by_domain_metrics.csv", index=False)

    # LogReg coefficients
    lr_model = fitted["logreg"]
    lr = lr_model.named_steps["lr"]
    scaler = lr_model.named_steps["scaler"]
    coef = lr.coef_[0]
    pd.DataFrame({
        "feature": cols,
        "coef_standardized": coef,
        "abs_coef": np.abs(coef),
        "odds_ratio": np.exp(coef),
        "scaler_mean": scaler.mean_,
        "scaler_scale": scaler.scale_,
        "intercept": lr.intercept_[0],
        "C": lr.C,
    }).sort_values("abs_coef", ascending=False).to_csv(RESULTS / "logreg_coefficients.csv", index=False)

    # feature importance for tree components
    imp_rows = []
    cb_imp = np.asarray(fitted["catboost"].get_feature_importance(type="PredictionValuesChange"), dtype=float)
    rf_imp = np.asarray(fitted["random_forest"].named_steps["rf"].feature_importances_, dtype=float)
    score = fitted["xgboost"].get_booster().get_score(importance_type="gain", fmap="")
    xgb_imp = np.array([float(score.get(f, 0.0)) for f in cols], dtype=float)
    for comp, vals, itype in [
        ("catboost", cb_imp, "PredictionValuesChange"),
        ("random_forest", rf_imp, "impurity_importance"),
        ("xgboost", xgb_imp, "gain"),
    ]:
        total = float(np.sum(vals))
        for f, raw in zip(cols, vals):
            imp_rows.append({"component": comp, "feature": f, "raw_importance": float(raw),
                             "norm_importance": float(raw / total) if total > 0 else float(raw),
                             "importance_type": itype})
    pd.DataFrame(imp_rows).to_csv(RESULTS / "feature_importance_trees.csv", index=False)

    # summary
    summary = {
        "release": "CANDIDATE_FINAL_MODEL_3",
        "author": AUTHOR,
        "date": "2026-12-25",
        "features": cols,
        "n_features": len(cols),
        "train": {"loadmatched150": 150, "extended150": 150, "total": 300, "leak": 150, "benign": 150},
        "models": MODEL_IDS,
        "threshold": THRESHOLD,
        "cv": "StratifiedKFold(5, shuffle=True, random_state=2026)",
        "external_tests": {
            name: {"n": int(len(mt)), "leak": int(mt["label"].sum()),
                   "benign": int((mt["label"] == 0).sum())}
            for name, (Xt, mt) in test_frames.items()
        },
        "oof_metrics": oof_rows,
        "external_metrics_file": "results/tables/metrics_external_all.csv",
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (RESULTS / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("oof_metrics",)}, ensure_ascii=False, indent=2), flush=True)
    print("saved results", RESULTS, "models", MODELS, "elapsed", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
