# -*- coding: utf-8 -*-
"""Build residual-trend (RT) features for the 2026-12-23 experiment.

Idea (Wang et al. 2021 + PrecogMF): remove the part of memory utilization that is
predictable from workload/load, then describe the remaining trend.  The load model
is fit ONLY on old153 timestamps (no test labels, no frozen test45).

Targets (in % of Xmx/old-gen capacity):
  heap_pct    = heapUsedMiB / heapMaxMiB * 100
  oldgen_pct  = oldGenUsedMiB / (oldGenMaxMiB or heapMaxMiB) * 100
  meta_pct    = metaspace.usedMiB / heapMaxMiB * 100

Load predictors at each timestamp:
  log1p(rps), log1p(conc), log1p(queue), log1p(allocRate mibps),
  log1p(cumulative allocated MiB), log1p(cumulative requests)
degree-2 polynomial, standardized, Ridge(alpha=1.0), fit on old153 timestamps.

For each view, trend features on the residual:
  spearman/pearson corr with time, late slope/R2, early-vs-late median delta,
  positive-diff fraction, trend efficiency, max drawdown (pp and ratio),
  breakout above early max, fraction above early max, corr with step/sawtooth.
"""
from __future__ import annotations

import json
import math
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr
from sklearn.linear_model import Ridge
from sklearn.preprocessing import PolynomialFeatures, StandardScaler

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "resid_trend_20261223"
OUT.mkdir(parents=True, exist_ok=True)
SPLIT = ROOT / "data" / "retrain_old153_absth30_20261222"

VIEWS = ["heap", "oldgen", "meta"]
TARGET_COLS = {"heap": "heap_pct", "oldgen": "oldgen_pct", "meta": "meta_pct"}
LOAD_COLS = ["rps", "conc", "queue", "alloc_mibps", "cum_alloc_mib", "cum_requests"]


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else np.nan
    except (TypeError, ValueError):
        return np.nan


def discover(prefix, exclude=("pilot", "smoke", "backup", "failed", "rerun")):
    by_id = {}
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir() or not d.name.startswith(prefix):
            continue
        if any(k in d.name for k in exclude):
            continue
        for p in sorted(d.iterdir()):
            if not p.is_dir() or not (p / "bundle.json").exists():
                continue
            sid = None
            info_p = p / "info.json"
            if info_p.exists():
                try:
                    info = json.loads(info_p.read_text(encoding="utf-8"))
                    sid = (info.get("scenario") or {}).get("scenario_id")
                except Exception:
                    pass
            if not sid:
                try:
                    b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
                    sid = b.get("scenarioId") or p.name
                except Exception:
                    sid = p.name
            by_id.setdefault(str(sid), p)
    return by_id


def _series_map(rows, fields):
    """Return dict fname -> (t_array, value_array), dropping nonfinite t/v."""
    out = {}
    for f in fields:
        ts, vs = [], []
        for r in rows or []:
            if not isinstance(r, dict):
                continue
            t = _f(r.get("t"))
            v = _f(r.get(f))
            if np.isfinite(t) and np.isfinite(v):
                ts.append(t)
                vs.append(v)
        if ts:
            order = np.argsort(ts, kind="mergesort")
            ts = np.asarray(ts, float)[order]
            vs = np.asarray(vs, float)[order]
            # drop duplicate timestamps, keeping last
            keep = np.r_[np.diff(ts) > 0, True]
            out[f] = (ts[keep], vs[keep])
    return out


def _interp(t_src, v_src, t_query):
    if len(t_src) == 0:
        return np.full(len(t_query), np.nan)
    # np.interp clamps at boundaries; keep NaN outside observed range
    y = np.interp(t_query, t_src, v_src)
    y[(t_query < t_src[0]) | (t_query > t_src[-1])] = np.nan
    return y


