"""Step 1: grid experiments for candidate methods on new-analises subset."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]  # верхнеуровневый анализатор
ROOT = PROJECT / "ml-research"
sys.path.insert(0, str(HERE))
from fix_methods import (  # noqa: E402
    m1_gaussian_variance_dp,
    m2_ols_dp,
    m3_tukey_dp,
    m4_hierarchical_clusters,
    predict_from_segments,
)

SUBSET = [
    "BENIGN_017", "BENIGN_039", "BENIGN_056", "BENIGN_057", "BENIGN_081", "BENIGN_097",
    "SYN_0067", "SYN_0103", "SYN_0104", "SYN_0108",
]
COPIES = {
    "BENIGN_081": "BENIGN_081 — копия.png",
    "SYN_0103": "SYN_0103 — копия.png",
    "SYN_0104": "SYN_0104 — копия.png",
    "SYN_0108": "SYN_0108 — копия.png",
}
RESULTS = HERE / "results"
RESULTS.mkdir(exist_ok=True)


def load_subset():
    real = pd.read_parquet(ROOT / "data/processed/windows_timeseries.parquet")
    syn = pd.read_csv(ROOT / "data/synthetic/synthetic_series.csv")
    data = {}
    for sid in SUBSET:
        src = real if sid in set(real["sample_id"]) else syn
        g = src[src["sample_id"] == sid].sort_values("point_index")
        t = g["t_rel_s"].to_numpy(float) / 60.0
        y = g["heap_mib"].to_numpy(float)
        data[sid] = (t, y)
    return data


def detect_axes_bbox(img: np.ndarray):
    dark = img.max(axis=2) < 100
    H, W = dark.shape
    rows = np.where(dark.sum(axis=1) > W * 0.5)[0]
    cols = np.where(dark.sum(axis=0) > H * 0.4)[0]
    return int(min(rows)), int(max(rows)), int(min(cols)), int(max(cols))


def extract_purple(data: dict) -> dict:
    src_dir = PROJECT / "new-analises"
    out = {}
    rows = []
    for sid, fname in COPIES.items():
        im = np.array(Image.open(src_dir / fname).convert("RGB"))
        top, bottom, left, right = detect_axes_bbox(im)
        t, y = data[sid]
        xmin, xmax = float(t.min()), float(t.max())
        xr = xmax - xmin
        xlim = (xmin - 0.05 * xr, xmax + 0.05 * xr)
        # ylim from plotted raw points (old attempt2 plot lines are inside raw y range for these windows)
        ymin, ymax = float(y.min()), float(y.max())
        yr = ymax - ymin
        # current plot includes raw points only as extremes for these windows
        ylim = (ymin - 0.05 * yr, ymax + 0.05 * yr)
        mask = np.all(im == np.array([163, 73, 164]), axis=2)
        py, px = np.where(mask)
        xp = xlim[0] + (px - left) / (right - left) * (xlim[1] - xlim[0])
        yp = ylim[1] - (py - top) / (bottom - top) * (ylim[1] - ylim[0])
        # for each data point find purple y near x
        vals = []
        for x_i in t:
            for tol in (0.25, 0.45):
                m = np.abs(xp - x_i) <= tol
                if m.any():
                    vals.append(float(np.median(yp[m])))
                    break
            else:
                vals.append(float("nan"))
        out[sid] = {
            "t": t.tolist(), "y": y.tolist(), "purple_y": vals,
            "axes_bbox": [top, bottom, left, right], "xlim": list(xlim), "ylim": list(ylim),
            "n_purple_pixels": int(mask.sum()),
        }
        for i, (ti, yi, pi) in enumerate(zip(t, y, vals)):
            rows.append({"sample_id": sid, "point_index": i, "t_min": float(ti), "heap_mib": float(yi), "purple_y_mib": pi})
    pd.DataFrame(rows).to_csv(RESULTS / "purple_extracted_points.csv", index=False)
    with open(RESULTS / "purple_extracted.json", "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=2)
    return out


def score(segs, t, y, purple=None):
    pred = predict_from_segments(segs, t)
    assert np.all(np.isfinite(pred)), "not all points assigned"
    rmse = float(np.sqrt(np.mean((y - pred) ** 2)))
    last_included = (segs[-1].end == len(y)) and (segs[-1].start <= len(y) - 1)
    sim = float("nan")
    cov = float("nan")
    if purple is not None:
        p = np.asarray(purple, float)
        m = np.isfinite(p)
        cov = float(m.mean())
        if m.any():
            sim = float(np.sqrt(np.mean((pred[m] - p[m]) ** 2)))
    return {"K": len(segs), "rmse": rmse, "last_included": bool(last_included), "purple_rmse_vs_point": sim, "purple_coverage": cov, "pred": pred}


def main():
    data = load_subset()
    purple = extract_purple(data)
    # print extracted purple point values summary
    print("Purple extraction:")
    for sid, d in purple.items():
        p = np.array(d["purple_y"], float)
        print(f"  {sid}: covered {np.isfinite(p).sum()}/{len(p)} pts; values={np.round(p,2).tolist()}")

    grid_rows = []
    # M1
    for sigma0 in [0.05, 0.15, 0.3]:
        for gamma in [0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 5.0]:
            per = []
            for sid, (t, y) in data.items():
                segs = m1_gaussian_variance_dp(t, y, gamma=gamma, sigma0_mib=sigma0, min_size=3)
                sc = score(segs, t, y, purple.get(sid, {}).get("purple_y"))
                per.append({"sample_id": sid, **{k: v for k, v in sc.items() if k != "pred"}})
            pdf = pd.DataFrame(per)
            grid_rows.append({"method": "M1", "sigma0": sigma0, "gamma": gamma, "mean_K": pdf.K.mean(), "median_K": pdf.K.median(),
                              "min_K": pdf.K.min(), "max_K": pdf.K.max(), "n_K1": int((pdf.K == 1).sum()),
                              "n_K_ge3": int((pdf.K >= 3).sum()), "mean_rmse": pdf.rmse.mean(),
                              "purple_sim_mean": pdf.purple_rmse_vs_point.mean(), "n_last_ok": int(pdf.last_included.sum()),
                              "K_by_window": ";".join(f"{r.sample_id}:{int(r.K)}" for r in pdf.itertuples())})
    # M2
    for pen in [0.02, 0.05, 0.08, 0.12, 0.18, 0.25, 0.35, 0.5, 0.8, 1.2]:
        per = []
        for sid, (t, y) in data.items():
            segs = m2_ols_dp(t, y, penalty=pen, min_size=3)
            sc = score(segs, t, y, purple.get(sid, {}).get("purple_y"))
            per.append({"sample_id": sid, **{k: v for k, v in sc.items() if k != "pred"}})
        pdf = pd.DataFrame(per)
        grid_rows.append({"method": "M2", "sigma0": np.nan, "gamma": pen, "mean_K": pdf.K.mean(), "median_K": pdf.K.median(),
                          "min_K": pdf.K.min(), "max_K": pdf.K.max(), "n_K1": int((pdf.K == 1).sum()),
                          "n_K_ge3": int((pdf.K >= 3).sum()), "mean_rmse": pdf.rmse.mean(),
                          "purple_sim_mean": pdf.purple_rmse_vs_point.mean(), "n_last_ok": int(pdf.last_included.sum()),
                          "K_by_window": ";".join(f"{r.sample_id}:{int(r.K)}" for r in pdf.itertuples())})
    # M3
    for c_frac in [0.10, 0.20]:
        for pen_mult in [0.05, 0.1, 0.2, 0.35, 0.5, 0.75, 1.0]:
            per = []
            for sid, (t, y) in data.items():
                segs = m3_tukey_dp(t, y, c_frac=c_frac, c_floor=0.5, penalty_mult=pen_mult, min_size=3)
                sc = score(segs, t, y, purple.get(sid, {}).get("purple_y"))
                per.append({"sample_id": sid, **{k: v for k, v in sc.items() if k != "pred"}})
            pdf = pd.DataFrame(per)
            grid_rows.append({"method": "M3", "sigma0": c_frac, "gamma": pen_mult, "mean_K": pdf.K.mean(), "median_K": pdf.K.median(),
                              "min_K": pdf.K.min(), "max_K": pdf.K.max(), "n_K1": int((pdf.K == 1).sum()),
                              "n_K_ge3": int((pdf.K >= 3).sum()), "mean_rmse": pdf.rmse.mean(),
                              "purple_sim_mean": pdf.purple_rmse_vs_point.mean(), "n_last_ok": int(pdf.last_included.sum()),
                              "K_by_window": ";".join(f"{r.sample_id}:{int(r.K)}" for r in pdf.itertuples())})
    # M4
    for sigma0 in [0.1, 0.3]:
        for thr in [0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 10.0]:
            per = []
            for sid, (t, y) in data.items():
                segs = m4_hierarchical_clusters(t, y, threshold=thr, sigma0_mib=sigma0, initial_block=3, min_final=2)
                sc = score(segs, t, y, purple.get(sid, {}).get("purple_y"))
                per.append({"sample_id": sid, **{k: v for k, v in sc.items() if k != "pred"}})
            pdf = pd.DataFrame(per)
            grid_rows.append({"method": "M4", "sigma0": sigma0, "gamma": thr, "mean_K": pdf.K.mean(), "median_K": pdf.K.median(),
                              "min_K": pdf.K.min(), "max_K": pdf.K.max(), "n_K1": int((pdf.K == 1).sum()),
                              "n_K_ge3": int((pdf.K >= 3).sum()), "mean_rmse": pdf.rmse.mean(),
                              "purple_sim_mean": pdf.purple_rmse_vs_point.mean(), "n_last_ok": int(pdf.last_included.sum()),
                              "K_by_window": ";".join(f"{r.sample_id}:{int(r.K)}" for r in pdf.itertuples())})
    grid = pd.DataFrame(grid_rows)
    grid.to_csv(RESULTS / "grid_summary.csv", index=False)
    pd.set_option("display.width", 320)
    pd.set_option("display.max_columns", 30)
    print("\nGrid summary (selected):")
    print(grid[["method", "sigma0", "gamma", "mean_K", "min_K", "max_K", "n_K1", "n_K_ge3", "mean_rmse", "purple_sim_mean", "K_by_window"]].to_string(index=False))


if __name__ == "__main__":
    main()
