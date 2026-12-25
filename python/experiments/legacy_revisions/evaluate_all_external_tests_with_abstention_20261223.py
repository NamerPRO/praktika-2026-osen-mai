# -*- coding: utf-8 -*-
"""Evaluate LOADPROOF V3 CatBoost + RandomForest (raw and abstention wrapper) on ALL external tests.

Uses the frozen models and the package abstention wrapper. One model per call; no ensemble.
Fixed threshold 0.5. No test-driven tuning.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PACKAGE = WORKSPACE.parent.parent
sys.path.insert(0, str(PACKAGE / "abstention"))
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from loadproof_guard import LoadProofAbstentionPredictor  # noqa: E402
from evaluation.metrics import binary_metrics  # noqa: E402

OUT = ROOT / "reports" / "tables" / "all_external_tests_abstention_20261223"
OUT.mkdir(parents=True, exist_ok=True)
PRED_DIR = OUT / "predictions"
PRED_DIR.mkdir(exist_ok=True)
MODELS = ["LOADPROOF_V3__catboost", "LOADPROOF_V3__random_forest"]
THRESHOLD = 0.5


def load_features_service(ftr_path, svc_path, ids=None):
    f = pd.read_csv(ftr_path)
    if "sample_id" in f.columns:
        f = f.set_index("sample_id")
    s = pd.read_csv(svc_path)
    if "sample_id" in s.columns:
        s = s.set_index("sample_id")
    if ids is None:
        ids = list(s.index.astype(str)) if len(s) else list(f.index.astype(str))
    ids = [str(x) for x in ids]
    f.index = f.index.astype(str)
    s.index = s.index.astype(str)
    miss_f = [x for x in ids if x not in f.index]
    miss_s = [x for x in ids if x not in s.index]
    assert not miss_f, (ftr_path, miss_f[:5])
    assert not miss_s, (svc_path, miss_s[:5])
    return f.loc[ids].copy(), s.loc[ids].copy(), ids


def main():
    t0 = time.perf_counter()
    ids_doc = json.loads((PACKAGE / "config" / "training_and_eval_ids.json").read_text(encoding="utf-8"))
    sel_doc = json.loads((PACKAGE / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    U = PACKAGE / "data" / "features" / "unified_features"
    EV = PACKAGE / "data" / "evaluation"
    datasets = {}

    # old75 / old75_clean
    f_old, s_old, ids = load_features_service(
        U / "unified_features_old.csv",
        PACKAGE / "data/features/new_collection_20261220/dataset_228_service_fields.csv",
        ids_doc["old75_external_test"]["scenario_ids"],
    )
    datasets["old75"] = (f_old, s_old, ids)
    datasets["old75_clean"] = load_features_service(
        U / "unified_features_old.csv",
        PACKAGE / "data/features/new_collection_20261220/dataset_228_service_fields.csv",
        ids_doc["old75_clean_subset"]["scenario_ids"],
    )
    # reverse90
    datasets["reverse90"] = load_features_service(
        U / "unified_features_reverse.csv",
        EV / "reverse90_service" / "dataset_90_service_fields.csv",
        ids_doc["reverse90_external_stress_test"]["scenario_ids"],
    )
    # ABSTH90 and ABSTH30
    datasets["ABSTH90"] = load_features_service(
        U / "unified_features_absth.csv",
        EV / "absth90_service" / "dataset_service_fields.csv",
        ids_doc["absth90_external_test"]["scenario_ids"],
    )
    datasets["ABSTH30"] = load_features_service(
        U / "unified_features_absth.csv",
        EV / "absth90_service" / "dataset_service_fields.csv",
        ids_doc["absth30_external_subset"]["scenario_ids"],
    )
    # heldout59
    datasets["heldout59_w08_w12"] = load_features_service(
        EV / "heldout59_w08_w12" / "unified_features_heldout59.csv",
        EV / "heldout59_w08_w12" / "service_fields_heldout59.csv",
        ids_doc["heldout59_w08_w12"]["scenario_ids"],
    )
    # extended150
    ext_dir = ROOT / "data" / "loadproof_v3_extended_all150_20261223"
    datasets["extended150"] = load_features_service(
        ext_dir / "features_extended_all150.csv.gz",
        ext_dir / "service_fields_extended_all150.csv",
        None,
    )
    # controlling_stake new schema2 and legacy
    cs_dir = ROOT / "data" / "loadproof_v3_controlling_stake_20261223"
    datasets["controlling_stake_new_schema2"] = load_features_service(
        cs_dir / "new_schema2_20261221" / "features_controlling_stake.csv.gz",
        cs_dir / "new_schema2_20261221" / "service_fields_controlling_stake.csv",
        None,
    )
    datasets["controlling_stake_legacy_16_12"] = load_features_service(
        cs_dir / "legacy_20261216" / "features_controlling_stake.csv.gz",
        cs_dir / "legacy_20261216" / "service_fields_controlling_stake.csv",
        None,
    )

    predictors = {mid: LoadProofAbstentionPredictor(PACKAGE, None, model_id=mid) for mid in MODELS}
    rows = []
    preds_store = {}
    for name, (feat, svc, ids) in datasets.items():
        X = feat[selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        y = svc["label"].astype(int).to_numpy()
        assert len(y) == len(ids)
        preds_store[name] = {}
        for mid in MODELS:
            res = predictors[mid].predict_batch(X, sample_ids=ids)
            p = np.asarray([
                (r["content"]["probability"] if r["status"] == "predict" else r["diagnostics"].get("model_probability"))
                for r in res
            ], dtype=float)
            raw = binary_metrics(y, p, THRESHOLD)
            status_counts, code_counts = {}, {}
            for r in res:
                status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
                if r["status"] == "abstain":
                    c = r["content"]["code"]
                    code_counts[c] = code_counts.get(c, 0) + 1
            covered_idx = [i for i, r in enumerate(res) if r["status"] == "predict"]
            y_cov = y[covered_idx]
            p_cov = p[covered_idx]
            if len(covered_idx) and len(set(y_cov.tolist())) == 2:
                cov = binary_metrics(y_cov, p_cov, THRESHOLD)
            else:
                cov = {k: float("nan") for k in ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
                cov["n"] = len(covered_idx); cov["n_pos"] = int(y_cov.sum()) if len(covered_idx) else 0
            row = {
                "test": name, "model_id": mid, "model_kind": "catboost" if "catboost" in mid else "random_forest",
                "n": int(len(y)), "n_leak": int(y.sum()), "n_nonleak": int((y == 0).sum()),
                "raw_F1": raw["F1"], "raw_ROC_AUC": raw["ROC_AUC"], "raw_PR_AUC": raw["PR_AUC"],
                "raw_TPR": raw["TPR"], "raw_FPR": raw["FPR"], "raw_Precision": raw["Precision"],
                "raw_Brier": raw["Brier"], "raw_Accuracy": raw["Accuracy"],
                "raw_TP": raw["TP"], "raw_FP": raw["FP"], "raw_TN": raw["TN"], "raw_FN": raw["FN"],
                "predict_n": status_counts.get("predict", 0),
                "abstain_n": status_counts.get("abstain", 0),
                "coverage": float(status_counts.get("predict", 0) / len(y)),
                "abstain_codes": json.dumps(code_counts, ensure_ascii=False, sort_keys=True),
                "covered_F1": cov["F1"], "covered_ROC_AUC": cov["ROC_AUC"], "covered_PR_AUC": cov["PR_AUC"],
                "covered_TPR": cov["TPR"], "covered_FPR": cov["FPR"], "covered_Precision": cov["Precision"],
                "covered_Brier": cov["Brier"], "covered_Accuracy": cov["Accuracy"],
                "covered_TP": cov.get("TP", float("nan")), "covered_FP": cov.get("FP", float("nan")),
                "covered_TN": cov.get("TN", float("nan")), "covered_FN": cov.get("FN", float("nan")),
            }
            rows.append(row)
            preds_store[name][mid] = res
            print(f"{name:34s} {mid:32s} n={len(y):3d} rawF1={raw['F1']:.3f} ROC={raw['ROC_AUC']:.3f} | pred={status_counts.get('predict',0):3d}/{len(y):3d} abst={status_counts.get('abstain',0):3d} {code_counts} covF1={cov['F1']:.3f}", flush=True)

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "metrics_all_external_models_raw_and_abstention.csv", index=False)
    # JSON predictions grouped per test/model
    for name, d in preds_store.items():
        for mid, res in d.items():
            suffix = "catboost" if "catboost" in mid else "random_forest"
            (PRED_DIR / f"{name}__{suffix}.json").write_text(json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "summary.json").write_text(json.dumps({
        "experiment": "all_external_tests_abstention_20261223",
        "models": MODELS, "threshold": THRESHOLD,
        "datasets": list(datasets.keys()), "elapsed_sec": round(time.perf_counter() - t0, 1),
        "note": "Raw metrics are on all rows at 0.5; covered metrics only on predict rows. No test tuning.",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, "elapsed", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
