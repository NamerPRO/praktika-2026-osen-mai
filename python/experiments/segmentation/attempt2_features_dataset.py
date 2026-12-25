"""Build Attempt-2 fingerprint datasets including heap start/end features."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.fingerprint_v2 import feature_column_names_v2, fingerprint_v2_vectors  # noqa: E402
from segmentation.attempt2 import SegmentV2  # noqa: E402

K = 8
OUT = ROOT / "data" / "datasets" / "attempt_2"
OUT.mkdir(parents=True, exist_ok=True)
T2 = ROOT / "reports" / "tables" / "attempt_2"
T2.mkdir(parents=True, exist_ok=True)


def segment_from_row(r: pd.Series) -> SegmentV2:
    return SegmentV2(
        index=int(r["segment_index"]),
        start_idx=int(r["start_idx"]),
        end_idx=int(r["end_idx"]),
        n_points=int(r["n_points"]),
        segment_type=str(r["segment_type"]),
        slope_mib_per_min=float(r["slope_mib_per_min"]),
        intercept_mib=float(r["intercept_mib"]),
        t_start_s=float(r["t_start_s"]),
        t_end_s=float(r["t_end_s"]),
        duration_s=float(r["duration_s"]),
        duration_norm=float(r["duration_norm"]),
        heap_start_fit_mib=float(r["heap_start_fit_mib"]),
        heap_end_fit_mib=float(r["heap_end_fit_mib"]),
        heap_start_obs_mib=float(r["heap_start_obs_mib"]),
        heap_end_obs_mib=float(r["heap_end_obs_mib"]),
        heap_start_inlier_mib=float(r["heap_start_inlier_mib"]),
        heap_end_inlier_mib=float(r["heap_end_inlier_mib"]),
        inlier_start_idx=int(r["inlier_start_idx"]),
        inlier_end_idx=int(r["inlier_end_idx"]),
        heap_min_obs_mib=float(r["heap_min_obs_mib"]),
        heap_max_obs_mib=float(r["heap_max_obs_mib"]),
        osc_low_mib=float(r["osc_low_mib"]),
        osc_high_mib=float(r["osc_high_mib"]),
        robust_rmse_mib=float(r["robust_rmse_mib"]),
        n_outliers=int(r["n_outliers"]),
        original_indices=tuple(range(int(r["start_idx"]), int(r["end_idx"]))),
    )


def build_from_tables(results_df: pd.DataFrame, segments_df: pd.DataFrame, manifest: pd.DataFrame, out_dir: Path, prefix: str):
    mby = manifest.set_index("sample_id")
    seg_groups = {sid: [segment_from_row(r) for _, r in g.sort_values("segment_index").iterrows()] for sid, g in segments_df.groupby("sample_id", sort=False)}
    variants = ["A2", "B2", "C2", "D"]
    frames = {v: [] for v in variants}
    service_rows = []
    real_ts = pd.read_parquet(ROOT / "data" / "processed" / "windows_timeseries.parquet")
    syn_ts = pd.read_csv(ROOT / "data" / "synthetic" / "synthetic_series.csv")
    real_ts_by = {sid: g.sort_values("point_index") for sid, g in real_ts.groupby("sample_id", sort=False)}
    syn_ts_by = {sid: g.sort_values("point_index") for sid, g in syn_ts.groupby("sample_id", sort=False)}
    res_by = results_df.set_index("sample_id")
    for sid in results_df["sample_id"]:
        segs = seg_groups[sid]
        if len(segs) > K:
            raise ValueError(f"{sid}: N={len(segs)} > K={K}")
        mrow = mby.loc[sid]
        # window endpoints from original series
        g = real_ts_by[sid] if sid in real_ts_by else syn_ts_by[sid]
        h0 = float(g["heap_mib"].iloc[0])
        h1 = float(g["heap_mib"].iloc[-1])
        service_rows.append(
            {
                "sample_id": sid,
                "scenario_id": str(mrow.get("scenario_id", sid)),
                "run_id": str(mrow.get("run_id", f"SYNTHETIC_{sid}")),
                "family": str(mrow.get("family", "")),
                "label": int(mrow.get("label", res_by.loc[sid, "label"])),
                "K": K,
                "original_segment_count": len(segs),
                "merge_count": 0,
                "data_quality": "OK_ATTEMPT2",
                "group_key": str(mrow.get("scenario_class", mrow.get("family", ""))),
                "scenario_class": str(mrow.get("scenario_class", mrow.get("family", ""))),
                "source_group": str(mrow.get("source_group", "synthetic" if sid.startswith("SYN_") else "")),
                "label_name": str(mrow.get("label_name", res_by.loc[sid, "label_name"])),
                "n_points": int(len(g)),
                "window_duration_s": float(mrow.get("window_duration_s", 1800.0)),
                "segment_types": ";".join(s.segment_type for s in segs),
                "sum_duration_norm": float(sum(s.duration_norm for s in segs)),
            }
        )
        for v in variants:
            vec = fingerprint_v2_vectors(segs, K, h0, h1, v)["x"]
            names = feature_column_names_v2(K, v)
            frames[v].append(dict(zip(names, map(float, vec))))
    service = pd.DataFrame(service_rows)
    out = {}
    for v in variants:
        df = pd.concat([service.reset_index(drop=True), pd.DataFrame(frames[v])], axis=1)
        fname = f"{prefix}_{v}_{'b_d_hs_he_mask' if v == 'D' else {'A2': 'b', 'B2': 'bd', 'C2': 'bdmask'}[v]}"
        df.to_csv(out_dir / f"{fname}.csv", index=False)
        df.to_parquet(out_dir / f"{fname}.parquet", index=False)
        out[v] = {"file_base": fname, "n_rows": len(df), "n_features": len(feature_column_names_v2(K, v)),
                  "feature_columns": feature_column_names_v2(K, v)}
    return service, out


def main():
    results = pd.read_csv(ROOT / "data/processed/attempt_2/real_segmentation_results.csv")
    segments = pd.read_csv(ROOT / "data/processed/attempt_2/real_segments.csv")
    manifest = pd.read_csv(ROOT / "data/processed/windows_manifest.csv")
    service, out = build_from_tables(results, segments, manifest, OUT, "dataset_attempt2")
    D = pd.read_csv(OUT / f"{out['D']['file_base']}.csv")
    # checks
    feat_cols = feature_column_names_v2(K, "D")
    service_cols = [c for c in D.columns if c not in feat_cols]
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
        "n_windows": len(D),
        "feature_columns_D": feat_cols,
        "dim_D": len(feat_cols),
        "service_columns": service_cols,
        "no_service_feature_overlap": not bool(set(feat_cols) & set(service_cols)),
        "no_nan_features": bool(not D[feat_cols].isna().any().any()),
        "mask_ok": bool(ok_mask),
        "sum_d_ok": bool(ok_sum),
        "n_windows_with_heap_start_end_content": int(((D["H_window_start"] != D["H_window_end"])).sum()),
        "D_has_H_window_start_end": bool("H_window_start" in D.columns and "H_window_end" in D.columns),
        "files": out,
    }
    with open(OUT / "attempt2_dataset_checks.json", "w", encoding="utf-8") as fh:
        json.dump(checks, fh, ensure_ascii=False, indent=2)
    print(json.dumps({k: v for k, v in checks.items() if k not in ("files", "feature_columns_D")}, ensure_ascii=False, indent=2))
    # document
    doc = f"""# Attempt-2 fingerprint dataset (K={K}) — heap start/end included

