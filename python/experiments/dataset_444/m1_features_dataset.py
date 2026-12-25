"""Build M1 feature datasets for ALL variants (A2/B2/C2/D) on real + synthetic.

Dense real windows with M1 N > K=8 are reduced to K via documented controlled
merging; all other windows (156 real, 200 synthetic) keep their M1 segments.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.fingerprint_v2 import feature_column_names_v2, fingerprint_v2_vectors  # noqa: E402
from features.m1_fingerprint import merge_segments_to_k  # noqa: E402
from ingestion import PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from segmentation.attempt2 import SegmentV2  # noqa: E402

K = 8
OUT_REAL = ensure_dir(ROOT / "data" / "datasets" / "m1")
OUT_SYN = ROOT / "data" / "synthetic"
T1 = ensure_dir(TABLES_DIR / "m1")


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


def build_dataset(results_df, segments_df, series_df, service_source_df, out_dir: Path, prefix: str, synthetic: bool):
    mby = service_source_df.set_index("sample_id")
    es_by = {sid: [seg_from_row(r) for _, r in g.sort_values("segment_index").iterrows()] for sid, g in segments_df.groupby("sample_id", sort=False)}
    ts_by = {sid: g.sort_values("point_index") for sid, g in series_df.groupby("sample_id", sort=False)}
    variants = ["A2", "B2", "C2", "D"]
    frames = {v: [] for v in variants}
    service_rows = []
    merge_logs = []
    for r in results_df.itertuples():
        sid = r.sample_id
        segs = es_by[sid]
        t_s = ts_by[sid]["t_rel_s"].to_numpy(float)
        y = ts_by[sid]["heap_mib"].to_numpy(float)
        orig_n = len(segs)
        log = []
        if orig_n > K:
            segs, log = merge_segments_to_k(segs, K, t_s, y)
        merge_count = orig_n - len(segs)
        mrow = mby.loc[sid]
        label = int(r.label)
        label_name = str(r.label_name)
        stem = str(mrow.get("file_stem", sid))
        service_rows.append({
            "sample_id": sid,
            "scenario_id": str(mrow.get("scenario_id", sid)),
            "run_id": str(mrow.get("run_id", f"SYNTHETIC_{sid}")),
            "family": str(r.family),
            "label": label,
            "K": K,
            "original_segment_count": orig_n,
            "merge_count": merge_count,
            "data_quality": "MERGED_DENSE_M1" if merge_count > 0 else "OK_M1",
            "group_key": str(mrow.get("scenario_class", r.family)) if not synthetic else str(r.family),
            "scenario_class": str(mrow.get("scenario_class", r.family)) if not synthetic else str(r.family),
            "source_group": str(mrow.get("source_group", "synthetic")) if not synthetic else "synthetic",
            "label_name": label_name,
            "n_points": int(len(y)),
            "window_duration_s": float(mrow.get("window_duration_s", 1800.0)),
            "file_stem": stem,
            "segment_types": ";".join(s.segment_type for s in segs),
            "sum_duration_norm": float(sum(s.duration_norm for s in segs)),
        })
        if merge_count:
            merge_logs.append({"sample_id": sid, "K": K, "original_segment_count": orig_n, "merge_count": merge_count, "merge_log": log})
        for v in variants:
            vec = fingerprint_v2_vectors(segs, K, float(y[0]), float(y[-1]), v)["x"]
            frames[v].append(dict(zip(feature_column_names_v2(K, v), map(float, vec))))
    service = pd.DataFrame(service_rows)
    info = {}
    for v in variants:
        df = pd.concat([service.reset_index(drop=True), pd.DataFrame(frames[v])], axis=1)
        suffix = {"A2": "A2_b", "B2": "B2_bd", "C2": "C2_bdmask", "D": "D_b_d_hs_he_mask"}[v]
        fname = f"{prefix}_{suffix}"
        df.to_csv(out_dir / f"{fname}.csv", index=False)
        df.to_parquet(out_dir / f"{fname}.parquet", index=False)
        info[v] = {"file_base": fname, "n_rows": len(df), "n_features": len(feature_column_names_v2(K, v)), "feature_columns": feature_column_names_v2(K, v)}
    return service, info, pd.DataFrame([x for x in merge_logs])


def main():
    # ---------- real ----------
    real_res = pd.read_csv(ROOT / "data/processed/m1/real_segmentation_results.csv")
    real_segs = pd.read_csv(ROOT / "data/processed/m1/real_segments.csv")
    win_man = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    win_ts = pd.read_parquet(PROCESSED_DIR / "windows_timeseries.parquet")
    real_service, real_info, real_merges = build_dataset(real_res, real_segs, win_ts, win_man, OUT_REAL, "dataset_m1", synthetic=False)
    with open(ROOT / "data/processed/m1/merge_logs_k8.jsonl", "w", encoding="utf-8") as fh:
        for row in real_service.loc[real_service.merge_count > 0, "sample_id"]:
            rec = next(x for x in real_merges.to_dict(orient="records") if x["sample_id"] == row)
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    real_service.to_csv(OUT_REAL / "dataset_m1_service_fields.csv", index=False)
    # checks
    D = pd.read_csv(OUT_REAL / f"{real_info['D']['file_base']}.csv")
    feat_cols = feature_column_names_v2(K, "D")
    mask_cols = [f"m_{i}" for i in range(1, K + 1)]
    d_cols = [f"d_{i}" for i in range(1, K + 1)]
    ok_mask = True
    ok_sum = True
    for _, row in D.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        m = row[mask_cols].to_numpy(float)
        if not (np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)):
            ok_mask = False
        if abs(row[d_cols].to_numpy(float).sum() - 1.0) > 1e-8:
            ok_sum = False
    checks = {
        "K": K, "n_windows_real": len(D), "dim_D": len(feat_cols), "feature_columns_D": feat_cols,
        "no_nan_features": bool(not D[feat_cols].isna().any().any()), "mask_ok": bool(ok_mask), "sum_d_ok": bool(ok_sum),
        "n_windows_merged_dense": int((real_service.merge_count > 0).sum()),
        "merged_windows": real_service.loc[real_service.merge_count > 0, ["sample_id", "original_segment_count", "merge_count"]].to_dict(orient="records"),
        "real_variants": real_info,
    }
    # ---------- synthetic ----------
    syn_res = pd.read_csv(ROOT / "data/synthetic/synthetic_m1_segmentation_results.csv")
    syn_segs = pd.read_csv(ROOT / "data/synthetic/synthetic_m1_segments.csv")
    syn_man = pd.read_csv(ROOT / "data/synthetic/synthetic_manifest.csv")
    syn_series = pd.read_csv(ROOT / "data/synthetic/synthetic_series.csv")
    syn_service, syn_info, syn_merges = build_dataset(syn_res, syn_segs, syn_series, syn_man, OUT_SYN, "synthetic_m1_dataset", synthetic=True)
    syn_service.to_csv(OUT_SYN / "synthetic_m1_dataset_service_fields.csv", index=False)
    checks["synthetic"] = {"n_scenarios": len(syn_service), "all_no_merge": bool((syn_service.merge_count == 0).all()), "variants": syn_info}
    with open(OUT_REAL / "m1_dataset_checks.json", "w", encoding="utf-8") as fh:
        json.dump(checks, fh, ensure_ascii=False, indent=2)
    doc = f"""# M1 fingerprint datasets (K={K}) для всех вариантов

