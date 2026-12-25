"""Build the held-out control-test dataset from independent control tests.

Reads the 100 runs produced by control_tests (50 benign / 50 leak), extracts
Full-GC After-GC series exactly like the real corpus, applies M1 segmentation
and builds the same feature variants A2/B2/C2/D plus analytic G1/G2/G3/Q/F
features.  No existing Java code or scenario is modified.

Run after control_tests/runs/<scenario_id>/result.json exist:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/control_tests_prepare_dataset.py
"""
from __future__ import annotations

import argparse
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
from ingestion import FIGURES_DIR, ensure_dir  # noqa: E402
from ingestion.load_corpus import extract_full_gc_series  # noqa: E402
from ingestion.paths import PROJECT_ROOT  # noqa: E402
from preprocessing.timeseries import prepare_window_series  # noqa: E402
from segmentation.attempt2 import SegmentV2  # noqa: E402
from segmentation.m1 import DEFAULT_M1_CONFIG, segment_window_m1  # noqa: E402
from visualization import plot_m1_window  # noqa: E402

CONTROL_ROOT = PROJECT_ROOT / "control_tests"
RUNS_DIR = CONTROL_ROOT / "runs"
OUT_DIR = ensure_dir(ROOT / "data" / "control_test")
SEG_FIG_DIR = ensure_dir(FIGURES_DIR / "control_test" / "segmentation")
K = 8


def seg_from_row(r: pd.Series) -> SegmentV2:
    return SegmentV2(
        index=int(r["segment_index"]), start_idx=int(r["start_idx"]), end_idx=int(r["end_idx"]),
        n_points=int(r["n_points"]), segment_type=str(r["segment_type"]),
        slope_mib_per_min=float(r["slope_mib_per_min"]), intercept_mib=float(r["intercept_mib"]),
        t_start_s=float(r["t_start_s"]), t_end_s=float(r["t_end_s"]),
        duration_s=float(r["duration_s"]), duration_norm=float(r["duration_norm"]),
        heap_start_fit_mib=float(r["heap_start_fit_mib"]), heap_end_fit_mib=float(r["heap_end_fit_mib"]),
        heap_start_obs_mib=float(r["heap_start_obs_mib"]), heap_end_obs_mib=float(r["heap_end_obs_mib"]),
        heap_start_inlier_mib=float(r["heap_start_inlier_mib"]), heap_end_inlier_mib=float(r["heap_end_inlier_mib"]),
        inlier_start_idx=int(r["inlier_start_idx"]), inlier_end_idx=int(r["inlier_end_idx"]),
        heap_min_obs_mib=float(r["heap_min_obs_mib"]), heap_max_obs_mib=float(r["heap_max_obs_mib"]),
        osc_low_mib=float(r["osc_low_mib"]), osc_high_mib=float(r["osc_high_mib"]),
        robust_rmse_mib=float(r["robust_rmse_mib"]), n_outliers=int(r["n_outliers"]),
        original_indices=tuple(range(int(r["start_idx"]), int(r["end_idx"]))),
    )


def _label_of(entry: dict) -> int:
    if "label_binary" in entry and entry["label_binary"] is not None:
        return int(entry["label_binary"])
    if "label" in entry and isinstance(entry["label"], (int, float)):
        return int(entry["label"])
    return 1 if str(entry.get("scenario_type", entry.get("label", ""))).lower() == "leak" else 0


