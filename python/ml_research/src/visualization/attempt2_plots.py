"""Plots for Attempt-2 robust / oscillation-aware segmentation."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from segmentation.attempt2 import (  # noqa: E402
    Attempt2Config,
    DEFAULT_ATTEMPT2_CONFIG,
    SegmentV2,
    adaptive_tukey_c,
)


def plot_attempt2_window(
    *,
    sample_id: str,
    label_name: str,
    family: str,
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    segments: list[SegmentV2],
    output_path: Path,
    config: Attempt2Config = DEFAULT_ATTEMPT2_CONFIG,
    subtitle: str = "",
    dpi: int = 120,
    show_ground_truth: np.ndarray | None = None,
) -> None:
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    c_global = adaptive_tukey_c(y, config)
    fig, ax = plt.subplots(figsize=(9.0, 4.6))

    # raw series (grey); oscillation points highlighted afterwards
    ax.plot(t_min, y, color="#9a9a9a", lw=0.8, marker="o", ms=2.4 if n <= 60 else 1.2, alpha=0.8,
            zorder=2, label="Full GC After GC (observed)")
    if show_ground_truth is not None:
        ax.plot(t_min, show_ground_truth, color="#17becf", lw=1.0, ls="--", alpha=0.7,
                label="synthetic true trajectory", zorder=1)

    palette = plt.get_cmap("tab10")
    osc_band_drawn = False
    for i, seg in enumerate(segments):
        x0p = seg.t_start_s / 60.0
        x1p = seg.t_end_s / 60.0
        if i > 0:
            ax.axvline(x0p, color="black", ls=":", lw=0.9, alpha=0.65, zorder=1)
        if seg.segment_type.startswith("oscillation"):
            if np.isfinite(seg.osc_low_mib) and np.isfinite(seg.osc_high_mib):
                ax.fill_between([x0p, x1p], seg.osc_low_mib, seg.osc_high_mib, color="#ff7f0e", alpha=0.14,
                                zorder=0, label="oscillation band (low..high states)" if not osc_band_drawn else None)
                osc_band_drawn = True
            xs = np.array([x0p, x1p])
            ax.plot(xs, seg.slope_mib_per_min * xs + seg.intercept_mib, color="#d62728", lw=2.4,
                    zorder=4, label="oscillation centre line" if i == 0 or not any(s.segment_type.startswith("oscillation") for s in segments[:i]) else None)
            idx = np.arange(seg.start_idx, seg.end_idx)
            ax.scatter(t_min[idx], y[idx], s=16, marker="^", color="#ff7f0e", edgecolor="#b35900", zorder=5,
                       label="oscillation observations" if not any(s.segment_type.startswith("oscillation") for s in segments[:i]) else None)
        else:
            i0 = seg.inlier_start_idx if seg.inlier_start_idx >= 0 else seg.start_idx
            i1 = seg.inlier_end_idx if seg.inlier_end_idx >= 0 else seg.end_idx - 1
            x0 = t_min[i0]
            x1 = t_min[i1]
            if x1 <= x0:
                x1 = x0 + 1e-6
            xs = np.array([x0, x1])
            ax.plot(xs, seg.slope_mib_per_min * xs + seg.intercept_mib, color=palette(i % 10), lw=2.1, alpha=0.95,
                    zorder=3, label="robust Tukey segment line" if i == 0 or all(s.segment_type.startswith("oscillation") for s in segments[:i]) else None)
            # mark local outliers inside this segment
            idx = np.arange(seg.start_idx, seg.end_idx)
            resid = y[idx] - (seg.slope_mib_per_min * t_min[idx] + seg.intercept_mib)
            out_mask = np.abs(resid) > c_global
            if out_mask.any():
                ax.scatter(t_min[idx[out_mask]], y[idx[out_mask]], s=34, marker="x", color="#b22222",
                           linewidths=1.4, zorder=6,
                           label="ignored outlier point" if not any(
                               (np.abs(y[np.arange(s.start_idx, s.end_idx)] - (s.slope_mib_per_min * t_min[np.arange(s.start_idx, s.end_idx)] + s.intercept_mib)) > c_global).any()
                               for s in segments[:i] if not s.segment_type.startswith("oscillation")
                           ) else None)
        # annotations for small number of segments
        if len(segments) <= 8:
            idx = np.arange(seg.start_idx, seg.end_idx)
            if seg.segment_type.startswith("oscillation"):
                xm = 0.5 * (t_min[seg.start_idx] + t_min[seg.end_idx - 1])
                ym = float(np.median(y[idx]))
                txt = f"osc {seg.slope_mib_per_min:+.2f}\n{seg.osc_low_mib:.1f}..{seg.osc_high_mib:.1f}"
            else:
                i0 = seg.inlier_start_idx if seg.inlier_start_idx >= 0 else seg.start_idx
                i1 = seg.inlier_end_idx if seg.inlier_end_idx >= 0 else seg.end_idx - 1
                xm = 0.5 * (t_min[i0] + t_min[i1])
                ym = float(np.median(y[i0 : i1 + 1]))
                txt = f"b={seg.slope_mib_per_min:+.2f}\n{seg.heap_start_inlier_mib:.1f}->{seg.heap_end_inlier_mib:.1f}"
            y_span = float(np.max(y) - np.min(y)) if np.max(y) > np.min(y) else 1.0
            ax.annotate(txt, (xm, ym), textcoords="offset points", xytext=(0, 9 if i % 2 == 0 else -18),
                        ha="center", fontsize=6.6, color="#333333",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.55))

    title = f"{sample_id} [{label_name}] | {family} | Attempt 2: robust Tukey DP + oscillation regimes | N={len(segments)}"
    if subtitle:
        title += f"\n{subtitle}"
    ax.set_title(title, fontsize=8.6)
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Full GC, MiB")
    ax.grid(alpha=0.22)
    # deduplicate legend labels
    handles, labels = ax.get_legend_handles_labels()
    seen = {}
    for h, l in zip(handles, labels):
        if l not in seen:
            seen[l] = h
    ax.legend(seen.values(), seen.keys(), fontsize=6.8, loc="best", framealpha=0.85)
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=dpi)
    plt.close(fig)
