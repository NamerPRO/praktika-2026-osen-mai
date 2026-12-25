"""Step 2: plots and per-window details for selected method configurations."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
ROOT = PROJECT / "ml-research"
sys.path.insert(0, str(HERE))
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from fix_methods import (  # noqa: E402
    m1_gaussian_variance_dp,
    m2_ols_dp,
    m3_tukey_dp,
    m4_hierarchical_clusters,
    predict_from_segments,
)
from run_grid import SUBSET, RESULTS, load_subset, extract_purple, score  # noqa: E402

CONFIGS = {
    "M1_s005_g05": lambda t, y: m1_gaussian_variance_dp(t, y, gamma=0.5, sigma0_mib=0.05, min_size=3),
    "M1_s005_g1": lambda t, y: m1_gaussian_variance_dp(t, y, gamma=1.0, sigma0_mib=0.05, min_size=3),
    "M1_s015_g05": lambda t, y: m1_gaussian_variance_dp(t, y, gamma=0.5, sigma0_mib=0.15, min_size=3),
    "M2_pen008": lambda t, y: m2_ols_dp(t, y, penalty=0.08, min_size=3),
    "M3_c010_p005": lambda t, y: m3_tukey_dp(t, y, c_frac=0.10, c_floor=0.5, penalty_mult=0.05, min_size=3),
    "M4_s01_thr05": lambda t, y: m4_hierarchical_clusters(t, y, threshold=0.5, sigma0_mib=0.10, initial_block=3, min_final=2),
}


def plot_fit(t, y, segs, title, out_path, purple=None):
    fig, ax = plt.subplots(figsize=(9.2, 4.6))
    ax.plot(t, y, color="#8a8a8a", lw=0.9, marker="o", ms=3.0, alpha=0.8, label="Full GC After GC (observed)")
    if purple is not None:
        p = np.asarray(purple, float)
        m = np.isfinite(p)
        ax.scatter(t[m], p[m], s=45, marker="_", color="#a349a4", linewidths=2.5, zorder=6, label="user purple line (extracted)")
    colors = plt.get_cmap("tab10")
    for k, s in enumerate(segs):
        xs = np.array([t[s.start], t[s.end - 1]])
        ax.plot(xs, s.value(xs), color=colors(k % 10), lw=2.2, zorder=4)
        if k > 0:
            xb = 0.5 * (t[s.start - 1] + t[s.start])
            ax.axvline(xb, color="black", ls=":", lw=0.9, alpha=0.7)
        xm = 0.5 * (t[s.start] + t[s.end - 1])
        ym = float(np.median(y[s.start:s.end]))
        ax.annotate(f"b={s.slope:+.2f}", (xm, ym), textcoords="offset points", xytext=(0, 8 if k % 2 == 0 else -14),
                    ha="center", fontsize=7, color="#333333", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.6))
    ax.set_title(title, fontsize=9)
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Full GC, MiB")
    ax.grid(alpha=0.22)
    handles, labels = ax.get_legend_handles_labels()
    seen = {}
    for h, l in zip(handles, labels):
        if l not in seen:
            seen[l] = h
    ax.legend(seen.values(), seen.keys(), fontsize=7, loc="best")
    plt.tight_layout()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_path, dpi=120)
    plt.close(fig)


def main():
    data = load_subset()
    purple = extract_purple(data)
    rows = []
    for cname, fn in CONFIGS.items():
        for sid, (t, y) in data.items():
            segs = fn(t, y)
            sc = score(segs, t, y, purple.get(sid, {}).get("purple_y"))
            rows.append({
                "config": cname, "sample_id": sid, "K": len(segs), "rmse_all": sc["rmse"],
                "last_included": sc["last_included"], "purple_rmse": sc["purple_rmse_vs_point"],
                "purple_coverage": sc["purple_coverage"],
                "slopes": ";".join(f"{s.slope:+.3f}" for s in segs),
                "bounds_end": ";".join(str(s.end) for s in segs[:-1]),
                "segment_sizes": ";".join(str(s.end - s.start) for s in segs),
            })
            plot_fit(t, y, segs, f"{sid} | {cname} | K={len(segs)} | RMSE={sc['rmse']:.2f} MiB | all points assigned (last idx {len(y)-1})",
                     RESULTS / "plots" / cname / f"{sid}.png", purple=None)
            if sid in purple:
                plot_fit(t, y, segs, f"{sid} | {cname} | K={len(segs)} | purple similarity RMSE={sc['purple_rmse_vs_point']:.2f} MiB",
                         RESULTS / "plots" / "vs_purple" / cname / f"{sid}.png", purple=purple[sid]["purple_y"])
    df = pd.DataFrame(rows)
    df.to_csv(RESULTS / "selected_configs_per_window.csv", index=False)
    print(df.to_string(index=False))


if __name__ == "__main__":
    main()
