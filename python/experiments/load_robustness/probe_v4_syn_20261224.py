# -*- coding: utf-8 -*-
"""Probe: train V4 + synthetic old153 (algorithm from V3 section 2.4) and evaluate external tests."""
from __future__ import annotations
import json, sys, time, shutil
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer, MissingIndicator
from sklearn.pipeline import FeatureUnion, Pipeline
from sklearn.model_selection import StratifiedKFold
from sklearn.metrics import f1_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1] if Path(__file__).name != "<stdin>" else Path.cwd() / "ml-research"
# robust: use cwd workspace
WS = Path.cwd()
ML = WS / "ml-research"
PKG1 = WS / "CANDIDATE_FINAL_MODEL_1"
PKG2 = WS / "CANDIDATE_FINAL_MODEL_2"
sys.path.insert(0, str(ML / "src"))
sys.path.insert(0, str(PKG2 / "abstention"))
from models import make_catboost, make_random_forest
from loadproof_guard import LoadProofAbstentionPredictor
from evaluation.metrics import binary_metrics

sel = json.loads((PKG1 / "config/selected_features.json").read_text(encoding="utf-8"))["selected_columns"]
v4 = pd.read_csv(ML / "data/loadproof_v4_20261224/train_loadproof_v4.csv.gz")
v3train = pd.read_csv(PKG1 / "data/training/synthetic_and_combined/train_loadproof_v3.csv.gz")
syn = v3train[v3train["row_type"] == "synthetic_old153"].copy()
assert len(syn) == 109 and len(v4) == 300
Xtr = pd.concat([v4[sel], syn[sel]], axis=0, ignore_index=True).apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
ytr = np.r_[v4["label"].astype(int).to_numpy(), syn["label"].astype(int).to_numpy()]
row_ids = list(v4["row_id"].astype(str)) + list(syn["row_id"].astype(str))
print("train rows", len(Xtr), "leak", int(ytr.sum()), flush=True)

MODELS_DIR = ML / "models/loadproof_v4_syn_20261224"
MODELS_DIR.mkdir(parents=True, exist_ok=True)
# OOF calibration
skf = StratifiedKFold(5, shuffle=True, random_state=2026)
oof = {"catboost": np.zeros(len(Xtr)), "random_forest": np.zeros(len(Xtr))}

def make_rf():
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([("prep", prep), ("rf", make_random_forest(seed=42))])

for fold, (tr, va) in enumerate(skf.split(Xtr, ytr), 1):
    cb = make_catboost(seed=42)
    cb.fit(Xtr.iloc[tr], ytr[tr], verbose=False)
    oof["catboost"][va] = cb.predict_proba(Xtr.iloc[va])[:, 1]
    rf = make_rf()
    rf.fit(Xtr.iloc[tr], ytr[tr])
    oof["random_forest"][va] = rf.predict_proba(Xtr.iloc[va])[:, 1]
    print("fold", fold, "done", flush=True)

grid = [0.01,0.02,0.03,0.04,0.05,0.06,0.07,0.08,0.10,0.15]
margins = {}
for kind, p in oof.items():
    absm = np.abs(p - 0.5)
    chosen = None
    for th in grid:
        if (absm < th).mean() <= 0.05 + 1e-12:
            chosen = th
    margins[kind] = float(chosen)
    print(kind, "margin", chosen, "oof abstain", float((absm < chosen).mean()),
          "auc", float(roc_auc_score(ytr, p)), "f1@0.5", float(f1_score(ytr, (p >= 0.5).astype(int))), flush=True)

