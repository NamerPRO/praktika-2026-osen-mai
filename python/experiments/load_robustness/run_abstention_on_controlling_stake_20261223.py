# -*- coding: utf-8 -*-
"""Apply LOADPROOF V3 CatBoost abstention wrapper and emit JSON.

Primary target: controlling_stake new schema2 collection (50 scenarios).
Also audits: controlling_stake legacy batch, heldout59, extended w01-w09.
Single model per call: LOADPROOF_V3__catboost. No retraining/calibration on test.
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
PACKAGE = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))

from abstention import LoadProofAbstentionPredictor  # noqa: E402
from evaluation.metrics import binary_metrics  # noqa: E402
from load_correction_experiment_20261222 import fast_bootstrap_ci, CI_METRICS  # noqa: E402

POLICY = ROOT / "config" / "abstention_loadproof_v3_20261223.json"
OUT = ROOT / "reports" / "abstention_20261223"
OUT.mkdir(parents=True, exist_ok=True)
MODEL_ID = "LOADPROOF_V3__catboost"
BATCH = "col_controlling_stake_20261221"


def summarize_results(results: list[dict], labels=None, sample_ids=None):
    status_counts = {}
    code_counts = {}
    for r in results:
        status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
        if r["status"] == "abstain":
            c = r["content"]["code"]
            code_counts[c] = code_counts.get(c, 0) + 1
    out = {"n": len(results), "status_counts": status_counts, "abstain_code_counts": code_counts}
    preds = [r for r in results if r["status"] == "predict"]
    out["coverage"] = float(len(preds) / len(results)) if results else float("nan")
    out["abstain_fraction"] = float(1.0 - out["coverage"])
    if labels is not None and preds:
        idx = [i for i, r in enumerate(results) if r["status"] == "predict"]
        y = np.asarray(labels, dtype=int)[idx]
        p = np.asarray([r["content"]["probability"] for r in preds], dtype=float)
        verdicts = np.asarray([1 if r["content"]["verdict"] == "leak" else 0 for r in preds], dtype=int)
        if len(set(y.tolist())) == 2:
            bm = binary_metrics(y, p, 0.5)
            out["covered_metrics"] = {k: bm[k] for k in ["n", "n_pos", "F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
            out["covered_verdict_matches"] = int((verdicts == y).sum())
        else:
            out["covered_metrics"] = {"n": int(len(y)), "n_pos": int(y.sum())}
    return out


def run_table(predictor, name, features_path, service_path=None, id_col="sample_id"):
    feat = pd.read_csv(features_path)
    svc = pd.read_csv(service_path) if service_path else None
    if "sample_id" in feat.columns:
        ids = feat["sample_id"].astype(str).tolist()
    elif svc is not None and "sample_id" in svc.columns:
        ids = svc["sample_id"].astype(str).tolist()
    else:
        ids = [str(i) for i in range(len(feat))]
    results = predictor.predict_batch(feat, sample_ids=ids)
    out_dir = OUT / name
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "predictions.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    (out_dir / "predictions.jsonl").write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n", encoding="utf-8"
    )
    labels = None
    if svc is not None and "label" in svc.columns:
        smap = svc.set_index("sample_id")["label"].to_dict()
        labels = [int(smap[sid]) for sid in ids]
    summary = summarize_results(results, labels=labels)
    summary.update({"name": name, "model_id": MODEL_ID, "features_path": str(features_path), "service_path": str(service_path) if service_path else None})
    return results, summary


def main():
    t0 = time.perf_counter()
    predictor = LoadProofAbstentionPredictor(PACKAGE, POLICY, model_id=MODEL_ID)
    summaries = {}
    # Primary: controlling_stake new schema2 collection.
    f_new = ROOT / "data/loadproof_v3_controlling_stake_20261223/new_schema2_20261221/features_controlling_stake.csv.gz"
    s_new = ROOT / "data/loadproof_v3_controlling_stake_20261223/new_schema2_20261221/service_fields_controlling_stake.csv"
    res_new, sum_new = run_table(predictor, "controlling_stake_new_schema2_20261221", f_new, s_new)
    summaries["controlling_stake_new_schema2_20261221"] = sum_new
    # Legacy controlling-stake.
    f_leg = ROOT / "data/loadproof_v3_controlling_stake_20261223/legacy_20261216/features_controlling_stake.csv.gz"
    s_leg = ROOT / "data/loadproof_v3_controlling_stake_20261223/legacy_20261216/service_fields_controlling_stake.csv"
    res_leg, sum_leg = run_table(predictor, "controlling_stake_legacy_20261216", f_leg, s_leg)
    summaries["controlling_stake_legacy_20261216"] = sum_leg
    # Sanity: heldout59 (clean test of the frozen corpus, audit only)
    f_h59 = PACKAGE / "data/evaluation/heldout59_w08_w12/unified_features_heldout59.csv"
    s_h59 = PACKAGE / "data/evaluation/heldout59_w08_w12/service_fields_heldout59.csv"
    res_h59, sum_h59 = run_table(predictor, "heldout59", f_h59, s_h59)
    summaries["heldout59"] = sum_h59
    # Sanity: extended w01-w09
    f_ext = ROOT / "data/loadproof_v3_extended_w01_w09_20261223/features_extended_w01_w09.csv.gz"
    s_ext = ROOT / "data/loadproof_v3_extended_w01_w09_20261223/service_fields_extended_w01_w09.csv"
    res_ext, sum_ext = run_table(predictor, "extended_w01_w09", f_ext, s_ext)
    summaries["extended_w01_w09"] = sum_ext

    summary_doc = {
        "experiment": "loadproof_v3_abstention_runner_20261223",
        "policy": str(POLICY.relative_to(WORKSPACE)).replace("\\", "/"),
        "model_id": MODEL_ID,
        "threshold": 0.5,
        "elapsed_sec": round(time.perf_counter() - t0, 1),
        "summaries": summaries,
    }
    (OUT / "summary.json").write_text(json.dumps(summary_doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary_doc, ensure_ascii=False, indent=2), flush=True)
    # concise per-scenario list for primary controlling_stake
    print("\nCONTROLLING_STAKE NEW statuses/sample_ids:")
    for r in res_new:
        print(r["sample_id"], r["status"], r["content"].get("code", r["content"].get("verdict")), r.get("diagnostics", {}).get("model_probability", ""))

if __name__ == "__main__":
    main()
