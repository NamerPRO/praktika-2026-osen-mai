# -*- coding: utf-8 -*-
"""Build feature tables for the ABSTH controlling-stake corpus (90 scenarios).

Reads ONLY runs/v10_batches/col_absth_20261221_w01..w07 (the new corpus).
Does NOT read col_20261220_full_*, col_controlling_stake_*, or any old dataset;
does NOT train/evaluate models.

Feature blocks:
  legacy_m1d    : Attempt2 raw heap M1 profile D (K=8) = 42 m1d_* + m1d_segments_n
  analytic      : existing ANALYTIC_FEATURE_COLUMNS (147, incl. 47 G1, G2, G3)
  meta_native   : H_meta / H_native result-channel features
  bundle_series : raw heap/oldGen/metaspace/classLoading/container/GC/oldSamples/
                  load/allocRate/state series statistics
  G1            : 47 legacy G1 columns with B0_new_nan policy + g1_score_available
  YG_M1         : 42 Young-GC M1 features via young_gc_segments_fix_1
  F1, F3, F4, F5, F6 : per PRIZNAKI-2 with availability flags and NaN semantics
  F2, F7        : diagnostic blocks (completeness unknown), NOT validated main features

Outputs to ml-research/data/absth_controlling_stake_20261221/:
  dataset_all_features.csv, dataset_service_fields.csv,
  dataset_legacy_raw_features.csv, feature_columns.json,
  dataset_checks.json, build_diagnostics.csv, scenario_summary.csv,
  collection_validation.json, load_dominance_checks.json, signal_checks.json
Also writes tables to ml-research/reports/tables/absth_controlling_stake_20261221/
and the report ml-research/reports/absth_controlling_stake_20261221.md.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

EXP_DIR = Path(__file__).resolve().parent
ML_ROOT = EXP_DIR.parent
WORKSPACE = ML_ROOT.parent
DOK_ROOT = WORKSPACE.parent / "proof"
BATCH_ROOT = DOK_ROOT / "runs" / "v10_batches"
CORPUS_PKG_DIR = DOK_ROOT / "a_bullet_straight_to_the_heart_controlling_stake"
MANIFEST_PATH = CORPUS_PKG_DIR / "manifest.json"
DATA_OUT = ML_ROOT / "data" / "absth_controlling_stake_20261221"
REPORT_TABLES = ML_ROOT / "reports" / "tables" / "absth_controlling_stake_20261221"
REPORT_MD = ML_ROOT / "reports" / "absth_controlling_stake_20261221.md"
DATA_OUT.mkdir(parents=True, exist_ok=True)
REPORT_TABLES.mkdir(parents=True, exist_ok=True)
(ML_ROOT / "reports").mkdir(parents=True, exist_ok=True)

sys.path.insert(0, str(ML_ROOT / "src"))
sys.path.insert(0, str(EXP_DIR))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
import new_collection_20261220_features as nf  # noqa: E402
import younggc_g1_f_ablation_features as yf  # noqa: E402
import absth_controlling_stake_validate as val  # noqa: E402

PKG = val.PKG
WAVES = val.WAVES
F2_COLS = [
    "f2_object_growth_per_young_gc",
    "f2_object_growth_per_young_gc_rel",
]
F2_FLAGS = [
    "f2_ref_slice_unavailable",
    "f2_slices_incomparable",
    "f2_no_young_gc",
    "f2_complete_unknown",
]
F7_COLS = [
    "f7_live_count_growth_rel",
    "f7_live_count_growth_per_ygc_rel",
    "f7_live_size_growth_rel",
    "f7_live_size_growth_share_xmx",
]
F7_FLAGS = [
    "f7_slices_unavailable",
    "f7_slices_incomparable",
    "f7_no_young_gc",
    "f7_xmx_unavailable",
    "f7_count_complete_unknown",
]
G1_SCORE_FLAG = "g1_score_available"
F1_FLAGS = ["f1_oldgen_available", "f1_oldgen_max_available"]
F3_DIAG = ["f3_pairs_valid", "f3_pairs_incomplete", "f3_negative_delta_frac",
           "f3_oldgen_delta_available", "f3_positive_oldgen_delta_proxy_used"]
F4_DIAG = ["f4_fullgc_events_n", "f4_fullgc_available"]
F5_DIAG = ["f5_old_samples_n", "f5_old_samples_sufficient"]
F6_DIAG = ["f6_alloc_rate_available"]


def _finite(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def _f1_flags(bundle):
    heap = [h for h in (bundle.get("heap") or []) if isinstance(h, dict)]
    xmx = yf.get_xmx(bundle)
    has_old = any(_finite(h.get("oldGenUsedMiB")) is not None for h in heap)
    has_max = any((_finite(h.get("oldGenMaxMiB")) or 0.0) > 0 for h in heap)
    if not has_max:
        for h in bundle.get("oldGenJmx") or []:
            if isinstance(h, dict) and (_finite(h.get("maxMiB")) or 0.0) > 0:
                has_max = True
                break
    return {
        "f1_oldgen_available": 1.0 if (has_old and xmx is not None and xmx > 0) else 0.0,
        "f1_oldgen_max_available": 1.0 if has_max else 0.0,
    }


def _object_slices(bundle):
    out = []
    for i, x in enumerate(bundle.get("objectCountAfterGc") or []):
        if not isinstance(x, dict):
            continue
        t = _finite(x.get("t"))
        tc = _finite(x.get("totalCount"))
        if t is None or tc is None:
            continue
        ts = _finite(x.get("totalSizeMiB"))
        entries = [e for e in (x.get("entries") or []) if isinstance(e, dict)]
        if entries:
            sig = tuple(sorted(str(e.get("objectClass")) for e in entries))
        else:
            sig = ("__nclasses__", str(x.get("nClasses")))
        out.append({"idx": i, "t": t, "totalCount": tc,
                    "totalSizeMiB": ts if ts is not None else float("nan"),
                    "sig": sig, "nClasses": x.get("nClasses"), "gcId": x.get("gcId")})
    out.sort(key=lambda z: (z["t"], z["idx"]))
    return out


def _young_gc_unique(bundle):
    gcs = [x for x in (bundle.get("gcCollections") or []) if isinstance(x, dict)]
    seen = set()
    for i, x in enumerate(gcs):
        nm = str(x.get("name") or "").lower()
        if any(k in nm for k in ("new", "young", "scavenge", "parnew")):
            gid = x.get("gcId")
            seen.add(gid if gid is not None else ("row", i))
    return len(seen)


def f2_features(bundle):
    slices = _object_slices(bundle)
    ngc = _young_gc_unique(bundle)
    n = len(slices)
    out = {
        "f2_object_growth_per_young_gc": float("nan"),
        "f2_object_growth_per_young_gc_rel": float("nan"),
        "f2_ref_slice_unavailable": 1.0 if n < 2 else 0.0,
        "f2_slices_incomparable": 0.0,
        "f2_no_young_gc": 1.0 if ngc <= 0 else 0.0,
        "f2_complete_unknown": 1.0,
    }
    diag = {"f2_slices_n": float(n), "f2_n_young_gc": float(ngc),
            "f2_comparable": 0.0, "f2_o_ref": float("nan"), "f2_o_last": float("nan")}
    if n < 2:
        return out, diag
    first, last = slices[0], slices[-1]
    if first["sig"] != last["sig"] or first["t"] == last["t"]:
        out["f2_slices_incomparable"] = 1.0
        return out, diag
    diag["f2_comparable"] = 1.0
    o_ref = first["totalCount"]
    o_last = last["totalCount"]
    diag["f2_o_ref"] = float(o_ref)
    diag["f2_o_last"] = float(o_last)
    if ngc > 0:
        d = o_last - o_ref
        out["f2_object_growth_per_young_gc"] = float(d / ngc)
        out["f2_object_growth_per_young_gc_rel"] = float(d / (max(o_ref, 1.0) * ngc))
    return out, diag


def f7_features(bundle):
    all_slices = _object_slices(bundle)
    slices = [s for s in all_slices if math.isfinite(s["totalSizeMiB"])]
    ngc = _young_gc_unique(bundle)
    xmx = yf.get_xmx(bundle)
    xmx_ok = _finite(xmx) is not None and xmx > 0
    n = len(slices)
    out = {
        "f7_live_count_growth_rel": float("nan"),
        "f7_live_count_growth_per_ygc_rel": float("nan"),
        "f7_live_size_growth_rel": float("nan"),
        "f7_live_size_growth_share_xmx": float("nan"),
        "f7_slices_unavailable": 1.0 if n < 2 else 0.0,
        "f7_slices_incomparable": 0.0,
        "f7_no_young_gc": 1.0 if ngc <= 0 else 0.0,
        "f7_xmx_unavailable": 0.0 if xmx_ok else 1.0,
        "f7_count_complete_unknown": 1.0,
    }
    diag = {"f7_slices_n": float(n), "f7_slices_total_n": float(len(all_slices)),
            "f7_n_young_gc": float(ngc), "f7_comparable": 0.0,
            "f7_c_start": float("nan"), "f7_c_end": float("nan"),
            "f7_s_start": float("nan"), "f7_s_end": float("nan")}
    if n < 2:
        return out, diag
    first, last = slices[0], slices[-1]
    if first["sig"] != last["sig"] or first["t"] == last["t"]:
        out["f7_slices_incomparable"] = 1.0
        return out, diag
    diag["f7_comparable"] = 1.0
    c0, c1 = first["totalCount"], last["totalCount"]
    s0, s1 = first["totalSizeMiB"], last["totalSizeMiB"]
    diag.update({"f7_c_start": float(c0), "f7_c_end": float(c1),
                 "f7_s_start": float(s0), "f7_s_end": float(s1)})
    dc = c1 - c0
    out["f7_live_count_growth_rel"] = float(dc / max(c0, 1.0))
    if ngc > 0:
        out["f7_live_count_growth_per_ygc_rel"] = float(dc / (max(c0, 1.0) * ngc))
    eps_m = max(1.0, 0.005 * s0)
    out["f7_live_size_growth_rel"] = float((s1 - s0) / max(s0, eps_m))
    if xmx_ok:
        out["f7_live_size_growth_share_xmx"] = float((s1 - s0) / xmx)
    return out, diag


def build_rows():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    specs = {x["class"]: x for x in manifest}
    waves = val.wave_lists()
    meta_rows, feature_rows, legacy_rows = [], [], []
    diagnostics = []
    # key orders per legacy block captured from first row
    key_orders = {"m1d": [], "analytic": list(ANALYTIC_FEATURE_COLUMNS),
                  "meta_native": [], "bundle_series": []}
    seen_mn, seen_bs = set(), set()
    t0 = time.time()
    count = 0
    for wi, wave_name in enumerate(WAVES, 1):
        for cls in waves[wi - 1]:
            spec = specs[cls]
            run_dir = BATCH_ROOT / wave_name / f"{PKG}.{cls}"
            bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
            result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
            info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or spec["scenario_id"])
            assert sid == spec["scenario_id"], (sid, spec["scenario_id"])
            stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or spec["label"])
            label = 1 if stype == "leak" else 0
            assert label == (1 if spec["label"] == "leak" else 0), (cls, stype)
            domain = spec["domain"]
            src = f"absth_{domain}_{spec['label']}"
            meta = {
                "sample_id": sid,
                "folder": run_dir.name,
                "wave": wave_name,
                "scenario_id": sid,
                "scenario_type": stype,
                "scenario_class": str(sc.get("scenario_class") or bundle.get("scenarioClass") or ""),
                "combination": str(sc.get("combination") or ""),
                "leak_types": ";".join(sc.get("leak_types") or []),
                "expected_memory_domain": ";".join(sc.get("expected_memory_domain") or []),
                "expected_growth_pattern": str(sc.get("expected_growth_pattern") or ""),
                "label": label,
                "label_name": "leak" if label else "benign",
                "source_group": src,
                "analysis_source": src,
                "family_id": str(sc.get("scenario_class") or bundle.get("scenarioClass") or "unknown"),
                "mechanism_id": str(sc.get("combination") or sc.get("scenario_class") or "unknown"),
            }
            meta_rows.append(meta)

            legacy = {}
            m1d, nsegs = nf._m1d_features(bundle)
            if not key_orders["m1d"]:
                key_orders["m1d"] = list(m1d.keys()) + ["m1d_segments_n"]
            legacy.update(m1d)
            legacy["m1d_segments_n"] = float(nsegs)
            an = extract_analytic_features(result)
            for c in ANALYTIC_FEATURE_COLUMNS:
                legacy[c] = nf._nan(an.get(c))
            mn = nf._meta_native_result_features(result)
            for k in mn:
                if k not in seen_mn:
                    seen_mn.add(k)
                    key_orders["meta_native"].append(k)
            legacy.update(mn)
            bs = nf._bundle_features(bundle, result)
            for k in bs:
                if k not in seen_bs:
                    seen_bs.add(k)
                    key_orders["bundle_series"].append(k)
            legacy.update(bs)
            legacy_rows.append({"sample_id": sid, **legacy})

            canon = {}
            # legacy columns (G1 handled separately below)
            for c in key_orders["m1d"]:
                canon[c] = legacy.get(c, float("nan"))
            for c in ANALYTIC_FEATURE_COLUMNS:
                if not c.startswith("g1_"):
                    canon[c] = legacy.get(c, float("nan"))
            for c in key_orders["meta_native"]:
                canon[c] = legacy.get(c, float("nan"))
            for c in key_orders["bundle_series"]:
                canon[c] = legacy.get(c, float("nan"))

            # G1 block with B0_new_nan policy
            g1_cols_47 = [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")]
            g1_row = {c: legacy.get(c, float("nan")) for c in g1_cols_47}
            g1_over, g1_avail = yf.g1_missing_policy(g1_row, result)
            for c in g1_cols_47:
                canon[c] = g1_row[c]
            for c, v in g1_over.items():
                if c == G1_SCORE_FLAG:
                    continue
                canon[c] = v
            canon[G1_SCORE_FLAG] = 1.0 if g1_avail else 0.0

            # YG_M1
            yg, yg_diag = yf.yg_m1_features(bundle)
            for c in yf.YG_COLS:
                canon[c] = yg.get(c, float("nan"))

            # F1
            f1 = yf.f1_features(bundle)
            canon.update(f1)
            canon.update(_f1_flags(bundle))

            # F3
            f3 = yf.f3_features(bundle)
            canon.update(f3)
            f3_main = yf.F3_MAIN
            canon["f3_positive_oldgen_delta_proxy_used"] = (
                1.0 if _finite(canon.get(f3_main)) is not None else 0.0)

            # F4
            f4 = yf.f4_features(bundle)
            canon.update(f4)

            # F5
            f5 = yf.f5_features(bundle)
            canon.update(f5)

            # F6
            f6 = yf.f6_features(bundle)
            canon.update(f6)

            # F2/F7 diagnostic blocks
            f2, f2_diag = f2_features(bundle)
            canon.update(f2)
            f7, f7_diag = f7_features(bundle)
            canon.update(f7)

            feature_rows.append({"sample_id": sid, **canon})
            diag = {"sample_id": sid, "class": cls, "domain": domain, "label": spec["label"],
                    "wave": wave_name,
                    "g1_score_available": int(bool(g1_avail)),
                    "yg_n_points": yg_diag.get("n_points"), "yg_n_segments": yg_diag.get("n_segments"),
                    "yg_method": yg_diag.get("method"),
                    "f3_pairs_valid": f3.get("f3_pairs_valid"),
                    "f3_pairs_incomplete": f3.get("f3_pairs_incomplete"),
                    "f4_fullgc_events_n": f4.get("f4_fullgc_events_n"),
                    "f5_old_samples_n": f5.get("f5_old_samples_n"),
                    "f6_alloc_rate_available": f6.get("f6_alloc_rate_available"),
                    "m1d_segments_n": float(nsegs)}
            diag.update(f2_diag)
            diag.update(f7_diag)
            diagnostics.append(diag)
            count += 1
            if count % 15 == 0:
                print(f"extracted {count}/90 elapsed={time.time()-t0:.1f}s", flush=True)
    return manifest, meta_rows, feature_rows, legacy_rows, diagnostics, key_orders


def _flags_list():
    return ([G1_SCORE_FLAG] + F1_FLAGS + ["f3_oldgen_delta_available",
            "f3_positive_oldgen_delta_proxy_used"] + ["f4_fullgc_available"]
            + ["f5_old_samples_sufficient"] + ["f6_alloc_rate_available"]
            + F2_FLAGS + F7_FLAGS)


def main():
    t_start = time.time()
    # 1) run telemetry validation (writes collection_validation.json, load_dominance_checks.json,
    #    signal_checks.json, scenario_summary.csv into data dir and report tables)
    validation = val.run_validation(write=True, verbose=False)

    manifest, meta_rows, feature_rows, legacy_rows, diagnostics, key_orders = build_rows()
    meta_df = pd.DataFrame(meta_rows)
    feat_df = pd.DataFrame(feature_rows)
    legacy_df = pd.DataFrame(legacy_rows)
    diag_df = pd.DataFrame(diagnostics)

    # deterministic column order: key blocks + new blocks
    g1_cols_47 = [c for c in ANALYTIC_FEATURE_COLUMNS if c.startswith("g1_")]
    ordered_cols = []
    for c in key_orders["m1d"]:
        ordered_cols.append(c)
    for c in ANALYTIC_FEATURE_COLUMNS:
        if not c.startswith("g1_"):
            ordered_cols.append(c)
    for c in g1_cols_47:
        ordered_cols.append(c)
    ordered_cols.append(G1_SCORE_FLAG)
    for c in key_orders["meta_native"]:
        ordered_cols.append(c)
    for c in key_orders["bundle_series"]:
        ordered_cols.append(c)
    ordered_cols += list(yf.YG_COLS)
    ordered_cols += list(yf.F1_COLS) + F1_FLAGS
    ordered_cols += [yf.F3_MAIN, yf.F3_ALT_PER_YGC, yf.F3_ALT_RATE] + F3_DIAG
    ordered_cols += [yf.F4_COL] + F4_DIAG
    ordered_cols += list(yf.F5_COLS) + [yf.F5_ALT_UPTIME] + F5_DIAG
    ordered_cols += [yf.F6_COL] + F6_DIAG
    ordered_cols += F2_COLS + F2_FLAGS
    ordered_cols += F7_COLS + F7_FLAGS
    # keep only columns actually present; report any missing expected
    missing_expected = [c for c in ordered_cols if c not in feat_df.columns]
    if missing_expected:
        raise RuntimeError(f"missing expected feature columns: {missing_expected}")
    # any unexpected extra columns appended deterministically
    extra = [c for c in feat_df.columns if c != "sample_id" and c not in ordered_cols]
    ordered_cols = ordered_cols + extra
    feat_df = feat_df[["sample_id"] + ordered_cols].copy()
    legacy_cols = ["sample_id"] + [c for c in legacy_df.columns if c != "sample_id"]
    legacy_df = legacy_df[legacy_cols].copy()

    # numeric conversion + inf -> NaN, never fillna
    for df in (feat_df, legacy_df):
        for c in df.columns:
            if c == "sample_id":
                continue
            df[c] = pd.to_numeric(df[c], errors="coerce")
        num_cols = [c for c in df.columns if c != "sample_id"]
        df[num_cols] = df[num_cols].replace([np.inf, -np.inf], np.nan)

    assert len(feat_df) == 90 and len(meta_df) == 90 and len(legacy_df) == 90
    assert feat_df["sample_id"].is_unique and list(feat_df["sample_id"]) == list(meta_df["sample_id"])
    service_cols = list(meta_df.columns)
    feature_cols = [c for c in feat_df.columns if c != "sample_id"]
    overlap = sorted(set(feature_cols) & set(service_cols))
    assert not overlap, overlap
    assert not set(feature_cols) & {"scenario_id", "label", "wave", "folder", "domain"}
    inf_count = int(np.isinf(feat_df[feature_cols].to_numpy(dtype=float)).sum())

    # legacy raw table: ensure raw G1 columns retain pre-mask values (audit)
    raw_cols = [c for c in legacy_df.columns if c != "sample_id"]
    assert all(c in raw_cols for c in g1_cols_47)

    # update scenario_summary with F availability flags from the feature table
    summary_path = DATA_OUT / "scenario_summary.csv"
    sdf = pd.read_csv(summary_path)
    flag_merge_cols = [G1_SCORE_FLAG, "f1_oldgen_available", "f1_oldgen_max_available",
                       "f3_oldgen_delta_available", "f4_fullgc_available",
                       "f5_old_samples_sufficient", "f6_alloc_rate_available",
                       "f2_complete_unknown", "f7_count_complete_unknown"]
    flag_map = feat_df[["sample_id"] + flag_merge_cols].copy()
    sdf = sdf.drop(columns=[c for c in flag_merge_cols[1:] if c in sdf.columns], errors="ignore")
    if G1_SCORE_FLAG in sdf.columns:
        sdf = sdf.drop(columns=[G1_SCORE_FLAG])
    sdf = sdf.merge(flag_map, on="sample_id", how="left")
    sdf.to_csv(DATA_OUT / "scenario_summary.csv", index=False, encoding="utf-8")
    sdf.to_csv(REPORT_TABLES / "scenario_summary.csv", index=False, encoding="utf-8")

    # block definitions (disjoint coverage check)
    blocks = {
        "legacy_m1d": [c for c in key_orders["m1d"] if c in feature_cols],
        "analytic_non_g1": [c for c in ANALYTIC_FEATURE_COLUMNS if not c.startswith("g1_") and c in feature_cols],
        "G1": [c for c in g1_cols_47 if c in feature_cols] + [G1_SCORE_FLAG],
        "meta_native": [c for c in key_orders["meta_native"] if c in feature_cols],
        "bundle_series": [c for c in key_orders["bundle_series"] if c in feature_cols],
        "YG_M1": list(yf.YG_COLS),
        "F1": list(yf.F1_COLS) + F1_FLAGS,
        "F3": [yf.F3_MAIN, yf.F3_ALT_PER_YGC, yf.F3_ALT_RATE] + F3_DIAG,
        "F4": [yf.F4_COL] + F4_DIAG,
        "F5": list(yf.F5_COLS) + [yf.F5_ALT_UPTIME] + F5_DIAG,
        "F6": [yf.F6_COL] + F6_DIAG,
        "F2_diagnostic": F2_COLS + F2_FLAGS,
        "F7_diagnostic": F7_COLS + F7_FLAGS,
    }
    # remove F3_DIAG entries not present in feature_cols check (all should be present)
    for b, cols in blocks.items():
        blocks[b] = [c for c in cols if c in feature_cols]
    flag_cols = [c for c in _flags_list() if c in feature_cols]
    union_blocks = set(c for cols in blocks.values() for c in cols)
    uncovered = [c for c in feature_cols if c not in union_blocks]
    double_counted = sorted({c for c in union_blocks if sum(c in cols for cols in blocks.values()) > 1})
    # flags are intentionally highlighted subset; overlapping with their blocks is expected
    block_sets = {b: set(cols) for b, cols in blocks.items()}
    dup_across_blocks = []
    for c in union_blocks:
        owners = [b for b, s in block_sets.items() if c in s]
        if len(owners) > 1:
            dup_across_blocks.append((c, owners))
    if uncovered:
        blocks["other_legacy"] = uncovered
    main_feature_blocks = ["legacy_m1d", "analytic_non_g1", "G1", "meta_native", "bundle_series",
                           "YG_M1", "F1", "F3", "F4", "F5", "F6"]
    main_feature_cols_no_f2f7 = [c for b in main_feature_blocks for c in blocks[b]]
    diag_feature_cols_f2f7 = blocks["F2_diagnostic"] + blocks["F7_diagnostic"]

    feature_columns_info = {
        "corpus": "absth_controlling_stake_20261221",
        "n_rows": 90,
        "n_features": len(feature_cols),
        "blocks": blocks,
        "block_counts": {b: len(cols) for b, cols in blocks.items()},
        "flags": flag_cols,
        "service_columns": service_cols,
        "main_feature_columns_no_F2_F7": main_feature_cols_no_f2f7,
        "n_main_features_no_F2_F7": len(main_feature_cols_no_f2f7),
        "F2_F7_diagnostic_only_columns": diag_feature_cols_f2f7,
        "duplicate_columns_across_blocks": [{"column": c, "blocks": o} for c, o in dup_across_blocks],
        "notes": [
            "F2 and F7 are diagnostic blocks with completeness unknown and are NOT validated main features.",
            "G1 score fields use B0_new_nan policy; raw values are preserved in dataset_legacy_raw_features.csv.",
            "NaN is preserved for missing/insufficient sources; availability flags are separate explicit 0/1 columns.",
            "sample_id in dataset_all_features.csv is the join key; service fields are in dataset_service_fields.csv.",
        ],
    }
    (DATA_OUT / "feature_columns.json").write_text(
        json.dumps(feature_columns_info, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # dataset checks
    def nan_frac_block(cols):
        sub = feat_df[[c for c in cols if c in feat_df.columns]]
        return float(sub.isna().to_numpy().mean()) if sub.shape[1] else float("nan")

    flag_counts = {c: int((pd.to_numeric(feat_df[c], errors="coerce") == 1).sum()) for c in flag_cols}
    nan_by_block = {b: nan_frac_block(cols) for b, cols in blocks.items()}
    checks = {
        "corpus": "absth_controlling_stake_20261221",
        "n_rows": int(len(feat_df)),
        "n_features": len(feature_cols),
        "n_service_fields": len(service_cols),
        "n_columns_dataset_all_features_incl_key": int(feat_df.shape[1]),
        "n_columns_legacy_raw_incl_key": int(legacy_df.shape[1]),
        "group_counts": {f"{d}_{l}": int(((meta_df["expected_memory_domain"] == d)
                                          & (meta_df["label"] == (1 if l == "leak" else 0))).sum())
                         for d in ("heap", "metaspace", "native") for l in ("benign", "leak")},
        "unique_sample_ids": bool(feat_df["sample_id"].is_unique),
        "service_feature_overlap": overlap,
        "inf_count_after_replace": inf_count,
        "nan_fraction_overall_features": float(feat_df[feature_cols].isna().to_numpy().mean()),
        "nan_fraction_by_block": nan_by_block,
        "n_features_all_nan": int(feat_df[feature_cols].isna().all().sum()),
        "n_features_with_any_nan": int(feat_df[feature_cols].isna().any().sum()),
        "flag_counts": flag_counts,
        "f4_fullgc_available_by_group": {f"{r['domain']}_{r['label']}": int(((diag_df["domain"] == r["domain"]) & (diag_df["label"] == r["label"]) & (feat_df["f4_fullgc_available"] == 1)).sum())
                                         for r in [{"domain": "heap", "label": "benign"}, {"domain": "heap", "label": "leak"},
                                                   {"domain": "metaspace", "label": "benign"}, {"domain": "metaspace", "label": "leak"},
                                                   {"domain": "native", "label": "benign"}, {"domain": "native", "label": "leak"}]},
        "f5_sufficient_by_group": {f"{r['domain']}_{r['label']}": int(((diag_df["domain"] == r["domain"]) & (diag_df["label"] == r["label"]) & (feat_df["f5_old_samples_sufficient"] == 1)).sum())
                                  for r in [{"domain": "heap", "label": "benign"}, {"domain": "heap", "label": "leak"},
                                            {"domain": "metaspace", "label": "benign"}, {"domain": "metaspace", "label": "leak"},
                                            {"domain": "native", "label": "benign"}, {"domain": "native", "label": "leak"}]},
        "g1_score_available_count": int((feat_df[G1_SCORE_FLAG] == 1).sum()),
        "f3_oldgen_delta_available_count": int((feat_df["f3_oldgen_delta_available"] == 1).sum()),
        "f3_pairs_valid_positive_count": int((pd.to_numeric(feat_df["f3_pairs_valid"], errors="coerce") > 0).sum()),
        "f4_fullgc_available_count": int((feat_df["f4_fullgc_available"] == 1).sum()),
        "f5_old_samples_sufficient_count": int((feat_df["f5_old_samples_sufficient"] == 1).sum()),
        "f6_alloc_rate_available_count": int((feat_df["f6_alloc_rate_available"] == 1).sum()),
        "f2_complete_unknown_count": int((feat_df["f2_complete_unknown"] == 1).sum()),
        "f7_count_complete_unknown_count": int((feat_df["f7_count_complete_unknown"] == 1).sum()),
        "f2_ref_unavailable_count": int((feat_df["f2_ref_slice_unavailable"] == 1).sum()),
        "f2_slices_incomparable_count": int((feat_df["f2_slices_incomparable"] == 1).sum()),
        "f2_no_young_gc_count": int((feat_df["f2_no_young_gc"] == 1).sum()),
        "f7_slices_unavailable_count": int((feat_df["f7_slices_unavailable"] == 1).sum()),
        "f7_slices_incomparable_count": int((feat_df["f7_slices_incomparable"] == 1).sum()),
        "f7_no_young_gc_count": int((feat_df["f7_no_young_gc"] == 1).sum()),
        "f7_xmx_unavailable_count": int((feat_df["f7_xmx_unavailable"] == 1).sum()),
        "f2_non_nan_count": int(feat_df["f2_object_growth_per_young_gc"].notna().sum()),
        "f7_non_nan_count": int(feat_df["f7_live_count_growth_rel"].notna().sum()),
        "valid_runs": validation["collection_validation"]["n_valid"],
        "signal_ok": validation["signal_checks"]["signal_ok"],
        "load_dominance_all_pass": validation["load_dominance"]["all_pass"],
        "waves_read": WAVES,
        "only_new_waves_read": True,
        "models_trained_or_evaluated": False,
        "nan_policy": "missing/insufficient -> NaN, explicit availability flags 0/1; never filled with zero",
    }
    (DATA_OUT / "dataset_checks.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (REPORT_TABLES / "dataset_checks.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # save outputs
    feat_df.to_csv(DATA_OUT / "dataset_all_features.csv", index=False, encoding="utf-8")
    meta_df.to_csv(DATA_OUT / "dataset_service_fields.csv", index=False, encoding="utf-8")
    legacy_df.to_csv(DATA_OUT / "dataset_legacy_raw_features.csv", index=False, encoding="utf-8")
    diag_df.to_csv(DATA_OUT / "build_diagnostics.csv", index=False, encoding="utf-8")
    diag_df.to_csv(REPORT_TABLES / "build_diagnostics.csv", index=False, encoding="utf-8")
    feat_df.to_csv(REPORT_TABLES / "dataset_all_features.csv", index=False, encoding="utf-8")
    meta_df.to_csv(REPORT_TABLES / "dataset_service_fields.csv", index=False, encoding="utf-8")

    # report
    write_report(validation, checks, feat_df, diag_df, blocks, feature_columns_info)
    print(json.dumps(checks, ensure_ascii=False, indent=2))
    print("wrote", DATA_OUT / "dataset_all_features.csv")
    print("elapsed", round(time.time() - t_start, 1), "s")


def write_report(validation, checks, feat_df, diag_df, blocks, feature_columns_info):
    cv = validation["collection_validation"]
    ld = validation["load_dominance"]
    sc = validation["signal_checks"]
    sdf = validation["df"]
    lines = []
    lines.append("# ABSTH controlling-stake corpus (20261221): сбор, валидация и признаки")
    lines.append("")
    lines.append("## 1. Назначение и ограничения")
    lines.append("")
    lines.append("- Корпус: `apps.a_bullet_straight_to_the_heart_controlling_stake` — 90 сценариев "
                 "(45 benign + 45 leak; по 15 на каждую комбинацию домена heap/metaspace/native и метки).")
    lines.append("- Корпус является **контрольным/adversarial**; данные controlling_stake нельзя использовать "
                 "для обучения/оценки моделей без явного разрешения. **Модели на этом корпусе не обучались и не оценивались.**")
    lines.append("- Сбор: 7 волн `col_absth_20261221_w01..w07` (13,13,13,13,13,13,12), duration=1800 c, idle=620 c, heap=512m.")
    lines.append("- Ни один сценарий не вызывает `System.gc()`/`Runtime.gc()`; Full GC не форсировался.")
    lines.append("")
    lines.append("## 2. Сбор телеметрии и валидность")
    lines.append("")
    prog_path = DOK_ROOT / "runs" / "collection_absth_20261221" / "progress.json"
    try:
        prog = json.loads(prog_path.read_text(encoding="utf-8"))
    except Exception:
        prog = {}
    cw = prog.get("completed_waves") or []
    if cw:
        lines.append("- Волны сбора (фактические даты завершения из progress.json):")
        for w in cw:
            lines.append(f"  - wave {w.get('wave')}: batch `{w.get('batch')}`, finished `{w.get('finished_at')}`, "
                         f"elapsed_sec={w.get('elapsed_sec')}, raw_summary_ok={w.get('ok_count')}/{w.get('total')} "
                         f"(поле ok в run_v10_batch учитывает G1 VALID/DEGRADED и для этого корпуса не является критерием валидности).")
    lines.append(f"- Всего прогонов: {cv['n_runs']}/90; валидных: **{cv['n_valid']}/90**; невалидных: {cv['n_invalid']}.")
    lines.append(f"- schemaVersion: {cv['schemaVersion_counts']}; exit: {cv['exit_counts']}.")
    lines.append(f"- durationSec: min={cv['duration_sec_min']:.1f}, median={cv['duration_sec_median']:.1f}, max={cv['duration_sec_max']:.1f}.")
    lines.append(f"- OOM: {cv['oom_count']}; safety_stop: {cv['safety_stop_count']}; request_errors!=0: {cv['request_errors_nonzero']}; "
                 f"collectionErrors!=0: {cv['collection_errors_nonzero']}; bundle_complete: {cv['bundle_complete_count']}/90.")
    lines.append(f"- G1 status (валидное состояние, не влияет на валидность): {cv['g1_status_counts']}; "
                 f"g1_score_available=1: {cv['g1_score_available']}/90 (при DEGRADED/OLD_GEN без hMaxR/deltaHMin score-поля G1 замаскированы в NaN по B0_new_nan).")
    lines.append(f"- direct source: {cv['direct_source_counts']}.")
    if cv["invalid_runs"]:
        lines.append("- Невалидные прогоны: " + "; ".join(f"{r['sample_id']} ({r['invalid_reasons']})" for r in cv["invalid_runs"]))
    else:
        lines.append("- Невалидных прогонов по телеметрии нет.")
    reruns = prog.get("reruns") or []
    lines.append("")
    lines.append("### Перезапуски и инциденты")
    lines.append("")
    lines.append("- Первичные прогоны 7 волн: все 90 сценариев имели exit=0, schemaVersion=2, request_errors=0, без OOM/safety_stop. "
                 "По результатам валидации сигналов/ориентиров были выявлены и перезапущены 6 сценариев (подробно ниже); "
                 "остальные 84 сценария не перезапускались.")
    lines.append("- `HeapBenign02` и `HeapBenign03` (первичная волна 1): пик heap выше ориентира 400 MiB (460.6 и 440.5 MiB), "
                 "у HB02 также oldGen late slope 3.22 MiB/min, из-за накопления old-gen мусора от вытесняемых крупных значений кэша/кольца "
                 "(safety-stop/OOM не было). Перезапущены с `AbsthHeapSafeMech`: вставка нового значения каждый 8-й запрос, кэш/кольцо 8 MiB; "
                 "новые пики heap 318.8 и 317.7 MiB, late slope 0.64 и 0.54 MiB/min.")
    lines.append("- `HeapBenign10` (первичная волна 2): пик heap 405.4 MiB > 400 MiB (фиксированный пул 48 x 1 MiB в G1-регионах занимал ~96 MiB old gen). "
                 "Перезапущен с poolCount=32; новый пик heap 373.6 MiB, late slope 0.03 MiB/min.")
    lines.append("- `HeapBenign09` (первичная волна 2): пик heap 394.5 MiB (<400, но близко к ориентиру); профилактически перезапущен "
                 "с maxMiB=48 (вместо 64); новый пик heap 373.5 MiB, late slope 0.03 MiB/min.")
    lines.append("- `HeapLeak03` (первичная волна 2): композитный сигнал роста heap 20.2 MiB был ниже цели 24-60 MiB (net retained 31.6 MiB из-за "
                 "удержания части объектов G1 в young/survivor); перезапущен с payloadBytes=768; новый сигнал 25.6 MiB (oldGen delta 25.6, live heap delta 25.2), пик heap 322.6 MiB.")
    lines.append("- `HeapLeak08` (первичная волна 3): композитный сигнал роста heap 20.1 MiB был ниже цели 24-60 MiB (sawtooth net retained 36.2 MiB); "
                 "перезапущен с payloadBytes=1280; новый сигнал 32.2 MiB (oldGen delta 28.6, live heap delta 32.2), пик heap 325.1 MiB.")
    lines.append("- Все 6 перезапусков выполнены одним параллельным батчем `col_absth_20261221_rerun1` (6 JVM, 1800 c / 620 c idle / 512m); "
                 "исходные каталоги сохранены в `runs/v10_batches/col_absth_20261221_w01_backup_before_rerun/`, `..._w02_backup_before_rerun/`, "
                 "`..._w03_backup_before_rerun/`; сводки `batch_summary.json` соответствующих волн обновлены только для перезапущенных сценариев.")
    lines.append("- Оркестратор при первом запуске преждевременно счёл процесс-лаунчер wave 1 завершившимся (PID venv-лаунчера), "
                 "но волна 2 не была запущена: проверка числа java-процессов заблокировала старт. Оркестратор был остановлен и "
                 "перезапущен с ожиданием `batch_summary.json` и проверкой только java-процессов; лимит 13 JVM не нарушался.")
    lines.append("- Остаточные процессы после сбора: приложений/коллекторов/оркестратора/монитора не осталось (проверено).")
    if reruns:
        for rr in reruns:
            lines.append(f"- Rerun batch `{rr.get('batch')}` classes={rr.get('classes')} rc={rr.get('rc')} "
                         f"elapsed_sec={rr.get('elapsed_sec')} finished={rr.get('finished_at')}.")
    lines.append("")
    lines.append("## 3. Доминирование нагрузки (фактические load[]/allocRate[])")
    lines.append("")
    lines.append("| Домен | Метрика | min benign | max leak | margin | pass |")
    lines.append("|---|---|---:|---:|---:|---|")
    for dom in ("heap", "metaspace", "native"):
        for name in ("rps", "concurrency", "allocRate_mibps"):
            m = ld["domains"][dom]["metrics"][name]
            lines.append(f"| {dom} | {name} | {m['min_benign']:.4f} | {m['max_leak']:.4f} | "
                         f"{m['min_benign']-m['max_leak']:+.4f} | {'PASS' if m['pass'] else 'FAIL'} |")
    lines.append("")
    lines.append(f"Итог load dominance: **{'PASS' if ld['all_pass'] else 'FAIL'}**.")
    lines.append("")
    lines.append("## 4. Сигналы роста leak и отсутствие устойчивого роста benign")
    lines.append("")
    lines.append("| Группа | n | signal_ok | target_in_range |")
    lines.append("|---|---:|---:|---:|")
    for g, info in sc["by_group"].items():
        lines.append(f"| {g} | {info['n']} | {info['signal_ok']} | {info['target_in_range']} |")
    lines.append("")
    if cv["signal_not_ok"]:
        lines.append("- Сценарии с signal_ok=0: " + "; ".join(f"{r['sample_id']}: {r['signal_note']}" for r in cv["signal_not_ok"]))
    else:
        lines.append("- Все 90 сценариев прошли сигнальные проверки (leak растут в своём домене; benign без устойчивого роста в конце окна).")
    lines.append("")
    lines.append("## 5. Признаки")
    lines.append("")
    lines.append(f"- Строк: {checks['n_rows']}; признаков: {checks['n_features']}; служебных полей: {checks['n_service_fields']}.")
    lines.append(f"- Пересечение service/feature колонок: {checks['service_feature_overlap']}; inf после замены: {checks['inf_count_after_replace']}.")
    lines.append(f"- Группы (domain x label): {checks['group_counts']}.")
    lines.append("")
    lines.append("| Блок | Колонок | Доля NaN |")
    lines.append("|---|---:|---:|")
    for b, cols in blocks.items():
        lines.append(f"| {b} | {len(cols)} | {checks['nan_fraction_by_block'][b]:.4f} |")
    lines.append("")
    lines.append("- Ключевые availability counts:")
    for k in ("g1_score_available_count", "f3_oldgen_delta_available_count", "f3_pairs_valid_positive_count",
              "f4_fullgc_available_count", "f5_old_samples_sufficient_count", "f6_alloc_rate_available_count",
              "f2_complete_unknown_count", "f7_count_complete_unknown_count", "f2_ref_unavailable_count",
              "f2_non_nan_count", "f7_non_nan_count"):
        lines.append(f"  - `{k}` = {checks[k]}")
    lines.append("")
    lines.append("- F4: естественный Full GC не форсировался; если событий нет — `f4_fullgc_retention_ratio=NaN`, `f4_fullgc_available=0`.")
    lines.append("- F5: n>=20 обязательно; иначе NaN и `f5_old_samples_sufficient=0`.")
    lines.append("- F2/F7: только диагностические блоки (`completeness unknown`), не входят в основные матрицы "
                 f"(основных признаков без F2/F7: {feature_columns_info['n_main_features_no_F2_F7']}).")
    lines.append("- G1: применена политика B0_new_nan; raw legacy-значения сохранены в `dataset_legacy_raw_features.csv`.")
    lines.append("- F1/F3 используют JMX OldGen (occupancy_*/Xmx и Before/After G1New oldUsedMiB); рост heap-leak сценариев "
                 "дополнительно виден по live heap после Young GC (`g1new_after_heap_delta_mib` в scenario_summary), "
                 "поскольку G1 может удерживать часть сильных ссылок в young/survivor до порога tenure/переполнения survivor.")
    lines.append("")
    lines.append("## 6. Предупреждения и ограничения")
    lines.append("")
    lines.append("- Full GC не форсировался; естественные Full GC в этом корпусе могут отсутствовать, тогда F4 = NaN и `f4_fullgc_available=0` (это валидное состояние).")
    lines.append("- F5 требует n>=20 сэмплов OldObjectSample; при меньшем числе F5 = NaN, `f5_old_samples_sufficient=0`.")
    lines.append("- F2/F7 зависят от JFR ObjectCountAfterGC; при <2 сопоставимых срезах значения NaN и соответствующие флаги недоступности =1; полнота срезов не подтверждена (`*_complete_unknown=1`).")
    lines.append("- G1 в корпусе часто DEGRADED/OLD_GEN без hMaxR/deltaHMin; score-поля замаскированы в NaN согласно B0_new_nan, `g1_score_available=0`; это не ошибка сбора.")
    lines.append("- 31 колонка полностью NaN: 15 G1 (3 отсутствующих anchor + 12 замаскированных score), 5 meta risk/limit полей (нет risk-объекта), 2 ms max/headroom (metaspace max не задан), 2 NMT (NMT не включён), 1 F4 (нет Full GC), 2 F2 и 4 F7 (нет сопоставимых ObjectCountAfterGC срезов). Это ожидаемая NaN-семантика, а не нули.")
    lines.append("- HeapLeak01: измеренный прирост JMX OldGen 65.5 MiB немного выше верхней цели 60 MiB (net payload 47.5 MiB + шум промоушена G1); сигнал положительный, пик heap 362.7 MiB < 400 MiB (оставлен без перезапуска).")
    lines.append("")
    lines.append("## 7. Файлы")
    lines.append("")
    lines.append("- Java-пакет: `доказательство/java/src/apps/a_bullet_straight_to_the_heart_controlling_stake/`")
    lines.append("- Манифест/README: `доказательство/a_bullet_straight_to_the_heart_controlling_stake/{manifest.json,README.md}`")
    lines.append("- Телеметрия: `доказательство/runs/v10_batches/col_absth_20261221_w01..w07/`; лог/прогресс: `доказательство/runs/collection_absth_20261221/`")
    lines.append("- Признаки: `ml-research/data/absth_controlling_stake_20261221/` (dataset_all_features.csv, dataset_service_fields.csv, "
                 "dataset_legacy_raw_features.csv, feature_columns.json, dataset_checks.json, build_diagnostics.csv, scenario_summary.csv, "
                 "collection_validation.json, load_dominance_checks.json, signal_checks.json)")
    lines.append("- Таблицы отчёта: `ml-research/reports/tables/absth_controlling_stake_20261221/`")
    lines.append("")
    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
