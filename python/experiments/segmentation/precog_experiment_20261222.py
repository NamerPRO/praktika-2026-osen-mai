# -*- coding: utf-8 -*-
"""Population-trained Precog adaptation on our utilization series.

Adapts the paper Precog algorithm (change points + linear regression + historical
trend thresholds) to 1800-second scenario windows. Training uses ONLY old153
(benign153 or all153); tests are old75/ABSTH90/ABSTH30/reverse90.
Views: heap_pct, container_pct, oldgen_pct; values clipped to [0,100].
No test labels are used for training or parameter selection.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from evaluation.metrics import binary_metrics  # noqa: E402

DATA = ROOT / "data"
PRECOG_DATA = DATA / "precog_20261222"
U = DATA / "unified_features_20261222"
SPLIT = DATA / "retrain_old153_absth30_20261222"
MODELS = ROOT / "models" / "precog_20261222"
TABLES = ROOT / "reports" / "tables" / "precog_20261222"
MODELS.mkdir(parents=True, exist_ok=True)
TABLES.mkdir(parents=True, exist_ok=True)

SEED = 42
THRESHOLD = 0.5
N_BOOT = 2000
BOOT_SEED = 2026
VIEWS = ["heap_pct", "container_pct", "oldgen_pct"]
FIT_SETS = ["benign153", "all153"]
DOMAINS = ["heap", "metaspace", "native"]
CONFIGS = {
    "scaled_2520": {
        "resample_s": 2.0, "smooth_s": 15.0, "min_trend_s": 120.0,
        "critical_s": 2520.0, "r2_min": 0.75, "min_value": 0.0,
        "min_sep_s": 60.0, "cpd_z": 3.0, "limit": 100.0,
    },
    "paperC_7d": {
        "resample_s": 5.0, "smooth_s": 30.0, "min_trend_s": 180.0,
        "critical_s": 604800.0, "r2_min": 0.75, "min_value": 0.0,
        "min_sep_s": 60.0, "cpd_z": 3.0, "limit": 100.0,
    },
}


def preprocess(t, x, cfg):
    t = np.asarray(t, dtype=float)
    x = np.asarray(x, dtype=float)
    m = np.isfinite(t) & np.isfinite(x)
    t, x = t[m], x[m]
    order = np.argsort(t)
    t, x = t[order], x[order]
    if len(t) < 2:
        return np.array([0.0, 1.0]), np.array([0.0, 0.0])
    # dedupe times
    tu, idx = np.unique(t, return_index=True)
    t, x = tu, x[idx]
    # utilizations are bounded 0..100; clip rare telemetry overshoot (4 old container scenarios)
    x = np.clip(x, 0.0, 100.0)
    dt = float(cfg["resample_s"])
    t0 = float(t[0])
    bins = np.floor((t - t0) / dt).astype(int)
    s = pd.Series(x).groupby(bins).median()
    nb = int(np.floor((t[-1] - t0) / dt)) + 1
    vals = s.reindex(np.arange(nb)).interpolate(limit_direction="both").to_numpy(float)
    grid = t0 + np.arange(nb) * dt
    k = max(1, int(round(float(cfg["smooth_s"]) / dt)))
    if k > 1:
        vals = pd.Series(vals).rolling(k, center=True, min_periods=1).median().to_numpy(float)
    return grid, vals


def make_prefix(t, x):
    n = len(x)
    p = {
        "n": n,
        "sy": np.r_[0.0, np.cumsum(x)],
        "syy": np.r_[0.0, np.cumsum(x * x)],
        "st": np.r_[0.0, np.cumsum(t)],
        "stt": np.r_[0.0, np.cumsum(t * t)],
        "syt": np.r_[0.0, np.cumsum(x * t)],
    }
    return p


def reg_metrics(t, x, p, i, j, limit=100.0):
    # inclusive window i..j
    n = j - i + 1
    if n < 3:
        return None
    sy = p["sy"][j + 1] - p["sy"][i]
    syy = p["syy"][j + 1] - p["syy"][i]
    st = p["st"][j + 1] - p["st"][i]
    stt = p["stt"][j + 1] - p["stt"][i]
    syt = p["syt"][j + 1] - p["syt"][i]
    den = n * stt - st * st
    if den <= 1e-12:
        return None
    slope = (n * syt - st * sy) / den
    intercept = (sy - slope * st) / n
    ss_tot = syy - sy * sy / n
    sse = syy - (intercept * sy + slope * syt)
    r2 = 1.0 - sse / ss_tot if ss_tot > 1e-12 else 0.0
    r2 = float(max(0.0, min(1.0, r2))) if math.isfinite(r2) else 0.0
    duration = float(t[j] - t[i])
    cur = float(x[j])
    if slope > 1e-12:
        exit_s = float((limit - cur) / slope)
    else:
        exit_s = float("inf")
    return {"slope": float(slope), "slope_per_min": float(slope * 60.0), "r2": float(r2),
            "duration": duration, "exit_s": exit_s, "current": cur, "i": int(i), "j": int(j)}


def change_points(t, x, cpd_z=3.0, min_sep_s=60.0):
    n = len(x)
    if n < 3:
        return np.array([0, n - 1], dtype=int)
    d = np.abs(np.diff(x))
    sd = float(np.std(d))
    if sd <= 1e-12:
        raw = [0, n - 1]
    else:
        z = (d - float(np.mean(d))) / sd
        hits = (np.where(z > cpd_z)[0] + 1).tolist()
        raw = [0] + hits + [n - 1]
    # unique sorted
    raw = sorted(set(int(i) for i in raw if 0 <= i < n))
    kept = [0]
    for i in raw[1:-1]:
        if t[i] - t[kept[-1]] >= min_sep_s and t[-1] - t[i] >= min_sep_s:
            kept.append(i)
    if n - 1 != kept[-1]:
        kept.append(n - 1)
    return np.array(kept, dtype=int)


def fit_precog(prepped_train, cfg, fit_ids):
    """Learn historical trends and max normal slope/duration from training series."""
    max_slope = 0.0
    max_duration = float(cfg["min_trend_s"])
    saved = []
    n_with_trends = 0
    for sid in fit_ids:
        t, x, p, cp = prepped_train[sid]
        n = len(x)
        found_here = 0
        for ai in range(len(cp) - 1):
            i = int(cp[ai])
            best = None
            for bj in range(ai + 1, len(cp)):
                j = int(cp[bj])
                m = reg_metrics(t, x, p, i, j, cfg["limit"])
                if m is None:
                    continue
                if m["slope"] <= 1e-12 or m["duration"] < cfg["min_trend_s"] or m["r2"] < cfg["r2_min"]:
                    continue
                if best is None:
                    best = m
                elif m["r2"] >= best["r2"] and m["duration"] >= best["duration"] and m["slope"] >= best["slope"]:
                    best = m
            if best is not None:
                # trends that finished before the end of the training series and reached limit within C
                if best["j"] < n - 1 and best["exit_s"] <= cfg["critical_s"]:
                    saved.append({
                        "sample_id": sid, "slope_per_min": best["slope_per_min"],
                        "duration_s": best["duration"], "r2": best["r2"], "exit_s": best["exit_s"],
                    })
                    found_here += 1
                    max_slope = max(max_slope, best["slope"])
                    max_duration = max(max_duration, best["duration"])
        if found_here:
            n_with_trends += 1
    model = {
        "config": cfg, "fit_ids_n": int(len(fit_ids)), "n_with_saved_trends": int(n_with_trends),
        "n_saved_trends": int(len(saved)),
        "max_training_slope": float(max_slope), "max_training_slope_per_min": float(max_slope * 60.0),
        "max_training_duration_s": float(max_duration),
        "saved_trends": saved,
        "saved_slopes": [x["slope_per_min"] for x in saved],
        "saved_durations": [x["duration_s"] for x in saved],
    }
    return model


def candidate_score(cfg, t, x, p, cp):
    """Max trend severity over candidate suffixes passing R2/duration/exit filters."""
    if x[-1] < cfg["min_value"]:
        return 0.0, 0
    best = 0.0
    ncand = 0
    n = len(x)
    for idx in range(len(cp) - 2, -1, -1):
        i = int(cp[idx]); j = n - 1
        m = reg_metrics(t, x, p, i, j, cfg["limit"])
        if m is None:
            continue
        if m["slope"] <= 1e-12 or m["r2"] < cfg["r2_min"] or m["duration"] < cfg["min_trend_s"]:
            continue
        if m["exit_s"] > cfg["critical_s"]:
            continue
        ncand += 1
        sev = float(m["slope_per_min"] * (m["duration"] / 60.0) * m["r2"])
        best = max(best, sev)
    return best, ncand


def find_train_thresholds(scores, y):
    """Learn thresholds on old153 labels only: max-F1 and empirical FPR<=5%."""
    scores = np.asarray(scores, dtype=float); y = np.asarray(y, dtype=int)
    cands = np.unique(scores[scores > 0])
    if len(cands) == 0:
        return float("inf"), float("inf"), {"f1": 0.0, "tpr": 0.0, "fpr": 0.0}
    best = (-1.0, 1.0, float("inf"), 0.0, 0.0)
    for th in cands:
        pred = scores >= th
        tp = int(np.sum(pred & (y == 1))); fp = int(np.sum(pred & (y == 0)))
        fn = int(np.sum((~pred) & (y == 1))); tn = int(np.sum((~pred) & (y == 0)))
        tpr = tp / (tp + fn) if (tp + fn) else 0.0
        fpr = fp / (fp + tn) if (fp + tn) else 0.0
        f1 = 2 * tp / (2 * tp + fp + fn) if (2 * tp + fp + fn) else 0.0
        if f1 > best[0] or (f1 == best[0] and fpr < best[1]):
            best = (f1, fpr, float(th), tpr, f1)
    thr_f1 = best[2]
    thr_fpr5 = float("inf")
    for th in cands:
        fpr = float(np.mean(scores[y == 0] >= th))
        if fpr <= 0.05:
            thr_fpr5 = float(th)
            break
    return thr_f1, thr_fpr5, {"f1": float(best[0]), "fpr": float(best[1]), "tpr": float(best[3]), "threshold": float(thr_f1)}


def predict_precog(model, t, x, p, cp):
    cfg = model["config"]
    n = len(x)
    if x[-1] < cfg["min_value"]:
        return 0, 0.0, {"n_candidates": 0, "reason": "below_min_value"}
    detected = False
    best_score = 0.0
    candidates = []
    max_slope = model["max_training_slope"]
    max_duration = model["max_training_duration_s"]
    saved_slope = np.asarray(model["saved_slopes"], dtype=float)
    saved_dur = np.asarray(model["saved_durations"], dtype=float)
    for idx in range(len(cp) - 2, -1, -1):
        i = int(cp[idx])
        j = n - 1
        m = reg_metrics(t, x, p, i, j, cfg["limit"])
        if m is None:
            continue
        if m["slope"] <= 1e-12 or m["r2"] < cfg["r2_min"] or m["duration"] < cfg["min_trend_s"]:
            continue
        if m["exit_s"] > cfg["critical_s"]:
            continue
        sev = float(m["slope_per_min"] * (m["duration"] / 60.0) * m["r2"])
        best_score = max(best_score, sev)
        candidates.append(m)
        cond_global = (m["slope"] >= max_slope and m["duration"] >= max_duration)
        cond_hist = bool(len(saved_slope) and np.any((m["slope"] >= saved_slope) & (m["duration"] >= saved_dur)))
        if cond_global or cond_hist:
            detected = True
    info = {"n_candidates": len(candidates), "score": best_score,
            "max_candidate_slope_per_min": max([c["slope_per_min"] for c in candidates], default=0.0),
            "max_candidate_duration_s": max([c["duration"] for c in candidates], default=0.0),
            "max_candidate_r2": max([c["r2"] for c in candidates], default=0.0)}
    return int(detected), float(best_score), info


def _fast_ap(yy, pp):
    order = np.argsort(-pp, kind="mergesort")
    ys, ps = yy[order], pp[order]
    n = len(ys)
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


def fast_metrics(yy, pred, score):
    pos = yy == 1
    neg = ~pos
    tp = int(np.sum((pred == 1) & pos)); fp = int(np.sum((pred == 1) & neg))
    fn = int(np.sum((pred == 0) & pos)); tn = int(np.sum((pred == 0) & neg))
    tpr = tp / (tp + fn) if (tp + fn) else float("nan")
    fpr = fp / (fp + tn) if (fp + tn) else float("nan")
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if (prec + tpr) > 0 else 0.0
    npos, nneg = int(pos.sum()), int(neg.sum())
    order = np.argsort(score, kind="mergesort"); s = score[order]
    ranks = np.empty(len(score), dtype=float)
    i = 0
    while i < len(s):
        j = i
        while j + 1 < len(s) and s[j + 1] == s[i]:
            j += 1
        ranks[order[i:j + 1]] = 0.5 * (i + j) + 1.0
        i = j + 1
    auc = (ranks[pos].sum() - npos * (npos + 1) / 2.0) / (npos * nneg) if npos and nneg else float("nan")
    ap = _fast_ap(yy, score)
    return {"F1": float(f1), "TPR": float(tpr), "FPR": float(fpr), "Precision": float(prec),
            "Recall": float(tpr), "ROC_AUC": float(auc), "PR_AUC": float(ap)}


def bootstrap_ci(y, pred, score, n_boot=N_BOOT, seed=BOOT_SEED):
    wanted = ["F1", "TPR", "FPR", "Precision", "ROC_AUC", "PR_AUC"]
    if len(set(y.tolist())) < 2:
        return {k: (float("nan"), float("nan")) for k in wanted}
    rng = np.random.default_rng(seed)
    pos = np.where(y == 1)[0]; neg = np.where(y == 0)[0]
    vals = {k: [] for k in wanted}
    for _ in range(n_boot):
        idx = np.concatenate([rng.choice(pos, len(pos), True), rng.choice(neg, len(neg), True)])
        m = fast_metrics(y[idx], pred[idx], score[idx])
        for k in wanted:
            if np.isfinite(m[k]):
                vals[k].append(m[k])
    return {k: (float(np.quantile(vals[k], 0.025)), float(np.quantile(vals[k], 0.975))) if vals[k] else (float("nan"), float("nan")) for k in wanted}


def main():
    t_start = time.perf_counter()
    # load series
    series = {}
    for corpus, fname in [("old", "series_old228.csv.gz"), ("absth", "series_absth90.csv.gz"), ("reverse", "series_reverse90.csv.gz")]:
        df = pd.read_csv(PRECOG_DATA / fname)
        for sid, g in df.groupby("sample_id", sort=False):
            for view in VIEWS:
                series[(corpus, str(sid), view)] = (g["t"].to_numpy(float), g[view].to_numpy(float))
    # labels and IDs
    old_svc = pd.read_csv(DATA / "new_collection_20261220/dataset_228_service_fields.csv").set_index("sample_id")
    ab_svc = pd.read_csv(DATA / "absth_controlling_stake_20261221/dataset_service_fields.csv").set_index("sample_id")
    rev_svc = pd.read_csv(DATA / "absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv").set_index("sample_id")
    ids_train = json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8"))
    ids_old_test = json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8"))
    ids_ab30 = json.loads((SPLIT / "absth_test_ids.json").read_text(encoding="utf-8"))
    ids_ab = ab_svc.index.astype(str).tolist()
    ids_rev = rev_svc.index.astype(str).tolist()
    y_train = old_svc.loc[ids_train, "label"].to_numpy(int)
    benign_ids = [s for s in ids_train if int(old_svc.at[s, "label"]) == 0]
    fit_id_map = {"benign153": benign_ids, "all153": ids_train}
    test_sets = {
        "old75": (ids_old_test, old_svc),
        "reverse90": (ids_rev, rev_svc),
        "absth90": (ids_ab, ab_svc),
        "absth30": (ids_ab30, ab_svc),
    }

    # preprocessed cache and CPD per (view, config, corpus, sid)
    print("preprocessing/caching series ...", flush=True)
    prepped = {}
    for view in VIEWS:
        for cfg_name, cfg in CONFIGS.items():
            for corpus in ["old", "absth", "reverse"]:
                svc = {"old": old_svc, "absth": ab_svc, "reverse": rev_svc}[corpus]
                ids = svc.index.astype(str).tolist()
                for sid in ids:
                    t, x = series[(corpus, sid, view)]
                    tg, xg = preprocess(t, x, cfg)
                    p = make_prefix(tg, xg)
                    cp = change_points(tg, xg, cfg["cpd_z"], cfg["min_sep_s"])
                    prepped[(view, cfg_name, corpus, sid)] = (tg, xg, p, cp)
    print(f"preprocessed {len(prepped)} series in {time.perf_counter()-t_start:.1f}s", flush=True)

    metric_rows, domain_rows, pred_rows = [], [], []
    model_meta = {}
    n_done = 0
    total = len(VIEWS) * len(CONFIGS) * len(FIT_SETS)
    for view in VIEWS:
        for cfg_name, cfg in CONFIGS.items():
            for fit_set in FIT_SETS:
                t0 = time.perf_counter()
                fit_ids = fit_id_map[fit_set]
                prepped_train = {sid: prepped[(view, cfg_name, "old", sid)] for sid in fit_ids}
                model = fit_precog(prepped_train, cfg, fit_ids)
                mid = f"Precog__{view}__{cfg_name}__{fit_set}"
                model["model_id"] = mid
                model["view"] = view
                model["fit_set"] = fit_set
                model["config_name"] = cfg_name
                mp = MODELS / f"{mid}.json"
                mp.write_text(json.dumps(model, ensure_ascii=False, indent=2), encoding="utf-8")
                base = {"model_id": mid, "view": view, "config_name": cfg_name, "fit_set": fit_set,
                        "mode": "paper_population",
                        "n_saved_trends": model["n_saved_trends"],
                        "max_training_slope_per_min": model["max_training_slope_per_min"],
                        "max_training_duration_s": model["max_training_duration_s"],
                        "threshold_score": float("nan"),
                        "model_path": str(mp.relative_to(ROOT)).replace("\\", "/")}
                # predict each test set once at full corpus granularity
                preds_by_corpus = {}
                for corpus, key, ids in [("old", "old75", ids_old_test), ("reverse", "reverse90", ids_rev), ("absth", "absth90", ids_ab)]:
                    out = {}
                    for sid in ids:
                        tg, xg, p, cp = prepped[(view, cfg_name, corpus, sid)]
                        det, score, info = predict_precog(model, tg, xg, p, cp)
                        out[sid] = (det, score, info)
                    preds_by_corpus[key] = out
                for ts, (ids, svc) in test_sets.items():
                    if ts in ("old75",):
                        src = preds_by_corpus["old75"]
                    elif ts == "reverse90":
                        src = preds_by_corpus["reverse90"]
                    else:
                        src = preds_by_corpus["absth90"]
                    y = svc.loc[ids, "label"].to_numpy(int)
                    pred = np.asarray([src[s][0] for s in ids], dtype=int)
                    score = np.asarray([src[s][1] for s in ids], dtype=float)
                    m = binary_metrics(y, pred.astype(float), 0.5)
                    auc = float(roc_auc_score(y, score)) if len(set(y.tolist())) == 2 else float("nan")
                    ap = float(average_precision_score(y, score)) if len(set(y.tolist())) == 2 else float("nan")
                    ci = bootstrap_ci(y, pred, score)
                    row = {**base, "test_set": ts, "n": int(len(y)), "n_pos": int(y.sum()),
                           "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
                           "TPR": float(m["TPR"]), "Recall": float(m["Recall"]), "FPR": float(m["FPR"]),
                           "Precision": float(m["Precision"]), "F1": float(m["F1"]),
                           "BalancedAccuracy": float(m["BalancedAccuracy"]),
                           "ROC_AUC_score": auc, "PR_AUC_score": ap}
                    for k in ["F1", "TPR", "FPR", "Precision", "ROC_AUC", "PR_AUC"]:
                        lo, hi = ci[k]
                        out_k = "ROC_AUC_score" if k == "ROC_AUC" else ("PR_AUC_score" if k == "PR_AUC" else k)
                        row[f"{out_k}_ci_low"] = lo
                        row[f"{out_k}_ci_high"] = hi
                    metric_rows.append(row)
                    # per domain for reverse90 and absth90
                    if ts in ("reverse90", "absth90"):
                        doms = svc.loc[ids, "expected_memory_domain"].astype(str).to_numpy()
                        for d in DOMAINS:
                            mask = doms == d
                            if not mask.any():
                                continue
                            dm = binary_metrics(y[mask], pred[mask].astype(float), 0.5)
                            dd = {**base, "test_set": ts, "domain": d, "n": int(mask.sum()), "n_pos": int(y[mask].sum()),
                                  "TP": int(dm["TP"]), "FP": int(dm["FP"]), "TN": int(dm["TN"]), "FN": int(dm["FN"]),
                                  "TPR": float(dm["TPR"]), "FPR": float(dm["FPR"]), "Precision": float(dm["Precision"]),
                                  "F1": float(dm["F1"]),
                                  "ROC_AUC_score": float(roc_auc_score(y[mask], score[mask])) if len(set(y[mask].tolist())) == 2 else float("nan"),
                                  "PR_AUC_score": float(average_precision_score(y[mask], score[mask])) if len(set(y[mask].tolist())) == 2 else float("nan")}
                            domain_rows.append(dd)
                    for sid, yv, pv, sv in zip(ids, y, pred, score):
                        pred_rows.append({"model_id": mid, "view": view, "config_name": cfg_name,
                                          "fit_set": fit_set, "test_set": ts, "sample_id": sid,
                                          "label": int(yv), "pred": int(pv), "score": float(sv),
                                          "correct": int(pv == int(yv))})
                n_done += 1
                print(f"[{n_done:02d}/{total}] {mid} saved_trends={model['n_saved_trends']} "
                      f"thr_slope/min={model['max_training_slope_per_min']:.4f} "
                      f"thr_dur={model['max_training_duration_s']:.0f}s elapsed={time.perf_counter()-t0:.1f}s", flush=True)
                pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
                pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
                pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    # ---- calibrated score-threshold variants (thresholds learned ONLY on old153 labels) ----
    for view in VIEWS:
        for cfg_name, cfg in CONFIGS.items():
            scores_tr = np.array([candidate_score(cfg, *prepped[(view, cfg_name, "old", sid)])[0] for sid in ids_train], dtype=float)
            thr_f1, thr_fpr5, train_diag = find_train_thresholds(scores_tr, y_train)
            train_scores_auc = float(roc_auc_score(y_train, scores_tr)) if len(set(y_train.tolist())) == 2 else float("nan")
            for tag, thr in [("F1", thr_f1), ("FPR5", thr_fpr5)]:
                mid = f"PrecogTrained{tag}__{view}__{cfg_name}"
                mp = MODELS / f"{mid}.json"
                meta = {"model_id": mid, "view": view, "config_name": cfg_name,
                        "fit_set": "old153_calibrated", "mode": "calibrated_old153",
                        "threshold_score": float(thr), "train_diag": train_diag,
                        "train_scores_auc": train_scores_auc, "config": cfg,
                        "threshold_old153": float(thr)}
                mp.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
                base = {"model_id": mid, "view": view, "config_name": cfg_name,
                        "fit_set": "old153_calibrated", "mode": "calibrated_old153",
                        "n_saved_trends": 0, "max_training_slope_per_min": float("nan"),
                        "max_training_duration_s": float("nan"), "threshold_score": float(thr),
                        "model_path": str(mp.relative_to(ROOT)).replace("\\", "/")}
                # evaluate tests using prepped cache and score threshold
                for corpus, key, ids in [("old", "old75", ids_old_test), ("reverse", "reverse90", ids_rev),
                                         ("absth", "absth90", ids_ab), ("absth", "absth30", ids_ab30)]:
                    svc = {"old": old_svc, "reverse": rev_svc, "absth": ab_svc}[corpus]
                    y = svc.loc[ids, "label"].to_numpy(int)
                    sc = np.array([candidate_score(cfg, *prepped[(view, cfg_name, corpus, sid)])[0] for sid in ids], dtype=float)
                    pred = (sc >= thr).astype(int) if np.isfinite(thr) else np.zeros(len(ids), dtype=int)
                    # never call all-zero threshold positive: scores>0 required
                    pred = pred * (sc > 0)
                    m = binary_metrics(y, pred.astype(float), 0.5)
                    auc = float(roc_auc_score(y, sc)) if len(set(y.tolist())) == 2 else float("nan")
                    ap = float(average_precision_score(y, sc)) if len(set(y.tolist())) == 2 else float("nan")
                    ci = bootstrap_ci(y, pred, sc)
                    row = {**base, "test_set": key, "n": int(len(y)), "n_pos": int(y.sum()),
                           "TP": int(m["TP"]), "FP": int(m["FP"]), "TN": int(m["TN"]), "FN": int(m["FN"]),
                           "TPR": float(m["TPR"]), "Recall": float(m["Recall"]), "FPR": float(m["FPR"]),
                           "Precision": float(m["Precision"]), "F1": float(m["F1"]),
                           "BalancedAccuracy": float(m["BalancedAccuracy"]),
                           "ROC_AUC_score": auc, "PR_AUC_score": ap}
                    for k in ["F1", "TPR", "FPR", "Precision", "ROC_AUC", "PR_AUC"]:
                        lo, hi = ci[k]
                        out_k = "ROC_AUC_score" if k == "ROC_AUC" else ("PR_AUC_score" if k == "PR_AUC" else k)
                        row[f"{out_k}_ci_low"] = lo; row[f"{out_k}_ci_high"] = hi
                    metric_rows.append(row)
                    if key in ("reverse90", "absth90"):
                        doms = svc.loc[ids, "expected_memory_domain"].astype(str).to_numpy()
                        for d in DOMAINS:
                            mask = doms == d
                            if not mask.any():
                                continue
                            dm = binary_metrics(y[mask], pred[mask].astype(float), 0.5)
                            domain_rows.append({**base, "test_set": key, "domain": d, "n": int(mask.sum()),
                                                "n_pos": int(y[mask].sum()),
                                                "TP": int(dm["TP"]), "FP": int(dm["FP"]), "TN": int(dm["TN"]), "FN": int(dm["FN"]),
                                                "TPR": float(dm["TPR"]), "FPR": float(dm["FPR"]), "Precision": float(dm["Precision"]),
                                                "F1": float(dm["F1"]),
                                                "ROC_AUC_score": float(roc_auc_score(y[mask], sc[mask])) if len(set(y[mask].tolist())) == 2 else float("nan"),
                                                "PR_AUC_score": float(average_precision_score(y[mask], sc[mask])) if len(set(y[mask].tolist())) == 2 else float("nan")})
                    for sid, yv, pv, sv in zip(ids, y, pred, sc):
                        pred_rows.append({"model_id": mid, "view": view, "config_name": cfg_name,
                                          "fit_set": "old153_calibrated", "test_set": key, "sample_id": sid,
                                          "label": int(yv), "pred": int(pv), "score": float(sv),
                                          "correct": int(pv == int(yv))})
                print(f"calibrated {mid} thr={thr:.4f} train_f1={train_diag['f1']:.3f} train_fpr={train_diag['fpr']:.3f}", flush=True)
    pd.DataFrame(metric_rows).to_csv(TABLES / "metrics_all_models.csv", index=False)
    pd.DataFrame(domain_rows).to_csv(TABLES / "metrics_by_domain.csv", index=False)
    pd.DataFrame(pred_rows).to_csv(TABLES / "predictions_per_scenario.csv", index=False)

    mdf = pd.DataFrame(metric_rows)
    summary = {
        "experiment": "precog_20261222",
        "method": "population-trained Precog (paper: CPD + linear regression + historical trend thresholds)",
        "views": VIEWS, "configs": CONFIGS, "fit_sets": FIT_SETS,
        "train_sizes": {"benign153": len(benign_ids), "all153": len(ids_train)},
        "tests": {"old75": len(ids_old_test), "absth90": len(ids_ab), "absth30": len(ids_ab30), "reverse90": len(ids_rev)},
        "threshold": "native Precog rule (anomalous window -> leak); score = max(slope_per_min*(duration/60)*r2) on candidates",
        "n_boot": N_BOOT, "seed": SEED,
        "n_models": int(mdf["model_id"].nunique()),
        "best_by_test_set": {},
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
    }
    for ts in ["old75", "reverse90", "absth90", "absth30"]:
        s = mdf[mdf["test_set"] == ts]
        summary["best_by_test_set"][ts] = {
            "best_F1": s.sort_values("F1", ascending=False).iloc[0][["model_id", "F1", "TPR", "FPR", "ROC_AUC_score"]].to_dict(),
            "best_ROC": s.sort_values("ROC_AUC_score", ascending=False).iloc[0][["model_id", "ROC_AUC_score", "F1"]].to_dict(),
        }
    (TABLES / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str), flush=True)
    print("ALL DONE", round(time.perf_counter() - t_start, 1), "s", flush=True)


if __name__ == "__main__":
    main()
