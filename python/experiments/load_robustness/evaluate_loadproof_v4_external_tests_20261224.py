# -*- coding: utf-8 -*-
"""Evaluate LOADPROOF V4 (CatBoost + RandomForest) raw and with the abstention
wrapper on ALL external corpora not used for training.

Train (300 rows): full original load-matched 150 (w01-w12) + 150 extended load-matched.
External tests: all old228 scenarios (and canonical old75/old75_clean/old153 splits),
reverse90, ABSTH90, ABSTH30, controlling_stake new/legacy. Held-out 59 (w08-w12)
is now part of the full 150 training corpus and is no longer an external test.
Fixed threshold 0.5; no test-driven tuning. One model per decision, no ensemble.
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
PACKAGE1 = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
PACKAGE2 = WORKSPACE / "CANDIDATE_FINAL_MODEL_2"
sys.path.insert(0, str(PACKAGE2 / "abstention"))
sys.path.insert(0, str(ROOT / "src"))
from loadproof_guard import LoadProofAbstentionPredictor  # noqa: E402
from evaluation.metrics import binary_metrics  # noqa: E402

DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
OUT = ROOT / "reports" / "tables" / "loadproof_v4_20261224"
OUT.mkdir(parents=True, exist_ok=True)
PRED_DIR = OUT / "predictions"
PRED_DIR.mkdir(exist_ok=True)
MODELS = ["LOADPROOF_V4__catboost", "LOADPROOF_V4__random_forest"]
KIND = {"LOADPROOF_V4__catboost": "catboost", "LOADPROOF_V4__random_forest": "random_forest"}
SUFFIX = {"catboost": "catboost", "random_forest": "random_forest"}
THRESHOLD = 0.5


def load_features(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    assert "sample_id" in df.columns, path
    df["sample_id"] = df["sample_id"].astype(str)
    df = df.set_index("sample_id")
    assert df.index.is_unique, path
    return df


def load_service(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    assert "sample_id" in df.columns, path
    df["sample_id"] = df["sample_id"].astype(str)
    df = df.set_index("sample_id")
    assert df.index.is_unique, path
    return df


def select_rows(feat: pd.DataFrame, svc: pd.DataFrame, ids: list[str], selected: list[str], name: str):
    miss_f = [i for i in ids if i not in feat.index]
    miss_s = [i for i in ids if i not in svc.index]
    assert not miss_f, (name, "missing features", miss_f[:5])
    assert not miss_s, (name, "missing service", miss_s[:5])
    X = feat.loc[ids, selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    s = svc.loc[ids].copy()
    y = s["label"].astype(int).to_numpy()
    return X, s, y


def build_datasets(selected: list[str]):
    datasets = {}
    old_feat = load_features(U / "unified_features_old.csv")
    old_svc = load_service(DATA / "new_collection_20261220" / "dataset_228_service_fields.csv")
    ids_all = list(old_svc.index)
    assert set(ids_all) == set(old_feat.index)
    datasets["old228_all"] = select_rows(old_feat, old_svc, ids_all, selected, "old228_all")

    old75_ids = json.loads((DATA / "retrain_old153_absth30_20261222" / "old_test_ids.json").read_text(encoding="utf-8"))
    old153_ids = json.loads((DATA / "retrain_old153_absth30_20261222" / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_doc = json.loads((PACKAGE1 / "config" / "training_and_eval_ids.json").read_text(encoding="utf-8"))
    old75_clean_ids = ids_doc["old75_clean_subset"]["scenario_ids"]
    old153_clean_ids = ids_doc["synthetic_old153"]["source_ids"]
    assert len(old75_ids) == 75 and len(old153_ids) == 153 and len(old75_clean_ids) == 59 and len(old153_clean_ids) == 109
    assert set(old75_ids).isdisjoint(set(old153_ids)) and (set(old75_ids) | set(old153_ids)) == set(ids_all)
    assert set(old75_clean_ids) <= set(old75_ids) and set(old153_clean_ids) <= set(old153_ids)
    datasets["old75"] = select_rows(old_feat, old_svc, old75_ids, selected, "old75")
    datasets["old75_clean"] = select_rows(old_feat, old_svc, old75_clean_ids, selected, "old75_clean")
    datasets["old153_all"] = select_rows(old_feat, old_svc, old153_ids, selected, "old153_all")
    datasets["old153_clean"] = select_rows(old_feat, old_svc, old153_clean_ids, selected, "old153_clean")

    rev_feat = load_features(U / "unified_features_reverse.csv")
    rev_svc = load_service(DATA / "absth_reverse_f6_stress_20261222" / "dataset_90_service_fields.csv")
    assert set(rev_feat.index) == set(rev_svc.index) and len(rev_feat) == 90
    datasets["reverse90"] = select_rows(rev_feat, rev_svc, list(rev_svc.index), selected, "reverse90")

    ab_feat = load_features(U / "unified_features_absth.csv")
    ab_svc = load_service(DATA / "absth_controlling_stake_20261221" / "dataset_service_fields.csv")
    assert set(ab_feat.index) == set(ab_svc.index) and len(ab_feat) == 90
    datasets["ABSTH90"] = select_rows(ab_feat, ab_svc, list(ab_svc.index), selected, "ABSTH90")
    ab30_ids = json.loads((DATA / "retrain_old153_absth30_20261222" / "absth_test_ids.json").read_text(encoding="utf-8"))
    assert len(ab30_ids) == 30 and set(ab30_ids) <= set(ab_svc.index)
    datasets["ABSTH30"] = select_rows(ab_feat, ab_svc, ab30_ids, selected, "ABSTH30")

    cs_base = DATA / "loadproof_v3_controlling_stake_20261223"
    for key, sub in [("controlling_stake_new_schema2", "new_schema2_20261221"),
                     ("controlling_stake_legacy_16_12", "legacy_20261216")]:
        f = load_features(cs_base / sub / "features_controlling_stake.csv.gz")
        s = load_service(cs_base / sub / "service_fields_controlling_stake.csv")
        assert set(f.index) == set(s.index) and len(f) == 50
        datasets[key] = select_rows(f, s, list(s.index), selected, key)
    return datasets


def get_domain_series(svc: pd.DataFrame) -> pd.Series | None:
    for c in ["expected_memory_domain", "domain"]:
        if c in svc.columns:
            return svc[c].astype(str)
    return None


def main():
    t0 = time.perf_counter()
    sel_doc = json.loads((PACKAGE2 / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    assert len(selected) == 336
    datasets = build_datasets(selected)

    # Sanity: no overlap with training ids.
    train_man = json.loads((PACKAGE2 / "data" / "training" / "training_manifest.json").read_text(encoding="utf-8"))
    train_ids = set(train_man["sources"]["loadmatched150"]["scenario_ids"]) | set(train_man["sources"]["extended150"]["scenario_ids"])
    assert len(train_ids) == 300
    for name, (X, svc, y) in datasets.items():
        overlap = train_ids & set(svc.index)
        assert not overlap, (name, sorted(overlap)[:5])

    predictors = {mid: LoadProofAbstentionPredictor(PACKAGE2, None, model_id=mid) for mid in MODELS}
    rows, domain_rows, pred_rows = [], [], []
    preds_store = {}
    for name, (X, svc, y) in datasets.items():
        ids = list(svc.index)
        domains = get_domain_series(svc)
        preds_store[name] = {}
        for mid in MODELS:
            res = predictors[mid].predict_batch(X, sample_ids=ids)
            probs = np.asarray([
                (r["content"]["probability"] if r["status"] == "predict" else r["diagnostics"].get("model_probability"))
                for r in res
            ], dtype=float)
            assert np.all(np.isfinite(probs)), (name, mid)
            # cross-check wrapper probabilities equal direct model probabilities
            direct = np.asarray(predictors[mid].model.predict_proba(X)[:, 1], dtype=float)
            assert np.allclose(probs, direct, rtol=0, atol=1e-12), (name, mid)
            raw = binary_metrics(y, probs, THRESHOLD)
            status_counts, code_counts = {}, {}
            for r in res:
                status_counts[r["status"]] = status_counts.get(r["status"], 0) + 1
                if r["status"] == "abstain":
                    c = r["content"]["code"]
                    code_counts[c] = code_counts.get(c, 0) + 1
            covered_idx = [i for i, r in enumerate(res) if r["status"] == "predict"]
            y_cov = y[covered_idx]
            p_cov = probs[covered_idx]
            if covered_idx and len(set(y_cov.tolist())) == 2:
                cov = binary_metrics(y_cov, p_cov, THRESHOLD)
            else:
                cov = {k: float("nan") for k in ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
                cov["n"] = len(covered_idx)
                cov["n_pos"] = int(y_cov.sum()) if len(covered_idx) else 0
                if covered_idx:
                    # binary_metrics handles single-class F1/PR etc via nan except F1; keep custom
                    cov["F1"] = float("nan")
            row = {
                "test": name, "model_id": mid, "model_kind": KIND[mid],
                "n": int(len(y)), "n_leak": int(y.sum()), "n_nonleak": int((y == 0).sum()),
                "raw_F1": raw["F1"], "raw_ROC_AUC": raw["ROC_AUC"], "raw_PR_AUC": raw["PR_AUC"],
                "raw_TPR": raw["TPR"], "raw_FPR": raw["FPR"], "raw_Precision": raw["Precision"],
                "raw_Brier": raw["Brier"], "raw_Accuracy": raw["Accuracy"], "raw_BalancedAccuracy": raw["BalancedAccuracy"],
                "raw_TP": raw["TP"], "raw_FP": raw["FP"], "raw_TN": raw["TN"], "raw_FN": raw["FN"],
                "predict_n": int(status_counts.get("predict", 0)),
                "abstain_n": int(status_counts.get("abstain", 0)),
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
            print(f"{name:32s} {mid:32s} n={len(y):3d} rawF1={raw['F1']:.3f} ROC={raw['ROC_AUC']:.3f} "
                  f"| pred={row['predict_n']:3d}/{len(y):3d} abst={row['abstain_n']:3d} {code_counts} "
                  f"covF1={row['covered_F1']:.3f}", flush=True)

            # per-domain breakdown when domain metadata available
            if domains is not None:
                for dom in sorted(domains.unique()):
                    mask = (domains == dom).to_numpy()
                    if not mask.any():
                        continue
                    y_d = y[mask]
                    p_d = probs[mask]
                    cov_mask_local = np.zeros(mask.sum(), dtype=bool)
                    covered_positions = [i for i in covered_idx if mask[i]]
                    status_d = [res[i] for i in np.where(mask)[0]]
                    pred_d = sum(1 for r in status_d if r["status"] == "predict")
                    code_d = {}
                    for r in status_d:
                        if r["status"] == "abstain":
                            code_d[r["content"]["code"]] = code_d.get(r["content"]["code"], 0) + 1
                    if len(set(y_d.tolist())) == 2:
                        raw_d = binary_metrics(y_d, p_d, THRESHOLD)
                    else:
                        raw_d = {k: float("nan") for k in ["F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
                    if covered_positions and len(set(y[covered_positions].tolist())) == 2:
                        cov_d = binary_metrics(y[covered_positions], probs[covered_positions], THRESHOLD)
                    else:
                        cov_d = {k: float("nan") for k in ["F1", "ROC_AUC", "PR_AUC", "TPR", "FPR", "Precision", "Brier", "Accuracy", "TP", "FP", "TN", "FN"]}
                    domain_rows.append({
                        "test": name, "model_id": mid, "model_kind": KIND[mid],
                        "domain": dom, "n": int(mask.sum()), "n_leak": int(y_d.sum()),
                        "raw_TP": raw_d["TP"], "raw_FP": raw_d["FP"], "raw_TN": raw_d["TN"], "raw_FN": raw_d["FN"],
                        "raw_F1": raw_d["F1"], "raw_ROC_AUC": raw_d["ROC_AUC"], "raw_PR_AUC": raw_d["PR_AUC"],
                        "raw_TPR": raw_d["TPR"], "raw_FPR": raw_d["FPR"], "raw_Precision": raw_d["Precision"],
                        "raw_Brier": raw_d["Brier"],
                        "predict_n": int(pred_d), "abstain_n": int((mask.sum() - pred_d)),
                        "abstain_codes": json.dumps(code_d, ensure_ascii=False, sort_keys=True),
                        "covered_F1": cov_d["F1"], "covered_ROC_AUC": cov_d["ROC_AUC"],
                        "covered_TP": cov_d.get("TP", float("nan")), "covered_FP": cov_d.get("FP", float("nan")),
                        "covered_TN": cov_d.get("TN", float("nan")), "covered_FN": cov_d.get("FN", float("nan")),
                    })

            for sid, yv, pv, r in zip(ids, y, probs, res):
                pred_rows.append({
                    "test": name, "model_id": mid, "model_kind": KIND[mid],
                    "sample_id": sid, "label": int(yv),
                    "model_probability": float(pv),
                    "raw_pred": int(pv >= THRESHOLD),
                    "status": r["status"],
                    "verdict": r["content"].get("verdict") if r["status"] == "predict" else "",
                    "abstain_code": r["content"].get("code") if r["status"] == "abstain" else "",
                    "abstain_reason": r["content"].get("reason") if r["status"] == "abstain" else "",
                })

    df = pd.DataFrame(rows)
    df.to_csv(OUT / "metrics_external_raw_and_abstention.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(OUT / "metrics_external_by_domain.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(OUT / "predictions_all_tests.csv", index=False)
    for name, d in preds_store.items():
        for mid, res in d.items():
            (PRED_DIR / f"{name}__{SUFFIX[KIND[mid]]}.json").write_text(
                json.dumps(res, ensure_ascii=False, indent=2), encoding="utf-8"
            )
    summary = {
        "experiment": "loadproof_v4_external_tests_20261224",
        "release": "LOADPROOF_V4_20261224",
        "models": MODELS,
        "threshold": THRESHOLD,
        "train": {"n": 300, "loadmatched150": 150, "extended150": 150, "synthetic": 0, "n_leak": 150, "n_benign": 150},
        "tests": {name: {"n": int(len(svc)), "n_leak": int(svc["label"].astype(int).sum())} for name, (X, svc, y) in datasets.items()},
        "abstention_policy": "CANDIDATE_FINAL_MODEL_2/config/abstention_loadproof_v4_20261224.json",
        "elapsed_sec": round(time.perf_counter() - t0, 1),
        "note": "Raw metrics on all rows at threshold 0.5; covered metrics only on status=predict rows. No test-driven tuning.",
    }
    (OUT / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, "elapsed", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
