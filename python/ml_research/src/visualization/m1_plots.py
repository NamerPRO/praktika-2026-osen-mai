"""Plotting for M1 variance-aware segmentation (all points assigned)."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from segmentation.attempt2 import SegmentV2  # noqa: E402


def plot_m1_window(
    *,
    sample_id: str,
    label_name: str,
    family: str,
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    segments: list[SegmentV2],
    output_path: Path,
    subtitle: str = "",
    show_ground_truth: np.ndarray | None = None,
    dpi: int = 120,
) -> None:
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(heap_mib, dtype=float)
    n = len(y)
    fig, ax = plt.subplots(figsize=(9.0, 4.6))
    ax.plot(t_min, y, color="#9a9a9a", lw=0.8, marker="o", ms=2.5 if n <= 60 else 1.2, alpha=0.82,
            zorder=2, label="Full GC After GC (observed, all points used)")
    if show_ground_truth is not None:
        ax.plot(t_min, show_ground_truth, color="#17becf", lw=1.1, ls="--", alpha=0.75,
                label="synthetic true trajectory", zorder=1)
    palette = plt.get_cmap("tab10")
    for k, seg in enumerate(segments):
        if k > 0:
            xb = 0.5 * (t_min[seg.start_idx - 1] + t_min[seg.start_idx])
            ax.axvline(xb, color="black", ls=":", lw=0.8, alpha=0.6, zorder=1)
        xs = np.array([t_min[seg.start_idx], t_min[seg.end_idx - 1]])
        if xs[1] <= xs[0]:
            xs[1] = xs[0] + 1e-6
        ax.plot(xs, seg.slope_mib_per_min * xs + seg.intercept_mib, color=palette(k % 10), lw=2.1,
                alpha=0.95, zorder=3, label="M1 segment line (OLS, variance-aware)" if k == 0 else None)
        if len(segments) <= 8:
            xm = 0.5 * (t_min[seg.start_idx] + t_min[seg.end_idx - 1])
            ym = float(np.median(y[seg.start_idx:seg.end_idx]))
            ax.annotate(f"b={seg.slope_mib_per_min:+.2f}\n{seg.heap_start_obs_mib:.1f}->{seg.heap_end_obs_mib:.1f}",
                        (xm, ym), textcoords="offset points", xytext=(0, 8 if k % 2 == 0 else -16),
                        ha="center", fontsize=6.5, color="#333333",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.55))
    title = f"{sample_id}_{label_name} [{label_name}] | {family} | M1 variance-aware DP | K={len(segments)}"
    if subtitle:
        title += f"\n{subtitle}"
    ax.set_title(title, fontsize=8.8)
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Full GC, MiB")
    ax.grid(alpha=0.22)
    handles, labels = ax.get_legend_handles_labels()
    seen = {}
    for h, l in zip(handles, labels):
        if l not in seen:
            seen[l] = h
    ax.legend(seen.values(), seen.keys(), fontsize=7, loc="best", framealpha=0.85)
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=dpi)
    plt.close(fig)