# fit final models
meta = {}
model_objs = {}
for kind, mid, fname in [("catboost", "LOADPROOF_V4__catboost", "LOADPROOF_V4__catboost.cbm"),
                          ("random_forest", "LOADPROOF_V4__random_forest", "LOADPROOF_V4__random_forest.joblib")]:
    if kind == "catboost":
        m = make_catboost(seed=42)
        m.fit(Xtr, ytr, verbose=False)
        p = MODELS_DIR / fname
        m.save_model(str(p))
    else:
        m = make_rf()
        m.fit(Xtr, ytr)
        p = MODELS_DIR / fname
        joblib.dump(m, p)
    model_objs[mid] = m
    meta[mid] = {
        "model_id": mid, "model_kind": kind, "release": "LOADPROOF_V4_SYN_PROBE_20261224",
        "n_features": 336, "n_train": 409, "n_train_leak": int(ytr.sum()), "n_train_benign": int((ytr == 0).sum()),
        "n_loadmatched150": 150, "n_extended150": 150, "n_synthetic_old153": 109,
        "threshold": 0.5, "seed": 42, "model_path": f"models/loadproof_v4_syn_20261224/{fname}",
        "feature_columns": sel, "train_row_ids": row_ids,
    }
(MODELS_DIR / "model_metadata.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

# temp package for wrapper
TMP = Path(r"C:\Users\PeterA\AppData\Local\Temp\opencode\v4syn_pkg")
if TMP.exists():
    shutil.rmtree(TMP)
(TMP / "config").mkdir(parents=True)
shutil.copytree(MODELS_DIR, TMP / "models/loadproof_v4_syn_20261224")
policy = {
    "schema_version": "1.0", "policy_id": "LOADPROOF_V4_SYN_PROBE_ABSTENTION_20261224",
    "model_package": "TEMP_PROBE", "model_metadata_path": "models/loadproof_v4_syn_20261224/model_metadata.json",
    "threshold": 0.5, "selected_features": sel,
    "nan_fraction_max": 0.05, "batch_constant_fraction_max": 0.20,
    "min_batch_size_for_batch_gate": 10,
    "critical_missing_features": ["native_b_heap", "lif_live_yield_late_per_alloc"],
    "margin_min_by_model": margins,
    "oof_abstention_budget": 0.05, "margin_grid": grid,
}
(TMP / "config/abstention_loadproof_v4_syn_probe.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2), encoding="utf-8")
predictors = {mid: LoadProofAbstentionPredictor(TMP, TMP / "config/abstention_loadproof_v4_syn_probe.json", model_id=mid) for mid in meta}

# external datasets
def load_csv(path):
    df = pd.read_csv(path)
    if "sample_id" in df.columns:
        df["sample_id"] = df["sample_id"].astype(str)
        df = df.set_index("sample_id")
    return df

old = load_csv(ML / "data/unified_features_20261222/unified_features_old.csv")
svc_old = load_csv(ML / "data/new_collection_20261220/dataset_228_service_fields.csv")
ids_doc = json.loads((PKG1 / "config/training_and_eval_ids.json").read_text(encoding="utf-8"))
ids75 = json.loads((ML / "data/retrain_old153_absth30_20261222/old_test_ids.json").read_text(encoding="utf-8"))
ids75clean = ids_doc["old75_clean_subset"]["scenario_ids"]
rev = load_csv(ML / "data/unified_features_20261222/unified_features_reverse.csv")
rev_svc = load_csv(ML / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv")
ab = load_csv(ML / "data/unified_features_20261222/unified_features_absth.csv")
ab_svc = load_csv(ML / "data/absth_controlling_stake_20261221/dataset_service_fields.csv")
ab30 = json.loads((ML / "data/retrain_old153_absth30_20261222/absth_test_ids.json").read_text(encoding="utf-8"))
cs_base = ML / "data/loadproof_v3_controlling_stake_20261223"
datasets = {
    "old75": (old.loc[ids75, sel], svc_old.loc[ids75, "label"].astype(int).to_numpy(), ids75),
    "old75_clean": (old.loc[ids75clean, sel], svc_old.loc[ids75clean, "label"].astype(int).to_numpy(), ids75clean),
    "reverse90": (rev[sel], rev_svc.loc[rev.index, "label"].astype(int).to_numpy(), list(rev.index)),
    "ABSTH90": (ab[sel], ab_svc.loc[ab.index, "label"].astype(int).to_numpy(), list(ab.index)),
    "ABSTH30": (ab.loc[ab30, sel], ab_svc.loc[ab30, "label"].astype(int).to_numpy(), ab30),
    "controlling_stake_new_schema2": (load_csv(cs_base / "new_schema2_20261221/features_controlling_stake.csv.gz")[sel],
                                      load_csv(cs_base / "new_schema2_20261221/service_fields_controlling_stake.csv").loc[lambda d: d.index, "label"].astype(int).to_numpy(), None),
    "controlling_stake_legacy_16_12": (load_csv(cs_base / "legacy_20261216/features_controlling_stake.csv.gz")[sel],
                                       load_csv(cs_base / "legacy_20261216/service_fields_controlling_stake.csv").loc[lambda d: d.index, "label"].astype(int).to_numpy(), None),
}
# fix ids for CS datasets
for k in ["controlling_stake_new_schema2", "controlling_stake_legacy_16_12"]:
    X, y, _ = datasets[k]
    datasets[k] = (X, y, list(X.index))
rows = []
pred_store = {}
for name, (X, y, ids) in datasets.items():
    X = X.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    for mid, pred in predictors.items():
        res = pred.predict_batch(X, sample_ids=ids)
        p = np.asarray([r["content"]["probability"] if r["status"] == "predict" else r["diagnostics"].get("model_probability") for r in res], float)
        raw = binary_metrics(y, p, 0.5)
        status_counts, code_counts = {}, {}
        for r in res:
            status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
            if r["status"] == "abstain":
                code_counts[r["content"]["code"]] = code_counts.get(r["content"]["code"], 0) + 1
        cov_idx = [i for i, r in enumerate(res) if r["status"] == "predict"]
        y_cov = y[cov_idx] if cov_idx else np.array([])
        p_cov = p[cov_idx] if cov_idx else np.array([])
        if len(cov_idx) and len(set(y_cov.tolist())) == 2:
            cov = binary_metrics(y_cov, p_cov, 0.5)
        else:
            cov = {k: float("nan") for k in ["F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
        row = {
            "test": name, "model_id": mid, "model_kind": meta[mid]["model_kind"],
            "n": len(y), "n_leak": int(y.sum()),
            "raw_F1": raw["F1"], "raw_ROC_AUC": raw["ROC_AUC"], "raw_PR_AUC": raw["PR_AUC"],
            "raw_TPR": raw["TPR"], "raw_FPR": raw["FPR"], "raw_Precision": raw["Precision"],
            "raw_Brier": raw["Brier"], "raw_Accuracy": raw["Accuracy"],
            "raw_TP": raw["TP"], "raw_FP": raw["FP"], "raw_TN": raw["TN"], "raw_FN": raw["FN"],
            "predict_n": status_counts.get("predict", 0), "abstain_n": status_counts.get("abstain", 0),
            "coverage": status_counts.get("predict", 0) / len(y),
            "abstain_codes": json.dumps(code_counts, ensure_ascii=False, sort_keys=True),
            "covered_F1": cov["F1"], "covered_ROC_AUC": cov["ROC_AUC"], "covered_PR_AUC": cov["PR_AUC"],
            "covered_TP": cov.get("TP", float("nan")), "covered_FP": cov.get("FP", float("nan")),
            "covered_TN": cov.get("TN", float("nan")), "covered_FN": cov.get("FN", float("nan")),
        }
        rows.append(row)
        pred_store[(name, meta[mid]["model_kind"])] = res
        print(f"{name:30s} {meta[mid]['model_kind']:13s} rawF1={raw['F1']:.3f} ROC={raw['ROC_AUC']:.3f} pred={row['predict_n']}/{len(y)} abst={row['abstain_n']} covF1={cov['F1']:.3f}", flush=True)

out = ML / "reports/tables/v4_syn_probe_20261224"
out.mkdir(parents=True, exist_ok=True)
df = pd.DataFrame(rows)
df.to_csv(out / "metrics_v4_syn_external_raw_and_abstention.csv", index=False)
(out / "oof_and_margins.json").write_text(json.dumps({
    "n_train": 409, "margins": margins,
    "oof_auc": {k: float(roc_auc_score(ytr, p)) for k, p in oof.items()},
    "oof_f1": {k: float(f1_score(ytr, (p >= 0.5).astype(int))) for k, p in oof.items()},
}, ensure_ascii=False, indent=2), encoding="utf-8")
print("saved", out)
