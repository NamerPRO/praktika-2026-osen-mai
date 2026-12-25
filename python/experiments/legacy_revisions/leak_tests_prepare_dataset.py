"""Prepare the 84 LEAK_TESTS leak scenarios as an M1 dataset.

Reads the existing completed runs in ``доказательство/LEAK_TESTS/LEAK_*``
(no Java code or scenario is changed), extracts Full-GC After-GC series,
applies M1 segmentation (with K=8 controlled merge when needed), builds
A2/B2/C2/D fingerprints and extracts analytic G1/G2/G3/Q/F features from the
existing result.json.

LEAK_048 has only 5 Full-GC points (< 6 needed by M1); it is kept with an
explicit single-segment OLS fallback and data_quality=SHORT_M1_SINGLE_SEGMENT
so all 84 leak scenarios are represented.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/leak_tests_prepare_dataset.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from features.fingerprint_v2 import feature_column_names_v2, fingerprint_v2_vectors  # noqa: E402
from features.m1_fingerprint import merge_segments_to_k  # noqa: E402
from ingestion import ensure_dir  # noqa: E402
from ingestion.load_corpus import extract_full_gc_series  # noqa: E402
from ingestion.paths import PROJECT_ROOT  # noqa: E402
from preprocessing.timeseries import prepare_window_series  # noqa: E402
from segmentation.attempt2 import SegmentV2  # noqa: E402
from segmentation.m1 import DEFAULT_M1_CONFIG, segment_window_m1  # noqa: E402

LEAK_ROOT = PROJECT_ROOT.parent / "proof" / "LEAK_TESTS"
OUT_DIR = ensure_dir(ROOT / "data" / "leak_tests")
K = 8


def single_segment_fallback(t_rel_s: np.ndarray, y: np.ndarray, duration_s: float) -> SegmentV2:
    """OLS single-segment fingerprint for windows shorter than M1 minimum (6 points)."""
    t_min = t_rel_s / 60.0
    X = np.c_[t_min, np.ones_like(t_min)]
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    slope, intercept = float(beta[0]), float(beta[1])
    rmse = float(np.sqrt(np.mean((y - (slope * t_min + intercept)) ** 2)))
    typ = "plateau" if abs(slope) < 1e-6 else "linear"
    T = float(duration_s)
    return SegmentV2(
        index=0, start_idx=0, end_idx=int(len(y)), n_points=int(len(y)),
        segment_type=typ, slope_mib_per_min=slope, intercept_mib=intercept,
        t_start_s=0.0, t_end_s=T, duration_s=T, duration_norm=1.0,
        heap_start_fit_mib=float(intercept), heap_end_fit_mib=float(slope * (T / 60.0) + intercept),
        heap_start_obs_mib=float(y[0]), heap_end_obs_mib=float(y[-1]),
        heap_start_inlier_mib=float(y[0]), heap_end_inlier_mib=float(y[-1]),
        inlier_start_idx=0, inlier_end_idx=int(len(y) - 1),
        heap_min_obs_mib=float(np.min(y)), heap_max_obs_mib=float(np.max(y)),
        osc_low_mib=float("nan"), osc_high_mib=float("nan"),
        robust_rmse_mib=rmse, n_outliers=0,
        original_indices=tuple(range(len(y))),
    )


def main() -> None:
    run_dirs = sorted(p for p in LEAK_ROOT.iterdir() if p.is_dir() and p.name.startswith("LEAK_"))
    assert len(run_dirs) == 84, len(run_dirs)
    manifest = pd.read_csv(LEAK_ROOT / "manifest.csv").set_index("scenario_id")

    series_rows, results_rows, segments_rows, analytic_rows, service_rows = [], [], [], [], []
    merge_logs = []
    variant_frames = {v: [] for v in ["A2", "B2", "C2", "D"]}
    valid_sids = []
    missing = []
    for run_dir in run_dirs:
        sid = run_dir.name
        need = ["result.json", "bundle.json", "metadata.json", "info.json"]
        if not all((run_dir / f).exists() for f in need):
            missing.append(sid)
            continue
        info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
        meta = json.loads((run_dir / "metadata.json").read_text(encoding="utf-8"))
        bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        result = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        rec = bundle["recording"]
        start_sec, end_sec = float(rec["startSec"]), float(rec["endSec"])
        duration = end_sec - start_sec
        extraction = extract_full_gc_series(bundle)
        prepared = prepare_window_series(extraction.series, start_sec, end_sec)
        t_abs, t_rel, heap = prepared.t_abs, prepared.t_rel_s, prepared.heap_mib
        n_points = int(len(heap))
        scenario_class = str(meta.get("scenario_class") or "leak_tests")
        leak_types = meta.get("leak_types")
        if isinstance(leak_types, list):
            leak_types = ";".join(str(x) for x in leak_types)
        domain = meta.get("expected_memory_domain")
        if isinstance(domain, list):
            domain = ";".join(str(x) for x in domain)
        family = scenario_class
        scenario_id = str(meta.get("scenario_id", sid))
        group_key = f"LT_{sid}"

        service = {
            "sample_id": sid, "scenario_id": scenario_id,
            "run_id": str(info.get("run_id", "")), "family": family,
            "label": 1, "K": K, "group_key": group_key,
            "scenario_class": scenario_class, "source_group": "leak_tests",
            "label_name": "leak", "n_points": n_points,
            "window_duration_s": duration, "file_stem": sid,
            "description": str(meta.get("description", "")),
            "leak_types": leak_types or "",
            "memory_domain": domain or "",
            "expected_growth_pattern": str(meta.get("expected_growth_pattern", "")),
            "combination": str(meta.get("combination", "")),
            "quality_flags": ";".join(str(x) for x in prepared.quality_flags),
        }
        for pi in range(n_points):
            series_rows.append({
                "sample_id": sid, "scenario_id": scenario_id, "run_id": service["run_id"],
                "label": 1, "label_name": "leak", "family": family,
                "point_index": pi, "t_abs": float(t_abs[pi]), "t_rel_s": float(t_rel[pi]),
                "t_rel_min": float(t_rel[pi] / 60.0), "heap_mib": float(heap[pi]),
            })
        analytic_rows.append({"sample_id": sid, "label": 1, "label_name": "leak", "family": family, **extract_analytic_features(result)})

        segs = []
        merge_log = []
        if n_points >= 6:
            try:
                segs, diag = segment_window_m1(t_rel, heap, duration, DEFAULT_M1_CONFIG)
                orig_n = len(segs)
                segs_feat = segs
                if orig_n > K:
                    segs_feat, merge_log = merge_segments_to_k(segs, K, t_rel, heap)
                data_quality = "MERGED_DENSE_M1" if len(segs_feat) < orig_n else "OK_M1"
            except Exception as exc:
                print("M1 failed", sid, exc)
                segs = []
        if not segs and n_points >= 3:
            segs = [single_segment_fallback(t_rel, heap, duration)]
            segs_feat = segs
            orig_n = 1
            data_quality = "SHORT_M1_SINGLE_SEGMENT"
        if not segs:
            print("SKIP no series", sid)
            continue
        service["original_segment_count"] = int(orig_n)
        service["merge_count"] = int(orig_n - len(segs_feat))
        service["data_quality"] = data_quality
        service["segment_types"] = ";".join(s.segment_type for s in segs_feat)
        service["sum_duration_norm"] = float(sum(s.duration_norm for s in segs_feat))
        if merge_log:
            merge_logs.append({"sample_id": sid, "K": K, "original_segment_count": int(orig_n), "merge_count": int(len(merge_log)), "merge_log": merge_log})
        results_rows.append({
            "sample_id": sid, "label": 1, "label_name": "leak", "family": family,
            "scenario_class": scenario_class, "source_group": "leak_tests",
            "n_points": n_points, "window_duration_s": duration,
            "heap_start_mib": float(heap[0]), "heap_end_mib": float(heap[-1]),
            "m1_n_segments": int(orig_n),
            "m1_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
            "m1_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
            "m1_all_points_covered": bool(segs[0].start_idx == 0 and segs[-1].end_idx == n_points),
            "m1_rmse_mean_mib": float(np.mean([s.robust_rmse_mib for s in segs])),
            "exceeds_K8": bool(orig_n > K),
            "data_quality": data_quality, "merge_count": int(orig_n - len(segs_feat)),
        })
        for s in segs:
            segments_rows.append({"sample_id": sid, "label": 1, "label_name": "leak", "family": family, **s.as_dict()})
        service_rows.append(service)
        valid_sids.append(sid)
        for v in ["A2", "B2", "C2", "D"]:
            vec = fingerprint_v2_vectors(segs_feat, K, float(heap[0]), float(heap[-1]), v)["x"]
            variant_frames[v].append(dict(zip(feature_column_names_v2(K, v), map(float, vec))))

    if missing:
        raise FileNotFoundError(f"LEAK_TESTS runs missing files: {missing[:10]}")
    assert len(service_rows) == 84, len(service_rows)
    service_df = pd.DataFrame(service_rows)
    series_df = pd.DataFrame(series_rows)
    results_df = pd.DataFrame(results_rows)
    segments_df = pd.DataFrame(segments_rows)
    analytic_df = pd.DataFrame(analytic_rows)
    for c in ANALYTIC_FEATURE_COLUMNS:
        if c not in analytic_df.columns:
            analytic_df[c] = 0.0
    analytic_df = analytic_df.fillna(0.0)

    service_df.to_csv(OUT_DIR / "leak_tests_dataset_service_fields.csv", index=False)
    series_df.to_csv(OUT_DIR / "leak_tests_series.csv", index=False)
    series_df.to_parquet(OUT_DIR / "leak_tests_series.parquet", index=False)
    results_df.to_csv(OUT_DIR / "leak_tests_m1_segmentation_results.csv", index=False)
    segments_df.to_csv(OUT_DIR / "leak_tests_m1_segments.csv", index=False)
    analytic_df.to_csv(OUT_DIR / "leak_tests_analytic_features.csv", index=False)
    analytic_df.to_parquet(OUT_DIR / "leak_tests_analytic_features.parquet", index=False)
    with open(OUT_DIR / "leak_tests_merge_logs_k8.jsonl", "w", encoding="utf-8") as fh:
        for rec in merge_logs:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    suffix = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}
    vinfo = {}
    for v in ["A2", "B2", "C2", "D"]:
        df = pd.concat([service_df.reset_index(drop=True), pd.DataFrame(variant_frames[v])], axis=1)
        fname = f"leak_tests_dataset_{suffix[v]}"
        df.to_csv(OUT_DIR / f"{fname}.csv", index=False)
        df.to_parquet(OUT_DIR / f"{fname}.parquet", index=False)
        vinfo[v] = {"file_base": fname, "n_rows": len(df), "n_features": len(feature_column_names_v2(K, v))}

    checks = {
        "n_scenarios": int(len(service_df)),
        "n_series_rows": int(len(series_df)),
        "n_points_min": int(series_df.groupby("sample_id").size().min()),
        "n_points_max": int(series_df.groupby("sample_id").size().max()),
        "m1_n_segments_distribution": {str(k): int(v) for k, v in results_df["m1_n_segments"].value_counts().sort_index().items()},
        "data_quality_counts": service_df["data_quality"].value_counts().to_dict(),
        "n_merged_dense": int((service_df["merge_count"] > 0).sum()),
        "analytic_no_nan": bool(not analytic_df[ANALYTIC_FEATURE_COLUMNS].isna().any().any()),
        "variants": vinfo,
    }
    (OUT_DIR / "leak_tests_dataset_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in checks.items() if k != "variants"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