def extract_scenario(bundle):
    """Extract aligned timestamps, three memory targets and six load predictors."""
    rec = bundle.get("recording") or {}
    start = _f(rec.get("startSec"))
    dur = _f(rec.get("durationSec"))
    if not np.isfinite(dur) or dur <= 0:
        dur = 1800.0
    heap_rows = bundle.get("heap") or []
    h = _series_map(heap_rows, ["t", "heapUsedMiB", "heapMaxMiB", "oldGenUsedMiB", "oldGenMaxMiB"])
    if "t" not in h or "heapUsedMiB" not in h:
        return pd.DataFrame()
    t = h["t"][0]
    used = h["heapUsedMiB"][1]
    hmax_v = h.get("heapMaxMiB", (None, np.full(len(t), np.nan)))[1]
    hmax = float(np.nanmedian(hmax_v)) if np.isfinite(hmax_v).any() else np.nan
    if not np.isfinite(hmax) or hmax <= 0:
        hmax = 512.0
    old = h.get("oldGenUsedMiB", (None, np.full(len(t), np.nan)))[1]
    omax_v = h.get("oldGenMaxMiB", (None, np.full(len(t), np.nan)))[1]
    omax = float(np.nanmedian(omax_v)) if np.isfinite(omax_v).any() else np.nan
    if not np.isfinite(omax) or omax <= 0:
        omax = hmax

    ms = _series_map(bundle.get("metaspace") or [], ["t", "usedMiB"])
    if "t" in ms:
        meta_used = _interp(ms["t"][0], ms["usedMiB"][1], t)
    else:
        meta_used = np.full(len(t), np.nan)

    ld = _series_map(bundle.get("load") or [], ["t", "rps", "conc", "queue"])
    al = _series_map(bundle.get("allocRate") or [], ["t", "mibps"])
    rps = _interp(*ld["rps"], t) if "rps" in ld else np.full(len(t), np.nan)
    conc = _interp(*ld["conc"], t) if "conc" in ld else np.full(len(t), np.nan)
    queue = _interp(*ld["queue"], t) if "queue" in ld else np.full(len(t), np.nan)
    alloc = _interp(*al["mibps"], t) if "mibps" in al else np.full(len(t), np.nan)

    tr = t - start if np.isfinite(start) else t - t[0]
    # integrate instantaneous rates over relative time (trapezoid / cumulative)
    dt = np.r_[0.0, np.diff(tr)]
    dt = np.clip(np.where(np.isfinite(dt) & (dt >= 0), dt, 0.0), 0.0, 30.0)
    alloc_clean = np.where(np.isfinite(alloc), np.clip(alloc, 0.0, None), 0.0)
    rps_clean = np.where(np.isfinite(rps), np.clip(rps, 0.0, None), 0.0)
    cum_alloc = np.cumsum(alloc_clean * dt)
    cum_req = np.cumsum(rps_clean * dt)

    df = pd.DataFrame({
        "t_rel": tr,
        "heap_pct": used / hmax * 100.0 if np.isfinite(hmax) else np.nan,
        "oldgen_pct": old / omax * 100.0 if np.isfinite(omax) else np.nan,
        "meta_pct": meta_used / hmax * 100.0 if np.isfinite(hmax) else np.nan,
        "rps": rps,
        "conc": conc,
        "queue": queue,
        "alloc_mibps": alloc,
        "cum_alloc_mib": cum_alloc,
        "cum_requests": cum_req,
    })
    df = df[np.isfinite(df["t_rel"]) & (df["t_rel"] >= -2.0) & (df["t_rel"] <= dur + 2.0)].copy()
    df = df.sort_values("t_rel").drop_duplicates("t_rel", keep="last").reset_index(drop=True)
    return df


def design_matrix(df: pd.DataFrame) -> np.ndarray:
    X = np.column_stack([
        np.log1p(np.clip(df["rps"].to_numpy(float), 0, None)),
        np.log1p(np.clip(df["conc"].to_numpy(float), 0, None)),
        np.log1p(np.clip(df["queue"].to_numpy(float), 0, None)),
        np.log1p(np.clip(df["alloc_mibps"].to_numpy(float), 0, None)),
        np.log1p(np.clip(df["cum_alloc_mib"].to_numpy(float), 0, None)),
        np.log1p(np.clip(df["cum_requests"].to_numpy(float), 0, None)),
    ])
    X[~np.isfinite(X)] = np.nan
    return X


