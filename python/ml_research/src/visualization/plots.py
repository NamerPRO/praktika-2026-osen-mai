"""Visualisation helpers for segmentation and fingerprint diagnostics."""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from features.fingerprint import Segment  # noqa: E402


def plot_segmentation_window(
    *,
    sample_id: str,
    label_name: str,
    t_rel_s: np.ndarray,
    heap_mib: np.ndarray,
    segments: list[Segment],
    rmse_ols_mib: float,
    output_path: Path,
    subtitle: str = "",
    dpi: int = 110,
) -> None:
    """Plot raw heap series, segment boundaries, OLS and Theil-Sen lines."""
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(heap_mib, dtype=float)
    n_dense = len(y) > 60
    fig, ax = plt.subplots(figsize=(8.2, 4.2))
    ax.plot(
        t_min,
        y,
        color="#7f7f7f",
        lw=0.8,
        marker="o",
        ms=2.2 if not n_dense else 1.2,
        alpha=0.75,
        label="Full GC After GC",
        zorder=2,
    )
    # boundaries at partition cuts
    bounds = [segments[0].t_partition_start_s] + [s.t_partition_end_s for s in segments]
    for b in bounds[1:-1]:
        ax.axvline(b / 60.0, color="black", ls=":", lw=1.0, alpha=0.8, zorder=1)
    # fitted lines per segment
    for i, seg in enumerate(segments):
        x0 = seg.t_partition_start_s / 60.0
        x1 = seg.t_partition_end_s / 60.0
        xs = np.array([x0, x1])
        ax.plot(
            xs,
            seg.ols_slope_mib_per_min * xs + seg.ols_intercept_mib,
            color="#1f77b4",
            lw=1.6,
            alpha=0.9,
            label="OLS (CostLinear) fit" if i == 0 else None,
            zorder=3,
        )
        ax.plot(
            xs,
            seg.slope_mib_per_min * xs + seg.intercept_mib,
            color="#d62728",
            lw=1.5,
            ls="--",
            alpha=0.9,
            label="Theil-Sen fit" if i == 0 else None,
            zorder=4,
        )
        # annotate slope near the middle of segment (only for moderate N)
        if len(segments) <= 12:
            xm = 0.5 * (x0 + x1)
            ym = seg.slope_mib_per_min * xm + seg.intercept_mib
            ax.annotate(
                f"b{i + 1}={seg.slope_mib_per_min:.2f}",
                (xm, ym),
                textcoords="offset points",
                xytext=(0, 6),
                ha="center",
                fontsize=6.5,
                color="#b22222",
            )
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Full GC, MiB")
    title = (
        f"{sample_id} | {label_name} | n={len(y)} | N={len(segments)} | "
        f"RMSE_OLS={rmse_ols_mib:.3f} MiB"
    )
    if subtitle:
        title += f"\n{subtitle}"
    ax.set_title(title, fontsize=9)
    ax.grid(alpha=0.25)
    ax.legend(fontsize=7, loc="best", framealpha=0.85)
    plt.tight_layout()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=dpi)
    plt.close(fig)
