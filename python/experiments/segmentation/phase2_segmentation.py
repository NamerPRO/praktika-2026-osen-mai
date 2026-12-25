"""Phase 2 - change-point detection experiments and Theil-Sen segment features.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase2_segmentation.py
"""
from __future__ import annotations

import json
import sys
import time
from collections import Counter
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import adjusted_rand_score

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from features.fingerprint import build_segment_features  # noqa: E402
from ingestion import FIGURES_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir, load_all_runs  # noqa: E402
from preprocessing import MIN_POINTS_FOR_SEGMENTATION, prepare_window_series  # noqa: E402
from segmentation import (  # noqa: E402
    DEFAULT_CONFIG,
    SegmentationConfig,
    approximation_error,
    bkps_to_ranges,
    segment_series,
)
from segmentation.changepoints import InsufficientDataError  # noqa: E402
from visualization import plot_segmentation_window  # noqa: E402

P2_TABLES = ensure_dir(TABLES_DIR / "phase2")
P2_FIGS = ensure_dir(FIGURES_DIR / "phase2")
SEG_PLOTS = ensure_dir(P2_FIGS / "segmentation")


def partition_labels(ranges: list[tuple[int, int]], n: int) -> np.ndarray:
    lab = np.zeros(n, dtype=int)
    for k, (a, b) in enumerate(ranges):
        lab[a:b] = k
    return lab


def ari(ranges_a: list[tuple[int, int]], ranges_b: list[tuple[int, int]], n: int) -> float:
    return float(adjusted_rand_score(partition_labels(ranges_a, n), partition_labels(ranges_b, n)))


