"""Phase 3 - padding, mask, K analysis and controlled merging of segments.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase3_fingerprint.py
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from features.fingerprint import (  # noqa: E402
    Segment,
    classify_fingerprint_quality,
    compute_merge_loss,
    feature_column_names,
    fingerprint_vectors,
    merge_adjacent_segments,
)
from ingestion import FIGURES_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402

P3_TABLES = ensure_dir(TABLES_DIR / "phase3")
P3_FIGS = ensure_dir(FIGURES_DIR / "phase3")
MERGE_FIGS = ensure_dir(P3_FIGS / "merge_examples")

DEFAULT_K = 8
K_CANDIDATES = [4, 6, 8, 10, 12, 16, 20, 24, 34]


def segment_from_row(row: pd.Series) -> Segment:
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


def plot_merge_example(
    sid: str,
    original: list[Segment],
    merged: list[Segment],
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    loss: dict,
    status: str,
    flags: list[str],
    out_series: Path,
    out_profile: Path,
) -> None:
    t_min = t_rel_s / 60.0
    fig, ax = plt.subplots(figsize=(10.5, 4.4))
    ax.plot(t_min, heap_mib, color="#7f7f7f", lw=0.6, marker="o", ms=1.3, alpha=0.65, label="raw Full GC After GC")
    # original boundaries light
    for seg in original[:-1]:
        ax.axvline(seg.t_partition_end_s / 60.0, color="#999999", ls=":", lw=0.6, alpha=0.5)
    # merged lines thick colored
    cmap = plt.get_cmap("tab10")
    for i, seg in enumerate(merged):
        xs = np.array([seg.t_partition_start_s / 60.0, seg.t_partition_end_s / 60.0])
        ys = seg.slope_mib_per_min * xs + seg.intercept_mib
        ax.plot(xs, ys, color=cmap(i % 10), lw=2.2, alpha=0.95)
        if i == 0:
            ax.plot([], [], color=cmap(0), lw=2.2, label=f"merged K={len(merged)} Theil-Sen lines")
    ax.set_xlabel("time, min")
    ax.set_ylabel("heap after Full GC, MiB")
    ax.set_title(
        f"{sid}: merge N={len(original)} -> K={len(merged)} | quality={status}\n"
        f"flags={';'.join(flags) if flags else '-'} | profile_RMSE={loss.get('profile_rmse_mib_per_min', 0):.3f} MiB/min",
        fontsize=8.5,
    )
    ax.grid(alpha=0.22)
    ax.legend(fontsize=7.5, loc="best")
    plt.tight_layout()
    plt.savefig(out_series, dpi=120)
    plt.close(fig)

    # slope-profile comparison (original vs merged) over normalized time
    fig, ax = plt.subplots(figsize=(10.5, 3.6))
    for seg in original:
        x0 = seg.t_partition_start_s / original[-1].t_partition_end_s
        x1 = seg.t_partition_end_s / original[-1].t_partition_end_s
        ax.hlines(seg.slope_mib_per_min, x0, x1, color="#1f77b4", lw=1.3, alpha=0.85)
    for seg in merged:
        x0 = seg.t_partition_start_s / original[-1].t_partition_end_s
        x1 = seg.t_partition_end_s / original[-1].t_partition_end_s
        ax.hlines(seg.slope_mib_per_min, x0, x1, color="#d62728", lw=2.2, alpha=0.9)
    ax.plot([], [], color="#1f77b4", lw=1.3, label=f"original N={len(original)} slopes")
    ax.plot([], [], color="#d62728", lw=2.2, label=f"merged K={len(merged)} slopes")
    ax.set_xlabel("normalised time (partition duration fraction)")
    ax.set_ylabel("segment slope b_i, MiB/min")
    ax.set_title(f"{sid}: slope profile before/after merging (K={len(merged)})")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out_profile, dpi=120)
    plt.close(fig)


def main() -> None:
    results = pd.read_csv(PROCESSED_DIR / "segmentation_results.csv")
    segments_df = pd.read_csv(PROCESSED_DIR / "segments.csv")
    ts = pd.read_parquet(PROCESSED_DIR / "windows_timeseries.parquet")
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv").set_index("sample_id")

    ts_groups = {sid: g.sort_values("point_index") for sid, g in ts.groupby("sample_id", sort=False)}
    seg_groups = {
        sid: [segment_from_row(r) for _, r in g.sort_values("segment_index").iterrows()]
        for sid, g in segments_df.groupby("sample_id", sort=False)
    }
    res_by_id = results.set_index("sample_id").to_dict(orient="index")

    # ------------------------------------------------------------------
    # K analysis: coverage and merge loss for every candidate K
    # ------------------------------------------------------------------
    k_rows = []
    dense_k_rows = []
    for K in K_CANDIDATES:
        merged_windows = 0
        ordinary_merged = 0
        status_counts = Counter()
        prof_rmse, recon_inc, trans_lost, sharp_lost, max_atten = [], [], [], [], []
        for sid, orig in seg_groups.items():
            n = len(orig)
            if n <= K:
                status, flags = "OK", []
                merged_windows += 0
            else:
                merged_windows += 1
                dense = bool(res_by_id[sid]["n_points"] > 40)
                if not dense:
                    ordinary_merged += 1
                g = ts_groups[sid]
                t_rel = g["t_rel_s"].to_numpy(float)
                y = g["heap_mib"].to_numpy(float)
                mseg, _ = merge_adjacent_segments(orig, K, t_rel, y)
                loss = compute_merge_loss(orig, mseg, n_total_points=len(y))
                status, flags = classify_fingerprint_quality(
                    n_original_segments=n, K=K, loss=loss
                )
                prof_rmse.append(loss["profile_rmse_mib_per_min"])
                recon_inc.append(loss["reconstruction_rmse_increase_mib"])
                trans_lost.append(loss["transitions_lost"])
                sharp_lost.append(loss["sharp_growth_segments_lost"])
                max_atten.append(loss["max_slope_attenuation_frac"])
                if res_by_id[sid]["n_points"] > 40:
                    dense_k_rows.append(
                        {
                            "K": K,
                            "sample_id": sid,
                            "n_points": int(res_by_id[sid]["n_points"]),
                            "original_segments": n,
                            "merge_count": n - K,
                            "profile_rmse_mib_per_min": loss["profile_rmse_mib_per_min"],
                            "reconstruction_rmse_original_mib": loss["reconstruction_rmse_original_mib"],
                            "reconstruction_rmse_merged_mib": loss["reconstruction_rmse_merged_mib"],
                            "reconstruction_rmse_increase_mib": loss["reconstruction_rmse_increase_mib"],
                            "transitions_before": loss["transitions_before"],
                            "transitions_after": loss["transitions_after"],
                            "transitions_lost": loss["transitions_lost"],
                            "sharp_growth_segments_before": loss["sharp_growth_segments_before"],
                            "sharp_growth_segments_lost": loss["sharp_growth_segments_lost"],
                            "max_slope_before_mib_per_min": loss["max_slope_before_mib_per_min"],
                            "max_slope_after_mib_per_min": loss["max_slope_after_mib_per_min"],
                            "max_slope_attenuation_frac": loss["max_slope_attenuation_frac"],
                            "quality_status": status,
                            "quality_flags": ";".join(flags),
                        }
                    )
            status_counts[status] += 1
        k_rows.append(
            {
                "K": K,
                "feature_dim_A": K,
                "feature_dim_B": 2 * K,
                "feature_dim_C": 3 * K,
                "n_windows_total": len(seg_groups),
                "n_windows_N_le_K_no_merge": len(seg_groups) - merged_windows,
                "n_windows_merged": merged_windows,
                "n_ordinary_windows_merged": ordinary_merged,
                "frac_windows_no_merge": (len(seg_groups) - merged_windows) / len(seg_groups),
                "mean_profile_rmse_merged": float(np.mean(prof_rmse)) if prof_rmse else 0.0,
                "max_profile_rmse_merged": float(np.max(prof_rmse)) if prof_rmse else 0.0,
                "max_reconstruction_rmse_increase_mib": float(np.max(recon_inc)) if recon_inc else 0.0,
                "mean_transitions_lost_merged": float(np.mean(trans_lost)) if trans_lost else 0.0,
                "total_sharp_growth_segments_lost": int(np.sum(sharp_lost)),
                "max_slope_attenuation_frac": float(np.max(max_atten)) if max_atten else 0.0,
                "quality_status_counts": json.dumps(dict(status_counts)),
            }
        )
    k_df = pd.DataFrame(k_rows)
    dense_k_df = pd.DataFrame(dense_k_rows)
    k_df.to_csv(P3_TABLES / "k_analysis.csv", index=False)
    dense_k_df.to_csv(P3_TABLES / "dense_windows_merge_by_k.csv", index=False)
    print("K analysis:")
    print(k_df[["K", "feature_dim_C", "n_windows_N_le_K_no_merge", "n_windows_merged", "n_ordinary_windows_merged", "mean_profile_rmse_merged", "max_reconstruction_rmse_increase_mib", "quality_status_counts"]].to_string(index=False))

    # ------------------------------------------------------------------
    # Default K=8: merge, loss metrics, merge logs, fingerprints
    # ------------------------------------------------------------------
    loss_rows = []
    merged_segment_rows = []
    merge_logs: list[dict] = []
    fp_check_rows = []
    merged_by_id: dict[str, list[Segment]] = {}
    original_by_id: dict[str, list[Segment]] = {}

    for sid, orig in seg_groups.items():
        g = ts_groups[sid]
        t_rel = g["t_rel_s"].to_numpy(float)
        y = g["heap_mib"].to_numpy(float)
        original_by_id[sid] = orig
        n = len(orig)
        mrow = manifest.loc[sid]
        if n > DEFAULT_K:
            mseg, log = merge_adjacent_segments(orig, DEFAULT_K, t_rel, y)
            loss = compute_merge_loss(orig, mseg, n_total_points=len(y))
            status, flags = classify_fingerprint_quality(
                n_original_segments=n, K=DEFAULT_K, loss=loss
            )
        else:
            mseg = orig
            log = []
            loss = {
                "n_original_segments": n,
                "n_merged_segments": n,
                "merge_count": 0,
                "profile_rmse_mib_per_min": 0.0,
                "profile_max_abs_slope_delta_mib_per_min": 0.0,
                "reconstruction_rmse_original_mib": float(
                    np.sqrt(
                        sum(s.rmse_theil_sen_mib**2 * s.n_points for s in orig) / len(y)
                    )
                ),
                "reconstruction_rmse_merged_mib": float(
                    np.sqrt(
                        sum(s.rmse_theil_sen_mib**2 * s.n_points for s in orig) / len(y)
                    )
                ),
                "reconstruction_rmse_increase_mib": 0.0,
                "reconstruction_rmse_ratio": 1.0,
                "transitions_before": 0,
                "transitions_after": 0,
                "transitions_lost": 0,
                "sign_changes_before": 0,
                "sign_changes_after": 0,
                "sign_changes_lost": 0,
                "sharp_growth_segments_before": 0,
                "sharp_growth_segments_lost": 0,
                "max_sharp_slope_attenuation_frac": 0.0,
                "max_slope_before_mib_per_min": float(max(s.slope_mib_per_min for s in orig)),
                "max_slope_after_mib_per_min": float(max(s.slope_mib_per_min for s in orig)),
                "max_slope_attenuation_frac": 0.0,
                "min_slope_before_mib_per_min": float(min(s.slope_mib_per_min for s in orig)),
                "min_slope_after_mib_per_min": float(min(s.slope_mib_per_min for s in orig)),
            }
            # count transitions in original (for reporting) even when no merge
            jumps = sum(
                1
                for a, b in zip(orig[:-1], orig[1:])
                if abs(b.slope_mib_per_min - a.slope_mib_per_min) > 0.25
            )
            sign = sum(1 for a, b in zip(orig[:-1], orig[1:]) if a.slope_mib_per_min * b.slope_mib_per_min < 0)
            loss["transitions_before"] = jumps
            loss["transitions_after"] = jumps
            loss["sign_changes_before"] = sign
            loss["sign_changes_after"] = sign
            status, flags = "OK", []
        merged_by_id[sid] = mseg
        merge_logs.append({"sample_id": sid, "K": DEFAULT_K, "merge_log": log})
        row = {
            "sample_id": sid,
            "scenario_id": mrow["scenario_id"],
            "run_id": mrow["run_id"],
            "label": int(mrow["label"]),
            "label_name": mrow["label_name"],
            "family": mrow["family"],
            "source_group": mrow["source_group"],
            "scenario_class": mrow["scenario_class"],
            "n_points": int(mrow["n_points"]),
            "K": DEFAULT_K,
            "original_segment_count": n,
            "merged_segment_count": len(mseg),
            "merge_count": int(loss["merge_count"]),
            "merge_quality_status": status,
            "merge_quality_flags": ";".join(flags),
            "n_merge_steps_logged": len(log),
        }
        row.update({k: v for k, v in loss.items() if k not in ("n_original_segments", "n_merged_segments", "merge_count")})
        loss_rows.append(row)
        for s in mseg:
            d = {"sample_id": sid, "label_name": mrow["label_name"], **s.as_dict()}
            merged_segment_rows.append(d)
        # fingerprint vectors check
        fp = fingerprint_vectors(mseg, DEFAULT_K, "C")
        sum_d_real = float(fp["d"].sum())
        sum_d_check = float(sum(s.duration_norm for s in mseg))
        fp_check_rows.append(
            {
                "sample_id": sid,
                "K": DEFAULT_K,
                "N_merged": len(mseg),
                "mask_sum": float(fp["m"].sum()),
                "mask_matches_N": bool(np.all(fp["m"][: len(mseg)] == 1) and np.all(fp["m"][len(mseg) :] == 0)),
                "b_padded_zero_tail": bool(np.all(fp["b"][len(mseg) :] == 0)),
                "d_padded_zero_tail": bool(np.all(fp["d"][len(mseg) :] == 0)),
                "sum_d_norm": sum_d_check,
                "sum_d_norm_vs_1_err": abs(sum_d_check - 1.0),
                "vector_dim_C": int(len(fp["x"])),
                "expected_dim_C": 3 * DEFAULT_K,
            }
        )

    loss_df = pd.DataFrame(loss_rows)
    merged_seg_df = pd.DataFrame(merged_segment_rows)
    fp_check_df = pd.DataFrame(fp_check_rows)
    loss_df.to_csv(PROCESSED_DIR / "merge_loss_k8.csv", index=False)
    loss_df.to_parquet(PROCESSED_DIR / "merge_loss_k8.parquet", index=False)
    loss_df.to_csv(P3_TABLES / "merge_loss_k8.csv", index=False)
    merged_seg_df.to_csv(PROCESSED_DIR / "merged_segments_k8.csv", index=False)
    merged_seg_df.to_parquet(PROCESSED_DIR / "merged_segments_k8.parquet", index=False)
    fp_check_df.to_csv(P3_TABLES / "fingerprint_padding_mask_checks_k8.csv", index=False)
    with open(PROCESSED_DIR / "merge_logs_k8.jsonl", "w", encoding="utf-8") as fh:
        for rec in merge_logs:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    # CSV merge log only with actual merges (all steps for dense windows)
    log_rows = []
    for rec in merge_logs:
        for step in rec["merge_log"]:
            log_rows.append({"sample_id": rec["sample_id"], "K": rec["K"], **step})
    pd.DataFrame(log_rows).to_csv(PROCESSED_DIR / "merge_logs_k8_steps.csv", index=False)
    pd.DataFrame(log_rows).to_csv(P3_TABLES / "merge_logs_k8_steps.csv", index=False)

    print("\nMerged windows at K=8:")
    cols = [
        "sample_id",
        "n_points",
        "original_segment_count",
        "merge_count",
        "profile_rmse_mib_per_min",
        "reconstruction_rmse_original_mib",
        "reconstruction_rmse_merged_mib",
        "reconstruction_rmse_increase_mib",
        "transitions_before",
        "transitions_after",
        "transitions_lost",
        "sharp_growth_segments_before",
        "sharp_growth_segments_lost",
        "max_slope_before_mib_per_min",
        "max_slope_after_mib_per_min",
        "max_slope_attenuation_frac",
        "merge_quality_status",
        "merge_quality_flags",
    ]
    print(loss_df.loc[loss_df.merge_count > 0, cols].to_string(index=False))

    # sanity checks
    max_err = fp_check_df["sum_d_norm_vs_1_err"].max()
    assert max_err < 1e-8, f"Duration sum error {max_err}"
    assert fp_check_df["mask_matches_N"].all()
    assert fp_check_df["b_padded_zero_tail"].all()
    assert fp_check_df["d_padded_zero_tail"].all()
    assert (fp_check_df["vector_dim_C"] == fp_check_df["expected_dim_C"]).all()
    summary = {
        "default_K_working": DEFAULT_K,
        "k_analysis": k_df.to_dict(orient="records"),
        "merged_windows_k8": loss_df.loc[loss_df.merge_count > 0, cols].to_dict(orient="records"),
        "n_windows_total": int(len(loss_df)),
        "n_windows_merged_k8": int((loss_df.merge_count > 0).sum()),
        "quality_status_counts_k8": loss_df["merge_quality_status"].value_counts().to_dict(),
        "max_sum_d_norm_error": float(max_err),
        "all_padding_mask_checks_passed": True,
        "fingerprint_variants_dims_k8": {
            "A": feature_column_names(DEFAULT_K, "A"),
            "B_dim": len(feature_column_names(DEFAULT_K, "B")),
            "C_dim": len(feature_column_names(DEFAULT_K, "C")),
        },
    }
    with open(P3_TABLES / "phase3_summary.json", "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2, default=str)

    # ------------------------------------------------------------------
    # Visualisations
    # ------------------------------------------------------------------
    plt.rcParams.update({"figure.dpi": 120, "font.size": 9})

    # K analysis figure
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    axes[0].plot(k_df["K"], k_df["frac_windows_no_merge"], marker="o", color="#4c78a8")
    axes[0].axhline(1.0, color="gray", ls="--", lw=0.7)
    axes[0].set_xlabel("K (maximum number of segments)")
    axes[0].set_ylabel("fraction of windows with N <= K (no merge)")
    axes[0].set_title("Coverage of segment-count distribution by K")
    axes[0].grid(alpha=0.25)
    for _, rr in dense_k_df.iterrows():
        axes[1].plot(
            dense_k_df.loc[dense_k_df.sample_id == rr["sample_id"], "K"],
            dense_k_df.loc[dense_k_df.sample_id == rr["sample_id"], "profile_rmse_mib_per_min"],
            marker="o",
            ms=3,
            label=rr["sample_id"],
        )
    axes[1].set_xlabel("K")
    axes[1].set_ylabel("profile RMSE before/after merge, MiB/min")
    axes[1].set_title("Merge loss on 4 dense windows vs K")
    axes[1].legend(fontsize=7)
    axes[1].grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(P3_FIGS / "k_analysis.png")
    plt.close()

    # merge examples for dense windows (K=8)
    dense_sids = loss_df.loc[loss_df.merge_count > 0, "sample_id"].tolist()
    for sid in dense_sids:
        g = ts_groups[sid]
        t_rel = g["t_rel_s"].to_numpy(float)
        y = g["heap_mib"].to_numpy(float)
        loss = loss_df.set_index("sample_id").loc[sid].to_dict()
        plot_merge_example(
            sid=sid,
            original=original_by_id[sid],
            merged=merged_by_id[sid],
            t_rel_s=t_rel,
            heap_mib=y,
            loss=loss,
            status=str(loss["merge_quality_status"]),
            flags=[f for f in str(loss["merge_quality_flags"]).split(";") if f and f != "nan"],
            out_series=MERGE_FIGS / f"merge_{sid}_series.png",
            out_profile=MERGE_FIGS / f"merge_{sid}_profile.png",
        )

    # padding/mask illustration examples for N=1,2,4
    example_ids = ["CS_LEAK_01", "BENIGN_012", "BENIGN_056", "NT_LEAK_ACCEL"]
    fig, axes = plt.subplots(len(example_ids), 1, figsize=(10.5, 1.55 * len(example_ids)))
    for ax, sid in zip(axes, example_ids):
        mseg = merged_by_id[sid]
        fp = fingerprint_vectors(mseg, DEFAULT_K, "C")
        mat = np.vstack([fp["b"], fp["d"], fp["m"]])
        ax.imshow(mat, aspect="auto", cmap="viridis", vmin=0, vmax=max(1e-9, float(mat[:2].max())))
        for i in range(3):
            for j in range(DEFAULT_K):
                val = mat[i, j]
                txt = "0" if val == 0 else (f"{val:.2f}" if i < 2 else "1")
                ax.text(j, i, txt, ha="center", va="center", fontsize=6.5, color="white" if val < 0.6 * max(1e-9, float(mat[:2].max())) else "black")
        ax.set_yticks([0, 1, 2])
        ax.set_yticklabels(["b (MiB/min)", "d (norm)", "mask"])
        ax.set_xticks(range(DEFAULT_K))
        ax.set_xticklabels([f"{i + 1}" for i in range(DEFAULT_K)], fontsize=7)
        ax.set_title(f"{sid}: N_merged={len(mseg)}, K={DEFAULT_K}", fontsize=8)
    axes[-1].set_xlabel("fingerprint position (segments in temporal order, then zero padding)")
    plt.tight_layout()
    plt.savefig(P3_FIGS / "padding_mask_examples_k8.png")
    plt.close()

    print("\nPhase 3 complete. Summary saved.")
    print(json.dumps({"quality_status_counts_k8": summary["quality_status_counts_k8"], "max_sum_d_norm_error": max_err}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
