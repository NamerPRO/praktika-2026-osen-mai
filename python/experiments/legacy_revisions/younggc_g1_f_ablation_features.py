"""Build feature table for Young-GC M1 + G1 + available F_i ablation experiment.

Sources:
  - 228 new-collection bundles: .../доказательство/runs/v10_batches/col_20261220_full_w01..w18
  - existing analytic table for G1 columns: ml-research/data/new_collection_20261220/dataset_228_all_features.csv
  - correct Young-GC M1 segmentation from young_gc_segments_fix_1.py (YOUNG_GC_SEGMENTS_FIX_1)

Feature blocks:
  G1      : 47 existing g1_* columns with B0_new_nan missing policy
            (score fields -> NaN when g1_score_available=0; missing anchors -> NaN)
  YG_M1   : 42 relative YoungGC M1 features:
            ygc_b_rel_1..8, ygc_d_1..8, ygc_m_1..8,
            ygc_hs_frac_1..8, ygc_he_frac_1..8,
            ygc_h_window_start_frac, ygc_h_window_end_frac
  F1      : f1_oldgen_occupancy_last/median/trend
  F3      : primary f3_positive_oldgen_delta_over_window_share_xmx + ablation alternatives
  F5      : f5_object_age_p95_log1p, f5_object_age_median_log1p (n>=20; NaN if fewer)
            + f5_object_age_p95_over_jvm_uptime (ablation)
  F6      : f6_alloc_rate_over_xmx_per_s
  F4      : f4_fullgc_retention_ratio (only 15 natural FullGC windows; diagnostics/exploratory)
  F2/F7   : not built (ObjectCountAfterGC completeness not validated; not in main matrices)

Does NOT read controlling_stake.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import theilslopes

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(EXP_DIR))
from young_gc_segments_fix_1 import segment_m1, young_gc_points  # noqa: E402

DETECTOR_ROOT = ROOT.parent.parent / "proof" / "runs" / "v10_batches"
BASE_DATA = ROOT / "data" / "new_collection_20261220"
OUT = ROOT / "data" / "new_collection_20261220_ablation_ygc_g1_f"
OUT.mkdir(parents=True, exist_ok=True)

K = 8
SIGMA0 = 0.05
F5_MIN_SAMPLES = 20

G1_SCORE_COLS = [
    "g1_f1", "g1_S_g1", "g1_e_g1", "g1_S_g1_v2", "g1_verdictScore",
    "g1_S_g1_obs", "g1_S_g1_ref", "g1_S_g1_ref_lo", "g1_S_g1_ref_hi",
    "g1_S_ref_width", "g1_deltaHatRef", "g1_e_g1_ref",
]
G1_ANCHOR_MAP = {"g1_hMaxR": "hMaxR", "g1_deltaHMin": "deltaHMin", "g1_hFreeE": "hFreeE"}
YG_COLS = (
    [f"ygc_b_rel_{i}" for i in range(1, K + 1)]
    + [f"ygc_d_{i}" for i in range(1, K + 1)]
    + [f"ygc_m_{i}" for i in range(1, K + 1)]
    + [f"ygc_hs_frac_{i}" for i in range(1, K + 1)]
    + [f"ygc_he_frac_{i}" for i in range(1, K + 1)]
    + ["ygc_h_window_start_frac", "ygc_h_window_end_frac"]
)
F1_COLS = ["f1_oldgen_occupancy_last", "f1_oldgen_occupancy_median", "f1_oldgen_occupancy_trend"]
F3_MAIN = "f3_positive_oldgen_delta_over_window_share_xmx"
F3_ALT_PER_YGC = "f3_positive_oldgen_delta_per_ygc_share_xmx"
F3_ALT_RATE = "f3_positive_oldgen_delta_rate_share_xmx_per_s"
F5_COLS = ["f5_object_age_p95_log1p", "f5_object_age_median_log1p"]
F5_ALT_UPTIME = "f5_object_age_p95_over_jvm_uptime"
F6_COL = "f6_alloc_rate_over_xmx_per_s"
F4_COL = "f4_fullgc_retention_ratio"


def finite(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def get_xmx(bundle):
    vals = []
    for h in bundle.get("heap") or []:
        if isinstance(h, dict):
            v = finite(h.get("heapMaxMiB"))
            if v is not None and v > 0:
                vals.append(v)
    if not vals:
        for g in bundle.get("gc") or []:
            if isinstance(g, dict):
                v = finite(g.get("heapMaxMiB"))
                if v is not None and v > 0:
                    vals.append(v)
    return max(vals) if vals else float("nan")


def g1_missing_policy(g1_row, result):
    out = {}
    g1 = ((result.get("channels") or {}).get("G1") or {}) if isinstance(result, dict) else {}
    gamma = float((result.get("config") or {}).get("gamma", 0.25)) if isinstance(result, dict) else 0.25
    hmax = finite(g1.get("hMaxR"))
    dhmin = finite(g1.get("deltaHMin"))
    status = str(g1.get("status") or "").upper()
    available = bool(
        g1.get("seriesType") is not None
        and hmax is not None and hmax > 0
        and dhmin is not None and gamma * hmax - dhmin > 0
        and status in ("VALID", "DEGRADED")
    )
    out["g1_score_available"] = 1.0 if available else 0.0
    if not available:
        for c in G1_SCORE_COLS:
            out[c] = float("nan")
    for col, key in G1_ANCHOR_MAP.items():
        if g1.get(key) is None or finite(g1.get(key)) is None:
            out[col] = float("nan")
    return out, available


def yg_m1_features(bundle):
    t_s, y, _ = young_gc_points(bundle)
    rec = bundle.get("recording") or {}
    T = finite(rec.get("durationSec")) or 1800.0
    T = max(float(T), 1e-9)
    xmx = get_xmx(bundle)
    out = {c: 0.0 for c in YG_COLS}
    if len(y) == 0:
        for c in YG_COLS:
            out[c] = float("nan")
        return out, {"n_points": 0, "n_segments": 0, "method": "empty"}
    segs, _, method = segment_m1(t_s, y)
    n = len(segs)
    if n == 0:
        for c in YG_COLS:
            out[c] = float("nan")
        return out, {"n_points": int(len(y)), "n_segments": 0, "method": method}
    cuts = [0.0]
    for i in range(n - 1):
        left_last = int(segs[i]["end_idx"]) - 1
        right_first = int(segs[i + 1]["start_idx"])
        cuts.append(0.5 * (float(t_s[left_last]) + float(t_s[right_first])))
    cuts.append(T)
    # Ensure strict monotonic cuts in numerical edge cases.
    for i in range(1, len(cuts)):
        if cuts[i] <= cuts[i - 1]:
            cuts[i] = cuts[i - 1] + 1e-9
    slopes = [float(s["slope_mib_per_min"]) for s in segs]
    max_abs = max(abs(s) for s in slopes) if slopes else 0.0
    eps = max(1e-6, SIGMA0 / max(T / 60.0, 1e-9))
    for i in range(K):
        if i < n:
            b = slopes[i]
            b_rel = b / (max_abs + eps) if (max_abs + eps) > 0 else 0.0
            d = (cuts[i + 1] - cuts[i]) / T
            m = 1.0
            if math.isfinite(xmx) and xmx > 0:
                ic = float(segs[i]["intercept_mib"])
                hs = (b * (cuts[i] / 60.0) + ic) / xmx
                he = (b * (cuts[i + 1] / 60.0) + ic) / xmx
            else:
                hs = he = float("nan")
            out[f"ygc_b_rel_{i+1}"] = float(b_rel)
            out[f"ygc_d_{i+1}"] = float(d)
            out[f"ygc_m_{i+1}"] = m
            out[f"ygc_hs_frac_{i+1}"] = float(hs)
            out[f"ygc_he_frac_{i+1}"] = float(he)
        else:
            out[f"ygc_b_rel_{i+1}"] = 0.0
            out[f"ygc_d_{i+1}"] = 0.0
            out[f"ygc_m_{i+1}"] = 0.0
            out[f"ygc_hs_frac_{i+1}"] = 0.0
            out[f"ygc_he_frac_{i+1}"] = 0.0
    if math.isfinite(xmx) and xmx > 0:
        out["ygc_h_window_start_frac"] = float(y[0] / xmx)
        out["ygc_h_window_end_frac"] = float(y[-1] / xmx)
    else:
        out["ygc_h_window_start_frac"] = float("nan")
        out["ygc_h_window_end_frac"] = float("nan")
    return out, {
        "n_points": int(len(y)), "n_segments": int(n), "method": method,
        "max_abs_slope_mib_per_min": float(max_abs),
        "low_slope_signal": bool(max_abs < eps),
    }


def f1_features(bundle):
    heaps = [h for h in (bundle.get("heap") or []) if isinstance(h, dict)]
    xmx = get_xmx(bundle)
    pts = []
    t0 = finite((bundle.get("recording") or {}).get("startSec"))
    for h in heaps:
        t = finite(h.get("t"))
        used = finite(h.get("oldGenUsedMiB"))
        if t is not None and used is not None:
            pts.append((t, used))
    pts.sort()
    out = {c: float("nan") for c in F1_COLS}
    if not pts or not (math.isfinite(xmx) and xmx > 0):
        return out
    tt = np.array([p[0] for p in pts], dtype=float)
    yy = np.array([p[1] for p in pts], dtype=float)
    if t0 is not None:
        tt = tt - t0
    dur = finite((bundle.get("recording") or {}).get("durationSec")) or 1800.0
    out["f1_oldgen_occupancy_last"] = float(yy[-1] / xmx)
    out["f1_oldgen_occupancy_median"] = float(np.median(yy) / xmx)
    if len(yy) >= 3 and np.ptp(yy) > 0:
        try:
            slope_per_sec = float(theilslopes(yy, tt).slope)
            out["f1_oldgen_occupancy_trend"] = float(slope_per_sec * float(dur) / xmx)
        except Exception:
            pass
    elif len(yy) > 0:
        out["f1_oldgen_occupancy_trend"] = 0.0
    return out


def f3_features(bundle):
    xmx = get_xmx(bundle)
    gcs = [g for g in (bundle.get("gc") or []) if isinstance(g, dict)]
    pairs = {}
    for g in gcs:
        if str(g.get("name") or "") != "G1New":
            continue
        when = str(g.get("when") or "")
        if when not in ("Before GC", "After GC"):
            continue
        gid = g.get("gcId")
        if gid is None:
            continue
        pairs.setdefault(gid, {})[when] = g
    deltas = []
    neg = 0
    valid = 0
    incomplete = 0
    for gid, p in pairs.items():
        b, a = p.get("Before GC"), p.get("After GC")
        if not b or not a:
            incomplete += 1
            continue
        ob = finite(b.get("oldUsedMiB"))
        oa = finite(a.get("oldUsedMiB"))
        if ob is None or oa is None:
            incomplete += 1
            continue
        d = oa - ob
        valid += 1
        if d < 0:
            neg += 1
        deltas.append(d)
    n_ygc = sum(1 for x in (bundle.get("gcCollections") or []) if isinstance(x, dict)
                and any(k in str(x.get("name") or "").lower() for k in ("new", "young", "scavenge", "parnew")))
    if n_ygc <= 0:
        n_ygc = len(pairs)
    dur = finite((bundle.get("recording") or {}).get("durationSec")) or 1800.0
    out = {F3_MAIN: float("nan"), F3_ALT_PER_YGC: float("nan"), F3_ALT_RATE: float("nan"),
           "f3_pairs_valid": float(valid), "f3_pairs_incomplete": float(incomplete),
           "f3_negative_delta_frac": float(neg / valid) if valid else float("nan"),
           "f3_oldgen_delta_available": 1.0 if valid > 0 and math.isfinite(xmx) and xmx > 0 else 0.0}
    if valid == 0 or not (math.isfinite(xmx) and xmx > 0):
        return out
    dplus = float(sum(max(0.0, d) for d in deltas))
    out[F3_MAIN] = dplus / xmx
    if n_ygc > 0:
        out[F3_ALT_PER_YGC] = dplus / (n_ygc * xmx)
    if dur > 0:
        out[F3_ALT_RATE] = dplus / (dur * xmx)
    return out


def f5_features(bundle):
    olds = [s for s in (bundle.get("oldSamples") or []) if isinstance(s, dict)]
    ages = [finite(s.get("objectAgeSec")) for s in olds]
    ages = np.array([a for a in ages if a is not None], dtype=float)
    n = int(len(ages))
    out = {c: float("nan") for c in F5_COLS}
    out[F5_ALT_UPTIME] = float("nan")
    out["f5_old_samples_n"] = float(n)
    out["f5_old_samples_sufficient"] = 1.0 if n >= F5_MIN_SAMPLES else 0.0
    if n == 0 or n < F5_MIN_SAMPLES:
        return out
    p95 = float(np.percentile(ages, 95))
    med = float(np.median(ages))
    out["f5_object_age_p95_log1p"] = float(np.log1p(p95))
    out["f5_object_age_median_log1p"] = float(np.log1p(med))
    rec = bundle.get("recording") or {}
    jvm_start = finite(rec.get("jvmStartSec"))
    start = finite(rec.get("startSec"))
    if jvm_start is not None and start is not None:
        uptime = start + (finite(rec.get("durationSec")) or 1800.0) - jvm_start
        if uptime > 0:
            out[F5_ALT_UPTIME] = float(p95 / uptime)
    return out


def f6_features(bundle):
    ar = [finite(x.get("mibps")) for x in (bundle.get("allocRate") or []) if isinstance(x, dict)]
    ar = [x for x in ar if x is not None]
    xmx = get_xmx(bundle)
    out = {F6_COL: float("nan"), "f6_alloc_rate_available": 0.0}
    if not ar or not (math.isfinite(xmx) and xmx > 0):
        return out
    mean_mibps = float(np.mean(np.asarray(ar, dtype=float)))
    out[F6_COL] = float(mean_mibps / xmx)
    out["f6_alloc_rate_available"] = 1.0
    return out


def f4_features(bundle):
    gcs = [g for g in (bundle.get("gc") or []) if isinstance(g, dict)]
    pairs = {}
    for g in gcs:
        name = str(g.get("name") or "").lower()
        if "full" not in name and "marksweep" not in name:
            continue
        if str(g.get("when") or "") not in ("Before GC", "After GC"):
            continue
        gid = g.get("gcId")
        if gid is None:
            continue
        pairs.setdefault(gid, {})[str(g.get("when"))] = g
    rets = []
    for gid, p in pairs.items():
        b, a = p.get("Before GC"), p.get("After GC")
        if not b or not a:
            continue
        hb = finite(b.get("heapUsedMiB"))
        ha = finite(a.get("heapUsedMiB"))
        if hb is None or ha is None or hb <= 0 or ha < 0:
            continue
        rets.append(ha / hb)
    out = {F4_COL: float(np.median(rets)) if rets else float("nan"),
           "f4_fullgc_events_n": float(len(rets)),
           "f4_fullgc_available": 1.0 if rets else 0.0}
    return out


def main():
    t0 = time.perf_counter()
    meta = pd.read_csv(BASE_DATA / "dataset_228_service_fields.csv")
    base_df = pd.read_csv(BASE_DATA / "dataset_228_all_features.csv")
    fc_info = json.loads((BASE_DATA / "feature_columns.json").read_text(encoding="utf-8"))
    g1_cols = [c for c in fc_info["analytic_features"] if c.startswith("g1_")]
    assert len(g1_cols) == 47
    rows = []
    diagnostics = []
    for k, r in enumerate(meta.itertuples(), 1):
        bundle_path = DETECTOR_ROOT / r.wave / r.folder / "bundle.json"
        result_path = DETECTOR_ROOT / r.wave / r.folder / "result.json"
        bundle = json.loads(bundle_path.read_text(encoding="utf-8"))
        result = json.loads(result_path.read_text(encoding="utf-8"))
        # G1 base columns from existing dataset
        g1_row = base_df.loc[base_df["sample_id"] == r.sample_id, g1_cols].iloc[0].to_dict()
        g1_over, g1_avail = g1_missing_policy(g1_row, result)
        for c, v in g1_over.items():
            if c in g1_row:
                g1_row[c] = v
        yg, yg_diag = yg_m1_features(bundle)
        f1 = f1_features(bundle)
        f3 = f3_features(bundle)
        f5 = f5_features(bundle)
        f6 = f6_features(bundle)
        f4 = f4_features(bundle)
        row = {"sample_id": r.sample_id}
        row.update(g1_row)
        row.update(yg)
        row.update(f1)
        row.update(f3)
        row.update(f5)
        row.update(f6)
        row.update(f4)
        rows.append(row)
        diagnostics.append({"sample_id": r.sample_id, "g1_score_available": int(g1_avail),
                            **yg_diag, "f3_pairs_valid": f3["f3_pairs_valid"],
                            "f5_old_samples_n": f5["f5_old_samples_n"],
                            "f4_fullgc_events_n": f4["f4_fullgc_events_n"]})
        if k % 25 == 0 or k == len(meta):
            print(f"built {k}/{len(meta)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    df = pd.DataFrame(rows)
    for c in df.columns:
        if c != "sample_id":
            df[c] = pd.to_numeric(df[c], errors="coerce").replace([np.inf, -np.inf], np.nan)
    df.to_csv(OUT / "dataset_ablation_features.csv", index=False)
    pd.DataFrame(diagnostics).to_csv(OUT / "build_diagnostics.csv", index=False)
    blocks = {
        "G1": g1_cols,
        "YG_M1": YG_COLS,
        "F1": F1_COLS,
        "F3": [F3_MAIN, F3_ALT_PER_YGC, F3_ALT_RATE],
        "F5": [*F5_COLS, F5_ALT_UPTIME],
        "F6": [F6_COL],
        "F4": [F4_COL],
        "F5_diag": ["f5_old_samples_n", "f5_old_samples_sufficient"],
        "F3_diag": ["f3_pairs_valid", "f3_pairs_incomplete", "f3_negative_delta_frac", "f3_oldgen_delta_available"],
        "G1_service": ["g1_score_available"],
    }
    info = {
        "n_rows": int(len(df)),
        "blocks": blocks,
        "feature_union": [c for c in df.columns if c != "sample_id"],
        "f5_min_samples": F5_MIN_SAMPLES,
        "notes": [
            "YG_M1 features computed from correct M1 segmentation of G1New After GC series (young_gc_segments_fix_1.py).",
            "G1 score fields masked to NaN when g1_score_available=0 (B0_new_nan policy).",
            "F5 values are NaN when oldSamples count < 20.",
            "F4 computed only for 15 windows with natural FullGC.",
        ],
    }
    (OUT / "feature_columns.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    diag = pd.DataFrame(diagnostics)
    checks = {
        "n_rows": int(len(df)),
        "g1_score_available": int(diag["g1_score_available"].sum()),
        "yg_methods": diag.get("method", pd.Series(dtype=object)).value_counts().to_dict(),
        "yg_short_lt3": int((diag["n_points"] < 3).sum()),
        "f1_any_nan": int(df[F1_COLS].isna().any(axis=1).sum()),
        "f3_main_any_nan": int(df[F3_MAIN].isna().sum()),
        "f5_sufficient": int((df["f5_old_samples_sufficient"] == 1).sum()),
        "f5_any_nan": int(df[F5_COLS].isna().any(axis=1).sum()),
        "f6_any_nan": int(df[F6_COL].isna().sum()),
        "f4_available": int((df["f4_fullgc_available"] == 1).sum()),
        "f4_label_counts": meta.loc[df["f4_fullgc_available"] == 1, "label"].value_counts().to_dict(),
        "nan_fraction_by_block": {
            b: float(df[cols].isna().to_numpy().mean())
            for b, cols in blocks.items() if b in ("G1", "YG_M1", "F1", "F3", "F5", "F6", "F4")
        },
    }
    (OUT / "build_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print("saved", OUT / "dataset_ablation_features.csv")


if __name__ == "__main__":
    main()