def main() -> None:
    ensure_dir(PROCESSED_DIR)
    runs = load_all_runs()
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    man_by_id = manifest.set_index("sample_id").to_dict(orient="index")

    prepared: dict[str, dict] = {}
    for r in runs:
        ex = r.extraction
        ps = prepare_window_series(ex.series, r.recording["start_sec"], r.recording["end_sec"])
        prepared[r.sample_id] = {"run": r, "prep": ps}
    n_usable = sum(1 for v in prepared.values() if v["prep"].is_usable)
    print(f"Prepared {len(prepared)} windows, usable={n_usable}")

    # ------------------------------------------------------------------
    # 1. Default segmentation, features, plots
    # ------------------------------------------------------------------
    results_rows: list[dict] = []
    segment_rows: list[dict] = []
    timeseries_rows: list[dict] = []
    default_ranges: dict[str, list[tuple[int, int]]] = {}

    t0 = time.perf_counter()
    for idx, (sid, obj) in enumerate(prepared.items()):
        r = obj["run"]
        ps = obj["prep"]
        mrow = man_by_id[sid]
        if not ps.is_usable:
            results_rows.append(
                {
                    "sample_id": sid,
                    "scenario_id": r.scenario_id,
                    "run_id": r.run_id,
                    "label": r.label,
                    "label_name": r.label_name,
                    "family": mrow["family"],
                    "source_group": r.source_group,
                    "scenario_class": mrow["scenario_class"],
                    "n_points": ps.n_points,
                    "window_duration_s": ps.window_duration_s,
                    "usable": False,
                    "data_quality": "INSUFFICIENT_OR_INVALID_SERIES",
                    "quality_flags": ";".join(ps.quality_flags),
                    "ambiguity_flags": mrow["ambiguity_flags"],
                }
            )
            continue
        bkps, ranges = segment_series(ps.t_rel_s, ps.heap_mib, DEFAULT_CONFIG)
        default_ranges[sid] = ranges
        segs = build_segment_features(ps.t_rel_s, ps.heap_mib, ranges, ps.window_duration_s)
        err_ols = approximation_error(ps.t_rel_s, ps.heap_mib, ranges, fit="ols")
        err_ts = approximation_error(ps.t_rel_s, ps.heap_mib, ranges, fit="theil_sen")
        boundaries_time_s = [
            (segs[j - 1].t_partition_end_s if j > 0 else 0.0) for j in range(1, len(segs) + 1)
        ]
        results_rows.append(
            {
                "sample_id": sid,
                "scenario_id": r.scenario_id,
                "run_id": r.run_id,
                "label": r.label,
                "label_name": r.label_name,
                "family": mrow["family"],
                "source_group": r.source_group,
                "scenario_class": mrow["scenario_class"],
                "n_points": ps.n_points,
                "window_duration_s": ps.window_duration_s,
                "usable": True,
                "data_quality": "OK_PHASE2",
                "quality_flags": ";".join(ps.quality_flags),
                "ambiguity_flags": mrow["ambiguity_flags"],
                "method": DEFAULT_CONFIG.method,
                "cost_model": DEFAULT_CONFIG.cost_model,
                "penalty": DEFAULT_CONFIG.penalty,
                "min_size": DEFAULT_CONFIG.min_size,
                "jump": DEFAULT_CONFIG.jump,
                "standardize": DEFAULT_CONFIG.standardize,
                "heap_scale_floor_mib": DEFAULT_CONFIG.heap_scale_floor_mib,
                "n_segments": int(len(segs)),
                "boundaries_idx_json": json.dumps(bkps),
                "boundaries_partition_time_s_json": json.dumps(
                    [round(float(segs[j].t_partition_end_s), 6) for j in range(len(segs) - 1)]
                ),
                "approximation_sse": err_ols["sse"],
                "approximation_rmse_mib": err_ols["rmse_mib"],
                "approximation_mae_mib": err_ols["mae_mib"],
                "approximation_r2": err_ols["r2"],
                "approximation_normalized_rmse": err_ols["normalized_rmse"],
                "approximation_rmse_theil_sen_mib": err_ts["rmse_mib"],
                "segment_slopes_json": json.dumps([round(s.slope_mib_per_min, 6) for s in segs]),
                "segment_durations_norm_json": json.dumps([round(s.duration_norm, 6) for s in segs]),
                "sum_duration_norm": float(sum(s.duration_norm for s in segs)),
                "first_full_gc_rel_s": float(ps.t_rel_s[0]),
                "last_full_gc_rel_s": float(ps.t_rel_s[-1]),
                "heap_first_mib": float(ps.heap_mib[0]),
                "heap_last_mib": float(ps.heap_mib[-1]),
            }
        )
        for s in segs:
            row = {
                "sample_id": sid,
                "scenario_id": r.scenario_id,
                "run_id": r.run_id,
                "label": r.label,
                "label_name": r.label_name,
                "family": mrow["family"],
                "source_group": r.source_group,
                "scenario_class": mrow["scenario_class"],
                "window_duration_s": ps.window_duration_s,
            }
            row.update(s.as_dict())
            segment_rows.append(row)
        # long-format raw series with segment assignment
        seg_assign = np.empty(ps.n_points, dtype=int)
        for k, (a, b) in enumerate(ranges):
            seg_assign[a:b] = k
        for i in range(ps.n_points):
            timeseries_rows.append(
                {
                    "sample_id": sid,
                    "scenario_id": r.scenario_id,
                    "run_id": r.run_id,
                    "label": r.label,
                    "point_index": i,
                    "t_abs": float(ps.t_abs[i]),
                    "t_rel_s": float(ps.t_rel_s[i]),
                    "t_rel_min": float(ps.t_rel_s[i] / 60.0),
                    "heap_mib": float(ps.heap_mib[i]),
                    "segment_index": int(seg_assign[i]),
                    "data_quality": "OK_PHASE2",
                    "quality_flags": ";".join(ps.quality_flags),
                    "ambiguity_flags": mrow["ambiguity_flags"],
                }
            )
        # per-window visualisation
        plot_segmentation_window(
            sample_id=sid,
            label_name=r.label_name,
            t_rel_s=ps.t_rel_s,
            heap_mib=ps.heap_mib,
            segments=segs,
            rmse_ols_mib=float(err_ols["rmse_mib"]),
            output_path=SEG_PLOTS / f"{sid}.png",
            subtitle=(
                f"{r.source_group} / {mrow['scenario_class']} | "
                f"PELT CostLinear, pen={DEFAULT_CONFIG.penalty}, min_size={DEFAULT_CONFIG.min_size}, "
                f"scale_floor={DEFAULT_CONFIG.heap_scale_floor_mib} MiB, heap standardized, actual time"
            ),
        )
        if (idx + 1) % 20 == 0:
            print(f"  segmented+plotted {idx + 1}/{len(prepared)}")
    print(f"Default segmentation finished in {time.perf_counter() - t0:.1f}s")

    results = pd.DataFrame(results_rows)
    segments_df = pd.DataFrame(segment_rows)
    timeseries = pd.DataFrame(timeseries_rows)
    results.to_csv(PROCESSED_DIR / "segmentation_results.csv", index=False)
    results.to_parquet(PROCESSED_DIR / "segmentation_results.parquet", index=False)
    segments_df.to_csv(PROCESSED_DIR / "segments.csv", index=False)
    segments_df.to_parquet(PROCESSED_DIR / "segments.parquet", index=False)
    timeseries.to_parquet(PROCESSED_DIR / "windows_timeseries.parquet", index=False)
    timeseries.to_csv(PROCESSED_DIR / "windows_timeseries.csv", index=False)
    results.to_csv(P2_TABLES / "segmentation_results.csv", index=False)
    segments_df.to_csv(P2_TABLES / "segments.csv", index=False)

    # ------------------------------------------------------------------
    # 2. Method comparison: PELT vs BinSeg vs BottomUp vs L2 contrast
    # ------------------------------------------------------------------
    method_specs = [
        ("pelt_linear", SegmentationConfig(method="pelt", cost_model="linear", penalty=0.1, min_size=3)),
        ("binseg_linear", SegmentationConfig(method="binseg", cost_model="linear", penalty=0.1, min_size=3)),
        ("bottomup_linear", SegmentationConfig(method="bottomup", cost_model="linear", penalty=0.1, min_size=3)),
        ("pelt_l2_contrast", SegmentationConfig(method="pelt", cost_model="l2", penalty=10.0, min_size=3)),
    ]
    method_rows: list[dict] = []
    for sid, obj in prepared.items():
        ps = obj["prep"]
        if not ps.is_usable:
            continue
        n = ps.n_points
        base_ranges = default_ranges[sid]
        for spec_name, cfg in method_specs:
            # For the l2 contrast use a penalty matched to standardized l2 SSE scale:
            # pen=10 is far above typical noise but allows strong mean shifts.
            t_start = time.perf_counter()
            try:
                bk, rg = segment_series(ps.t_rel_s, ps.heap_mib, cfg)
                err = approximation_error(ps.t_rel_s, ps.heap_mib, rg, fit="ols")
                a = ari(base_ranges, rg, n)
                method_rows.append(
                    {
                        "sample_id": sid,
                        "label_name": obj["run"].label_name,
                        "n_points": n,
                        "method_spec": spec_name,
                        "n_segments": len(rg),
                        "ari_vs_default_pelt_linear": a,
                        "rmse_ols_mib": err["rmse_mib"],
                        "r2_ols": err["r2"],
                        "runtime_s": time.perf_counter() - t_start,
                        "error": "",
                    }
                )
            except Exception as exc:  # pragma: no cover
                method_rows.append(
                    {
                        "sample_id": sid,
                        "label_name": obj["run"].label_name,
                        "n_points": n,
                        "method_spec": spec_name,
                        "n_segments": np.nan,
                        "ari_vs_default_pelt_linear": np.nan,
                        "rmse_ols_mib": np.nan,
                        "r2_ols": np.nan,
                        "runtime_s": time.perf_counter() - t_start,
                        "error": repr(exc),
                    }
                )
    method_df = pd.DataFrame(method_rows)
    method_df.to_csv(P2_TABLES / "method_comparison_per_window.csv", index=False)
    method_summary = (
        method_df.groupby("method_spec")
        .agg(
            n_windows=("sample_id", "count"),
            mean_segments=("n_segments", "mean"),
            median_segments=("n_segments", "median"),
            max_segments=("n_segments", "max"),
            mean_ari_vs_pelt=("ari_vs_default_pelt_linear", "mean"),
            frac_identical_partition=("ari_vs_default_pelt_linear", lambda s: float((s >= 0.999999).mean())),
            mean_rmse_mib=("rmse_ols_mib", "mean"),
            total_runtime_s=("runtime_s", "sum"),
            n_errors=("error", lambda s: int((s != "").sum())),
        )
        .reset_index()
    )
    method_summary.to_csv(P2_TABLES / "method_comparison_summary.csv", index=False)
    print("\nMethod comparison summary:")
    print(method_summary.to_string(index=False))

    # ------------------------------------------------------------------
    # 3. Penalty sweep and min_size sweep
    # ------------------------------------------------------------------
    ordinary_ids = [sid for sid, o in prepared.items() if o["prep"].is_usable and o["prep"].n_points <= 40]
    dense_ids = [sid for sid, o in prepared.items() if o["prep"].is_usable and o["prep"].n_points > 40]
    penalties = [0.02, 0.05, 0.08, 0.1, 0.15, 0.2, 0.3, 0.5, 1.0]
    pen_rows = []
    for pen in penalties:
        cfg = SegmentationConfig(method="pelt", cost_model="linear", penalty=pen, min_size=3)
        counts, aris, rmses = [], [], []
        dense_counts = {}
        for sid, obj in prepared.items():
            ps = obj["prep"]
            if not ps.is_usable:
                continue
            _, rg = segment_series(ps.t_rel_s, ps.heap_mib, cfg)
            counts.append(len(rg))
            rmses.append(approximation_error(ps.t_rel_s, ps.heap_mib, rg)["rmse_mib"])
            aris.append(ari(default_ranges[sid], rg, ps.n_points))
            if sid in dense_ids:
                dense_counts[sid] = len(rg)
        # evaluate separately for non-dense windows for distribution clarity
        counts_ord = []
        for sid in ordinary_ids:
            o = prepared[sid]
            _, rg = segment_series(o["prep"].t_rel_s, o["prep"].heap_mib, cfg)
            counts_ord.append(len(rg))
        counts_ord = np.array(counts_ord)
        pen_rows.append(
            {
                "penalty": pen,
                "mean_segments_all": float(np.mean(counts)),
                "median_segments_all": float(np.median(counts)),
                "max_segments_all": int(np.max(counts)),
                "mean_segments_non_dense": float(counts_ord.mean()),
                "median_segments_non_dense": float(np.median(counts_ord)),
                "p95_segments_non_dense": float(np.quantile(counts_ord, 0.95)),
                "max_segments_non_dense": int(counts_ord.max()),
                "n_non_dense_gt_8": int((counts_ord > 8).sum()),
                "n_windows_gt_8_all": int(sum(c > 8 for c in counts)),
                "n_windows_gt_12_all": int(sum(c > 12 for c in counts)),
                "mean_ari_vs_default_pen0.1": float(np.mean(aris)),
                "frac_same_partition_vs_default": float(np.mean(np.array(aris) >= 0.999999)),
                "mean_rmse_ols_mib": float(np.mean(rmses)),
                "seg_count_distribution_non_dense": json.dumps(
                    {str(k): int(v) for k, v in sorted(Counter(counts_ord.tolist()).items())}
                ),
                "dense_window_segments": json.dumps(dense_counts),
            }
        )
    pen_df = pd.DataFrame(pen_rows)
    pen_df.to_csv(P2_TABLES / "penalty_sweep.csv", index=False)
    print("\nPenalty sweep:")
    print(pen_df[["penalty", "mean_segments_all", "max_segments_all", "mean_segments_non_dense", "max_segments_non_dense", "mean_ari_vs_default_pen0.1", "mean_rmse_ols_mib"]].to_string(index=False))

    ms_rows = []
    for ms in [2, 3, 4, 5]:
        cfg = SegmentationConfig(method="pelt", cost_model="linear", penalty=0.1, min_size=ms)
        counts_ord, aris = [], []
        dense_counts = {}
        for sid in ordinary_ids:
            o = prepared[sid]
            try:
                _, rg = segment_series(o["prep"].t_rel_s, o["prep"].heap_mib, cfg)
            except InsufficientDataError:
                continue
            counts_ord.append(len(rg))
            aris.append(ari(default_ranges[sid], rg, o["prep"].n_points))
        for sid in dense_ids:
            o = prepared[sid]
            _, rg = segment_series(o["prep"].t_rel_s, o["prep"].heap_mib, cfg)
            dense_counts[sid] = len(rg)
        counts_ord = np.array(counts_ord)
        ms_rows.append(
            {
                "min_size": ms,
                "mean_segments_non_dense": float(counts_ord.mean()),
                "median_segments_non_dense": float(np.median(counts_ord)),
                "max_segments_non_dense": int(counts_ord.max()),
                "n_non_dense_gt_8": int((counts_ord > 8).sum()),
                "mean_ari_vs_min_size_3": float(np.mean(aris)),
                "frac_same_as_min_size_3": float(np.mean(np.array(aris) >= 0.999999)),
                "seg_count_distribution_non_dense": json.dumps(
                    {str(k): int(v) for k, v in sorted(Counter(counts_ord.tolist()).items())}
                ),
                "dense_window_segments": json.dumps(dense_counts),
            }
        )
    ms_df = pd.DataFrame(ms_rows)
    ms_df.to_csv(P2_TABLES / "min_size_sweep.csv", index=False)
    print("\nmin_size sweep:")
    print(ms_df[["min_size", "mean_segments_non_dense", "max_segments_non_dense", "mean_ari_vs_min_size_3", "frac_same_as_min_size_3"]].to_string(index=False))

    # heap standardisation absolute floor sweep (stability of flat windows)
    floor_rows = []
    for floor in [0.0, 0.5, 1.0, 2.0, 4.0]:
        cfg = replace(DEFAULT_CONFIG, heap_scale_floor_mib=floor)
        counts_non_dense, aris, rmses = [], [], []
        dense_counts = {}
        for sid, obj in prepared.items():
            ps = obj["prep"]
            if not ps.is_usable:
                continue
            _, rg = segment_series(ps.t_rel_s, ps.heap_mib, cfg)
            if sid in dense_ids:
                dense_counts[sid] = len(rg)
            else:
                counts_non_dense.append(len(rg))
                aris.append(ari(default_ranges[sid], rg, ps.n_points))
                rmses.append(approximation_error(ps.t_rel_s, ps.heap_mib, rg)["rmse_mib"])
        ca = np.array(counts_non_dense)
        floor_rows.append(
            {
                "heap_scale_floor_mib": floor,
                "mean_segments_non_dense": float(ca.mean()),
                "median_segments_non_dense": float(np.median(ca)),
                "max_segments_non_dense": int(ca.max()),
                "n_single_segment_non_dense": int((ca == 1).sum()),
                "mean_ari_vs_floor2": float(np.mean(aris)),
                "frac_same_as_floor2": float(np.mean(np.array(aris) >= 0.999999)),
                "mean_rmse_ols_mib": float(np.mean(rmses)),
                "seg_count_distribution_non_dense": json.dumps(
                    {str(k): int(v) for k, v in sorted(Counter(ca.tolist()).items())}
                ),
                "dense_window_segments": json.dumps(dense_counts),
            }
        )
    floor_df = pd.DataFrame(floor_rows)
    floor_df.to_csv(P2_TABLES / "heap_scale_floor_sweep.csv", index=False)
    print("\nheap scale floor sweep:")
    print(floor_df[["heap_scale_floor_mib", "mean_segments_non_dense", "max_segments_non_dense", "n_single_segment_non_dense", "mean_ari_vs_floor2", "mean_rmse_ols_mib"]].to_string(index=False))

    # ------------------------------------------------------------------
    # 4. Penalty perturbation stability
    # ------------------------------------------------------------------
    pert_rows = []
    for factor in [0.5, 0.8, 0.9, 1.1, 1.25, 2.0]:
        pen = 0.1 * factor
        cfg = SegmentationConfig(method="pelt", cost_model="linear", penalty=pen, min_size=3)
        aris_ord, count_changes = [], []
        for sid in ordinary_ids:
            o = prepared[sid]
            _, rg = segment_series(o["prep"].t_rel_s, o["prep"].heap_mib, cfg)
            aris_ord.append(ari(default_ranges[sid], rg, o["prep"].n_points))
            count_changes.append(len(rg) - len(default_ranges[sid]))
        pert_rows.append(
            {
                "penalty_factor": factor,
                "penalty": pen,
                "mean_ari_vs_default_non_dense": float(np.mean(aris_ord)),
                "median_ari_vs_default_non_dense": float(np.median(aris_ord)),
                "frac_exact_same_partition": float(np.mean(np.array(aris_ord) >= 0.999999)),
                "mean_segment_count_change": float(np.mean(count_changes)),
                "n_windows_count_changed": int(np.sum(np.array(count_changes) != 0)),
            }
        )
    pert_df = pd.DataFrame(pert_rows)
    pert_df.to_csv(P2_TABLES / "penalty_perturbation_stability.csv", index=False)

    # ------------------------------------------------------------------
    # 5. Noise sensitivity (Gaussian noise added to real non-dense windows)
    # ------------------------------------------------------------------
    rng = np.random.default_rng(12345)
    noise_levels = [0.005, 0.01, 0.02, 0.05]
    noise_rows = []
    for sid in ordinary_ids:
        o = prepared[sid]
        ps = o["prep"]
        y = ps.heap_mib
        sd = float(np.std(y))
        if sd <= 1e-12:
            continue
        for rel in noise_levels:
            for rep in range(3):
                y_noisy = y + rng.normal(0.0, rel * sd, size=len(y))
                _, rg = segment_series(ps.t_rel_s, y_noisy, DEFAULT_CONFIG)
                noise_rows.append(
                    {
                        "sample_id": sid,
                        "label_name": o["run"].label_name,
                        "noise_rel_std": rel,
                        "rep": rep,
                        "n_segments_noisy": len(rg),
                        "n_segments_clean": len(default_ranges[sid]),
                        "ari_vs_clean": ari(default_ranges[sid], rg, ps.n_points),
                        "exact_same_partition": bool(ari(default_ranges[sid], rg, ps.n_points) >= 0.999999),
                    }
                )
    noise_df = pd.DataFrame(noise_rows)
    noise_df.to_csv(P2_TABLES / "noise_sensitivity_per_sample.csv", index=False)
    noise_summary = (
        noise_df.groupby("noise_rel_std")
        .agg(
            n_trials=("sample_id", "count"),
            mean_ari_vs_clean=("ari_vs_clean", "mean"),
            median_ari_vs_clean=("ari_vs_clean", "median"),
            frac_exact_same=("exact_same_partition", "mean"),
            mean_segment_count_noisy=("n_segments_noisy", "mean"),
            mean_segment_count_change=("n_segments_noisy", lambda s: float(s.mean() - noise_df.loc[s.index, "n_segments_clean"].mean())),
            max_segments_noisy=("n_segments_noisy", "max"),
        )
        .reset_index()
    )
    noise_summary.to_csv(P2_TABLES / "noise_sensitivity_summary.csv", index=False)
    print("\nNoise sensitivity summary:")
    print(noise_summary.to_string(index=False))

    # ------------------------------------------------------------------
    # 6. Small slope-change sensitivity (synthetic, known change point)
    # ------------------------------------------------------------------
    rng = np.random.default_rng(777)
    n_pts = 15
    t_synth = np.linspace(100.0, 1780.0, n_pts)  # seconds, typical spacing
    x_min = t_synth / 60.0
    base_slope = 1.0
    change_slope = base_slope + 0.0
    noise_sigma = 0.05  # MiB, typical small noise
    deltas = [0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.4, 0.5, 0.75, 1.0]
    small_rows = []
    for delta in deltas:
        for rep in range(100):
            y = base_slope * x_min + rng.normal(0, noise_sigma, n_pts)
            y[8:] += delta * (x_min[8:] - x_min[7])
            _, rg = segment_series(t_synth, y, DEFAULT_CONFIG)
            det = len(rg) > 1
            # internal boundary indices are ranges[:-1] ends
            bpts = [r[1] for r in rg[:-1]]
            hit = any(abs(b - 8) <= 1 for b in bpts)
            err = min([abs(b - 8) for b in bpts]) if bpts else np.nan
            small_rows.append(
                {
                    "slope_delta_mib_per_min": delta,
                    "rep": rep,
                    "detected": det,
                    "detected_within_pm1_index": hit,
                    "boundary_index_error": err,
                    "n_segments": len(rg),
                }
            )
    small_df = pd.DataFrame(small_rows)
    small_df.to_csv(P2_TABLES / "small_change_sensitivity_per_trial.csv", index=False)
    small_summary = (
        small_df.groupby("slope_delta_mib_per_min")
        .agg(
            n_trials=("rep", "count"),
            detection_rate_any=("detected", "mean"),
            detection_rate_within_pm1=("detected_within_pm1_index", "mean"),
            mean_segments=("n_segments", "mean"),
            boundary_mae_when_detected=("boundary_index_error", "mean"),
        )
        .reset_index()
    )
    small_summary.to_csv(P2_TABLES / "small_change_sensitivity.csv", index=False)
    print("\nSmall-change sensitivity (synthetic, noise sigma=0.05 MiB):")
    print(small_summary.to_string(index=False))

    # ------------------------------------------------------------------
    # 7. Outlier sensitivity of CostLinear (injected spikes into real windows)
    # ------------------------------------------------------------------
    rng = np.random.default_rng(2024)
    outlier_rows = []
    for sid in ordinary_ids:
        o = prepared[sid]
        ps = o["prep"]
        y = ps.heap_mib
        sd = float(np.std(y))
        if sd <= 1e-12:
            continue
        k_out = max(1, int(round(0.10 * len(y))))
        for rep in range(5):
            y_out = y.copy()
            positions = rng.choice(len(y), size=k_out, replace=False)
            signs = rng.choice([-1.0, 1.0], size=k_out)
            y_out[positions] += signs * rng.uniform(0.5, 1.5, size=k_out) * sd
            _, rg = segment_series(ps.t_rel_s, y_out, DEFAULT_CONFIG)
            outlier_rows.append(
                {
                    "sample_id": sid,
                    "rep": rep,
                    "n_outliers": int(k_out),
                    "n_segments_clean": len(default_ranges[sid]),
                    "n_segments_with_outliers": len(rg),
                    "ari_vs_clean": ari(default_ranges[sid], rg, ps.n_points),
                    "segment_count_change": len(rg) - len(default_ranges[sid]),
                }
            )
    out_df = pd.DataFrame(outlier_rows)
    out_df.to_csv(P2_TABLES / "outlier_sensitivity_per_sample.csv", index=False)
    out_summary = pd.DataFrame(
        [
            {
                "n_windows": int(out_df["sample_id"].nunique()),
                "n_trials": int(len(out_df)),
                "mean_ari_vs_clean": float(out_df["ari_vs_clean"].mean()),
                "median_ari_vs_clean": float(out_df["ari_vs_clean"].median()),
                "frac_exact_same": float((out_df["ari_vs_clean"] >= 0.999999).mean()),
                "mean_segment_count_change": float(out_df["segment_count_change"].mean()),
                "mean_segments_with_outliers": float(out_df["n_segments_with_outliers"].mean()),
            }
        ]
    )
    out_summary.to_csv(P2_TABLES / "outlier_sensitivity_summary.csv", index=False)
    print("\nOutlier sensitivity summary:")
    print(out_summary.to_string(index=False))

    # ------------------------------------------------------------------
    # 8. Figures
    # ------------------------------------------------------------------
    plt.rcParams.update({"figure.dpi": 120, "font.size": 9})
    usable_res = results[results["usable"] == True]

    # segment count distribution
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    for ax, title, sub in [
        (axes[0], "All 160 windows", usable_res),
        (axes[1], "Non-dense windows (n<=40)", usable_res[usable_res["n_points"] <= 40]),
    ]:
        b = sub.loc[sub.label == 0, "n_segments"].value_counts().sort_index()
        l = sub.loc[sub.label == 1, "n_segments"].value_counts().sort_index()
        idxs = sorted(set(b.index) | set(l.index))
        xs = np.arange(len(idxs))
        ax.bar(xs - 0.2, [b.get(i, 0) for i in idxs], width=0.4, label="benign", color="#4c78a8")
        ax.bar(xs + 0.2, [l.get(i, 0) for i in idxs], width=0.4, label="leak", color="#e45756")
        ax.set_xticks(xs)
        ax.set_xticklabels([str(i) for i in idxs])
        ax.set_xlabel("number of segments N")
        ax.set_ylabel("windows")
        ax.set_title(title)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(P2_FIGS / "segment_count_distribution.png")
    plt.close()

    # penalty sweep
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.6))
    axes[0].plot(pen_df["penalty"], pen_df["mean_segments_non_dense"], marker="o", label="non-dense mean")
    axes[0].plot(pen_df["penalty"], pen_df["max_segments_non_dense"], marker="s", label="non-dense max")
    axes[0].plot(pen_df["penalty"], pen_df["mean_segments_all"], marker="^", label="all mean")
    axes[0].set_xscale("log")
    axes[0].set_xlabel("PELT penalty (standardized SSE units)")
    axes[0].set_ylabel("segments")
    axes[0].set_title("Segment count vs penalty")
    axes[0].axvline(0.1, color="gray", ls="--", lw=0.8)
    axes[0].legend(fontsize=7)
    axes[0].grid(alpha=0.25)
    axes[1].plot(pen_df["penalty"], pen_df["mean_rmse_ols_mib"], marker="o", color="#e45756")
    axes[1].set_xscale("log")
    axes[1].set_xlabel("PELT penalty")
    axes[1].set_ylabel("mean in-segment OLS RMSE, MiB")
    axes[1].set_title("Approximation error vs penalty")
    axes[1].axvline(0.1, color="gray", ls="--", lw=0.8)
    axes[1].grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(P2_FIGS / "penalty_sweep.png")
    plt.close()

    # method comparison bar
    fig, ax = plt.subplots(figsize=(8, 3.6))
    ms_plot = method_summary.set_index("method_spec").loc[
        ["pelt_linear", "binseg_linear", "bottomup_linear", "pelt_l2_contrast"]
    ]
    ax.bar(np.arange(len(ms_plot)) - 0.2, ms_plot["mean_segments"], width=0.4, label="mean N", color="#4c78a8")
    ax.bar(np.arange(len(ms_plot)) + 0.2, ms_plot["mean_rmse_mib"], width=0.4, label="mean OLS RMSE (MiB)", color="#f58518")
    ax.set_xticks(np.arange(len(ms_plot)))
    ax.set_xticklabels(ms_plot.index, rotation=15)
    ax.set_title("Segmentation methods / cost models")
    ax.legend(fontsize=8)
    ax.grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(P2_FIGS / "method_comparison.png")
    plt.close()

    # noise sensitivity
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(noise_summary["noise_rel_std"] * 100, noise_summary["mean_ari_vs_clean"], marker="o", label="mean ARI vs clean")
    ax.plot(noise_summary["noise_rel_std"] * 100, noise_summary["frac_exact_same"], marker="s", label="fraction identical partition")
    ax.set_xlabel("added Gaussian noise, % of window std")
    ax.set_ylabel("stability vs clean segmentation")
    ax.set_ylim(0, 1.02)
    ax.set_title("Noise sensitivity of PELT CostLinear (non-dense windows)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(P2_FIGS / "noise_sensitivity.png")
    plt.close()

    # small change sensitivity
    fig, ax = plt.subplots(figsize=(7, 3.6))
    ax.plot(small_summary["slope_delta_mib_per_min"], small_summary["detection_rate_any"], marker="o", label="any break")
    ax.plot(small_summary["slope_delta_mib_per_min"], small_summary["detection_rate_within_pm1"], marker="s", label="break within ±1 index")
    ax.set_xlabel("slope change delta, MiB/min")
    ax.set_ylabel("detection rate")
    ax.set_ylim(-0.02, 1.02)
    ax.set_title("Sensitivity to small slope changes (synthetic, noise 0.05 MiB)")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(P2_FIGS / "small_change_sensitivity.png")
    plt.close()

    # outlier sensitivity
    fig, ax = plt.subplots(figsize=(6.5, 3.6))
    ax.hist(out_df["ari_vs_clean"], bins=np.linspace(0, 1, 21), color="#f58518", alpha=0.8)
    ax.set_xlabel("ARI vs clean segmentation after injecting 10% outliers")
    ax.set_ylabel("trials")
    ax.set_title("CostLinear outlier sensitivity (real non-dense windows)")
    plt.tight_layout()
    plt.savefig(P2_FIGS / "outlier_sensitivity.png")
    plt.close()

    # key stats json
    key = {
        "n_windows_total": int(len(results)),
        "n_windows_segmented": int(len(usable_res)),
        "default_config": DEFAULT_CONFIG.as_dict(),
        "n_segments_distribution_all": {str(k): int(v) for k, v in Counter(usable_res["n_segments"]).items()},
        "n_segments_distribution_non_dense": {
            str(k): int(v)
            for k, v in Counter(usable_res.loc[usable_res.n_points <= 40, "n_segments"]).items()
        },
        "n_segments_by_label": {
            lab: {str(k): int(v) for k, v in Counter(sub["n_segments"]).items()}
            for lab, sub in usable_res.groupby("label_name")
        },
        "max_segments_non_dense": int(usable_res.loc[usable_res.n_points <= 40, "n_segments"].max()),
        "dense_windows_segments": usable_res.loc[
            usable_res.n_points > 40, ["sample_id", "n_points", "n_segments", "approximation_rmse_mib"]
        ].to_dict(orient="records"),
        "mean_rmse_ols_mib": float(usable_res["approximation_rmse_mib"].mean()),
        "sum_duration_norm_min_max": [
            float(usable_res["sum_duration_norm"].min()),
            float(usable_res["sum_duration_norm"].max()),
        ],
    }
    with open(P2_TABLES / "phase2_summary.json", "w", encoding="utf-8") as fh:
        json.dump(key, fh, ensure_ascii=False, indent=2)
    print("\nPhase 2 summary:")
    print(json.dumps(key, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
