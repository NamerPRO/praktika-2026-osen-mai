"""Phase 6 (Stage X) - final report visualisations from real experimental data.

Generates numbered figures 01..12 required by the task plus calibration,
ablation and family-holdout diagnostics in reports/figures/final/.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/phase6_visualization_report.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import (
    average_precision_score,
    confusion_matrix,
    precision_recall_curve,
    roc_auc_score,
    roc_curve,
)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

from ingestion import FIGURES_DIR, PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402

S9 = TABLES_DIR / "phase5_stage9"
FINAL_FIGS = ensure_dir(FIGURES_DIR / "final")
plt.rcParams.update({"figure.dpi": 130, "font.size": 9})

PRIMARY_PROTOCOL = "inner_threshold"


def load_all():
    d = {}
    d["manifest"] = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv").set_index("sample_id")
    d["seg"] = pd.read_csv(PROCESSED_DIR / "segmentation_results.csv")
    d["segments"] = pd.read_csv(PROCESSED_DIR / "segments.csv")
    d["merged"] = pd.read_csv(PROCESSED_DIR / "merged_segments_k8.csv")
    d["merge_loss"] = pd.read_csv(PROCESSED_DIR / "merge_loss_k8.csv")
    d["ts"] = pd.read_parquet(PROCESSED_DIR / "windows_timeseries.parquet")
    d["oof"] = pd.read_csv(S9 / "stage9_oof_predictions.csv")
    d["metrics"] = pd.read_csv(S9 / "stage9_metrics_wide.csv")
    d["cal"] = pd.read_csv(S9 / "stage9_calibration_summary.csv")
    d["rel"] = pd.read_csv(S9 / "stage9_reliability_bins.csv")
    d["family_err"] = pd.read_csv(S9 / "stage9_family_error_analysis.csv")
    d["tag_err"] = pd.read_csv(S9 / "stage9_tag_fp_analysis.csv")
    d["err_pred"] = pd.read_csv(S9 / "stage9_error_analysis_predictions.csv")
    d["ablation"] = pd.read_csv(S9 / "stage9_ablation_metrics.csv")
    d["holdout"] = pd.read_csv(S9 / "stage9_family_holdout.csv")
    d["thresholds"] = pd.read_csv(S9 / "stage9_inner_thresholds.csv")
    d["dataset_c"] = pd.read_csv(ROOT / "data" / "datasets" / "dataset_C_bdmask.csv")
    return d


def draw_window(
    ax,
    sid: str,
    ts: pd.DataFrame,
    segs: pd.DataFrame,
    manifest: pd.DataFrame,
    *,
    title_prefix: str = "",
    show_slopes: bool = True,
    line_width: float = 1.3,
    marker_size: float = 2.2,
    show_ols: bool = False,
):
    g = ts[ts.sample_id == sid].sort_values("point_index")
    t_min = g["t_rel_min"].to_numpy(float)
    y = g["heap_mib"].to_numpy(float)
    s = segs[segs.sample_id == sid].sort_values("segment_index")
    dense = len(y) > 60
    ax.plot(t_min, y, color="#777777", lw=0.7, marker="o", ms=marker_size if not dense else 1.0, alpha=0.7)
    bounds = s["t_partition_end_s"].to_numpy(float)[:-1] / 60.0
    for b in bounds:
        ax.axvline(b, color="black", ls=":", lw=0.7, alpha=0.65)
    colors = plt.get_cmap("tab10")
    for k, (_, seg) in enumerate(s.iterrows()):
        xs = np.array([seg["t_partition_start_s"] / 60.0, seg["t_partition_end_s"] / 60.0])
        ys = seg["slope_mib_per_min"] * xs + seg["intercept_mib"]
        ax.plot(xs, ys, color=colors(k % 10), lw=line_width, alpha=0.95)
        if show_ols:
            ys2 = seg["ols_slope_mib_per_min"] * xs + seg["ols_intercept_mib"]
            ax.plot(xs, ys2, color="#1f77b4", lw=0.8, alpha=0.7)
        if show_slopes and len(s) <= 8:
            xm = 0.5 * (xs[0] + xs[1])
            ym = seg["slope_mib_per_min"] * xm + seg["intercept_mib"]
            ax.annotate(f"{seg['slope_mib_per_min']:.2f}", (xm, ym), textcoords="offset points",
                        xytext=(0, 5), ha="center", fontsize=6.4, color="#b22222")
    row = manifest.loc[sid]
    nm = len(s)
    ax.set_title(
        f"{title_prefix}{sid} [{row['label_name']}] N={nm}, n={len(y)}\n{row['scenario_class']}",
        fontsize=8.2,
    )
    ax.set_xlabel("time, min", fontsize=7.5)
    ax.set_ylabel("heap after Full GC, MiB", fontsize=7.5)
    ax.tick_params(labelsize=7)
    ax.grid(alpha=0.22)


def main():
    d = load_all()
    manifest = d["manifest"]
    ts = d["ts"]
    segs = d["segments"]
    metrics = d["metrics"].copy()

    # ---------------------------------------------------------------- 01
    seg_res = d["seg"]
    dense_ids = set(seg_res.loc[seg_res.n_points > 40, "sample_id"])
    non_dense = seg_res[seg_res["sample_id"].isin(dense_ids) == False]
    cats = sorted(non_dense["n_segments"].unique())
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.8), gridspec_kw={"width_ratios": [2.2, 1]})
    xs = np.arange(len(cats))
    for lab, color, offset in [("benign", "#4c78a8", -0.2), ("leak", "#e45756", 0.2)]:
        sub = non_dense[non_dense.label_name == lab]
        vals = [int((sub.n_segments == c).sum()) for c in cats]
        axes[0].bar(xs + offset, vals, width=0.4, label=lab, color=color)
        for x, v in zip(xs + offset, vals):
            if v > 0:
                axes[0].text(x, v + 1.5, str(v), ha="center", fontsize=7)
    axes[0].set_xticks(xs)
    axes[0].set_xticklabels([str(c) for c in cats])
    axes[0].set_xlabel("N segments (non-dense windows, n<=40)")
    axes[0].set_ylabel("windows")
    axes[0].set_title("Segment count distribution (156 non-dense windows)")
    axes[0].legend(fontsize=8)
    axes[0].grid(axis="y", alpha=0.25)
    dense = seg_res[seg_res.n_points > 40].sort_values("n_points")
    ypos = np.arange(len(dense))
    axes[1].barh(ypos, dense["n_segments"], color="#54a24b")
    axes[1].set_yticks(ypos)
    axes[1].set_yticklabels([f"{r.sample_id}\n(n={int(r.n_points)})" for _, r in dense.iterrows()], fontsize=7)
    for yv, n in zip(ypos, dense["n_segments"]):
        axes[1].text(n + 0.5, yv, str(int(n)), va="center", fontsize=8)
    axes[1].set_xlabel("N segments")
    axes[1].set_title("4 dense benign windows (n>40)")
    axes[1].set_xlim(0, dense["n_segments"].max() * 1.15)
    axes[1].grid(axis="x", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "01_segment_count_distribution.png")
    plt.close()

    # ---------------------------------------------------------------- 02
    seg_meta = segs.merge(
        seg_res[["sample_id", "n_points"]].rename(columns={"n_points": "window_points"}),
        on="sample_id",
        how="left",
    )
    seg_norm = seg_meta[seg_meta.window_points <= 40].copy()
    clipped = seg_norm[seg_norm.slope_mib_per_min.abs() > 50]
    seg_plot = seg_norm[seg_norm.slope_mib_per_min.abs() <= 50]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    bins = np.linspace(-15, 15, 61)
    for lab, color in [("benign", "#4c78a8"), ("leak", "#e45756")]:
        v = seg_plot.loc[seg_plot.label_name == lab, "slope_mib_per_min"].to_numpy(float)
        axes[0].hist(v, bins=bins, histtype="stepfilled", alpha=0.45, color=color, label=f"{lab} (n={len(v)})")
    axes[0].axvline(0, color="gray", lw=0.7, ls="--")
    axes[0].set_xlabel("segment Theil-Sen slope b_i, MiB/min")
    axes[0].set_ylabel("segments")
    axes[0].set_title(f"Distribution of segment slopes (non-dense; |b|<=50 shown, {len(clipped)} clipped)")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.25)
    # log-scale full including dense extremes, by label
    all_seg = seg_meta[seg_meta.slope_mib_per_min.abs() > 1e-4]
    bins_log = np.logspace(-2, 5.2, 50)
    for lab, color in [("benign", "#4c78a8"), ("leak", "#e45756")]:
        v = all_seg.loc[all_seg.label_name == lab, "slope_mib_per_min"].abs().to_numpy(float)
        axes[1].hist(v, bins=bins_log, histtype="step", lw=1.5, color=color, label=lab)
    axes[1].set_xscale("log")
    axes[1].set_xlabel("|b_i|, MiB/min (log scale, all 160 windows)")
    axes[1].set_ylabel("segments")
    axes[1].set_title("Absolute slope magnitude incl. dense bursty segments")
    axes[1].legend(fontsize=8)
    axes[1].grid(alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "02_slope_distribution.png")
    plt.close()

    # ---------------------------------------------------------------- 03
    dur_plot = seg_norm[seg_norm.duration_norm > 0]
    fig, axes = plt.subplots(1, 2, figsize=(11, 3.8))
    bins = np.linspace(0, 1, 41)
    for lab, color in [("benign", "#4c78a8"), ("leak", "#e45756")]:
        v = dur_plot.loc[dur_plot.label_name == lab, "duration_norm"].to_numpy(float)
        axes[0].hist(v, bins=bins, histtype="stepfilled", alpha=0.45, color=color, label=f"{lab} (n={len(v)})")
    axes[0].set_xlabel("normalised segment duration d_i = duration_i / T")
    axes[0].set_ylabel("segments")
    axes[0].set_title("Distribution of normalised segment durations (non-dense windows)")
    axes[0].legend(fontsize=8)
    axes[0].grid(alpha=0.25)
    # box/strip by label, excluding single-segment windows? Show only windows N>1 for multi-segment duration structure
    multi = dur_plot[dur_plot.sample_id.isin(seg_res.loc[seg_res.n_segments > 1, "sample_id"])]
    data_box = [multi.loc[multi.label_name == lab, "duration_norm"].to_numpy(float) for lab in ["benign", "leak"]]
    axes[1].boxplot(data_box, tick_labels=["benign", "leak"], showfliers=False)
    rng = np.random.default_rng(1)
    for i, (lab, color) in enumerate([("benign", "#4c78a8"), ("leak", "#e45756")], start=1):
        v = data_box[i - 1]
        axes[1].scatter(i + rng.uniform(-0.08, 0.08, len(v)), v, s=12, alpha=0.6, color=color)
    axes[1].set_ylabel("d_i (only windows with N>1)")
    axes[1].set_title("Segment durations in multi-segment windows")
    axes[1].grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "03_duration_distribution.png")
    plt.close()

    # ---------------------------------------------------------------- 04 successful examples
    success = [
        ("BENIGN_012", "benign bounded cache: fill -> plateau"),
        ("NT_LEAK_ACCEL", "leak: accelerating (two slopes 5.61 -> 8.49)"),
        ("BENIGN_017", "benign periodic working set: alternating spikes"),
        ("BENIGN_039", "benign SoftReference release: growth -> drop -> flat"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.0))
    for ax, (sid, desc) in zip(axes.flat, success):
        draw_window(ax, sid, ts, segs, manifest, title_prefix="", show_slopes=True)
        ax.set_title(f"{sid} [{manifest.loc[sid, 'label_name']}] - {desc}\n{manifest.loc[sid, 'scenario_class']}; slopes annotated (MiB/min)", fontsize=8)
    plt.suptitle("Examples of interpretable / successful segmentation (real windows)", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FINAL_FIGS / "04_successful_segmentation_examples.png")
    plt.close()

    # ---------------------------------------------------------------- 05 failed segmentation examples
    failed = [
        ("CS_BENIGN_03", "benign bounded lifecycle: linear growth, N=1 - indistinguishable from linear leak"),
        ("BENIGN_040", "dense SoftRef/WeakRef bursts: N=34 spurious segments, extreme short-lived slopes"),
        ("BENIGN_051", "high-frequency Full GC bursts: N=34 micro-segments"),
        ("BENIGN_098", "bursty release with huge spikes: N=18, |b| up to 9.8e4 MiB/min"),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.0))
    for ax, (sid, desc) in zip(axes.flat, failed):
        draw_window(ax, sid, ts, segs, manifest, title_prefix="", show_slopes=False, line_width=0.9, marker_size=1.5)
        ax.set_title(f"{sid} [{manifest.loc[sid, 'label_name']}] - {desc}\n{manifest.loc[sid, 'scenario_class']}", fontsize=7.8)
    plt.suptitle("Examples of unsuccessful / problematic segmentation (real windows)", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.96])
    plt.savefig(FINAL_FIGS / "05_failed_segmentation_examples.png")
    plt.close()

    # ---------------------------------------------------------------- 06 merge examples
    fig, axes = plt.subplots(2, 2, figsize=(13, 7.2))
    dense_sids = d["merge_loss"].loc[d["merge_loss"].merge_count > 0, "sample_id"].tolist()
    seg_for_merge = d["merged"]
    for ax, sid in zip(axes.flat, dense_sids):
        g = ts[ts.sample_id == sid].sort_values("point_index")
        s = seg_for_merge[seg_for_merge.sample_id == sid].sort_values("segment_index")
        loss = d["merge_loss"].set_index("sample_id").loc[sid]
        ax.plot(g.t_rel_min, g.heap_mib, color="#888888", lw=0.5, marker="o", ms=1.0, alpha=0.55)
        colors = plt.get_cmap("tab10")
        for k, (_, seg) in enumerate(s.iterrows()):
            xs = np.array([seg.t_partition_start_s / 60.0, seg.t_partition_end_s / 60.0])
            ax.plot(xs, seg.slope_mib_per_min * xs + seg.intercept_mib, color=colors(k % 10), lw=2.0)
        ax.set_title(
            f"{sid}: N={int(loss.original_segment_count)} -> K=8, status={loss.merge_quality_status}\n"
            f"profile RMSE={loss.profile_rmse_mib_per_min:.2f} MiB/min, reconstruction +{loss.reconstruction_rmse_increase_mib:.1f} MiB",
            fontsize=7.8,
        )
        ax.set_xlabel("time, min", fontsize=7.5)
        ax.set_ylabel("heap, MiB", fontsize=7.5)
        ax.tick_params(labelsize=7)
        ax.grid(alpha=0.2)
    plt.suptitle("Controlled merging N>K (K=8): real dense benign windows and their Theil-Sen merged lines", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(FINAL_FIGS / "06_merge_examples.png")
    plt.close()

    # ---------------------------------------------------------------- 07 original vs reconstructed profile
    show_ids = ["BENIGN_040", "BENIGN_051"]
    fig, axes = plt.subplots(2, 2, figsize=(13, 6.8))
    for col, sid in enumerate(show_ids):
        orig = segs[segs.sample_id == sid].sort_values("segment_index")
        merged = d["merged"][d["merged"].sample_id == sid].sort_values("segment_index")
        T = orig.t_partition_end_s.max()
        ax0 = axes[0, col]
        for _, seg in orig.iterrows():
            ax0.hlines(seg.slope_mib_per_min, seg.t_partition_start_s / T, seg.t_partition_end_s / T, color="#1f77b4", lw=1.2, alpha=0.8)
        for _, seg in merged.iterrows():
            ax0.hlines(seg.slope_mib_per_min, seg.t_partition_start_s / T, seg.t_partition_end_s / T, color="#d62728", lw=2.2)
        ax0.set_yscale("symlog", linthresh=1.0)
        ax0.set_title(f"{sid}: original N={len(orig)} vs merged K={len(merged)} slope profile", fontsize=8.5)
        ax0.set_ylabel("slope, MiB/min (symlog)")
        ax0.plot([], [], color="#1f77b4", lw=1.2, label="original N slopes")
        ax0.plot([], [], color="#d62728", lw=2.2, label="reconstructed merged K slopes")
        ax0.legend(fontsize=7)
        ax0.grid(alpha=0.25)
        ax1 = axes[1, col]
        g = ts[ts.sample_id == sid].sort_values("point_index")
        ax1.plot(g.t_rel_min, g.heap_mib, color="#888888", lw=0.7, marker="o", ms=1.4, alpha=0.7, label="original Full GC After GC")
        colors = plt.get_cmap("tab10")
        for k, (_, seg) in enumerate(merged.iterrows()):
            xs = np.array([seg.t_partition_start_s / 60.0, seg.t_partition_end_s / 60.0])
            ax1.plot(xs, seg.slope_mib_per_min * xs + seg.intercept_mib, color=colors(k % 10), lw=2.0,
                     label="reconstructed K=8 Theil-Sen" if k == 0 else None)
        ax1.set_xlabel("time, min")
        ax1.set_ylabel("heap, MiB")
        ax1.set_title(f"{sid}: original series and reconstructed K=8 profile", fontsize=8.5)
        ax1.legend(fontsize=7)
        ax1.grid(alpha=0.25)
    plt.suptitle("Original vs reconstructed profile (merged K=8 representation of dense windows)", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(FINAL_FIGS / "07_original_vs_reconstructed_profile.png")
    plt.close()

    # ---------------------------------------------------------------- 08 variant comparison A/B/C (+ RF)
    models_order = ["catboost_A", "catboost_B", "catboost_C", "random_forest_C"]
    labels_map = {"catboost_A": "CatBoost A (b)", "catboost_B": "CatBoost B (b+d)",
                  "catboost_C": "CatBoost C (b+d+mask)", "random_forest_C": "RF C (b+d+mask)"}
    protocols = ["raw_05", "inner_threshold", "calibrated_05"]
    protocol_titles = {"raw_05": "raw probabilities, threshold 0.5",
                       "inner_threshold": "threshold chosen on inner train group-CV",
                       "calibrated_05": "nested Platt calibration, threshold 0.5"}
    metric_show = ["F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    fig, axes = plt.subplots(1, 3, figsize=(15, 4.2), sharey=True)
    colors = ["#4c78a8", "#f58518", "#54a24b", "#b279a2"]
    for ax, proto in zip(axes, protocols):
        sub = metrics[metrics.protocol == proto].set_index("model")
        xs = np.arange(len(metric_show))
        w = 0.8 / len(models_order)
        for j, m in enumerate(models_order):
            vals = [float(sub.loc[m, mt]) for mt in metric_show]
            ax.bar(xs + (j - 1.5) * w, vals, width=w, color=colors[j], label=labels_map[m])
        ax.set_xticks(xs)
        ax.set_xticklabels(["F1", "Balanced\nAcc.", "PR-AUC", "ROC-AUC"], fontsize=8)
        ax.set_ylim(0, 1.05)
        ax.set_title(protocol_titles[proto], fontsize=9)
        ax.grid(axis="y", alpha=0.25)
    axes[0].set_ylabel("OOF metric value")
    axes[0].legend(fontsize=7, loc="lower right")
    plt.suptitle("Comparison of feature variants b, b+d, b+d+mask (CatBoost) and RF baseline, grouped CV", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(FINAL_FIGS / "08_variant_comparison_ABC.png")
    plt.close()

    # ---------------------------------------------------------------- 09 confusion matrices
    oof = d["oof"]
    err_pred = d["err_pred"]
    cm_specs = [
        ("CatBoost C raw 0.5", err_pred[err_pred.protocol == "raw_05"][["label", "y_pred"]].to_numpy()),
        ("CatBoost C inner threshold", err_pred[err_pred.protocol == "inner_threshold"][["label", "y_pred"]].to_numpy()),
        ("CatBoost C calibrated 0.5", err_pred[err_pred.protocol == "calibrated_05"][["label", "y_pred"]].to_numpy()),
        ("RF C raw 0.5", oof[oof.model == "random_forest_C"][["label", "pred_raw_05"]].to_numpy()),
    ]
    fig, axes = plt.subplots(2, 2, figsize=(9.5, 7.5))
    cmap = LinearSegmentedColormap.from_list("cm", ["#f7fbff", "#08306b"])
    for ax, (title, arr) in zip(axes.flat, cm_specs):
        cm = confusion_matrix(arr[:, 0], arr[:, 1], labels=[0, 1])
        im = ax.imshow(cm, cmap=cmap)
        for i in range(2):
            for j in range(2):
                ax.text(j, i, str(int(cm[i, j])), ha="center", va="center",
                        color="white" if cm[i, j] > cm.max() / 2 else "black", fontsize=13, fontweight="bold")
        ax.set_xticks([0, 1])
        ax.set_yticks([0, 1])
        ax.set_xticklabels(["Pred Benign", "Pred Leak"])
        ax.set_yticklabels(["True Benign", "True Leak"])
        ax.set_title(title, fontsize=9.5)
    plt.suptitle("Confusion matrices (OOF over all 160 windows, grouped CV)", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.95])
    plt.savefig(FINAL_FIGS / "09_confusion_matrices.png")
    plt.close()

    # ---------------------------------------------------------------- 10 & 11 PR / ROC curves
    curve_models = ["catboost_A", "catboost_B", "catboost_C", "catboost_C_balanced", "random_forest_C"]
    curve_labels = {"catboost_A": "CatBoost A (b)", "catboost_B": "CatBoost B (b+d)",
                    "catboost_C": "CatBoost C (b+d+mask)", "catboost_C_balanced": "CatBoost C balanced",
                    "random_forest_C": "RF C baseline"}
    curve_colors = {"catboost_A": "#4c78a8", "catboost_B": "#f58518", "catboost_C": "#54a24b",
                    "catboost_C_balanced": "#e45756", "random_forest_C": "#b279a2"}
    y_all = oof[oof.model == "catboost_C"].label.to_numpy(int)
    fig_pr, ax_pr = plt.subplots(figsize=(7.2, 5.4))
    fig_roc, ax_roc = plt.subplots(figsize=(7.2, 5.4))
    for m in curve_models:
        sub = oof[oof.model == m].set_index("sample_id").loc[oof[oof.model == "catboost_C"].sample_id]
        p = sub["prob_raw"].to_numpy(float)
        y = sub["label"].to_numpy(int)
        prec, rec, _ = precision_recall_curve(y, p)
        ap = average_precision_score(y, p)
        ax_pr.plot(rec, prec, color=curve_colors[m], lw=1.7, label=f"{curve_labels[m]} (AP={ap:.3f})")
        fpr, tpr, _ = roc_curve(y, p)
        auc = roc_auc_score(y, p)
        ax_roc.plot(fpr, tpr, color=curve_colors[m], lw=1.7, label=f"{curve_labels[m]} (AUC={auc:.3f})")
    ax_pr.axhline(y_all.mean(), color="gray", ls="--", lw=0.8, label=f"chance prevalence={y_all.mean():.3f}")
    ax_pr.set_xlabel("Recall (TPR)")
    ax_pr.set_ylabel("Precision")
    ax_pr.set_xlim(0, 1.02)
    ax_pr.set_ylim(0, 1.02)
    ax_pr.set_title("Precision-Recall curves (OOF, grouped CV)")
    ax_pr.grid(alpha=0.25)
    ax_pr.legend(fontsize=7.5, loc="upper right")
    fig_pr.tight_layout()
    fig_pr.savefig(FINAL_FIGS / "10_precision_recall_curves.png")
    plt.close(fig_pr)
    ax_roc.plot([0, 1], [0, 1], color="gray", ls="--", lw=0.8, label="chance (AUC=0.5)")
    ax_roc.set_xlabel("FPR")
    ax_roc.set_ylabel("TPR")
    ax_roc.set_xlim(0, 1.02)
    ax_roc.set_ylim(0, 1.02)
    ax_roc.set_title("ROC curves (OOF, grouped CV)")
    ax_roc.grid(alpha=0.25)
    ax_roc.legend(fontsize=7.5, loc="lower right")
    fig_roc.tight_layout()
    fig_roc.savefig(FINAL_FIGS / "11_roc_curves.png")
    plt.close(fig_roc)

    # ---------------------------------------------------------------- 12 family error analysis
    fam = d["family_err"][d["family_err"].protocol == PRIMARY_PROTOCOL].copy()
    fam["leak_recall_label"] = np.where(fam.n_leak > 0, fam.TPR.map(lambda x: f"{x:.2f}" if pd.notna(x) else "-"), "-")
    fam["fp_rate_label"] = np.where(fam.n_benign > 0, fam.FPR.map(lambda x: f"{x:.2f}" if pd.notna(x) else "-"), "-")
    fam = fam.sort_values(["FP", "FN", "n"], ascending=[False, False, True]).reset_index(drop=True)
    fig, axes = plt.subplots(1, 2, figsize=(15, 6.6), gridspec_kw={"width_ratios": [1.5, 1]})
    ypos = np.arange(len(fam))
    left = np.zeros(len(fam))
    for col, color, lab in [("TP", "#2ca02c", "TP"), ("FP", "#d62728", "FP"), ("TN", "#4c78a8", "TN"), ("FN", "#ff7f0e", "FN")]:
        vals = fam[col].to_numpy(int)
        axes[0].barh(ypos, vals, left=left, color=color, label=lab, height=0.72)
        for yv, l, v in zip(ypos, left, vals):
            if v >= 3:
                axes[0].text(l + v / 2, yv, str(int(v)), ha="center", va="center", fontsize=6.8, color="white")
        left += vals
    axes[0].set_yticks(ypos)
    axes[0].set_yticklabels(fam["family"], fontsize=7.5)
    axes[0].invert_yaxis()
    axes[0].set_xlabel("windows")
    axes[0].set_title(
        "Per-family outcomes: CatBoost C, inner-train threshold\n"
        "(TP/FP/TN/FN counts; all 17 families)",
        fontsize=9,
    )
    axes[0].legend(fontsize=7.5, ncol=4, loc="lower right")
    axes[0].grid(axis="x", alpha=0.25)
    tags = d["tag_err"][d["tag_err"].protocol == PRIMARY_PROTOCOL].copy()
    tags = tags[tags.n_benign > 0].sort_values("FPR", ascending=True)
    ty = np.arange(len(tags))
    axes[1].barh(ty, tags["FPR"], color="#d62728", alpha=0.8)
    for yv, (_, row) in zip(ty, tags.iterrows()):
        axes[1].text(row.FPR + 0.015, yv, f"{int(row.FP)}/{int(row.n_benign)}", va="center", fontsize=7.5)
        if row.n_leak > 0:
            axes[1].text(0.02, yv, f"leak TPR={row.TPR:.2f} ({int(row.TP)}/{int(row.n_leak)})", va="center", fontsize=6.8, color="white")
    axes[1].set_yticks(ty)
    axes[1].set_yticklabels(tags["tag"], fontsize=7.5)
    axes[1].set_xlim(0, 1.02)
    axes[1].set_xlabel("benign false positive rate")
    axes[1].set_title("False positives by scenario tag (benign windows)\nCatBoost C, inner-train threshold", fontsize=9)
    axes[1].grid(axis="x", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "12_family_error_analysis.png")
    plt.close()

    # ---------------------------------------------------------------- extras
    # 13 calibration reliability
    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.2), sharey=True)
    for ax, model, title in [
        (axes[0], "catboost_C", "CatBoost C"),
        (axes[1], "random_forest_C", "RandomForest C"),
    ]:
        for ptype, color, lab, marker in [("raw", "#4c78a8", "raw", "o"), ("platt_nested", "#e45756", "nested Platt", "s")]:
            bins = d["rel"][(d["rel"].model == model) & (d["rel"].probability_type == ptype)]
            calrow = d["cal"][(d["cal"].model == model) & (d["cal"].probability_type == ptype)].iloc[0]
            ax.plot(bins["mean_predicted"], bins["observed_positive_rate"], marker=marker, color=color, lw=1.4,
                    label=f"{lab}: ECE={calrow.ECE:.3f}, Brier={calrow.Brier:.3f}")
        ax.plot([0, 1], [0, 1], color="gray", ls="--", lw=0.8)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xlabel("mean predicted probability")
        ax.set_title(f"Reliability diagram: {title}")
        ax.grid(alpha=0.25)
        ax.legend(fontsize=7.5, loc="upper left")
    axes[0].set_ylabel("observed positive rate")
    plt.suptitle("Probability calibration before and after nested Platt calibration (OOF)", fontsize=11)
    plt.tight_layout(rect=[0, 0, 1, 0.94])
    plt.savefig(FINAL_FIGS / "13_calibration_reliability.png")
    plt.close()

    # 14 ablation
    abl_all = d["ablation"][d["ablation"].eval_scope == "all_160"].copy()
    short_names = {
        "all_160_train_reference": "all 160 (reference)",
        "exclude_any_ambiguous_from_train": "exclude any AMB_* (60)",
        "exclude_sustained_linear_benign_from_train": "exclude sustained linear benign (17)",
        "exclude_quality_not_OK_from_train": "exclude quality!=OK (4)",
        "exclude_ambiguous_and_quality_not_OK_from_train": "exclude AMB_* + quality",
    }
    abl_all["label"] = abl_all["ablation"].map(short_names).fillna(abl_all["ablation"])
    fig, ax = plt.subplots(figsize=(11, 4.4))
    xs = np.arange(len(abl_all))
    metrics_bar = ["TPR", "FPR", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC"]
    colors_bar = ["#2ca02c", "#d62728", "#4c78a8", "#9467bd", "#f58518", "#8c564b"]
    w = 0.8 / len(metrics_bar)
    for j, (mt, col) in enumerate(zip(metrics_bar, colors_bar)):
        ax.bar(xs + (j - 2.5) * w, abl_all[mt], width=w, label=mt, color=col)
    ax.set_xticks(xs)
    ax.set_xticklabels(abl_all["label"], fontsize=7.5, rotation=10, ha="right")
    ax.set_ylim(0, 1.05)
    ax.set_ylabel("OOF metric value (threshold 0.5)")
    ax.set_title("Ablation: excluding ambiguous / quality-degraded windows from training only (CatBoost C, raw 0.5)")
    ax.legend(fontsize=7, ncol=6, loc="upper center", bbox_to_anchor=(0.5, -0.22))
    ax.grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "14_ablation_training_windows.png")
    plt.close()

    # 15 family holdout
    ho = d["holdout"].copy()
    ho["label"] = ho["probe"].str.replace("holdout_", "", regex=False) + " | " + ho["model"]
    fig, axes = plt.subplots(1, 2, figsize=(13, 4.1))
    xs = np.arange(len(ho))
    w = 0.35
    axes[0].bar(xs - w / 2, ho["TPR"].fillna(0), width=w, label="TPR", color="#2ca02c")
    axes[0].bar(xs + w / 2, ho["FPR"].fillna(0), width=w, label="FPR", color="#d62728")
    axes[0].set_xticks(xs)
    axes[0].set_xticklabels(ho["label"], rotation=20, ha="right", fontsize=7)
    axes[0].set_ylim(0, 1.02)
    axes[0].set_ylabel("rate")
    axes[0].set_title("Family-holdout probes: TPR / FPR (threshold 0.5)")
    axes[0].legend(fontsize=7)
    axes[0].grid(axis="y", alpha=0.25)
    axes[1].bar(xs - w / 2, ho["F1"].fillna(0), width=w, label="F1", color="#4c78a8")
    axes[1].bar(xs + w / 2, ho["ROC_AUC"].fillna(0), width=w, label="ROC-AUC", color="#f58518")
    axes[1].set_xticks(xs)
    axes[1].set_xticklabels(ho["label"], rotation=20, ha="right", fontsize=7)
    axes[1].set_ylim(0, 1.02)
    axes[1].set_title("Family-holdout probes: F1 / ROC-AUC (undefined shown as 0)")
    axes[1].legend(fontsize=7)
    axes[1].grid(axis="y", alpha=0.25)
    plt.tight_layout()
    plt.savefig(FINAL_FIGS / "15_family_holdout.png")
    plt.close()

    # save figure index
    fig_index = sorted(p.name for p in FINAL_FIGS.glob("*.png"))
    with open(FINAL_FIGS / "figures_index.json", "w", encoding="utf-8") as fh:
        json.dump({"figures": fig_index, "primary_protocol": PRIMARY_PROTOCOL}, fh, ensure_ascii=False, indent=2)
    print("Generated final figures:")
    for f in fig_index:
        print(" ", f)


if __name__ == "__main__":
    main()
