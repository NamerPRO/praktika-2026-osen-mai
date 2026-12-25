# -*- coding: utf-8 -*-
"""Build load-invariant LIF1-LIF3 features from collected bundle.json files.

Implements the pre-registered definitions from Load_Invariant_Features.md:
  LIF1 = Theil-Sen slope of post-GC live set vs cumulative allocated MiB,
         on the late allocation phase (A >= A* = A1 + 0.5*(An-A1));
  LIF2 = late-phase yield / early-phase yield (Theil-Sen slopes), NaN if early is insufficient;
  LIF3 = fraction of positive post-GC live increments (> 0.05 MiB).

No zero-filling; NaN + availability flags preserved. No forced GC and no collector changes.
Reads only bundle.json files from the existing waves and writes per-corpus LIF CSVs.
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "load_invariant_features_20261222"
OUT.mkdir(parents=True, exist_ok=True)

LIF_MAIN = [
    "lif_live_yield_late_per_alloc",
    "lif_live_yield_persistence",
    "lif_monotone_postgc_frac",
]
LIF_FLAGS = [
    "lif_postgc_available",
    "lif_alloc_cum_available",
    "lif_late_phase_available",
    "lif_early_phase_available",
    "lif_early_yield_insufficient",
    "lif_denom_alloc_floor",
    "lif_alloc_gap",
    "lif_increment_below_noise",
]
LIF_DIAG = [
    "lif_postgc_n",
    "lif_total_alloc_mib",
    "lif_postgc_span_s",
    "lif_alloc_gap_max_s",
    "lif_early_slope",
    "lif_late_slope",
    "lif_late_live_start_mib",
    "lif_late_live_end_mib",
]
LIF_ALL = LIF_MAIN + LIF_FLAGS + LIF_DIAG
EPS_INCREMENT_MIB = 0.05
EPS_DENOM_MIB = 1e-6
EPS_EARLY_SLOPE = 1e-6


def _num(v):
    if v is None:
        return None
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _is_young_name(name: str) -> bool:
    n = str(name or "").lower()
    if "full" in n or "old" in n or "marksweep" in n:
        return False
    return any(k in n for k in ("new", "young", "scavenge", "parnew"))


def _cumulative_alloc(ar):
    """Return sorted times t (s), rates (MiB/s), cumulative A(t), and validity flag."""
    pts = []
    for i, x in enumerate(ar or []):
        if not isinstance(x, dict):
            continue
        t = _num(x.get("t"))
        r = _num(x.get("mibps"))
        if t is not None and r is not None and r >= 0:
            pts.append((t, r))
    if len(pts) < 2:
        return None
    pts.sort()
    # collapse duplicate timestamps by averaging (rare)
    times, rates = [], []
    for t, r in pts:
        if times and abs(t - times[-1]) < 1e-9:
            rates[-1] = 0.5 * (rates[-1] + r)
        else:
            times.append(t)
            rates.append(r)
    if len(times) < 2 or times[-1] - times[0] <= 1e-9:
        return None
    t = np.asarray(times, dtype=float)
    r = np.asarray(rates, dtype=float)
    dt = np.diff(t)
    seg = 0.5 * (r[:-1] + r[1:]) * dt
    cum = np.concatenate([[0.0], np.cumsum(seg)])
    return t, r, cum


def _cum_at(tq, t, r, cum, dur=None, min_t=None):
    """Cumulative allocated MiB at timestamp tq; linear interpolation, constant extrapolation at edges."""
    t0, t1 = float(t[0]), float(t[-1])
    if tq <= t0:
        return 0.0, 0.0, 0.0
    if tq >= t1:
        gap = float(tq - t1)
        return float(cum[-1] + r[-1] * gap), gap, 0.0
    idx = int(np.searchsorted(t, tq, side="right") - 1)
    idx = max(0, min(idx, len(t) - 2))
    dt = tq - t[idx]
    if t[idx + 1] == t[idx]:
        val = cum[idx]
    else:
        frac = dt / (t[idx + 1] - t[idx])
        r_at = r[idx] + frac * (r[idx + 1] - r[idx])
        val = cum[idx] + 0.5 * (r[idx] + r_at) * dt
    return float(val), 0.0, float(tq - t0)


def _theil(x, y):
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    if len(x) < 2 or not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
        return float("nan")
    if np.allclose(x, x[0]):
        return float("nan")
    try:
        slope = float(theilslopes(y, x, method="joint")[0])
        return slope if math.isfinite(slope) else float("nan")
    except Exception:
        return float("nan")


def compute_lif(bundle):
    out = {c: float("nan") for c in LIF_ALL}
    for c in LIF_FLAGS:
        out[c] = 0.0
    rec = bundle.get("recording") or {}
    start = _num(rec.get("startSec"))
    ar = bundle.get("allocRate") or []
    alloc = _cumulative_alloc(ar)
    if alloc is None:
        out["lif_alloc_cum_available"] = 0.0
        out["lif_denom_alloc_floor"] = 1.0
        return out
    t_ar, r_ar, cum_ar = alloc
    out["lif_alloc_cum_available"] = 1.0

    # Post-GC live set points: unique Young GC After-GC entries.
    after = {}
    for x in bundle.get("gc") or []:
        if not isinstance(x, dict):
            continue
        if str(x.get("when") or "").strip().lower() != "after gc":
            continue
        if not _is_young_name(x.get("name")):
            continue
        tv, hv = _num(x.get("t")), _num(x.get("heapUsedMiB"))
        if tv is None or hv is None:
            continue
        gid = x.get("gcId")
        key = gid if gid is not None else (tv, hv)
        if key not in after:
            after[key] = (tv, hv)
    pts = sorted(after.values())
    n = len(pts)
    out["lif_postgc_n"] = float(n)
    if n < 2:
        out["lif_postgc_available"] = 0.0
        return out
    out["lif_postgc_available"] = 1.0
    t_gc = np.asarray([p[0] for p in pts], dtype=float)
    L = np.asarray([p[1] for p in pts], dtype=float)
    out["lif_postgc_span_s"] = float(t_gc[-1] - t_gc[0])

    A = []
    max_gap = 0.0
    for tk in t_gc:
        a, gap, _ = _cum_at(tk, t_ar, r_ar, cum_ar)
        A.append(a)
        max_gap = max(max_gap, gap)
    A = np.asarray(A, dtype=float)
    out["lif_alloc_gap_max_s"] = float(max_gap)
    out["lif_alloc_gap"] = 1.0 if max_gap > 10.0 else 0.0
    total_alloc = float(A[-1] - A[0])
    out["lif_total_alloc_mib"] = total_alloc
    if not math.isfinite(total_alloc) or total_alloc <= EPS_DENOM_MIB:
        out["lif_denom_alloc_floor"] = 1.0
        return out

    # Normalize A relative to first GC cumulative allocation for numerical stability.
    A0 = A[0]
    a_rel = A - A0
    total = float(a_rel[-1])
    if total <= EPS_DENOM_MIB:
        out["lif_denom_alloc_floor"] = 1.0
        return out
    a_star = 0.5 * total
    early = a_rel < a_star
    late = a_rel >= a_star
    if int(late.sum()) >= 2:
        out["lif_late_phase_available"] = 1.0
    if int(early.sum()) >= 2:
        out["lif_early_phase_available"] = 1.0

    # LIF1 late yield per allocated MiB
    if int(late.sum()) >= 2:
        slope_late = _theil(a_rel[late] - a_star, L[late])
        out["lif_late_slope"] = slope_late
        out["lif_live_yield_late_per_alloc"] = slope_late
        out["lif_late_live_start_mib"] = float(L[late][0])
        out["lif_late_live_end_mib"] = float(L[late][-1])
    else:
        slope_late = float("nan")

    # LIF2 persistence = late slope / early slope
    if int(early.sum()) >= 2:
        slope_early = _theil(a_rel[early], L[early])
        out["lif_early_slope"] = slope_early
        if math.isfinite(slope_early) and slope_early > EPS_EARLY_SLOPE and math.isfinite(slope_late):
            out["lif_live_yield_persistence"] = float(slope_late / slope_early)
        else:
            out["lif_early_yield_insufficient"] = 1.0
    else:
        out["lif_early_yield_insufficient"] = 1.0

    # LIF3 fraction of positive post-GC live increments
    if n >= 2:
        dL = np.diff(L)
        if float(np.max(np.abs(dL))) < EPS_INCREMENT_MIB:
            out["lif_increment_below_noise"] = 1.0
        else:
            out["lif_monotone_postgc_frac"] = float(np.mean(dL > EPS_INCREMENT_MIB))
    return out


def _load_bundle(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _find_sample_id(bundle, run_dir):
    for fn in ["info.json"]:
        p = run_dir / fn
        if p.exists():
            try:
                info = json.loads(p.read_text(encoding="utf-8"))
                sc = info.get("scenario") or {}
                sid = sc.get("scenario_id") or sc.get("scenarioId")
                if sid:
                    return str(sid)
            except Exception:
                pass
    for k in ["scenarioId", "scenario_id"]:
        if bundle.get(k):
            return str(bundle.get(k))
    return run_dir.name


def collect_runs(prefix, exclude=("backup", "pilot", "smoke", "failed", "rerun1")):
    runs = []
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir() or not d.name.startswith(prefix):
            continue
        if any(x in d.name for x in exclude):
            continue
        for p in sorted(d.iterdir()):
            if p.is_dir() and (p / "bundle.json").exists():
                runs.append(p)
    return runs


def build_corpus(name, runs, expected_service=None, expected_n=None):
    rows = []
    for run_dir in runs:
        bundle = _load_bundle(run_dir / "bundle.json")
        if bundle is None:
            continue
        sid = _find_sample_id(bundle, run_dir)
        feats = compute_lif(bundle)
        rows.append({"sample_id": sid, **feats})
    df = pd.DataFrame(rows)
    if df.empty:
        raise RuntimeError(f"no bundles found for {name}")
    if df["sample_id"].duplicated().any():
        raise RuntimeError(f"duplicate sample_id in {name}: {df.loc[df.sample_id.duplicated(keep=False), 'sample_id'].head().tolist()}")
    if expected_service is not None:
        svc = pd.read_csv(expected_service)
        ids = svc["sample_id"].astype(str).tolist()
        miss = set(ids) - set(df["sample_id"].astype(str))
        extra = set(df["sample_id"].astype(str)) - set(ids)
        if miss or extra:
            raise RuntimeError(f"{name}: id mismatch missing={len(miss)} extra={len(extra)} sample_missing={sorted(miss)[:5]} sample_extra={sorted(extra)[:5]}")
        df = df.set_index("sample_id").loc[ids].reset_index()
    if expected_n is not None and len(df) != expected_n:
        raise RuntimeError(f"{name}: expected {expected_n}, got {len(df)}")
    out = OUT / f"lif_{name}.csv"
    df.to_csv(out, index=False)
    summary = {
        "corpus": name, "n": int(len(df)), "runs": int(len(runs)),
        "availability": {c: int((df[c] == 1).sum()) for c in LIF_FLAGS},
        "non_nan": {c: int(df[c].notna().sum()) for c in LIF_MAIN},
        "medians": {c: float(pd.to_numeric(df[c], errors="coerce").median()) for c in LIF_MAIN},
        "by_postgc_n": df["lif_postgc_n"].describe().to_dict(),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return df, summary


def main():
    summaries = {}
    old_runs = collect_runs("col_20261220_full_w")
    df_old, summaries["old228"] = build_corpus(
        "old228", old_runs,
        expected_service=ROOT / "data/new_collection_20261220/dataset_228_service_fields.csv", expected_n=228)
    ab_runs = collect_runs("col_absth_20261221_w")
    df_ab, summaries["absth90"] = build_corpus(
        "absth90", ab_runs,
        expected_service=ROOT / "data/absth_controlling_stake_20261221/dataset_service_fields.csv", expected_n=90)
    rev_runs = collect_runs("col_absth_rev_20261222_w")
    df_rev, summaries["reverse90"] = build_corpus(
        "reverse90", rev_runs,
        expected_service=ROOT / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv", expected_n=90)

    # Load-matched 150 if complete (all 12 waves / 150 valid bundles); otherwise skip.
    lm_runs = collect_runs("col_absth_loadmatched_20261222_w")
    print(f"loadmatched runs with bundle.json currently: {len(lm_runs)}", flush=True)
    if len(lm_runs) >= 150:
        # No validated service table yet; write index by sample_id; validation happens later.
        df_lm, summaries["loadmatched150"] = build_corpus("loadmatched150", lm_runs, expected_n=150)
    meta = {
        "feature_definitions": {
            "LIF1": "lif_live_yield_late_per_alloc: Theil-Sen slope L [MiB] vs A-A* [MiB] on late post-GC phase (A>=A1+0.5*(An-A1))",
            "LIF2": "lif_live_yield_persistence: late Theil-Sen yield / early Theil-Sen yield; NaN if early slope <= 1e-6",
            "LIF3": "lif_monotone_postgc_frac: fraction of post-GC live increments > 0.05 MiB",
            "nan_policy": "no zero-fill; NaN + availability flags",
        },
        "columns_main": LIF_MAIN, "columns_flags": LIF_FLAGS, "columns_diag": LIF_DIAG,
        "summaries": summaries,
    }
    (OUT / "lif_feature_columns.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