Файлы (каталог `ml-research/data/datasets/attempt_2/`):

| Файл | Вариант | Признаки | Размерность |
|---|---|---|---:|
| `dataset_attempt2_A2_b.csv` / `.parquet` | A2 | `b_1..b_{K}` | {K} |
| `dataset_attempt2_B2_bd.csv` / `.parquet` | B2 | `b`, `d` | {2*K} |
| `dataset_attempt2_C2_bdmask.csv` / `.parquet` | C2 | `b`, `d`, `m` | {3*K} |
| **`dataset_attempt2_D_b_d_hs_he_mask.csv` / `.parquet`** | **D (рекомендуемый)** | `b`, `d`, `hs`, `he`, `m`, `H_window_start`, `H_window_end` | **{len(feat_cols)}** |

## Зачем heap start / heap end

Кусочно-линейная функция разрывна на границах сегментов: наклона `b_i` и длительности `d_i` недостаточно, чтобы восстановить уровень сегмента (пример `BENIGN_080`: три рампа имеют почти одинаковые наклоны 7.15/7.13/7.14 МиБ/мин, но разные `heap_start` и `heap_end`; пример `BENIGN_006` и ступенчатые/пиковые окна также требуют абсолютных уровней). Поэтому вариант D включает для каждого реального сегмента:

- `hs_i` — heap в начале сегмента (робастное наблюдаемое значение, без выбросов), МиБ;
- `he_i` — heap в конце сегмента (робастное наблюдаемое значение), МиБ;
- `H_window_start`, `H_window_end` — heap в первой и последней точке Full GC After GC окна, МиБ.

Порядок вектора D: `[b_1..b_K, d_1..d_K, hs_1..hs_K, he_1..he_K, m_1..m_K, H_window_start, H_window_end]`, размерность **5K+2 = {5*K+2}** при K={K}. Padding: хвосты `b,d,hs,he` = 0, `m` = 0; маска отличает реальные нулевые значения от padding.

Служебные поля (не передавать в модель): `sample_id, scenario_id, run_id, family, label, K, original_segment_count, merge_count, data_quality, group_key, scenario_class, source_group, label_name, n_points, window_duration_s, segment_types, sum_duration_norm`. В варианте D `H_window_start`, `H_window_end` — это глобальные признаки окна (не служебные поля); в A2/B2/C2 их нет.

Проверки: см. `attempt2_dataset_checks.json` (no NaN features={checks['no_nan_features']}, mask_ok={checks['mask_ok']}, sum_d_ok={checks['sum_d_ok']}).

Примечание: модель CatBoost в этом запросе не переобучалась (переделан только этап сегментации/признаков); для обучения следует использовать вариант D на новых отпечатках.
"""
    (OUT / "DATA_FORMAT_ATTEMPT2.md").write_text(doc, encoding="utf-8")
    # synthetic dataset D too
    syn_res = pd.read_csv(ROOT / "data/synthetic/synthetic_segmentation_results.csv")
    syn_seg = pd.read_csv(ROOT / "data/synthetic/synthetic_segments.csv")
    syn_man = pd.read_csv(ROOT / "data/synthetic/synthetic_manifest.csv")
    syn_out_dir = ROOT / "data" / "synthetic"
    _, syn_out = build_from_tables(syn_res, syn_seg, syn_man, syn_out_dir, "synthetic_dataset")
    with open(OUT / "attempt2_dataset_manifest.json", "w", encoding="utf-8") as fh:
        json.dump({"checks": checks, "synthetic_files": syn_out}, fh, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
