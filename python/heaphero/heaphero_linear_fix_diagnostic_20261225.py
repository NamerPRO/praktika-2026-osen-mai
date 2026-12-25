# -*- coding: utf-8 -*-
"""Diagnostic for the old-domain shortcut + cheap fix candidates (2026-12-25).

Not used to tune the released HH12 tree models. Demonstrates:
  * offheap residual is a mechanism proxy: high AUC overall in train, <0.5 within heap;
  * old heap leaks have strong heap/GC signals but trees miss them;
  * default regularized LogisticRegression and 50/50 linear+tree blends on the SAME
    12 features / SAME train300 dramatically improve old228 / old heap.
Outputs under ml-research/reports/tables/heaphero_compact_20261225/.
"""
from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, confusion_matrix, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "data" / "heaphero_compact_20261225"
T = ROOT / "reports" / "tables" / "heaphero_compact_20261225"
T.mkdir(parents=True, exist_ok=True)
MOD = ROOT / "models" / "heaphero_compact_20261225" / "HH12"
PKG1 = ROOT.parent / "CANDIDATE_FINAL_MODEL_1"


def metrics(y, p, thr=0.5):
    y = np.asarray(y, int); p = np.asarray(p, float)
    pr = (p >= thr).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pr, labels=[0, 1]).ravel()
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) else 0.0
    return {
        "n": int(len(y)), "n_pos": int(y.sum()), "threshold": thr,
        "TP": int(tp), "FP": int(fp), "TN": int(tn), "FN": int(fn),
        "TPR": float(tpr), "FPR": float(fpr), "Precision": float(prec),
        "F1": float(f1), "ROC_AUC": float(roc_auc_score(y, p)),
        "PR_AUC": float(average_precision_score(y, p)),
        "Brier": float(brier_score_loss(y, p)), "Accuracy": float((tp + tn) / len(y)),
    }


def make_lr():
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
        ("lr", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=42)),
    ])