M1 (variance-aware Gaussian DP: `sigma0=0.05 МиБ`, `gamma=0.5`, `min_size=3`) применён ко всем 160 реальным окнам и всем 200 синтетическим сценариям. Все точки входят в сегменты, последняя точка всегда в последнем сегменте.

## Реальные окна: `data/datasets/m1/`
- `dataset_m1_A2_b.csv/.parquet` — только `b` (8);
- `dataset_m1_B2_bd.csv/.parquet` — `b,d` (16);
- `dataset_m1_C2_bdmask.csv/.parquet` — `b,d,m` (24);
- **`dataset_m1_D_b_d_hs_he_mask.csv/.parquet`** — `b,d,hs,he,m,H_window_start,H_window_end` (5K+2 = {5*K+2});
- `dataset_m1_service_fields.csv`, `m1_dataset_checks.json`.
Для 4 плотных осциллирующих окон (`BENIGN_040, 051, 082, 098`) M1 даёт 50/33/60/22 сегмента (>K); для фиксированной размерности выполнено контролируемое жадное объединение соседних сегментов до K={K} (`data_quality=MERGED_DENSE_M1`, журнал `data/processed/m1/merge_logs_k8.jsonl`). Остальные 156 реальных и все 200 синтетических окон сохраняют M1-сегменты без объединения.

## Синтетические сценарии: `data/synthetic/`
- `synthetic_m1_dataset_A2_b`, `_B2_bd`, `_C2_bdmask`, `_D_b_d_hs_he_mask` (CSV+Parquet) — те же варианты для 200 сценариев;
- `synthetic_m1_dataset_service_fields.csv`;
- синтетические PNG и Java-Proof переименованы с меткой: `SYN_0001_leak`, `SYN_0103_benign`, … (`file_stem` в `synthetic_manifest.csv`).

## Проверки
- no NaN features: {checks['no_nan_features']}; mask_ok: {checks['mask_ok']}; sum_d_ok: {checks['sum_d_ok']};
- синтетика: {checks['synthetic']['n_scenarios']} сценариев, объединений: 0.
"""
    (OUT_REAL / "DATA_FORMAT_M1.md").write_text(doc, encoding="utf-8")
    print(json.dumps({k: v for k, v in checks.items() if k not in ("feature_columns_D", "real_variants", "synthetic")}, ensure_ascii=False, indent=2))
    print("real variant dims:", {v: real_info[v]["n_features"] for v in real_info}, "| synthetic rows:", len(syn_service))


if __name__ == "__main__":
    main()
