# -*- coding: utf-8 -*-
"""Learned stacking experiment: LogReg + XGBoost -> LogReg meta-model.

Protocol:
  1. Base models: median-imputed/scaled LogReg and XGBoost on HEAPHERO-12.
  2. 5-fold OOF predictions on train300 (same folds as the final package).
  3. Meta-model: LogReg trained on the two OOF probability scores.
  4. Base models refit on all 300 scenarios.
  5. External tests are scored by base models and passed to the meta-model.

Also computes an honest nested-CV OOF estimate for the stacked model and
sensitivity variants (meta on logits, fixed 50/50 probability average).
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "CANDIDATE_FINAL_MODEL_3"
OUT = Path(__file__).resolve().parent
RESULTS = OUT / "results"
RESULTS.mkdir(parents=True, exist_ok=True)

SEED = 42
CV_SEED = 2026
THRESHOLD = 0.5
EPS = 1e-6
TEST_NAMES = [
    "old228_all", "old75", "old75_clean", "old153_all", "old153_clean",
    "reverse90", "ABSTH90", "ABSTH30",
    "controlling_stake_new", "controlling_stake_legacy",
]


def make_logreg() -> Pipeline:
    return Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
        ("lr", LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)),
    ])


def make_xgboost() -> XGBClassifier:
    return XGBClassifier(
        n_estimators=300, max_depth=3, learning_rate=0.05,
        subsample=0.8, colsample_bytree=0.8, reg_lambda=2.0, min_child_weight=1.0,
        objective="binary:logistic", eval_metric="logloss", tree_method="hist",
        random_state=SEED, n_jobs=1,
    )


def make_meta(use_logit: bool = False) -> Pipeline:
    if use_logit:
        return Pipeline([
            ("scaler", StandardScaler()),
            ("lr", LogisticRegression(solver="lbfgs", max_iter=1000, random_state=SEED)),
        ])
    return Pipeline([
        ("lr", LogisticRegression(solver="lbfgs", max_iter=1000, random_state=SEED)),
    ])


def meta_features(p_logreg: np.ndarray, p_xgb: np.ndarray, use_logit: bool) -> np.ndarray:
    X = np.column_stack([p_logreg, p_xgb]).astype(float)
    if not use_logit:
        return X
    p = np.clip(X, EPS, 1.0 - EPS)
    return np.log(p / (1.0 - p))


def predict_proba(model, X: pd.DataFrame) -> np.ndarray:
    p = np.asarray(model.predict_proba(X)[:, 1], dtype=float)
    if not np.all(np.isfinite(p)):
        raise RuntimeError("non-finite probability")
    return p


def metrics(y: np.ndarray, p: np.ndarray, threshold: float = THRESHOLD) -> dict:
    y = np.asarray(y, dtype=int)
    p = np.asarray(p, dtype=float)
    pred = (p >= threshold).astype(int)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {
        "n": int(len(y)), "n_pos": int(y.sum()), "threshold": threshold,
        "TP": int(tp), "FP": int(fp), "TN": int(tn), "FN": int(fn),
        "TPR": float(tp / (tp + fn)) if tp + fn else float("nan"),
        "Recall": float(recall_score(y, pred, zero_division=0)),
        "FPR": float(fp / (fp + tn)) if fp + tn else float("nan"),
        "TNR": float(tn / (tn + fp)) if tn + fp else float("nan"),
        "Precision": float(precision_score(y, pred, zero_division=0)),
        "F1": float(f1_score(y, pred, zero_division=0)),
        "BalancedAccuracy": float(0.5 * (tp / (tp + fn) + tn / (tn + fp)))
        if (tp + fn) and (tn + fp) else float("nan"),
        "ROC_AUC": float(roc_auc_score(y, p)),
        "PR_AUC": float(average_precision_score(y, p)),
        "Brier": float(brier_score_loss(y, p)),
        "Accuracy": float(accuracy_score(y, pred)),
    }


def load_corpus(prefix: str, main_data: bool) -> tuple[pd.DataFrame, pd.DataFrame]:
    sub = "training" if main_data else "evaluation"
    X = pd.read_csv(PKG / "data" / sub / f"features_{prefix}.csv").set_index("sample_id")
    m = pd.read_csv(PKG / "data" / sub / f"service_fields_{prefix}.csv").set_index("sample_id").loc[X.index]
    return X, m


def load_data(cols: list[str]):
    X_lm, m_lm = load_corpus("loadmatched150", True)
    X_ext, m_ext = load_corpus("extended150", True)
    Xtr = pd.concat([X_lm, X_ext], axis=0)
    mtr = pd.concat([m_lm, m_ext], axis=0)
    ytr = mtr["label"].astype(int).to_numpy()
    assert len(Xtr) == 300 and int(ytr.sum()) == 150 and Xtr.index.is_unique
    Xtr = Xtr[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)

    X_old, m_old = load_corpus("old228", False)
    X_rev, m_rev = load_corpus("reverse90", False)
    X_ab, m_ab = load_corpus("absth90", False)
    X_csn, m_csn = load_corpus("controlling_stake_new", False)
    X_csl, m_csl = load_corpus("controlling_stake_legacy", False)
    subset_ids = json.loads((PKG / "config" / "evaluation_subset_ids.json").read_text(encoding="utf-8"))["subsets"]
    raw_tests = {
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
    tests = {}
    train_ids = set(Xtr.index.astype(str))
    for name, (X, m) in raw_tests.items():
        Xx = X[cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        assert set(Xx.index.astype(str)).isdisjoint(train_ids), name
        tests[name] = (Xx, m["label"].astype(int).to_numpy())
    return Xtr, ytr, tests


def main() -> None:
    t0 = time.perf_counter()
    cols = json.loads((PKG / "config" / "feature_columns.json").read_text(encoding="utf-8"))["columns"]
    assert len(cols) == 12
    Xtr, ytr, tests = load_data(cols)

    # Nested 5-fold CV for honest OOF estimates of all variants.
    outer = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)
    oof_names = [
        "logreg_base", "xgboost_base", "fixed_50_50",
        "stack_logreg_prob", "stack_logreg_logit",
    ]
    oof_probs = {name: np.zeros(len(Xtr), dtype=float) for name in oof_names}
    meta_rows = []
    fold_info = []
    for fold, (tr_idx, va_idx) in enumerate(outer.split(Xtr, ytr), 1):
        Xa, Xb = Xtr.iloc[tr_idx], Xtr.iloc[va_idx]
        ya = ytr[tr_idx]
        # Outer-fold base predictions.
        lr_out = make_logreg().fit(Xa, ya)
        xgb_out = make_xgboost().fit(Xa, ya)
        p_l_va = predict_proba(lr_out, Xb)
        p_x_va = predict_proba(xgb_out, Xb)
        oof_probs["logreg_base"][va_idx] = p_l_va
        oof_probs["xgboost_base"][va_idx] = p_x_va
        oof_probs["fixed_50_50"][va_idx] = 0.5 * p_l_va + 0.5 * p_x_va

        # Inner 5-fold OOF predictions for meta-model training on outer-train.
        inner = StratifiedKFold(n_splits=5, shuffle=True, random_state=CV_SEED)
        inner_l = np.zeros(len(tr_idx), dtype=float)
        inner_x = np.zeros(len(tr_idx), dtype=float)
        for itr, iva in inner.split(Xa, ya):
            Xit, Xiv = Xa.iloc[itr], Xa.iloc[iva]
            yit = ya[itr]
            m_l = make_logreg().fit(Xit, yit)
            m_x = make_xgboost().fit(Xit, yit)
            inner_l[iva] = predict_proba(m_l, Xiv)
            inner_x[iva] = predict_proba(m_x, Xiv)

        meta_prob = make_meta(use_logit=False).fit(
            meta_features(inner_l, inner_x, False), ya)
        meta_logit = make_meta(use_logit=True).fit(
            meta_features(inner_l, inner_x, True), ya)
        oof_probs["stack_logreg_prob"][va_idx] = predict_proba(
            meta_prob, pd.DataFrame(meta_features(p_l_va, p_x_va, False)))
        oof_probs["stack_logreg_logit"][va_idx] = predict_proba(
            meta_logit, pd.DataFrame(meta_features(p_l_va, p_x_va, True)))
        coef = meta_prob.named_steps["lr"].coef_.ravel().tolist()
        intercept = float(meta_prob.named_steps["lr"].intercept_[0])
        meta_rows.append({"fold": fold, "meta": "prob", "coef_logreg": coef[0],
                          "coef_xgboost": coef[1], "intercept": intercept})
        print(f"nested fold {fold} done", flush=True)

    # Standard 5-fold OOF predictions from outer folds; final meta-model is fit on these.
    oof_l = oof_probs["logreg_base"]
    oof_x = oof_probs["xgboost_base"]
    final_meta_prob = make_meta(use_logit=False).fit(meta_features(oof_l, oof_x, False), ytr)
    final_meta_logit = make_meta(use_logit=True).fit(meta_features(oof_l, oof_x, True), ytr)
    final_meta_prob_coef = final_meta_prob.named_steps["lr"].coef_.ravel()
    final_meta_prob_intercept = float(final_meta_prob.named_steps["lr"].intercept_[0])
    final_meta_logit_lr = final_meta_logit.named_steps["lr"]
    meta_summary = {
        "meta_prob": {
            "features": ["p_logreg_oof", "p_xgboost_oof"],
            "coef_logreg": float(final_meta_prob_coef[0]),
            "coef_xgboost": float(final_meta_prob_coef[1]),
            "intercept": final_meta_prob_intercept,
            "threshold": THRESHOLD,
        },
        "meta_logit": {
            "features": ["logit(p_logreg_oof)", "logit(p_xgboost_oof)"],
            "coef_logreg": float(final_meta_logit_lr.coef_.ravel()[0]),
            "coef_xgboost": float(final_meta_logit_lr.coef_.ravel()[1]),
            "intercept": float(final_meta_logit_lr.intercept_[0]),
            "threshold": THRESHOLD,
        },
        "nested_fold_coefficients": meta_rows,
    }
    (RESULTS / "meta_model.json").write_text(json.dumps(meta_summary, ensure_ascii=False, indent=2), encoding="utf-8")

    # Final base models refit on all 300 rows.
    final_lr = make_logreg().fit(Xtr, ytr)
    final_xgb = make_xgboost().fit(Xtr, ytr)

    # Nested-OOF metrics.
    oof_metric_rows = []
    for name, p in oof_probs.items():
        oof_metric_rows.append({"model": name, "eval": "train300_nested_oof", **metrics(ytr, p)})
    pd.DataFrame(oof_metric_rows).to_csv(RESULTS / "metrics_oof_nested.csv", index=False)

    oof_pred_df = pd.DataFrame({"sample_id": Xtr.index.astype(str), "label": ytr})
    for name, p in oof_probs.items():
        oof_pred_df[f"prob_{name}"] = p
        oof_pred_df[f"pred_{name}"] = (p >= THRESHOLD).astype(int)
    oof_pred_df.to_csv(RESULTS / "probabilities_oof_nested.csv", index=False)

    # External evaluation.
    ext_rows = []
    pred_rows = []
    for test_name in TEST_NAMES:
        Xte, yte = tests[test_name]
        p_l = predict_proba(final_lr, Xte)
        p_x = predict_proba(final_xgb, Xte)
        p_fixed = 0.5 * p_l + 0.5 * p_x
        p_stack_prob = predict_proba(
            final_meta_prob, pd.DataFrame(meta_features(p_l, p_x, False)))
        p_stack_logit = predict_proba(
            final_meta_logit, pd.DataFrame(meta_features(p_l, p_x, True)))
        model_probs = {
            "logreg_base": p_l,
            "xgboost_base": p_x,
            "fixed_50_50": p_fixed,
            "stack_logreg_prob": p_stack_prob,
            "stack_logreg_logit": p_stack_logit,
        }
        for name, p in model_probs.items():
            ext_rows.append({"model": name, "test": test_name, **metrics(yte, p)})
            for sid, yi, pi in zip(Xte.index.astype(str), yte, p):
                pred_rows.append({
                    "model": name, "test": test_name, "sample_id": sid,
                    "label": int(yi), "probability": float(pi),
                    "prediction": int(pi >= THRESHOLD),
                })
        print("external", test_name, "done", flush=True)

    pd.DataFrame(ext_rows).to_csv(RESULTS / "metrics_external.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(RESULTS / "probabilities_external.csv", index=False)

    # Cross-check against the existing package tables for the two shared methods.
    ref = pd.read_csv(PKG / "results/tables/metrics_external_all.csv")
    checks = []
    for ours, ref_model in [("logreg_base", "logreg"), ("fixed_50_50", "logreg_xgboost")]:
        a = pd.DataFrame([r for r in ext_rows if r["model"] == ours]).set_index("test")
        b = ref[ref["model"] == ref_model].set_index("test")
        for t in TEST_NAMES:
            for metric in ["F1", "ROC_AUC", "PR_AUC", "Brier"]:
                diff = abs(float(a.loc[t, metric]) - float(b.loc[t, metric]))
                checks.append({"model": ours, "test": t, "metric": metric, "abs_diff": diff})
    chk = pd.DataFrame(checks)
    chk.to_csv(RESULTS / "package_crosscheck.csv", index=False)
    print("max package crosscheck diff", float(chk["abs_diff"].max()))

    # Old228 heap-only domain diagnostics and paired bootstrap on old228.
    model_order = ["logreg_base", "xgboost_base", "fixed_50_50", "stack_logreg_prob", "stack_logreg_logit"]
    pred_df = pd.DataFrame(pred_rows)
    old_meta = pd.read_csv(PKG / "data/evaluation/service_fields_old228.csv").set_index("sample_id")
    old_df = pred_df[pred_df["test"] == "old228_all"].copy()
    old_df["domain"] = old_df["sample_id"].map(old_meta["domain"])
    heap_df = old_df[old_df["domain"] == "heap"]
    heap_rows = []
    for name in model_order:
        s = heap_df[heap_df["model"] == name]
        tp = int(((s["label"] == 1) & (s["prediction"] == 1)).sum())
        fn = int(((s["label"] == 1) & (s["prediction"] == 0)).sum())
        fp = int(((s["label"] == 0) & (s["prediction"] == 1)).sum())
        tn = int(((s["label"] == 0) & (s["prediction"] == 0)).sum())
        heap_rows.append({
            "model": name, "n": int(len(s)), "n_pos": int((s["label"] == 1).sum()),
            "TP": tp, "FN": fn, "FP": fp, "TN": tn,
            "TPR": tp / (tp + fn) if tp + fn else float("nan"),
            "TNR": tn / (tn + fp) if tn + fp else float("nan"),
            "F1": float(f1_score(s["label"], s["prediction"], zero_division=0)),
        })
    pd.DataFrame(heap_rows).to_csv(RESULTS / "old228_heap_domain.csv", index=False)

    old_probs = pred_df[pred_df["test"] == "old228_all"]
    y_old = old_probs[old_probs["model"] == model_order[0]]["label"].to_numpy(dtype=int)
    order_ids = old_probs[old_probs["model"] == model_order[0]]["sample_id"].to_numpy()
    p_old = {}
    for name in model_order:
        s = old_probs[old_probs["model"] == name].set_index("sample_id").loc[order_ids]
        p_old[name] = s["probability"].to_numpy(dtype=float)
    rng = np.random.default_rng(CV_SEED)
    pos_idx = np.where(y_old == 1)[0]
    neg_idx = np.where(y_old == 0)[0]
    boot = {name: {"F1": [], "ROC_AUC": []} for name in model_order}
    for _ in range(2000):
        idx = np.concatenate([
            rng.choice(pos_idx, size=len(pos_idx), replace=True),
            rng.choice(neg_idx, size=len(neg_idx), replace=True),
        ])
        yb = y_old[idx]
        for name in model_order:
            pb = p_old[name][idx]
            boot[name]["F1"].append(float(f1_score(yb, (pb >= THRESHOLD).astype(int), zero_division=0)))
            boot[name]["ROC_AUC"].append(float(roc_auc_score(yb, pb)))
    obs = {}
    for name in model_order:
        obs[name] = {
            "F1": float(f1_score(y_old, (p_old[name] >= THRESHOLD).astype(int), zero_division=0)),
            "ROC_AUC": float(roc_auc_score(y_old, p_old[name])),
        }
    boot_rows = []
    for name in ["stack_logreg_prob", "stack_logreg_logit"]:
        for metric in ["F1", "ROC_AUC"]:
            delta_obs = obs[name][metric] - obs["fixed_50_50"][metric]
            deltas = np.asarray(boot[name][metric]) - np.asarray(boot["fixed_50_50"][metric])
            boot_rows.append({
                "model": name, "reference": "fixed_50_50", "metric": metric,
                "observed_delta": delta_obs,
                "ci95_lo": float(np.percentile(deltas, 2.5)),
                "ci95_hi": float(np.percentile(deltas, 97.5)),
                "n_boot": 2000, "seed": CV_SEED,
            })
    pd.DataFrame(boot_rows).to_csv(RESULTS / "bootstrap_old228_diff.csv", index=False)

    # Compact comparison table.
    ext = pd.DataFrame(ext_rows)
    oof = pd.DataFrame(oof_metric_rows)
    lines = []
    lines.append("# Stacking experiment: results\n")
    lines.append("## Nested 5-fold OOF on train300\n")
    cols_show = ["model", "F1", "ROC_AUC", "PR_AUC", "Brier", "Precision", "Recall", "BalancedAccuracy"]
    lines.append(oof[cols_show].round(4).to_markdown(index=False))
    lines.append("\n## External tests (F1 / ROC-AUC)\n")
    piv = []
    for t in TEST_NAMES:
        row = {"test": t}
        for m in ["logreg_base", "xgboost_base", "fixed_50_50", "stack_logreg_prob", "stack_logreg_logit"]:
            r = ext[(ext["model"] == m) & (ext["test"] == t)].iloc[0]
            row[m] = f"{r.F1:.3f} / {r.ROC_AUC:.3f}"
        piv.append(row)
    lines.append(pd.DataFrame(piv).to_markdown(index=False))
    lines.append("\n## Meta-model coefficients (final, fit on 5-fold OOF)\n")
    lines.append(f"- prob meta: coef_logreg={final_meta_prob_coef[0]:.4f}, coef_xgboost={final_meta_prob_coef[1]:.4f}, intercept={final_meta_prob_intercept:.4f}")
    lines.append(f"- logit meta (standardized inputs): coef_logreg={final_meta_logit_lr.coef_.ravel()[0]:.4f}, coef_xgboost={final_meta_logit_lr.coef_.ravel()[1]:.4f}, intercept={float(final_meta_logit_lr.intercept_[0]):.4f}")
    lines.append("\n## old228 heap-only domain (66 leak / 84 benign)\n")
    lines.append(pd.DataFrame(heap_rows).round(3).to_markdown(index=False))
    lines.append("\n## Paired bootstrap on old228 (2000 resamples, seed 2026): delta vs fixed 50/50\n")
    lines.append(pd.DataFrame(boot_rows).round(4).to_markdown(index=False))
    (RESULTS / "RESULTS.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("elapsed", round(time.perf_counter() - t0, 1), "s")


if __name__ == "__main__":
    main()
