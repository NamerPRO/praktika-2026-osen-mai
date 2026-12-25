"""Source-classifier diagnostics on corrected 444 dataset and old v1 analytic features.

Tests whether the origin (provenance_source / analysis_source) is predictable
from feature sets using Random Forest with group-disjoint CV.  Saves confusion
matrices and accuracies for the PROOF.md evidence.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, confusion_matrix
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2  # noqa: E402
from ingestion import TABLES_DIR, ensure_dir  # noqa: E402

DATA = ROOT / "data" / "clean_419"
OLD_DATA = ROOT / "data" / "datasets" / "m1_444"
OUT = ensure_dir(TABLES_DIR / "clean_419")
K = 8


def oof_source_rf(X: pd.DataFrame, y: np.ndarray, groups: np.ndarray, seed=42):
    sgkf = StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=seed)
    pred = np.empty(len(y), dtype=object)
    proba_max = np.zeros(len(y))
    for tr, te in sgkf.split(X, y, groups):
        m = RandomForestClassifier(
            n_estimators=400, max_depth=4, min_samples_leaf=2,
            class_weight="balanced_subsample", random_state=seed, n_jobs=1,
        )
        m.fit(X.iloc[tr], y[tr])
        p = m.predict_proba(X.iloc[te])
        classes = m.classes_
        pred[te] = classes[np.argmax(p, axis=1)]
        proba_max[te] = p.max(axis=1)
        del m
    labels = sorted(set(y.tolist()))
    cm = confusion_matrix(y, pred, labels=labels)
    return {
        "n": int(len(y)),
        "classes": list(labels),
        "accuracy": float(accuracy_score(y, pred)),
        "confusion_matrix": cm.astype(int).tolist(),
        "per_class_recall": {lab: float(cm[i, i] / max(1, cm[i].sum())) for i, lab in enumerate(labels)},
        "mean_max_proba": float(proba_max.mean()),
        "oof_pred": pred,
    }


def main() -> None:
    svc = pd.read_csv(DATA / "dataset_419_service_fields.csv")
    C2 = pd.read_csv(DATA / "dataset_419_C2_bdmask.csv")
    D = pd.read_csv(DATA / "dataset_419_D_b_d_hs_he_mask.csv")
    an2 = pd.read_csv(DATA / "dataset_419_analytic_features.csv")
    an1 = pd.read_csv(OLD_DATA / "dataset_444_analytic_features.csv")
    an1 = an1[an1["sample_id"].isin(svc["sample_id"])].reset_index(drop=True)
    ids = svc["sample_id"].tolist()
    assert an1["sample_id"].tolist() == ids
    assert C2["sample_id"].tolist() == ids == D["sample_id"].tolist() == an1["sample_id"].tolist() == an2["sample_id"].tolist()
    groups = svc["group_key_mechanism"].to_numpy(str)

    base_C2 = feature_column_names_v2(K, "C2")
    base_D = feature_column_names_v2(K, "D")
    an_cols = [c for c in an2.columns if c in ANALYTIC_FEATURE_COLUMNS]
    g1 = [c for c in an_cols if c.startswith("g1_")]
    g2 = [c for c in an_cols if c.startswith("g2_")]
    g3 = [c for c in an_cols if c.startswith("g3_")]
    q = [c for c in an_cols if c.startswith("q_")]
    f = [c for c in an_cols if c.startswith("f_")]
    e6f_cols_v2 = base_D + g1 + g2 + g3 + f
    e6f_cols_v1 = base_D + [c for c in an1.columns if c in e6f_cols_v2]
    e5f_cols_v2 = base_C2 + g1 + g2 + g3 + q + f
    no_status = [c for c in e6f_cols_v2 if ("status_" not in c and "_label_" not in c and "labels_count" not in c)]

    feature_sets = {
        "C2_24": (C2[base_C2], base_C2),
        "G1_47": (an2[g1], g1),
        "G2_40": (an2[g2], g2),
        "G3_25": (an2[g3], g3),
        "Q_20": (an2[q], q),
        "F_15": (an2[f], f),
        "analytic_v1_147": (an1[an_cols], an_cols),
        "analytic_v2_147": (an2[an_cols], an_cols),
        "E6_F_v1_169": (pd.concat([D[base_D].reset_index(drop=True), an1[[c for c in e6f_cols_v1 if c not in base_D]].reset_index(drop=True)], axis=1), e6f_cols_v1),
        "E6_F_v2_169": (pd.concat([D[base_D].reset_index(drop=True), an2[[c for c in e6f_cols_v2 if c not in base_D]].reset_index(drop=True)], axis=1), e6f_cols_v2),
        "E5_F_v2_171": (pd.concat([C2[base_C2].reset_index(drop=True), an2[[c for c in e5f_cols_v2 if c not in base_C2]].reset_index(drop=True)], axis=1), e5f_cols_v2),
        "E6_F_v2_no_status_flags": (pd.concat([D[base_D].reset_index(drop=True), an2[[c for c in no_status if c not in base_D]].reset_index(drop=True)], axis=1), no_status),
    }
    results = []
    for target in ["provenance_source", "analysis_source"]:
        y = svc[target].to_numpy(str)
        for name, (X, cols) in feature_sets.items():
            assert len(cols) == X.shape[1] and not X.isna().any().any()
            res = oof_source_rf(X, y, groups)
            row = {
                "target": target, "feature_set": name, "n_features": len(cols),
                "n": res["n"], "accuracy": res["accuracy"],
                "classes": ";".join(res["classes"]),
                "confusion_matrix": json.dumps(res["confusion_matrix"]),
                "per_class_recall": json.dumps(res["per_class_recall"]),
                "mean_max_proba": res["mean_max_proba"],
            }
            results.append(row)
            print(f"{target:16s} {name:28s} acc={res['accuracy']:.3f} cm={res['confusion_matrix']}", flush=True)
    pd.DataFrame(results).to_csv(OUT / "source_classifier_diagnostics.csv", index=False)
    (OUT / "source_classifier_diagnostics.json").write_text(
        json.dumps({"results": results}, ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