def main():
    fdoc = json.loads((D / "feature_columns.json").read_text(encoding="utf-8"))
    cols, core10 = fdoc["columns"], fdoc["core10"]

    def load(c):
        X = pd.read_csv(D / f"features_{c}.csv").set_index("sample_id")
        m = pd.read_csv(D / f"service_fields_{c}.csv").set_index("sample_id").loc[X.index]
        return X[cols], m, m["label"].astype(int).to_numpy()

    Xtr, mtr, ytr = load("train300")
    # subsets of old228 / absth90
    ids_doc = json.loads((PKG1 / "config" / "training_and_eval_ids.json").read_text(encoding="utf-8"))
    old_train_ids = json.loads((ROOT / "data" / "retrain_old153_absth30_20261222" / "old_train_ids.json").read_text(encoding="utf-8"))
    tests = {}
    Xold, mold, yold = load("old228")
    segs = {
        "old228_all": np.ones(len(Xold), bool),
        "old75": Xold.index.isin(list(map(str, ids_doc["old75_external_test"]["scenario_ids"]))),
        "old75_clean": Xold.index.isin(list(map(str, ids_doc["old75_clean_subset"]["scenario_ids"]))),
        "old153_all": Xold.index.isin(list(map(str, old_train_ids))),
        "old153_clean": Xold.index.isin(list(map(str, ids_doc["synthetic_old153"]["source_ids"]))),
    }
    for name, mask in segs.items():
        tests[name] = (Xold.loc[mask], yold[mask])
    for name, corpus, ids in [
        ("reverse90", "reverse90", None),
        ("ABSTH90", "absth90", None),
        ("ABSTH30", "absth90", list(map(str, ids_doc["absth30_external_subset"]["scenario_ids"]))),
        ("controlling_stake_new", "controlling_stake_new", None),
        ("controlling_stake_legacy", "controlling_stake_legacy", None),
    ]:
        X, m, y = load(corpus)
        if ids is not None:
            X = X.loc[ids]; y = pd.Series(y, index=m.index).loc[ids].to_numpy(int)
        tests[name] = (X, y)

    # models: saved HH12 trees + default logistic; 50/50 blends = mean probability
    trees = {
        "catboost": CatBoostClassifier().load_model(str(MOD / "HEAPHERO_HH_CATBOOST__HH12.cbm")),
        "random_forest": joblib.load(MOD / "HEAPHERO_HH_RANDOM_FOREST__HH12.joblib"),
        "xgboost": (lambda m: (m.load_model(str(MOD / "HEAPHERO_HH_XGBOOST__HH12.json")), m)[1])(XGBClassifier()),
    }
    lr = make_lr(); lr.fit(Xtr, ytr)
    # OOF logistic
    skf = StratifiedKFold(5, shuffle=True, random_state=2026)
    p_oof = np.zeros(len(Xtr))
    for tr, va in skf.split(Xtr, ytr):
        m = make_lr(); m.fit(Xtr.iloc[tr], ytr[tr]); p_oof[va] = m.predict_proba(Xtr.iloc[va])[:, 1]

    rows = []
    for name, (X, y) in [("train300_oof", (Xtr, ytr))] + list(tests.items()):
        if name == "train300_oof":
            probs = {"logreg": p_oof}
            # tree OOF not saved; skip in this diagnostic
        else:
            probs = {"logreg": lr.predict_proba(X)[:, 1]}
            for k, model in trees.items():
                probs[k] = model.predict_proba(X)[:, 1]
            for k in ["catboost", "random_forest", "xgboost"]:
                probs[f"logreg+{k}"] = 0.5 * (probs["logreg"] + probs[k])
        for mname, p in probs.items():
            mm = metrics(y, p)
            rows.append({"test": name, "model": mname, **mm})
    out = pd.DataFrame(rows)
    out.to_csv(T / "diagnostic_linear_blend_metrics.csv", index=False)

    # feature AUC by subset proof
    feat_rows = []
    oldheap = (mold["domain"].astype(str) == "heap").to_numpy()
    trheap = (mtr["domain"].astype(str) == "heap").to_numpy()
    for c in cols:
        def auc(X, y, m=None):
            if m is None:
                m = np.ones(len(y), bool)
            yy, xx = y[m], X[c].to_numpy(float)[m]
            ok = np.isfinite(xx)
            return float(roc_auc_score(yy[ok], xx[ok])) if len(set(yy[ok])) == 2 else float("nan")
        feat_rows.append({
            "feature": c,
            "auc_train300": auc(Xtr, ytr),
            "auc_train300_heap": auc(Xtr, ytr, trheap),
            "auc_old228": auc(Xold, yold),
            "auc_old228_heap": auc(Xold, yold, oldheap),
        })
    pd.DataFrame(feat_rows).to_csv(T / "diagnostic_feature_auc_by_subset.csv", index=False)

    # composition / medians summary
    tr_grp = pd.crosstab(mtr["group"], mtr["label"])
    od_grp = pd.crosstab(mold["domain"], mold["label"])
    summary = {
        "train300_leak_groups": tr_grp.get(1, pd.Series(dtype=int)).to_dict(),
        "train300_benign_groups": tr_grp.get(0, pd.Series(dtype=int)).to_dict(),
        "old228_domain_label": od_grp.to_dict("index"),
        "old228_heap_leak_n": int(((mold["domain"] == "heap") & (mold["label"] == 1)).sum()),
        "train300_heap_columns_note": "train300 domains are combined strings; pure heap rows = (mtr.domain=='heap')",
        "logreg_coefficients": {k: float(v) for k, v in zip(cols, lr.named_steps["lr"].coef_[0])},
    }
    (T / "diagnostic_shortcut_evidence.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    pd.set_option("display.width", 260); pd.set_option("display.max_rows", 200)
    print(out[["test", "model", "F1", "ROC_AUC", "TPR", "FPR", "TP", "FP", "TN", "FN"]].round(3).to_string(index=False))
    print("saved", T / "diagnostic_linear_blend_metrics.csv")


if __name__ == "__main__":
    main()
