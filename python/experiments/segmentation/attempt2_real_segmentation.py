"""Attempt 2 segmentation on the real corpus (after supervisor review).

* Moves attempt-1 segmentation figures into .../segmentation/attempt_1/.
* Saves new Attempt-2 figures into .../segmentation/ (same place).
* Saves new tables into data/processed/attempt_2/ and reports/tables/attempt_2/.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/attempt2_real_segmentation.py
"""
from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ingestion import FIGURES_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from segmentation.attempt2 import DEFAULT_ATTEMPT2_CONFIG, segment_window_attempt2  # noqa: E402
from visualization import plot_attempt2_window  # noqa: E402

SEG_FIG_DIR = FIGURES_DIR / "phase2" / "segmentation"
ATTEMPT1_DIR = SEG_FIG_DIR / "attempt_1"
ATTEMPT2_PROCESSED = ensure_dir(PROCESSED_DIR / "attempt_2")
ATTEMPT1_PROCESSED = ensure_dir(PROCESSED_DIR / "attempt_1")
T2 = ensure_dir(TABLES_DIR / "attempt_2")


def move_attempt1_images():
    ensure_dir(ATTEMPT1_DIR)
    moved = 0
    for png in sorted(SEG_FIG_DIR.glob("*.png")):
        # only old real-window figures directly in segmentation/ (SYN_* belong to synthetic)
        if png.name.startswith("SYN_"):
            continue
        dest = ATTEMPT1_DIR / png.name
        if not dest.exists():
            shutil.move(str(png), str(dest))
            moved += 1
        else:
            # already backed up; remove duplicate from root to avoid mixing
            png.unlink()
    return moved


def copy_attempt1_tables():
    for fname in [
        "segmentation_results.csv",
        "segmentation_results.parquet",
        "segments.csv",
        "segments.parquet",
        "merge_loss_k8.csv",
        "merged_segments_k8.csv",
        "merge_logs_k8.jsonl",
    ]:
        src = PROCESSED_DIR / fname
        if src.exists():
            shutil.copy2(src, ATTEMPT1_PROCESSED / fname)


