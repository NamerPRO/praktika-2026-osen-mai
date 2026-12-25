# -*- coding: utf-8 -*-
"""Extract features and evaluate all 26 released models on the reverse-F6 stress corpus (90).

Reads only:
  доказательство/runs/v10_batches/col_absth_rev_20261222_w01..w07
Models: 22 ABC (younggc_abc_models_20261221) + 4 all-feature baseline.
No training / threshold tuning on this corpus. Threshold fixed 0.5.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(EXP_DIR))

from evaluation.metrics import binary_metrics, bootstrap_metric_ci  # noqa: E402
from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from new_collection_20261220_features import (  # noqa: E402
    _bundle_features,
    _m1d_features,
    _meta_native_result_features,
    _nan,
)
from younggc_g1_f_ablation_features import (  # noqa: E402
    F1_COLS,
    F3_ALT_PER_YGC,
    F3_ALT_RATE,
    F3_MAIN,
    F4_COL,
    F5_ALT_UPTIME,
    F5_COLS,
    F6_COL,
    G1_SCORE_COLS,
    YG_COLS,
    f1_features,
    f3_features,
    f4_features,
    f5_features,
    f6_features,
    g1_missing_policy,
    yg_m1_features,
)

PROOF = ROOT.parent.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
WAVES = [f"col_absth_rev_20261222_w{i:02d}" for i in range(1, 8)]
DATA_OUT = ROOT / "data" / "absth_reverse_f6_stress_20261222"
TABLES = ROOT / "reports" / "tables" / "absth_reverse_f6_stress_20261222_eval"
MODELS = ROOT / "models"
THRESHOLD = 0.5
N_BOOT = 2000
SEED = 2026
Y_META = [
    "sample_id", "folder", "wave", "scenario_id", "scenario_type", "scenario_class",
    "combination", "leak_types", "expected_memory_domain", "expected_growth_pattern",
    "label", "label_name", "source_group", "analysis_source", "family_id", "mechanism_id",
]


def fnum(v):
    x = _nan(v)
    return float(x) if math.isfinite(x) else float("nan")


def build_features():
    DATA_OUT.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    dirs = []
    for w in WAVES:
        wd = BATCH_ROOT / w
        assert wd.is_dir(), wd
        dirs.extend(sorted(p for p in wd.iterdir() if p.is_dir()))
    assert len(dirs) == 90, len(dirs)
    meta_rows, legacy_rows, ab_rows = [], [], []
    feature_order = None
    for run_dir in dirs:
        bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
        sc = info.get("scenario") or {}
        sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or run_dir.name)
        stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or "")
        label = 1 if stype == "leak" else 0
        meta_rows.append({
            "sample_id": sid, "folder": run_dir.name, "wave": run_dir.parent.name,
            "scenario_id": sid, "scenario_type": stype,
            "scenario_class": str(sc.get("scenario_class") or bundle.get("scenarioClass") or ""),
            "combination": str(sc.get("combination") or ""),
            "leak_types": ";".join(sc.get("leak_types") or []),
            "expected_memory_domain": ";".join(sc.get("expected_memory_domain") or []),
            "expected_growth_pattern": str(sc.get("expected_growth_pattern") or ""),
            "label": label, "label_name": "leak" if label else "benign",
            "source_group": "absth_reverse_f6_stress",
            "analysis_source": "absth_reverse_f6_stress_20261222",
            "family_id": str(sc.get("scenario_class") or bundle.get("scenarioClass") or "unknown"),
            "mechanism_id": str(sc.get("combination") or sc.get("scenario_class") or "unknown"),
        })
        feats = {}
        m1d, nsegs = _m1d_features(bundle)
        feats.update(m1d)
        feats["m1d_segments_n"] = float(nsegs)
        an = extract_analytic_features(result)
        for c in ANALYTIC_FEATURE_COLUMNS:
            feats[c] = _nan(an.get(c))
        feats.update(_meta_native_result_features(result))
        feats.update(_bundle_features(bundle, result))
        if feature_order is None:
            feature_order = list(feats.keys())
        elif list(feats.keys()) != feature_order:
            raise RuntimeError(f"legacy feature order mismatch {sid}")
        legacy_rows.append({c: fnum(feats[c]) for c in feature_order})

        g1_cols = [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")]
        g1_row = {c: feats[c] for c in g1_cols}
        g1_over, av = g1_missing_policy(g1_row, result)
        for c, v in g1_over.items():
            if c in g1_row:
                g1_row[c] = v
        ab = dict(g1_row)
        ab["g1_score_available"] = float(av)
        yg, _ = yg_m1_features(bundle)
        ab.update(yg)
        ab.update(f1_features(bundle))
        ab.update(f3_features(bundle))
        ab.update(f5_features(bundle))
        ab.update(f6_features(bundle))
        ab.update(f4_features(bundle))
        ab_rows.append({k: fnum(v) for k, v in ab.items()})
        if len(meta_rows) % 15 == 0:
            print(f"features {len(meta_rows)}/90 elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    meta = pd.DataFrame(meta_rows)
    legacy = pd.DataFrame(legacy_rows)
    ablation = pd.DataFrame(ab_rows)
    assert len(meta) == 90 and meta["sample_id"].is_unique
    assert meta["label"].value_counts().to_dict() == {0: 45, 1: 45}
    assert meta.groupby(["expected_memory_domain", "label"]).size().to_dict() == {
        ("heap", 0): 15, ("heap", 1): 15,
        ("metaspace", 0): 15, ("metaspace", 1): 15,
        ("native", 0): 15, ("native", 1): 15,
    }
    ref = json.loads((ROOT / "data" / "new_collection_20261220" / "feature_columns.json").read_text(encoding="utf-8"))
    assert list(legacy.columns) == list(ref["all_features"])
    assert not (set(legacy.columns) & set(meta.columns))
    assert not (set(ablation.columns) & set(meta.columns))

    meta.to_csv(DATA_OUT / "dataset_90_service_fields.csv", index=False)
    legacy.to_csv(DATA_OUT / "dataset_90_all_features_raw.csv", index=False)
    ablation.to_csv(DATA_OUT / "dataset_90_ablation_features.csv", index=False)
    (DATA_OUT / "feature_columns.json").write_text(json.dumps({
        "corpus": "absth_reverse_f6_stress_20261222",
        "n_rows": 90,
        "legacy_all_features": list(legacy.columns),
        "ablation_features": list(ablation.columns),
        "blocks": {
            "legacy_all": list(legacy.columns),
            "G1": [c for c in ablation.columns if c.startswith("g1_")],
            "YG_M1": YG_COLS,
            "F1": F1_COLS,
            "F3": [F3_MAIN, F3_ALT_PER_YGC, F3_ALT_RATE],
            "F5": [*F5_COLS, F5_ALT_UPTIME],
            "F6": [F6_COL],
            "F4": [F4_COL, "f4_fullgc_events_n", "f4_fullgc_available"],
        },
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    checks = {
        "n_rows": int(len(meta)), "labels": {str(k): int(v) for k, v in meta.label.value_counts().to_dict().items()},
        "domains": meta.expected_memory_domain.value_counts().to_dict(),
        "legacy_features": int(legacy.shape[1]), "ablation_features": int(ablation.shape[1]),
        "legacy_nan_fraction": float(legacy.isna().to_numpy().mean()),
        "ablation_nan_fraction": float(ablation.isna().to_numpy().mean()),
        "g1_score_available": int((ablation["g1_score_available"] == 1).sum()),
        "f5_sufficient": int((ablation["f5_old_samples_sufficient"] == 1).sum()),
        "f4_available": int((ablation["f4_fullgc_available"] == 1).sum()),
        "f3_available": int((ablation["f3_oldgen_delta_available"] == 1).sum()),
        "f6_available": int((ablation["f6_alloc_rate_available"] == 1).sum()),
        "service_feature_overlap": [],
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (DATA_OUT / "build_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2), flush=True)
    return meta, legacy, ablation


# ---------------- fast bootstrap CI (stratified sample-level) ----------------
def _fast_ap(yy, pp):
    order = np.argsort(-pp, kind="mergesort")
    ys, ps = yy[order], pp[order]
    n = len(ys)
    # last index of each equal-score block
    cuts = np.r_[np.flatnonzero(np.diff(ps) != 0), n - 1]
    tp = np.cumsum(ys)[cuts]
    n_pred = (cuts + 1).astype(float)
    prec = np.divide(tp, n_pred, out=np.zeros_like(tp, dtype=float), where=n_pred > 0)
    total_pos = float(ys.sum())
    if total_pos <= 0:
        return float("nan")
    rec = tp / total_pos
    prev = np.r_[0.0, rec[:-1]]
    return float(np.sum((rec - prev) * prec))


def _fast_metrics(yy, pp, threshold=0.5):
    pred = pp >= threshold
    pos = yy == 1
    neg = ~pos
    tp = int(np.sum(pred & pos)); fp = int(np.sum(pred & neg))
    fn = int(np.sum(~pred & pos)); tn = int(np.sum(~pred & neg))
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) > 0 else 0.0
    npos, nneg = int(pos.sum()), int(neg.sum())
    # AUC via ranks with average ties
    order = np.argsort(pp, kind="mergesort")
    ranks = np.empty(len(pp), dtype=float)
    s = pp[order]
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    auc = (ranks[pos].sum() - npos * (npos + 1) / 2.0) / (npos * nneg) if npos and nneg else float("nan")
    brier = float(np.mean((pp - yy) ** 2))
    return {"F1": f1, "PR_AUC": _fast_ap(yy, pp), "ROC_AUC": float(auc),
            "TPR": tpr, "FPR": fpr, "Precision": prec, "Recall": tpr, "Brier": brier}


def fast_bootstrap_ci(y, p, n_boot=N_BOOT, seed=SEED):
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]
    neg = np.where(y == 0)[0]
    keys = ["F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
    vals = {k: [] for k in keys}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos, size=len(pos), replace=True),
                              rng.choice(neg, size=len(neg), replace=True)])
        m = _fast_metrics(y[idx], p[idx])
        for k in keys:
            v = m[k]
            if v is not None and np.isfinite(v):
                vals[k].append(float(v))
    out = {}
    for k in keys:
        arr = np.asarray(vals[k], dtype=float)
        out[k] = (float(np.quantile(arr, .025)), float(np.quantile(arr, .975))) if len(arr) else (float("nan"), float("nan"))
    return out


def load_predictor(kind, path):
    if kind == "catboost":
        m = CatBoostClassifier()
        m.load_model(str(path))
        return lambda X: np.asarray(m.predict_proba(X)[:, 1], dtype=float)
    m = joblib.load(path)
    return lambda X: np.asarray(m.predict_proba(X)[:, 1], dtype=float)


def evaluate(meta, legacy, ablation):
    TABLES.mkdir(parents=True, exist_ok=True)
    y = meta["label"].to_numpy(int)
    ids = meta["sample_id"].to_numpy(str)
    domains = meta["expected_memory_domain"].astype(str).to_numpy()
    specs = []
    abc_meta = json.loads((MODELS / "younggc_abc_models_20261221" / "model_metadata.json").read_text(encoding="utf-8"))
    for mid in ["A1", "A2", "A3", "B1", "B2", "B3", "B4", "B5", "C1", "C2", "C3"]:
        s = abc_meta["models"][mid]
        specs.append({"group": f"ABC_{mid}", "family": "younggc_abc_20261221", "feature_set": mid,
                      "feature_name": s["feature_name"], "n_features": int(s["n_features"]),
                      "columns": s["feature_columns"], "table": "ablation",
                      "catboost_file": s["catboost_file"], "random_forest_file": s["random_forest_file"]})
    for rel, tag, disp in [("models/new_collection_20261220", "ALL853", "All-feature 853 (incl. M1 slopes)"),
                           ("models/new_collection_20261220_no_m1b", "ALL845", "All-feature 845 (no M1 slopes)")]:
        mm = json.loads((ROOT / rel / "model_metadata.json").read_text(encoding="utf-8"))
        specs.append({"group": f"BASE_{tag}", "family": "baseline_all_features", "feature_set": tag,
                      "feature_name": disp, "n_features": int(mm["n_features"]),
                      "columns": mm["feature_columns"], "table": "legacy",
                      "catboost_file": mm["catboost"]["file"], "random_forest_file": mm["random_forest"]["file"]})

    rows, dom_rows, pred_rows = [], [], []
    for spec in specs:
        df = ablation if spec["table"] == "ablation" else legacy
        missing = [c for c in spec["columns"] if c not in df.columns]
        assert not missing, (spec["group"], missing[:5])
        X = df[spec["columns"]].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
        for algo, kind in [("catboost", "catboost"), ("random_forest", "random_forest")]:
            path = ROOT / spec[f"{kind}_file"]
            pred_fn = load_predictor(kind, path)
            t0 = time.perf_counter()
            prob = pred_fn(X)
            mm = binary_metrics(y, prob, THRESHOLD)
            ci = fast_bootstrap_ci(y, prob)
            mid = f"{spec['group']}_{algo}"
            row = {"model_id": mid, "family": spec["family"], "feature_set": spec["feature_set"],
                   "feature_name": spec["feature_name"], "model_kind": algo,
                   "n_features": spec["n_features"], "model_path": spec[f"{kind}_file"],
                   "threshold": THRESHOLD, **mm}
            for k, (lo, hi) in ci.items():
                row[f"{k}_ci_low"] = lo
                row[f"{k}_ci_high"] = hi
            row["elapsed_sec"] = round(time.perf_counter() - t0, 2)
            rows.append(row)
            for dom in ["heap", "metaspace", "native"]:
                mask = domains == dom
                dm = binary_metrics(y[mask], prob[mask], THRESHOLD)
                dom_rows.append({"model_id": mid, "model_kind": algo, "feature_set": spec["feature_set"],
                                 "domain": dom, "n": int(mask.sum()), **dm})
            for i in range(len(y)):
                pred_rows.append({"model_id": mid, "model_kind": algo, "feature_set": spec["feature_set"],
                                  "sample_id": ids[i], "wave": meta.loc[i, "wave"],
                                  "domain": domains[i], "label": int(y[i]), "prob": float(prob[i]),
                                  "pred": int(prob[i] >= THRESHOLD),
                                  "correct": int((prob[i] >= THRESHOLD) == bool(y[i]))})
        print(f"done {spec['group']} elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    metrics_df = pd.DataFrame(rows)
    dom_df = pd.DataFrame(dom_rows)
    preds_df = pd.DataFrame(pred_rows)
    metrics_df.to_csv(TABLES / "metrics_all_models.csv", index=False)
    dom_df.to_csv(TABLES / "metrics_by_domain.csv", index=False)
    preds_df.to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    # univariate checks + F6 ranges
    from sklearn.metrics import roc_auc_score
    abl = ablation.copy()
    f6 = abl[F6_COL].astype(float).to_numpy()
    uni = {}
    meta2 = meta.copy()
    f6df = pd.DataFrame({"domain": domains, "label": y, "F6": f6, "type": meta.scenario_type.astype(str)})
    uni["F6_by_type"] = {
        k: {"n": int(len(sub)), "min": float(sub.F6.min()), "median": float(sub.F6.median()), "max": float(sub.F6.max())}
        for k, sub in f6df.groupby("type")
    }
    uni["F6_by_group"] = {
        f"{dom}_{typ}": {"n": int(len(sub)), "min": float(sub.F6.min()), "median": float(sub.F6.median()), "max": float(sub.F6.max())}
        for (dom, typ), sub in f6df.groupby(["domain", "type"])
    }
    uni["F6_all_leak_above_all_benign"] = bool(f6df[f6df.type == "leak"].F6.min() > f6df[f6df.type == "benign"].F6.max()) if (f6df.type == "leak").any() else None
    uni["F6_auc_leak_vs_benign"] = float(roc_auc_score(y, f6))
    for c in [F6_COL, "ygc_d_1", "f1_oldgen_occupancy_last", F3_MAIN, "f5_object_age_p95_log1p", "ygc_h_window_end_frac"]:
        if c in abl.columns:
            x = abl[c].astype(float).to_numpy()
            if np.isfinite(x).sum() >= 10 and len(np.unique(x[np.isfinite(x)])) > 1:
                med = np.nanmedian(x); xx = np.where(np.isfinite(x), x, med)
                uni[c] = {"auc_leak_vs_benign": float(roc_auc_score(y, xx)),
                          "benign_median": float(np.nanmedian(x[y == 0])),
                          "leak_median": float(np.nanmedian(x[y == 1]))}
    summary = {"corpus": "absth_reverse_f6_stress_20261222", "n_scenarios": int(len(meta)),
               "n_leak": int(y.sum()), "n_benign": int((y == 0).sum()), "threshold": THRESHOLD,
               "n_boot": N_BOOT, "ci_seed": SEED, "ci_method": "stratified sample-level bootstrap (2000, seed 2026)",
               "models_evaluated": int(len(metrics_df)), "univariate_checks": uni, "elapsed_sec": round(time.perf_counter(), 1)}
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(uni, ensure_ascii=False, indent=2), flush=True)
    return metrics_df, dom_df, preds_df


def main():
    meta, legacy, ablation = build_features()
    metrics_df, dom_df, preds = evaluate(meta, legacy, ablation)
    cols = ["model_id", "feature_name", "model_kind", "n_features", "TP", "FP", "TN", "FN", "F1", "PR_AUC", "ROC_AUC", "TPR", "FPR", "Precision", "Recall", "Brier"]
    print(metrics_df[cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
