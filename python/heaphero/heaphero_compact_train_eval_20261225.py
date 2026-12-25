# -*- coding: utf-8 -*-
"""HEAPHERO COMPACT (2026-12-25): train on BOTH load-matched corpora (150+150=300)
and evaluate on the remaining corpora.

Protocol:
  * train300 = loadmatched150 (a_bullet_load_matched_train_20261222)
             + extended150    (a_bullet_load_matched_extended_20261223)
  * 5-fold StratifiedKFold OOF on train300 (seed 2026)
  * final models trained on all 300, fixed threshold 0.5
  * external tests:
      - old228_all (228) + subsets old75 (75), old75_clean (59),
        old153_all (153), old153_clean (109)
      - reverse90 (90)
      - ABSTH90 (90), ABSTH30 (30)
      - controlling_stake_new (50), controlling_stake_legacy (50)
  * two feature sets:
      HH10  = 10 article-derived signals only
      HH12  = HH10 + metaspace velocity + off-heap residual slope
  * models: CatBoost, RandomForest, XGBoost
No test labels used for training/tuning; threshold fixed 0.5.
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
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluation.metrics import binary_metrics  # noqa: E402

DATA = ROOT / "data" / "heaphero_compact_20261225"
PKG1 = ROOT.parent / "CANDIDATE_FINAL_MODEL_1"
MODELS = ROOT / "models" / "heaphero_compact_20261225"
TABLES = ROOT / "reports" / "tables" / "heaphero_compact_20261225"
for d in (MODELS, TABLES):
    d.mkdir(parents=True, exist_ok=True)

SEED = 42
CV_SEED = 2026
THRESHOLD = 0.5
EPS = 1e-12
MODEL_IDS = {"catboost": "HEAPHERO_HH_CATBOOST", "random_forest": "HEAPHERO_HH_RANDOM_FOREST", "xgboost": "HEAPHERO_HH_XGBOOST"}


def make_catboost():
    return CatBoostClassifier(
        iterations=300, depth=2, learning_rate=0.05, l2_leaf_reg=6.0,
        loss_function="Logloss", eval_metric="AUC", bootstrap_type="Bayesian",
        bagging_temperature=1.0, random_seed=SEED, thread_count=1,
        allow_writing_files=False, verbose=False, boosting_type="Plain",
    )


def make_rf():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("rf", RandomForestClassifier(
            n_estimators=400, max_depth=4, min_samples_leaf=2,
            class_weight="balanced_subsample", random_state=SEED, n_jobs=1,
        )),
    ])


def make_xgb():
    return XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=2.0, min_child_weight=1.0,
        objective="binary:logistic", eval_metric="logloss", tree_method="hist",
        random_state=SEED, n_jobs=1,
    )


MAKERS = {"catboost": make_catboost, "random_forest": make_rf, "xgboost": make_xgb}


def proba(model, X):
    return np.asarray(model.predict_proba(X)[:, 1], dtype=float)


def main():
    t0 = time.perf_counter()
    fdoc = json.loads((DATA / "feature_columns.json").read_text(encoding="utf-8"))
    CORE10 = fdoc["core10"]
    ALL12 = fdoc["columns"]
    SETS = {"HH10": CORE10, "HH12": ALL12}

    Xtr = pd.read_csv(DATA / "features_train300.csv").set_index("sample_id")
    mtr = pd.read_csv(DATA / "service_fields_train300.csv").set_index("sample_id").loc[Xtr.index]
    ytr = mtr["label"].astype(int).to_numpy()
    assert len(Xtr) == 300 and int(ytr.sum()) == 150 and len(set(ytr)) == 2

    # external corpora
    ext = {}
    for corpus in ["old228", "reverse90", "absth90", "controlling_stake_new", "controlling_stake_legacy"]:
        X = pd.read_csv(DATA / f"features_{corpus}.csv").set_index("sample_id")
        meta = pd.read_csv(DATA / f"service_fields_{corpus}.csv").set_index("sample_id").loc[X.index]
        ext[corpus] = (X, meta)
    # subsets from V3/V4 registered splits
    ids_doc = json.loads((PKG1 / "config" / "training_and_eval_ids.json").read_text(encoding="utf-8"))
    old_train_ids = json.loads((ROOT / "data" / "retrain_old153_absth30_20261222" / "old_train_ids.json").read_text(encoding="utf-8"))
    if isinstance(old_train_ids, dict):
        old_train_ids = old_train_ids.get("scenario_ids") or old_train_ids.get("ids") or list(old_train_ids.values())[0]
        old_train_ids = list(map(str, old_train_ids))
    else:
        old_train_ids = list(map(str, old_train_ids))
    old_test_ids = json.loads((ROOT / "data" / "retrain_old153_absth30_20261222" / "old_test_ids.json").read_text(encoding="utf-8"))
    if isinstance(old_test_ids, dict):
        old_test_ids = old_test_ids.get("scenario_ids") or old_test_ids.get("ids") or list(old_test_ids.values())[0]
        old_test_ids = list(map(str, old_test_ids))
    else:
        old_test_ids = list(map(str, old_test_ids))
    subset_defs = {
        "old228_all": ("old228", None),
        "old75": ("old228", list(map(str, ids_doc["old75_external_test"]["scenario_ids"]))),
        "old75_clean": ("old228", list(map(str, ids_doc["old75_clean_subset"]["scenario_ids"]))),
        "old153_all": ("old228", old_train_ids),
        "old153_clean": ("old228", list(map(str, ids_doc["synthetic_old153"]["source_ids"]))),
        "reverse90": ("reverse90", None),
        "ABSTH90": ("absth90", None),
        "ABSTH30": ("absth90", list(map(str, ids_doc["absth30_external_subset"]["scenario_ids"]))),
        "controlling_stake_new": ("controlling_stake_new", None),
        "controlling_stake_legacy": ("controlling_stake_legacy", None),
    }
    test_sets = {}
    for name, (corpus, ids) in subset_defs.items():
        X, meta = ext[corpus]
        if ids is not None:
            missing = sorted(set(ids) - set(X.index.astype(str)))
            if missing:
                raise AssertionError((name, "missing", missing[:5]))
            X = X.loc[ids]
            meta = meta.loc[ids]
        y = meta["label"].astype(int).to_numpy()
        assert len(X) == len(meta) and len(set(y)) == 2, (name, len(X), np.unique(y))
        test_sets[name] = (X, meta, y)
        print("testset", name, len(X), "leak", int(y.sum()), "benign", int((y == 0).sum()), flush=True)

    # assert disjoint train/test ids
    train_ids = set(Xtr.index.astype(str))
    for name, (X, meta, y) in test_sets.items():
        overlap = train_ids & set(X.index.astype(str))
        assert not overlap, (name, sorted(overlap)[:5])

    # univariate AUCs for diagnostics
    uni_rows = []
    from sklearn.metrics import roc_auc_score
    for feat in ALL12:
        row = {"feature": feat, "set": "CORE10" if feat in CORE10 else "ANALOGY2"}
        v = pd.to_numeric(Xtr[feat], errors="coerce").to_numpy(float)
        ok = np.isfinite(v)
        row["auc_train300"] = float(roc_auc_score(ytr[ok], v[ok])) if ok.sum() > 5 and len(set(ytr[ok])) == 2 else np.nan
        for name in ["old228_all", "old75_clean", "reverse90", "ABSTH90", "controlling_stake_new", "controlling_stake_legacy"]:
            X, meta, y = test_sets[name]
            xv = pd.to_numeric(X[feat], errors="coerce").to_numpy(float)
            good = np.isfinite(xv)
            if good.sum() > 5 and len(set(y[good])) == 2:
                row[f"auc_{name}"] = float(roc_auc_score(y[good], xv[good]))
            else:
                row[f"auc_{name}"] = np.nan
        uni_rows.append(row)
    pd.DataFrame(uni_rows).to_csv(TABLES / "feature_univariate_auc.csv", index=False)

    # ---- OOF and final fit for each feature set / model ----
    oof_rows, ext_rows, imp_rows, pred_rows = [], [], [], []
    metadata = {}
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)

    for set_name, cols in SETS.items():
        Xtrain = Xtr[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        for kind in ["catboost", "random_forest", "xgboost"]:
            mid = f"{MODEL_IDS[kind]}__{set_name}"
            t1 = time.perf_counter()
            # OOF
            p_oof = np.zeros(len(Xtrain), dtype=float)
            for tr_idx, va_idx in skf.split(Xtrain, ytr):
                model = MAKERS[kind]()
                model.fit(Xtrain.iloc[tr_idx], ytr[tr_idx])
                p_oof[va_idx] = proba(model, Xtrain.iloc[va_idx])
            oof_m = binary_metrics(ytr, p_oof, THRESHOLD)
            oof_rows.append({"feature_set": set_name, "model": kind, "model_id": mid, "split": "train300_oof", "n": len(ytr), **oof_m})
            # OOF by source corpus
            for src in ["loadmatched150", "extended150"]:
                mask = (mtr["corpus"].astype(str).to_numpy() == src)
                m = binary_metrics(ytr[mask], p_oof[mask], THRESHOLD)
                oof_rows.append({"feature_set": set_name, "model": kind, "model_id": mid, "split": f"oof_{src}", "n": int(mask.sum()), **m})
                for sid, yi, pi in zip(Xtrain.index[mask], ytr[mask], p_oof[mask]):
                    pred_rows.append({"feature_set": set_name, "model": kind, "split": f"oof_{src}", "sample_id": sid,
                                      "label": int(yi), "probability": float(pi), "prediction": int(pi >= THRESHOLD),
                                      "correct": int((pi >= THRESHOLD) == yi)})
            # final fit on 300
            model = MAKERS[kind]()
            model.fit(Xtrain, ytr)
            # save models only for HH12 (primary) and HH10 ablation in separate folders
            subdir = MODELS / set_name
            subdir.mkdir(exist_ok=True)
            if kind == "catboost":
                model.save_model(str(subdir / f"{mid}.cbm"))
            elif kind == "random_forest":
                joblib.dump(model, subdir / f"{mid}.joblib")
            else:
                model.save_model(str(subdir / f"{mid}.json"))
            # external eval
            for tname, (Xt, mt, yt) in test_sets.items():
                Xc = Xt[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
                pt = proba(model, Xc)
                m = binary_metrics(yt, pt, THRESHOLD)
                ext_rows.append({
                    "feature_set": set_name, "model": kind, "model_id": mid, "test": tname,
                    "corpus": subset_defs[tname][0], "n": len(yt), **m,
                    "nan_input_cells": int(Xc.isna().sum().sum()),
                    "mean_prob_benign": float(np.mean(pt[yt == 0])),
                    "mean_prob_leak": float(np.mean(pt[yt == 1])),
                })
                for sid, yi, pi in zip(Xc.index, yt, pt):
                    pred_rows.append({"feature_set": set_name, "model": kind, "split": tname, "sample_id": sid,
                                      "label": int(yi), "probability": float(pi), "prediction": int(pi >= THRESHOLD),
                                      "correct": int((pi >= THRESHOLD) == yi)})
            # feature importance
            if kind == "catboost":
                imp = np.asarray(model.get_feature_importance(type="PredictionValuesChange"), dtype=float)
                imp_type = "PredictionValuesChange"
            elif kind == "random_forest":
                imp = np.asarray(model.named_steps["rf"].feature_importances_, dtype=float)
                imp_type = "impurity_importance"
            else:
                score = model.get_booster().get_score(importance_type="gain", fmap="")
                imp = np.array([float(score.get(f, 0.0)) for f in cols], dtype=float)
                imp_type = "gain"
            total = float(np.sum(imp))
            norm = imp / total if total > EPS else imp
            for feat, raw, nv in zip(cols, imp, norm):
                imp_rows.append({"feature_set": set_name, "model": kind, "feature": feat,
                                 "raw_importance": float(raw), "norm_importance": float(nv),
                                 "importance_type": imp_type})
            metadata[mid] = {
                "model_id": mid, "release": "HEAPHERO_COMPACT_20261225", "model_kind": kind,
                "feature_set": set_name, "n_features": len(cols), "features": cols,
                "train": "loadmatched150 + extended150 = 300", "n_train": 300,
                "n_train_leak": 150, "n_train_benign": 150,
                "threshold": THRESHOLD, "seed": SEED, "cv_seed": CV_SEED,
                "model_relpath": f"models/{set_name}/{mid}." + ("cbm" if kind == "catboost" else "joblib" if kind == "random_forest" else "json"),
                "params": {"catboost": "iterations=300, depth=2, lr=0.05, l2=6, Bayesian bootstrap",
                           "random_forest": "n_estimators=400, max_depth=4, min_samples_leaf=2, class_weight=balanced_subsample, median imputer",
                           "xgboost": "n_estimators=300, max_depth=3, lr=0.05, subsample=0.8, colsample_bytree=0.8, reg_lambda=2"}[kind],
                "train_oof_F1": oof_m["F1"], "train_oof_ROC_AUC": oof_m["ROC_AUC"],
            }
            print(f"done {set_name} {kind} OOF F1={oof_m['F1']:.3f} ROC={oof_m['ROC_AUC']:.3f} [{time.perf_counter()-t1:.1f}s]", flush=True)

    oof_df = pd.DataFrame(oof_rows)
    ext_df = pd.DataFrame(ext_rows)
    imp_df = pd.DataFrame(imp_rows)
    pred_df = pd.DataFrame(pred_rows)
    oof_df.to_csv(TABLES / "metrics_oof_train300.csv", index=False)
    ext_df.to_csv(TABLES / "metrics_external_all.csv", index=False)
    imp_df.to_csv(TABLES / "feature_importance.csv", index=False)
    pred_df.to_csv(TABLES / "predictions_all.csv", index=False)
    (MODELS / "model_metadata.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")

    # compact summary
    summary = {
        "release": "HEAPHERO_COMPACT_20261225",
        "feature_count": {"HH10": len(CORE10), "HH12": len(ALL12)},
        "train": {"loadmatched150": 150, "extended150": 150, "total": 300, "leak": 150, "benign": 150},
        "threshold": 0.5,
        "oof": oof_df[oof_df.split == "train300_oof"].to_dict("records"),
        "external": ext_df.to_dict("records"),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved tables", TABLES, flush=True)


if __name__ == "__main__":
    main()
