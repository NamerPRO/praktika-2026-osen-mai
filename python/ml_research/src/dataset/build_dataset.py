"""Build the supervised datasets (variants A, B, C) from merged fingerprints."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from features.fingerprint import Segment, feature_column_names, fingerprint_vectors

REQUIRED_SERVICE_FIELDS = [
    "sample_id",
    "scenario_id",
    "run_id",
    "family",
    "label",
    "K",
    "original_segment_count",
    "merge_count",
    "data_quality",
]

EXTRA_SERVICE_FIELDS = [
    "group_key",
    "scenario_class",
    "source_batch",
    "source_group",
    "label_name",
    "n_points",
    "window_duration_s",
    "ambiguity_flags",
    "quality_flags",
    "merge_quality_status",
    "merge_quality_flags",
    "sum_d_norm",
]

SERVICE_FIELDS = REQUIRED_SERVICE_FIELDS + EXTRA_SERVICE_FIELDS

VARIANT_FILES = {
    "A": "dataset_A_b",
    "B": "dataset_B_bd",
    "C": "dataset_C_bdmask",
}


@dataclass
class DatasetBundle:
    frames: dict[str, pd.DataFrame]
    service: pd.DataFrame
    checks: dict[str, object]


def _segment_from_merged_row(row: pd.Series) -> Segment:
    oi = str(row["original_indices"])
    orig = tuple(int(x) for x in oi.split(";") if x != "") if oi and oi != "nan" else (int(row["segment_index"]),)
    return Segment(
        index=int(row["segment_index"]),
        start_idx=int(row["start_idx"]),
        end_idx=int(row["end_idx"]),
        n_points=int(row["n_points"]),
        t_partition_start_s=float(row["t_partition_start_s"]),
        t_partition_end_s=float(row["t_partition_end_s"]),
        duration_s=float(row["duration_s"]),
        duration_norm=float(row["duration_norm"]),
        slope_mib_per_min=float(row["slope_mib_per_min"]),
        intercept_mib=float(row["intercept_mib"]),
        ols_slope_mib_per_min=float(row["ols_slope_mib_per_min"]),
        ols_intercept_mib=float(row["ols_intercept_mib"]),
        rmse_theil_sen_mib=float(row["rmse_theil_sen_mib"]),
        rmse_ols_mib=float(row["rmse_ols_mib"]),
        original_indices=orig,
    )


def build_dataset_bundle(
    *,
    merged_segments_df: pd.DataFrame,
    merge_loss_df: pd.DataFrame,
    manifest_df: pd.DataFrame,
    K: int,
) -> DatasetBundle:
    """Build A/B/C frames from standardized intermediate tables.

    ``merged_segments_df`` contains the final (possibly merged) segments per
    sample_id; ``merge_loss_df`` supplies segment counts / quality;
    ``manifest_df`` defines the canonical window order and metadata.
    """
    manifest = manifest_df.copy()
    loss_by_id = merge_loss_df.set_index("sample_id").to_dict(orient="index")
    merged_groups = {
        sid: [_segment_from_merged_row(r) for _, r in g.sort_values("segment_index").iterrows()]
        for sid, g in merged_segments_df.groupby("sample_id", sort=False)
    }

    service_rows: list[dict] = []
    feature_rows: dict[str, list[dict]] = {v: [] for v in ("A", "B", "C")}
    for _, mrow in manifest.iterrows():
        sid = str(mrow["sample_id"])
        if sid not in merged_groups:
            # Unusable/insufficient windows are logged in manifest but never
            # silently labelled benign; they are excluded from ML datasets.
            continue
        segs = merged_groups[sid]
        if not (1 <= len(segs) <= K):
            raise ValueError(f"{sid}: merged segment count {len(segs)} outside [1, {K}]")
        loss = loss_by_id.get(sid, {})
        orig_n = int(loss.get("original_segment_count", len(segs)))
        merge_count = int(loss.get("merge_count", max(0, orig_n - len(segs))))
        merge_status = str(loss.get("merge_quality_status", "OK"))
        merge_flags = str(loss.get("merge_quality_flags", ""))
        if merge_flags == "nan":
            merge_flags = ""
        data_quality = merge_status if merge_status != "OK" else "OK"
        all_quality_flags = ";".join(
            x
            for x in [
                str(mrow.get("quality_flags", "") or ""),
                merge_flags,
            ]
            if x and x != "nan"
        )
        service_rows.append(
            {
                "sample_id": sid,
                "scenario_id": str(mrow["scenario_id"]),
                "run_id": str(mrow["run_id"]),
                "family": str(mrow["family"]),
                "label": int(mrow["label"]),
                "K": int(K),
                "original_segment_count": orig_n,
                "merge_count": merge_count,
                "data_quality": data_quality,
                "group_key": str(mrow.get("group_key", mrow.get("scenario_class", ""))),
                "scenario_class": str(mrow.get("scenario_class", "")),
                "source_batch": str(mrow.get("source_batch", "")),
                "source_group": str(mrow.get("source_group", "")),
                "label_name": str(mrow.get("label_name", "")),
                "n_points": int(mrow.get("n_points", 0)),
                "window_duration_s": float(mrow.get("window_duration_s", np.nan)),
                "ambiguity_flags": str(mrow.get("ambiguity_flags", "") or "").replace("nan", ""),
                "quality_flags": all_quality_flags,
                "merge_quality_status": merge_status,
                "merge_quality_flags": merge_flags,
                "sum_d_norm": float(sum(s.duration_norm for s in segs)),
            }
        )
        for variant in ("A", "B", "C"):
            vec = fingerprint_vectors(segs, K, variant)["x"]
            names = feature_column_names(K, variant)
            feature_rows[variant].append({name: float(val) for name, val in zip(names, vec)})

    service_df = pd.DataFrame(service_rows)
    frames: dict[str, pd.DataFrame] = {}
    for variant in ("A", "B", "C"):
        fdf = pd.DataFrame(feature_rows[variant])
        if len(fdf) != len(service_df):
            raise RuntimeError("Feature/service length mismatch")
        frames[variant] = pd.concat([service_df.reset_index(drop=True), fdf.reset_index(drop=True)], axis=1)

    checks = validate_dataset_bundle(service_df, frames, K)
    return DatasetBundle(frames=frames, service=service_df, checks=checks)


def validate_dataset_bundle(
    service: pd.DataFrame,
    frames: dict[str, pd.DataFrame],
    K: int,
) -> dict[str, object]:
    checks: dict[str, object] = {}
    n = len(service)
    checks["n_samples"] = int(n)
    checks["same_sample_order_all_variants"] = all(
        frames[v]["sample_id"].tolist() == service["sample_id"].tolist() for v in frames
    )
    checks["unique_sample_ids"] = bool(service["sample_id"].is_unique)
    checks["required_service_fields_present"] = all(c in service.columns for c in REQUIRED_SERVICE_FIELDS)
    checks["no_nan_in_frames"] = {v: bool(not frames[v].isna().any().any()) for v in frames}
    checks["n_features"] = {v: len([c for c in frames[v].columns if c not in SERVICE_FIELDS]) for v in frames}
    checks["expected_feature_counts"] = {"A": K, "B": 2 * K, "C": 3 * K}
    checks["feature_names_match"] = all(
        [c for c in frames[v].columns if c not in SERVICE_FIELDS] == feature_column_names(K, v)
        for v in frames
    )
    checks["no_service_fields_used_as_features"] = all(
        not (set(feature_column_names(K, v)) & set(SERVICE_FIELDS)) for v in frames
    )
    checks["label_counts"] = service["label"].value_counts().sort_index().to_dict()
    checks["data_quality_counts"] = service["data_quality"].value_counts().to_dict()
    # mask + padding + duration invariants
    C = frames["C"]
    mask_cols = [f"m_{i}" for i in range(1, K + 1)]
    d_cols = [f"d_{i}" for i in range(1, K + 1)]
    b_cols = [f"b_{i}" for i in range(1, K + 1)]
    ok_mask = True
    ok_pad = True
    ok_sum = True
    for i, row in C.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        m = row[mask_cols].to_numpy(float)
        d = row[d_cols].to_numpy(float)
        b = row[b_cols].to_numpy(float)
        if not (np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)):
            ok_mask = False
        if not (np.all(d[n_real:] == 0) and np.all(b[n_real:] == 0)):
            ok_pad = False
        if abs(float(d.sum()) - 1.0) > 1e-8:
            ok_sum = False
    checks["mask_matches_real_segments"] = bool(ok_mask)
    checks["padding_zero_tails"] = bool(ok_pad)
    checks["sum_normalized_durations_equals_1"] = bool(ok_sum)
    checks["sum_d_norm_max_abs_error"] = float((C["sum_d_norm"] - 1.0).abs().max())
    checks["original_segment_count_ge_merged"] = bool(
        (C["original_segment_count"] >= C["original_segment_count"] - C["merge_count"]).all()
    )
    checks["merged_count_equals_K_when_merged"] = bool(
        (
            (C["merge_count"] == 0)
            | ((C["original_segment_count"] - C["merge_count"]) == K)
        ).all()
    )
    checks["all_checks_passed"] = bool(
        checks["same_sample_order_all_variants"]
        and checks["unique_sample_ids"]
        and checks["required_service_fields_present"]
        and all(checks["no_nan_in_frames"].values())
        and checks["n_features"] == checks["expected_feature_counts"]
        and checks["feature_names_match"]
        and checks["no_service_fields_used_as_features"]
        and ok_mask
        and ok_pad
        and ok_sum
        and checks["merged_count_equals_K_when_merged"]
    )
    return checks


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()