def main():
    t_start = time.time()
    n_moved = move_attempt1_images()
    copy_attempt1_tables()
    print(f"Moved attempt-1 figures: {n_moved}; attempt_1 dir: {ATTEMPT1_DIR}")

    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    ts = pd.read_parquet(PROCESSED_DIR / "windows_timeseries.parquet")
    old_res = pd.read_csv(PROCESSED_DIR / "segmentation_results.csv").set_index("sample_id")

    results_rows = []
    seg_rows = []
    for i, (_, mrow) in enumerate(manifest.iterrows()):
        sid = str(mrow["sample_id"])
        g = ts[ts.sample_id == sid].sort_values("point_index")
        t_s = g["t_rel_s"].to_numpy(float)
        y = g["heap_mib"].to_numpy(float)
        T = float(mrow["window_duration_s"])
        try:
            segs, diag = segment_window_attempt2(t_s, y, T, DEFAULT_ATTEMPT2_CONFIG)
        except Exception as exc:
            results_rows.append({"sample_id": sid, "error": repr(exc)})
            continue
        types = [s.segment_type for s in segs]
        results_rows.append(
            {
                "sample_id": sid,
                "label": int(mrow["label"]),
                "label_name": mrow["label_name"],
                "family": mrow["family"],
                "scenario_class": mrow["scenario_class"],
                "source_group": mrow["source_group"],
                "n_points": int(len(y)),
                "window_duration_s": T,
                "heap_start_mib": float(y[0]),
                "heap_end_mib": float(y[-1]),
                "attempt2_n_segments": int(len(segs)),
                "attempt2_segment_types": ";".join(types),
                "attempt2_slopes_json": json.dumps([round(s.slope_mib_per_min, 4) for s in segs]),
                "attempt2_durations_norm_json": json.dumps([round(s.duration_norm, 6) for s in segs]),
                "attempt2_sum_duration_norm": float(sum(s.duration_norm for s in segs)),
                "attempt2_n_oscillation_segments": int(sum(t.startswith("oscillation") for t in types)),
                "attempt2_n_outlier_points": int(sum(s.n_outliers for s in segs)),
                "attempt1_n_segments": int(old_res.loc[sid, "n_segments"]),
                "attempt1_slopes_json": old_res.loc[sid, "segment_slopes_json"],
                "n_segments_delta": int(len(segs) - int(old_res.loc[sid, "n_segments"])),
            }
        )
        for s in segs:
            row = {
                "sample_id": sid,
                "label": int(mrow["label"]),
                "label_name": mrow["label_name"],
                "family": mrow["family"],
                "attempt2_n_segments": len(segs),
                **s.as_dict(),
            }
            seg_rows.append(row)
        # new Attempt-2 figure in the same segmentation/ place
        plot_attempt2_window(
            sample_id=sid,
            label_name=str(mrow["label_name"]),
            family=str(mrow["family"]),
            t_rel_s=t_s,
            heap_mib=y,
            segments=segs,
            output_path=SEG_FIG_DIR / f"{sid}.png",
            config=DEFAULT_ATTEMPT2_CONFIG,
            subtitle=(
                "PELT/CostLinear attempt 1 moved to attempt_1/; "
                f"heap {y[0]:.1f} -> {y[-1]:.1f} MiB"
            ),
        )
        if (i + 1) % 20 == 0:
            print(f"processed {i + 1}/{len(manifest)} elapsed {time.time() - t_start:.1f}s")

    res_df = pd.DataFrame(results_rows)
    seg_df = pd.DataFrame(seg_rows)
    res_df.to_csv(ATTEMPT2_PROCESSED / "real_segmentation_results.csv", index=False)
    res_df.to_parquet(ATTEMPT2_PROCESSED / "real_segmentation_results.parquet", index=False)
    seg_df.to_csv(ATTEMPT2_PROCESSED / "real_segments.csv", index=False)
    seg_df.to_parquet(ATTEMPT2_PROCESSED / "real_segments.parquet", index=False)
    res_df.to_csv(T2 / "real_segmentation_results.csv", index=False)
    seg_df.to_csv(T2 / "real_segments.csv", index=False)

    # comparison table old vs new
    comp = res_df[
        [
            "sample_id", "label_name", "family", "attempt1_n_segments", "attempt2_n_segments",
            "n_segments_delta", "attempt2_segment_types", "attempt2_slopes_json",
            "attempt1_slopes_json", "attempt2_n_outlier_points",
        ]
    ].copy()
    comp.to_csv(T2 / "attempt1_vs_attempt2_segments.csv", index=False)

    summary = {
        "config": DEFAULT_ATTEMPT2_CONFIG.as_dict(),
        "n_windows": int(len(res_df)),
        "attempt1_n_segments_distribution": res_df["attempt1_n_segments"].value_counts().sort_index().to_dict(),
        "attempt2_n_segments_distribution": res_df["attempt2_n_segments"].value_counts().sort_index().to_dict(),
        "attempt2_mean_segments": float(res_df["attempt2_n_segments"].mean()),
        "attempt1_mean_segments": float(res_df["attempt1_n_segments"].mean()),
        "attempt2_n_windows_changed": int((res_df["n_segments_delta"] != 0).sum()),
        "attempt2_windows_with_oscillation_segment": int((res_df["attempt2_n_oscillation_segments"] > 0).sum()),
        "attempt2_oscillation_windows": res_df.loc[
            res_df["attempt2_n_oscillation_segments"] > 0, ["sample_id", "label_name", "attempt2_n_segments", "attempt2_segment_types"]
        ].to_dict(orient="records"),
        "sum_duration_norm_min_max": [
            float(res_df["attempt2_sum_duration_norm"].min()),
            float(res_df["attempt2_sum_duration_norm"].max()),
        ],
        "max_abs_slope_new": float(seg_df["slope_mib_per_min"].abs().max()),
        "runtime_s": time.time() - t_start,
    }
    with open(T2 / "attempt2_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)
    print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