def main() -> None:
    global OUT_DIR, SEG_FIG_DIR
    ap = argparse.ArgumentParser()
    ap.add_argument("--allow-missing", action="store_true")
    ap.add_argument("--out-dir", default="")
    args = ap.parse_args()
    if args.out_dir:
        OUT_DIR = ensure_dir(Path(args.out_dir))
        SEG_FIG_DIR = ensure_dir(OUT_DIR / "figures")
    manifest_path = CONTROL_ROOT / "manifest.json"
    if not manifest_path.exists():
        alt = ROOT / "data" / "control_tests_reconstructed_manifest.json"
        if alt.exists():
            manifest_path = alt
    if not manifest_path.exists():
        raise FileNotFoundError(f"Control manifest not found: {manifest_path}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, list) and len(manifest) == 100, "Expected 100 control scenarios"
    assert sum(_label_of(e) for e in manifest) == 50

    series_rows = []
    results_rows = []
    segments_rows = []
    merge_logs = []
    analytic_rows = []
    control_manifest_rows = []
    missing = []
    invalid = []

    for e in manifest:
        sid = str(e["scenario_id"])
        run_dir = RUNS_DIR / sid
        need = ["result.json", "bundle.json"]
        if not all((run_dir / f).exists() for f in need):
            missing.append(sid)
            continue
        meta = json.loads((run_dir / "result.json").read_text(encoding="utf-8"))
        bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
        result = meta
        info = {"run_id": meta.get("runId", "")}
        label = _label_of(e)
        label_name = "leak" if label == 1 else "benign"
        rec = bundle["recording"]
        start_sec, end_sec = float(rec["startSec"]), float(rec["endSec"])
        duration = end_sec - start_sec

        extraction = extract_full_gc_series(bundle)
        df_series = extraction.series
        prepared = prepare_window_series(df_series, start_sec, end_sec)
        t_abs = prepared.t_abs
        t_rel = prepared.t_rel_s
        heap = prepared.heap_mib
        n_points = int(len(heap))
        scenario_class = str(e.get("scenario_class") or meta.get("scenarioClass") or "control_unknown")
        family = str(e.get("family") or scenario_class.split(".")[0] or "control_unknown")
        memory_domain = e.get("expected_memory_domain", e.get("memory_domain"))
        if isinstance(memory_domain, list):
            memory_domain = ";".join(str(x) for x in memory_domain)
        memory_domain = str(memory_domain or "")
        service = {
            "sample_id": sid,
            "scenario_id": str(meta.get("scenarioId", sid)),
            "run_id": str(info.get("run_id", "")),
            "family": family,
            "label": label,
            "K": K,
            "original_segment_count": np.nan,
            "merge_count": 0,
            "data_quality": "OK_M1" if prepared.is_usable else "UNUSABLE",
            "group_key": scenario_class,
            "scenario_class": scenario_class,
            "source_group": "control_tests",
            "label_name": label_name,
            "n_points": n_points,
            "window_duration_s": duration,
            "file_stem": sid,
            "segment_types": "",
            "sum_duration_norm": np.nan,
            "description": str(e.get("description", "")),
            "memory_domain": memory_domain,
            "expected_growth_pattern": str(e.get("expected_growth_pattern", "")),
            "mechanism": str(e.get("retention_mechanism", e.get("mechanism", ""))),
            "quality_flags": ";".join(prepared.quality_flags),
        }

        # store series
        for pi in range(n_points):
            series_rows.append(
                {
                    "sample_id": sid,
                    "scenario_id": service["scenario_id"],
                    "run_id": service["run_id"],
                    "label": label,
                    "label_name": label_name,
                    "family": family,
                    "point_index": pi,
                    "t_abs": float(t_abs[pi]),
                    "t_rel_s": float(t_rel[pi]),
                    "t_rel_min": float(t_rel[pi] / 60.0),
                    "heap_mib": float(heap[pi]),
                }
            )
        # analytic features
        feat = extract_analytic_features(result)
        analytic_rows.append(
            {
                "sample_id": sid,
                "label": label,
                "label_name": label_name,
                "family": family,
                "scenario_class": scenario_class,
                **feat,
            }
        )

        segs = []
        m1_diag = {}
        if prepared.is_usable:
            try:
                segs, m1_diag = segment_window_m1(t_rel, heap, duration, DEFAULT_M1_CONFIG)
            except Exception as exc:
                invalid.append((sid, f"M1 failed: {exc}"))
                prepared.quality_flags.append("M1_FAILED")
        if segs:
            orig_n = len(segs)
            segs_for_features = segs
            merge_log = []
            if orig_n > K:
                segs_for_features, merge_log = merge_segments_to_k(segs, K, t_rel, heap)
                merge_logs.append(
                    {
                        "sample_id": sid,
                        "K": K,
                        "original_segment_count": orig_n,
                        "merge_count": orig_n - len(segs_for_features),
                        "merge_log": merge_log,
                    }
                )
            service["original_segment_count"] = orig_n
            service["merge_count"] = orig_n - len(segs_for_features)
            service["data_quality"] = "MERGED_DENSE_M1" if service["merge_count"] > 0 else "OK_M1"
            service["segment_types"] = ";".join(s.segment_type for s in segs)
            service["sum_duration_norm"] = float(sum(s.duration_norm for s in segs))
            results_rows.append(
                {
                    "sample_id": sid,
                    "label": label,
                    "label_name": label_name,
                    "family": family,
                    "scenario_class": scenario_class,
                    "source_group": "control_tests",
                    "n_points": n_points,
                    "window_duration_s": duration,
                    "heap_start_mib": float(heap[0]),
                    "heap_end_mib": float(heap[-1]),
                    "m1_n_segments": orig_n,
                    "m1_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
                    "m1_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
                    "m1_all_points_covered": bool(m1_diag.get("all_points_covered", False)),
                    "m1_rmse_mean_mib": float(np.mean([s.robust_rmse_mib for s in segs])),
                    "exceeds_K8": bool(orig_n > K),
                    "data_quality": service["data_quality"],
                    "merge_count": service["merge_count"],
                }
            )
            for s in segs:
                segments_rows.append(
                    {
                        "sample_id": sid,
                        "label": label,
                        "label_name": label_name,
                        "family": family,
                        **s.as_dict(),
                    }
                )
            # plot M1 segmentation (use full M1 segments before K-merge, like real)
            try:
                plot_m1_window(
                    sample_id=sid,
                    label_name=label_name,
                    family=family,
                    t_rel_s=t_rel,
                    heap_mib=heap,
                    segments=segs,
                    output_path=SEG_FIG_DIR / f"{sid}.png",
                    subtitle=(
                        f"M1 control test ({label_name}); n={n_points}; K={len(segs)}; "
                        f"heap {heap[0]:.1f}->{heap[-1]:.1f} MiB"
                    ),
                )
            except Exception:
                pass
        else:
            invalid.append((sid, "no M1 segments"))
            service["original_segment_count"] = 0
        control_manifest_rows.append(service)

    if missing and not args.allow_missing:
        raise FileNotFoundError(f"{len(missing)} control runs missing: {missing[:10]}")
    if missing:
        print(f"WARNING missing {len(missing)} control runs (partial dataset): {missing[:10]}")
    if invalid:
        print("WARNING invalid control runs:", invalid[:10], "count", len(invalid))

    control_manifest = pd.DataFrame(control_manifest_rows)
    series_df = pd.DataFrame(series_rows)
    results_df = pd.DataFrame(results_rows)
    segments_df = pd.DataFrame(segments_rows)
    analytic_df = pd.DataFrame(analytic_rows)
    assert len(control_manifest) == (100 if not args.allow_missing else len(control_manifest))
    assert control_manifest["sample_id"].is_unique

    # Fill analytic missing columns with 0, keep fixed order
    for c in ANALYTIC_FEATURE_COLUMNS:
        if c not in analytic_df.columns:
            analytic_df[c] = 0.0
    analytic_df = analytic_df.fillna(0.0)

    control_manifest.to_csv(OUT_DIR / "control_manifest.csv", index=False)
    series_df.to_csv(OUT_DIR / "control_series.csv", index=False)
    series_df.to_parquet(OUT_DIR / "control_series.parquet", index=False)
    results_df.to_csv(OUT_DIR / "control_m1_segmentation_results.csv", index=False)
    segments_df.to_csv(OUT_DIR / "control_m1_segments.csv", index=False)
    analytic_df.to_csv(OUT_DIR / "control_analytic_features.csv", index=False)
    analytic_df.to_parquet(OUT_DIR / "control_analytic_features.parquet", index=False)
    with open(OUT_DIR / "control_merge_logs_k8.jsonl", "w", encoding="utf-8") as fh:
        for rec in merge_logs:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")

    # Build datasets for A2/B2/C2/D using usable windows with segments
    valid_ids = results_df["sample_id"].tolist()
    res_by_id = results_df.set_index("sample_id")
    man_by_id = control_manifest.set_index("sample_id")
    seg_by_id = {
        sid: [seg_from_row(r) for _, r in g.sort_values("segment_index").iterrows()]
        for sid, g in segments_df.groupby("sample_id", sort=False)
    }
    ser_by_id = {
        sid: g.sort_values("point_index")
        for sid, g in series_df.groupby("sample_id", sort=False)
    }
    variants = ["A2", "B2", "C2", "D"]
    frames = {v: [] for v in variants}
    service_rows = []
    for sid in valid_ids:
        segs = seg_by_id[sid]
        t_s = ser_by_id[sid]["t_rel_s"].to_numpy(float)
        y = ser_by_id[sid]["heap_mib"].to_numpy(float)
        orig_n = len(segs)
        segs_feat = segs
        if orig_n > K:
            # already merged log exists; reapply deterministic merge
            segs_feat, _ = merge_segments_to_k(segs, K, t_s, y)
        mrow = man_by_id.loc[sid]
        rrow = res_by_id.loc[sid]
        service_rows.append(
            {
                "sample_id": sid,
                "scenario_id": str(mrow["scenario_id"]),
                "run_id": str(mrow["run_id"]),
                "family": str(mrow["family"]),
                "label": int(mrow["label"]),
                "K": K,
                "original_segment_count": orig_n,
                "merge_count": orig_n - len(segs_feat),
                "data_quality": str(mrow["data_quality"]),
                "group_key": str(mrow["group_key"]),
                "scenario_class": str(mrow["scenario_class"]),
                "source_group": "control_tests",
                "label_name": str(mrow["label_name"]),
                "n_points": int(len(y)),
                "window_duration_s": float(mrow["window_duration_s"]),
                "file_stem": sid,
                "segment_types": ";".join(s.segment_type for s in segs_feat),
                "sum_duration_norm": float(sum(s.duration_norm for s in segs_feat)),
                "description": str(mrow.get("description", "")),
                "memory_domain": str(mrow.get("memory_domain", "")),
                "expected_growth_pattern": str(mrow.get("expected_growth_pattern", "")),
                "mechanism": str(mrow.get("mechanism", "")),
            }
        )
        for v in variants:
            vec = fingerprint_v2_vectors(segs_feat, K, float(y[0]), float(y[-1]), v)["x"]
            frames[v].append(dict(zip(feature_column_names_v2(K, v), map(float, vec))))
    service_df = pd.DataFrame(service_rows)
    service_df.to_csv(OUT_DIR / "control_dataset_service_fields.csv", index=False)
    suffix = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}
    variant_info = {}
    for v in variants:
        df = pd.concat([service_df.reset_index(drop=True), pd.DataFrame(frames[v])], axis=1)
        fname = f"control_dataset_{suffix[v]}"
        df.to_csv(OUT_DIR / f"{fname}.csv", index=False)
        df.to_parquet(OUT_DIR / f"{fname}.parquet", index=False)
        variant_info[v] = {
            "file_base": fname,
            "n_rows": int(len(df)),
            "n_features": len(feature_column_names_v2(K, v)),
            "feature_columns": feature_column_names_v2(K, v),
        }

    # checks
    D = pd.concat([service_df.reset_index(drop=True), pd.DataFrame(frames["D"])], axis=1)
    mask_ok = True
    sum_ok = True
    m_cols = [f"m_{i}" for i in range(1, K + 1)]
    d_cols = [f"d_{i}" for i in range(1, K + 1)]
    for _, row in D.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        m = row[m_cols].to_numpy(float)
        if not (np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)):
            mask_ok = False
        if abs(row[d_cols].to_numpy(float).sum() - 1.0) > 1e-8:
            sum_ok = False
    checks = {
        "K": K,
        "n_control_scenarios_manifest": int(len(control_manifest)),
        "n_control_windows_with_series": int(len(results_df)),
        "n_benign": int((control_manifest["label"] == 0).sum()),
        "n_leak": int((control_manifest["label"] == 1).sum()),
        "n_points_total": int(len(series_df)),
        "n_points_min": int(series_df.groupby("sample_id").size().min()) if len(series_df) else 0,
        "n_points_max": int(series_df.groupby("sample_id").size().max()) if len(series_df) else 0,
        "m1_n_segments_distribution": {str(k): int(v) for k, v in results_df["m1_n_segments"].value_counts().sort_index().items()},
        "n_merged_dense": int((service_df["merge_count"] > 0).sum()),
        "mask_ok": bool(mask_ok),
        "sum_d_ok": bool(sum_ok),
        "no_nan_analytic": bool(not analytic_df[ANALYTIC_FEATURE_COLUMNS].isna().any().any()),
        "analytic_features_n": len(ANALYTIC_FEATURE_COLUMNS),
        "variants": variant_info,
        "invalid_runs": invalid,
    }
    (OUT_DIR / "control_dataset_checks.json").write_text(
        json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    doc = f"""# Held-out control-test dataset (independent 100 scenarios)

Собрано из `control_tests/` (50 benign / 50 leak), запущенных на существующем стенде `доказательство` без изменения его кода. Для каждого сценария взят Full-GC After-GC ряд (G1Full / After GC) в окне записи, применена M1-сегментация (`sigma0=0.05 МиБ`, `gamma=0.5`, `min_size=3`, K={K}) и построены те же варианты отпечатков A2/B2/C2/D, что и для реального корпуса.

## Файлы
- `control_manifest.csv` — 100 сценариев: метка, family/class, описание, M1-статистика, quality flags;
- `control_series.csv/.parquet` — Full-GC After-GC точки;
- `control_m1_segmentation_results.csv`, `control_m1_segments.csv`;
- `control_analytic_features.csv/.parquet` — G1/G2/G3/Q/F признаки из `result.json` (существующий Java-детектор);
- `control_dataset_{{A2_b,B2_bd,C2_bdmask,D_b_d_hs_he_mask}}.csv/.parquet` — признаки + служебные поля;
- `control_dataset_service_fields.csv`, `control_dataset_checks.json`.

## Проверки/состав
- сценариев: {len(control_manifest)} (benign={int((control_manifest['label']==0).sum())}, leak={int((control_manifest['label']==1).sum())});
- окон с рядом и M1: {len(results_df)}; точек всего: {len(series_df)} (min {checks['n_points_min']}, max {checks['n_points_max']} на окно);
- M1 K distribution: `{checks['m1_n_segments_distribution']}`; объединено плотных окон: {checks['n_merged_dense']};
- mask_ok={checks['mask_ok']}, sum_d_ok={checks['sum_d_ok']}, analytic_no_nan={checks['no_nan_analytic']}.
"""
    (OUT_DIR / "DATA_FORMAT_CONTROL_TEST.md").write_text(doc, encoding="utf-8")
    print(json.dumps({k: v for k, v in checks.items() if k not in ("variants", "m1_n_segments_distribution")}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