def _corr(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 8:
        return np.nan
    aa, bb = a[m], b[m]
    if np.std(aa) < 1e-12 or np.std(bb) < 1e-12:
        return np.nan
    return float(np.corrcoef(aa, bb)[0, 1])


def _spearman(a, b):
    m = np.isfinite(a) & np.isfinite(b)
    if m.sum() < 8:
        return np.nan
    aa, bb = a[m], b[m]
    if np.std(aa) < 1e-12 or np.std(bb) < 1e-12:
        return np.nan
    try:
        r = float(spearmanr(aa, bb).statistic)
        return r if np.isfinite(r) else np.nan
    except Exception:
        return np.nan


def _slope_r2(t, y):
    m = np.isfinite(t) & np.isfinite(y)
    if m.sum() < 8:
        return np.nan, np.nan
    tt, yy = t[m], y[m]
    if np.std(tt) < 1e-12:
        return np.nan, np.nan
    b, a = np.polyfit(tt, yy, 1)
    pred = a + b * tt
    ss_res = float(np.sum((yy - pred) ** 2))
    ss_tot = float(np.sum((yy - yy.mean()) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else np.nan
    return float(b), float(r2) if np.isfinite(r2) else np.nan


def trend_features(t_rel, y):
    t = np.asarray(t_rel, float)
    y = np.asarray(y, float)
    finite = np.isfinite(t) & np.isfinite(y)
    n = int(finite.sum())
    out = {f"n_{k}": np.nan for k in []}
    if n < 20:
        return {k: np.nan for k in FEATURE_SUFFIXES}
    t, y = t[finite], y[finite]
    order = np.argsort(t, kind="mergesort")
    t, y = t[order], y[order]
    dur = max(float(t[-1] - t[0]), 1e-9)
    tn = (t - t[0]) / dur
    eps = 1e-9

    feats = {}
    feats["spearman_time"] = _spearman(tn, y)
    feats["pearson_time"] = _corr(tn, y)

    # last 30% OLS slope in percentage points per minute
    late_mask = tn >= 0.70
    if late_mask.sum() >= 8:
        late_slope, late_r2 = _slope_r2(t[late_mask] / 60.0, y[late_mask])
    else:
        late_slope, late_r2 = _slope_r2(np.asarray([]), np.asarray([]))
    feats["late_slope_per_min"] = late_slope
    feats["late_r2"] = late_r2

    # early 20% vs late 20%
    early = y[tn <= 0.20]
    late20 = y[tn >= 0.80]
    early_med = float(np.median(early)) if len(early) else np.nan
    late_med = float(np.median(late20)) if len(late20) else np.nan
    feats["delta_late20_early20"] = late_med - early_med if np.isfinite(early_med) and np.isfinite(late_med) else np.nan
    early_stand = float(np.std(early)) if len(early) >= 8 else np.nan
    feats["delta_over_early_std"] = (feats["delta_late20_early20"] / (early_stand + 1e-6)
                                     if np.isfinite(feats["delta_late20_early20"]) and np.isfinite(early_stand) else np.nan)

    dy = np.diff(y)
    if len(dy) >= 8 and np.std(y) > 1e-12:
        feats["pos_diff_frac"] = float(np.mean(dy > 0))
        denom = float(np.sum(np.abs(dy))) + eps
        feats["trend_efficiency"] = float((y[-1] - y[0]) / denom)
    else:
        feats["pos_diff_frac"] = np.nan
        feats["trend_efficiency"] = np.nan

    # drawdown from running maximum
    run_max = np.maximum.accumulate(y)
    dd = run_max - y
    max_dd = float(np.max(dd)) if len(dd) else np.nan
    rng = float(np.max(y) - np.min(y))
    feats["max_drawdown_pp"] = max_dd
    feats["max_drawdown_ratio"] = max_dd / (rng + eps) if np.isfinite(rng) else np.nan

    # breakout above early max (PrecogMF analogue)
    early25 = y[tn <= 0.25]
    late25 = y[tn >= 0.75]
    if len(early25) and len(late25):
        early_max = float(np.max(early25))
        feats["breakout_late_vs_early_max"] = float(np.max(late25) - early_max)
        feats["frac_above_early_max"] = float(np.mean(late25 > early_max))
    else:
        feats["breakout_late_vs_early_max"] = np.nan
        feats["frac_above_early_max"] = np.nan

    # template correlations (Pearson): step at 50%, repeated sawtooth (3 cycles)
    step = (tn >= 0.5).astype(float)
    saw = (tn * 3.0) % 1.0
    feats["corr_step"] = _corr(step, y)
    feats["corr_sawtooth"] = _corr(saw, y)

    for k in FEATURE_SUFFIXES:
        if k not in feats:
            feats[k] = np.nan
    return feats


FEATURE_SUFFIXES = [
    "spearman_time", "pearson_time", "late_slope_per_min", "late_r2",
    "delta_late20_early20", "delta_over_early_std", "pos_diff_frac",
    "trend_efficiency", "max_drawdown_pp", "max_drawdown_ratio",
    "breakout_late_vs_early_max", "frac_above_early_max",
    "corr_step", "corr_sawtooth",
]


def fit_load_models(frames_old_train: dict[str, pd.DataFrame]):
    """Fit load -> memory target Ridge models on old153 timestamps only."""
    all_df = pd.concat([f for f in frames_old_train.values() if len(f)], ignore_index=True)
    Xraw = design_matrix(all_df)
    valid_cols = [j for j in range(Xraw.shape[1]) if np.isfinite(Xraw[:, j]).mean() >= 0.5]
    assert len(valid_cols) == Xraw.shape[1], valid_cols
    # median impute rare NaNs; record counts
    med = np.nanmedian(Xraw, axis=0)
    Ximp = np.where(np.isfinite(Xraw), Xraw, med[None, :])
    poly = PolynomialFeatures(degree=2, include_bias=False)
    Xp = poly.fit_transform(Ximp)
    scaler = StandardScaler().fit(Xp)
    Xs = scaler.transform(Xp)
    models = {}
    diag = {"fit_rows": int(len(all_df)), "n_scenarios": len(frames_old_train),
            "design_raw_dim": int(Xraw.shape[1]), "design_poly_dim": int(Xs.shape[1]),
            "nan_frac_raw": [float(np.mean(~np.isfinite(Xraw[:, j]))) for j in range(Xraw.shape[1])],
            "medians": med.tolist(), "targets": {}}
    for v in VIEWS:
        y = all_df[TARGET_COLS[v]].to_numpy(float)
        m = np.isfinite(y)
        yy = y[m]
        ridge = Ridge(alpha=1.0, fit_intercept=True).fit(Xs[m], yy)
        pred = ridge.predict(Xs[m])
        ss_res = float(np.sum((yy - pred) ** 2))
        ss_tot = float(np.sum((yy - yy.mean()) ** 2))
        r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else np.nan
        models[v] = ridge
        diag["targets"][v] = {"n_fit": int(m.sum()), "y_mean": float(np.mean(yy)),
                              "y_std": float(np.std(yy)), "ridge_r2_train_timestamps": r2}
    meta = {"poly": poly, "scaler": scaler, "models": models,
            "medians": med, "diag": diag}
    return meta


def residualize(df: pd.DataFrame, meta):
    Xraw = design_matrix(df)
    Ximp = np.where(np.isfinite(Xraw), Xraw, meta["medians"][None, :])
    Xp = meta["poly"].transform(Ximp)
    Xs = meta["scaler"].transform(Xp)
    out = {}
    for v in VIEWS:
        y = df[TARGET_COLS[v]].to_numpy(float)
        pred = meta["models"][v].predict(Xs)
        r = y - pred
        r[~np.isfinite(y)] = np.nan
        out[v] = r
    return out


def build():
    t0 = time.perf_counter()
    specs = {
        "old228": ("col_20261220_full_w", ROOT / "data/new_collection_20261220/dataset_228_service_fields.csv"),
        "absth90": ("col_absth_20261221_w", ROOT / "data/absth_controlling_stake_20261221/dataset_service_fields.csv"),
        "reverse90": ("col_absth_rev_20261222_w", ROOT / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv"),
    }
    service = {k: pd.read_csv(p).set_index("sample_id") for k, (_, p) in specs.items()}
    ids = {k: service[k].index.astype(str).tolist() for k in specs}
    old_train_ids = set(json.loads((SPLIT / "old_train_ids.json").read_text(encoding="utf-8")))
    old_test_ids = set(json.loads((SPLIT / "old_test_ids.json").read_text(encoding="utf-8")))

    frames = {}
    missing = {}
    series_audit = {}
    for corpus, (prefix, _) in specs.items():
        runs = discover(prefix)
        miss = [sid for sid in ids[corpus] if sid not in runs]
        missing[corpus] = miss
        frames[corpus] = {}
        for sid in ids[corpus]:
            if sid not in runs:
                continue
            try:
                b = json.loads((runs[sid] / "bundle.json").read_text(encoding="utf-8"))
                df = extract_scenario(b)
            except Exception as e:
                df = pd.DataFrame()
                print("ERR extract", corpus, sid, repr(e), flush=True)
            frames[corpus][sid] = df
        shapes = [len(f) for f in frames[corpus].values()]
        series_audit[corpus] = {
            "n_scenarios": len(ids[corpus]), "missing_bundles": miss,
            "rows_min": int(np.min(shapes)) if shapes else 0,
            "rows_median": float(np.median(shapes)) if shapes else 0,
            "rows_max": int(np.max(shapes)) if shapes else 0,
            "empty_scenarios": int(sum(1 for s in shapes if s == 0)),
            "non_nan_frac": {},
        }
        all_c = pd.concat([f for f in frames[corpus].values() if len(f)], ignore_index=True)
        for c in ["heap_pct", "oldgen_pct", "meta_pct", "rps", "conc", "queue", "alloc_mibps"]:
            series_audit[corpus]["non_nan_frac"][c] = float(all_c[c].notna().mean()) if len(all_c) else 0.0
        print(f"extracted {corpus}: n={len(ids[corpus])} missing={len(miss)} "
              f"rows_med={series_audit[corpus]['rows_median']:.0f}", flush=True)

    old_train_frames = {sid: frames["old228"][sid] for sid in ids["old228"]
                        if sid in old_train_ids and len(frames["old228"].get(sid, []))}
    assert len(old_train_frames) == len(old_train_ids), (len(old_train_frames), len(old_train_ids))
    meta = fit_load_models(old_train_frames)
    print("residualizer:", json.dumps(meta["diag"], ensure_ascii=False)[:1200], flush=True)

    # Build features per corpus
    rows = []
    audit = {"residualizer": meta["diag"], "corpora": series_audit, "features": {}}
    for corpus in specs:
        corpus_rows = []
        for sid in ids[corpus]:
            df = frames[corpus].get(sid)
            if df is None or len(df) == 0:
                rec = {"sample_id": sid, "corpus": corpus}
                if corpus == "old228":
                    rec["split"] = ("old_train153" if sid in old_train_ids else
                                    ("old_test75" if sid in old_test_ids else "other"))
                else:
                    rec["split"] = corpus
                for v in VIEWS:
                    for suf in FEATURE_SUFFIXES:
                        rec[f"rt_{v}_{suf}"] = np.nan
                corpus_rows.append(rec)
                continue
            resids = residualize(df, meta)
            rec = {"sample_id": sid, "corpus": corpus}
            if corpus == "old228":
                rec["split"] = ("old_train153" if sid in old_train_ids else
                                ("old_test75" if sid in old_test_ids else "other"))
            else:
                rec["split"] = corpus
            for v in VIEWS:
                fv = trend_features(df["t_rel"].to_numpy(float), resids[v])
                for suf in FEATURE_SUFFIXES:
                    rec[f"rt_{v}_{suf}"] = fv.get(suf, np.nan)
            corpus_rows.append(rec)
        cdf = pd.DataFrame(corpus_rows)
        rows.append(cdf)
        print(f"features {corpus}: {cdf.shape}", flush=True)
    feats = pd.concat(rows, ignore_index=True)
    feat_cols = [f"rt_{v}_{s}" for v in VIEWS for s in FEATURE_SUFFIXES]
    feats[feat_cols] = feats[feat_cols].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    # audit feature missingness and correlation with work descriptors
    audit["features"]["columns"] = feat_cols
    audit["features"]["n_features"] = len(feat_cols)
    audit["features"]["missing_frac_by_corpus"] = {
        c: {col: float(feats.loc[feats["corpus"] == c, col].isna().mean()) for col in feat_cols}
        for c in specs
    }

    feats.to_csv(OUT / "resid_trend_features_all_corpora.csv.gz", index=False, compression="gzip")
    (OUT / "residualizer_diagnostics.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
    # save residualizer state (numpy arrays/json)
    state = {
        "feature_names": LOAD_COLS, "targets": TARGET_COLS,
        "medians": meta["medians"].tolist(),
        "poly_powers": meta["poly"].powers_.tolist(),
        "scaler_mean": meta["scaler"].mean_.tolist(),
        "scaler_scale": meta["scaler"].scale_.tolist(),
        "coef": {v: meta["models"][v].coef_.tolist() for v in VIEWS},
        "intercept": {v: float(meta["models"][v].intercept_) for v in VIEWS},
        "diag": meta["diag"],
    }
    (OUT / "residualizer_state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, "n_features", len(feat_cols), "elapsed", round(time.perf_counter() - t0, 1), "s", flush=True)
    print(feats.head(3).to_string(), flush=True)


if __name__ == "__main__":
    build()
