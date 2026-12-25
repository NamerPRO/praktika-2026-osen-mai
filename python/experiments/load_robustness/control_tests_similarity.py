"""Check whether the independent control tests are distinct from clean-419 training data.

Produces metadata/mechanism novelty + feature-space near-duplicate/domain-shift
evidence. Run after control_tests_prepare_dataset.py.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS  # noqa: E402

CLEAN = ROOT / "data" / "clean_419"
REPORTS = ROOT / "reports"
TABLES = ROOT / "reports" / "tables" / "control_test_similarity"

CONCEPTS = [
    "unbounded_collection", "static_global", "queue_backlog", "cache", "thread_local",
    "listener", "observer", "timer", "executor", "futures", "metaspace", "classloader",
    "weak_reference", "soft_reference", "reference_queue", "direct_buffer", "memory_mapped",
    "file_io", "session", "dom", "xml", "metrics", "stringbuilder", "bytearrayoutputstream",
    "shutdown_hook", "virtual_thread", "thread_pool", "thread", "map", "list", "set",
    "queue", "properties", "class_registry", "dynamic_classes", "unclosed", "connection_pool",
    "cursor_resultset", "http_session", "high_cardinality", "multiphase", "broadcast",
]


def _norm_text(x) -> str:
    if isinstance(x, (list, tuple)):
        return " ".join(str(v) for v in x).lower()
    return str(x).lower()


def concept_counts(texts: list[str]) -> dict[str, int]:
    joined = " ".join(texts)
    out = {}
    for c in CONCEPTS:
        out[c] = int(c in joined)
    return out


def nn_stats(train_X: np.ndarray, ctrl_X: np.ndarray, train_labels: np.ndarray, ctrl_labels: np.ndarray, train_ids,
             raw_train: np.ndarray | None = None, raw_ctrl: np.ndarray | None = None):
    # squared euclidean distances
    d_tt = ((train_X[:, None, :] - train_X[None, :, :]) ** 2).sum(axis=2)
    np.fill_diagonal(d_tt, np.inf)
    d_ct = ((ctrl_X[:, None, :] - train_X[None, :, :]) ** 2).sum(axis=2)
    tt = np.sqrt(d_tt.min(axis=1))
    ct_min_idx = d_ct.argmin(axis=1)
    ct = np.sqrt(d_ct[np.arange(len(ctrl_X)), ct_min_idx])
    near_zero_std = int((ct <= 1e-6).sum())
    raw_exact = 0
    if raw_train is not None and raw_ctrl is not None:
        eq = np.all(raw_ctrl[:, None, :] == raw_train[None, :, :], axis=2)
        raw_exact = int(eq.any(axis=1).sum())
    near = int((ct <= max(1e-6, np.quantile(tt, 0.10))).sum())
    return {
        "n_train": int(len(train_X)), "n_control": int(len(ctrl_X)),
        "train_loo_nn_median": float(np.median(tt)),
        "train_loo_nn_p10": float(np.quantile(tt, 0.10)),
        "train_loo_nn_p90": float(np.quantile(tt, 0.90)),
        "control_nn_median": float(np.median(ct)),
        "control_nn_p10": float(np.quantile(ct, 0.10)),
        "control_nn_p90": float(np.quantile(ct, 0.90)),
        "control_nn_min": float(np.min(ct)),
        "control_exact_duplicates": raw_exact,
        "control_std_nn_le_1e-6": near_zero_std,
        "control_closer_than_train_p10": near,
        "control_nn_label_agreement": float((train_labels[ct_min_idx] == ctrl_labels).mean()),
    }


def domain_classifier(X_train, y_train, X_ctrl, seed=42):
    X = np.vstack([X_train, X_ctrl])
    y = np.concatenate([np.zeros(len(X_train), dtype=int), np.ones(len(X_ctrl), dtype=int)])
    pred = np.zeros(len(y), dtype=int)
    prob = np.zeros(len(y), dtype=float)
    skf = StratifiedKFold(n_splits=5, shuffle=True, random_state=seed)
    for tr, te in skf.split(X, y):
        clf = RandomForestClassifier(n_estimators=300, max_depth=4, min_samples_leaf=2,
                                     class_weight="balanced_subsample", random_state=seed, n_jobs=1)
        clf.fit(X[tr], y[tr])
        prob[te] = clf.predict_proba(X[te])[:, 1]
        pred[te] = (prob[te] >= 0.5).astype(int)
    return {
        "n_train": int(len(X_train)), "n_control": int(len(X_ctrl)),
        "roc_auc": float(roc_auc_score(y, prob)),
        "balanced_accuracy": float(balanced_accuracy_score(y, pred)),
        "accuracy": float((pred == y).mean()),
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--control-dir", default=str(ROOT / "data" / "control_test"))
    ap.add_argument("--tag", default="control_test")
    args = ap.parse_args()
    cdir = Path(args.control_dir)
    TABLES.mkdir(parents=True, exist_ok=True)

    tr_svc = pd.read_csv(CLEAN / "dataset_419_service_fields.csv")
    tr_c2 = pd.read_csv(CLEAN / "dataset_419_C2_bdmask.csv")
    tr_an = pd.read_csv(CLEAN / "dataset_419_analytic_features.csv")
    ct_svc = pd.read_csv(cdir / "control_dataset_service_fields.csv")
    ct_c2 = pd.read_csv(cdir / "control_dataset_C2_bdmask.csv")
    ct_an = pd.read_csv(cdir / "control_analytic_features.csv")
    ids_tr, ids_ct = tr_svc["sample_id"].tolist(), ct_svc["sample_id"].tolist()
    assert tr_c2["sample_id"].tolist() == ids_tr
    assert ct_c2["sample_id"].tolist() == ids_ct
    ct_an = ct_an.set_index("sample_id").reindex(ids_ct).reset_index()
    y_tr = tr_svc["label"].to_numpy(int)
    y_ct = ct_svc["label"].to_numpy(int)

    # feature spaces
    c2_cols = [c for c in tr_c2.columns if c.startswith(("b_", "d_", "m_"))]
    an_cols = [c for c in ANALYTIC_FEATURE_COLUMNS if c in tr_an.columns]
    feature_sets = {
        "M1_C2_24": (tr_c2[c2_cols].to_numpy(float), ct_c2[c2_cols].to_numpy(float)),
        "analytic_v2_147": (tr_an[an_cols].to_numpy(float), ct_an[an_cols].to_numpy(float)),
    }
    result = {"tag": args.tag, "n_control": int(len(ct_svc)), "feature_similarity": {},
              "domain_classifier": {}, "metadata": {}}

    tr_real_mask = tr_svc["provenance_source"].isin(["real_160", "leak_tests"]).to_numpy()
    for fname, (Xtr, Xct) in feature_sets.items():
        assert Xtr.shape[1] == Xct.shape[1] and not np.isnan(Xtr).any() and not np.isnan(Xct).any()
        sc = StandardScaler().fit(Xtr)
        Ztr, Zct = sc.transform(Xtr), sc.transform(Xct)
        res = {
            "all_train": nn_stats(Ztr, Zct, y_tr, y_ct, ids_tr, Xtr, Xct),
            "real_only_train": nn_stats(Ztr[tr_real_mask], Zct, y_tr[tr_real_mask], y_ct, ids_tr, Xtr[tr_real_mask], Xct),
        }
        result["feature_similarity"][fname] = res
        result["domain_classifier"][f"control_vs_all_train_{fname}"] = domain_classifier(Ztr, y_tr, Zct)
        result["domain_classifier"][f"control_vs_real_only_{fname}"] = domain_classifier(Ztr[tr_real_mask], y_tr[tr_real_mask], Zct)

    # metadata / mechanism novelty
    tr_text_cols = ["family_id", "mechanism_tokens", "mechanism", "description", "leak_types", "scenario_class", "memory_domain"]
    tr_texts = [" ".join(_norm_text(tr_svc[c].fillna("").iloc[i]) for c in tr_text_cols if c in tr_svc.columns) for i in range(len(tr_svc))]
    ct_text_cols = ["scenario_class", "memory_domain", "expected_growth_pattern", "mechanism", "description"]
    ct_texts = [" ".join(_norm_text(ct_svc[c].fillna("").iloc[i]) for c in ct_text_cols if c in ct_svc.columns) for i in range(len(ct_svc))]
    tr_concepts = concept_counts(tr_texts)
    ct_concepts = concept_counts(ct_texts)
    result["metadata"] = {
        "n_control": int(len(ct_svc)),
        "control_benign": int((y_ct == 0).sum()),
        "control_leak": int((y_ct == 1).sum()),
        "control_family_prefixes": int(ct_svc["family"].nunique()),
        "control_scenario_classes": int(ct_svc["scenario_class"].nunique()),
        "train_family_groups": int(tr_svc["family_id"].nunique()),
        "train_mechanism_groups": int(tr_svc["mechanism_id"].nunique()),
        "exact_scenario_class_overlap": sorted(set(ct_svc["scenario_class"].astype(str)) & set(tr_svc["scenario_class"].astype(str))) if "scenario_class" in tr_svc.columns else [],
        "exact_family_overlap": sorted(set(ct_svc["family"].astype(str)) & set(tr_svc["family_id"].astype(str))),
        "growth_patterns_control": ct_svc["expected_growth_pattern"].fillna("").value_counts().to_dict(),
        "growth_patterns_train": tr_svc["expected_growth_pattern"].fillna("").value_counts().to_dict(),
        "domains_control": ct_svc["memory_domain"].fillna("").value_counts().to_dict(),
        "domains_train": tr_svc["scope_domain"].fillna("").value_counts().to_dict() if "scope_domain" in tr_svc.columns else tr_svc["memory_domain"].fillna("").value_counts().to_dict(),
        "concepts_present_control_only": sorted(k for k in CONCEPTS if ct_concepts[k] and not tr_concepts[k]),
        "concepts_present_both": sorted(k for k in CONCEPTS if ct_concepts[k] and tr_concepts[k]),
        "concepts_present_train_only": sorted(k for k in CONCEPTS if tr_concepts[k] and not ct_concepts[k]),
        "concept_counts_train": tr_concepts,
        "concept_counts_control": ct_concepts,
    }

    (TABLES / f"{args.tag}_similarity.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    rows = []
    for fname, d in result["feature_similarity"].items():
        for subset, s in d.items():
            rows.append({"feature_set": fname, "subset": subset, **s})
    pd.DataFrame(rows).to_csv(TABLES / f"{args.tag}_nn_distance.csv", index=False)
    pd.DataFrame(result["domain_classifier"]).T.to_csv(TABLES / f"{args.tag}_domain_classifier.csv")

    # markdown report
    lines = [
        f"# Сходство control_tests с обучающим clean-419 ({args.tag})", "",
        f"Контрольных сценариев в выборке: **{len(ct_svc)}** (benign={int((y_ct==0).sum())}, leak={int((y_ct==1).sum())}).", "",
        "## Метаданные и механизмы", "",
        f"- control family-префиксов: {result['metadata']['control_family_prefixes']}, сценарных классов: {result['metadata']['control_scenario_classes']};",
        f"- точное пересечение `scenario_class` с train: {result['metadata']['exact_scenario_class_overlap']};",
        f"- точное пересечение family-префиксов с train `family_id`: {result['metadata']['exact_family_overlap']};",
        f"- control growth patterns: {result['metadata']['growth_patterns_control']};",
        f"- train growth patterns: {result['metadata']['growth_patterns_train']};",
        f"- control domains: {result['metadata']['domains_control']};",
        f"- концепты только в control: {result['metadata']['concepts_present_control_only']};",
        f"- концепты в обоих: {result['metadata']['concepts_present_both']};", "",
        "## Ближайшие соседи в пространстве признаков", "",
        "| feature_set | subset | n_train | n_control | train LOO NN median | control NN median | control closer than train p10 | exact dup | std NN<=1e-6 | NN label agreement |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in pd.DataFrame(rows).iterrows():
        lines.append(
            f"| {r['feature_set']} | {r['subset']} | {int(r['n_train'])} | {int(r['n_control'])} | "
            f"{r['train_loo_nn_median']:.2f} | {r['control_nn_median']:.2f} | {int(r['control_closer_than_train_p10'])} | "
            f"{int(r['control_exact_duplicates'])} | {int(r['control_std_nn_le_1e-6'])} | {r['control_nn_label_agreement']:.2f} |"
        )
    lines += ["", "## Domain classifier (control vs train)", "",
              "| постановка | ROC-AUC | BalancedAccuracy | Accuracy |", "|---|---:|---:|---:|"]
    for k, v in result["domain_classifier"].items():
        lines.append(f"| {k} | {v['roc_auc']:.3f} | {v['balanced_accuracy']:.3f} | {v['accuracy']:.3f} |")
    lines += ["", "Интерпретация: высокий ROC-AUC классификатора «control vs train» означает, что распределения признаков различимы (не одно и то же); "
              "отсутствие exact-дубликатов и NN-дистанции control не ниже train LOO p10 — что контрольные сценарии не являются копиями обучающих. "
              "При этом часть механизмов может быть концептуально близка (см. concepts_present_both), а 14/100 control-сценариев имеют native/off-heap домен — "
              "для оценки на чистом Heap/Metaspace используется отдельный поднабор."]
    (REPORTS / f"{args.tag}_similarity.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({"n_control": len(ct_svc), "nn": rows, "domain": result["domain_classifier"],
                      "concepts_control_only": result["metadata"]["concepts_present_control_only"]},
                     ensure_ascii=False, indent=2)[:4000])


if __name__ == "__main__":
    main()
