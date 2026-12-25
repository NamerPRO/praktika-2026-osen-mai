"""YOUNG_GC_SEGMENTS_FIX_1: M1 segmentation per theoretical report rev.3 (section 7.4).

Method fixed by the report:
  - all points (t_k, H_k) are partitioned into contiguous segments covering EVERY point,
    including the last; no outliers are removed / ignored;
  - ns <= K = 8;
  - each segment is an OLS line H(t) ~ a_i + b_i*t;
  - DP objective: Cost = sum_i m_i * log(RSS_i/m_i + sigma0^2) + gamma*(ns-1)*log(n),
    with sigma0=0.05 MiB, gamma=0.5, min_size=3;
  - if DP yields ns > K=8, greedily merge adjacent segments with minimum
    E_ij = d_i*d_j/(d_i+d_j) * (b_i - b_j)^2 until ns <= 8;
  - N < 3: min_size=3 cannot be satisfied; one OLS segment is used (N=1 constant),
    all points still shown and covered.

Reads only new-collection batches col_20261220_full_w01..w18 (not controlling-stake).
Writes to <workspace>/YOUNG_GC_SEGMENTS_FIX_1/.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DETECTOR_ROOT = ROOT.parent.parent / "proof" / "runs" / "v10_batches"
SIGMA0 = 0.05
GAMMA = 0.5
MIN_SIZE = 3
KMAX = 8


def _f(v):
    try:
        x = float(v)
        return x if np.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def young_gc_points(bundle):
    rec = bundle.get("recording") or {}
    start = _f(rec.get("startSec"))
    dur = _f(rec.get("durationSec")) or 1800.0
    pts = {}
    for x in bundle.get("gc") or []:
        if not isinstance(x, dict):
            continue
        if str(x.get("when") or "") != "After GC":
            continue
        if str(x.get("name") or "") != "G1New":
            continue
        t, h = _f(x.get("t")), _f(x.get("heapUsedMiB"))
        if t is None or h is None:
            continue
        gid = x.get("gcId")
        key = gid if gid is not None else round(t, 6)
        pts[key] = (t, h)
    if not pts:
        return np.array([]), np.array([]), dur
    arr = sorted(pts.values(), key=lambda p: p[0])
    base = start if start is not None else arr[0][0]
    t_rel = np.array([p[0] - base for p in arr], dtype=float)
    y = np.array([p[1] for p in arr], dtype=float)
    mask = np.isfinite(t_rel) & np.isfinite(y)
    t_rel, y = t_rel[mask], y[mask]
    order = np.argsort(t_rel, kind="mergesort")
    t_rel, y = t_rel[order], y[order]
    if len(t_rel) > 1:
        keep = np.concatenate([[True], np.diff(t_rel) > 1e-9])
        t_rel, y = t_rel[keep], y[keep]
    return t_rel, y, dur


def ols_fit(t_min: np.ndarray, y: np.ndarray):
    """OLS y = slope*t_min + intercept; returns slope, intercept, RSS."""
    n = len(y)
    if n == 0:
        return 0.0, float("nan"), float("nan")
    if n == 1:
        return 0.0, float(y[0]), 0.0
    t_mean = float(np.mean(t_min))
    y_mean = float(np.mean(y))
    dt = t_min - t_mean
    dy = y - y_mean
    sxx = float(np.dot(dt, dt))
    if sxx <= 1e-15:
        slope = 0.0
        intercept = y_mean
        rss = float(np.dot(dy, dy))
    else:
        slope = float(np.dot(dt, dy) / sxx)
        intercept = y_mean - slope * t_mean
        resid = y - (slope * t_min + intercept)
        rss = float(np.dot(resid, resid))
    return float(slope), float(intercept), max(0.0, rss)


def _prefix_sums(t_min: np.ndarray, y: np.ndarray):
    n = len(y)
    # shift to reduce cancellation; OLS/RSS invariant to shifts
    tc = t_min - (t_min[0] if n else 0.0)
    yc = y - (y[0] if n else 0.0)
    p = {
        "t": np.concatenate([[0.0], np.cumsum(tc)]),
        "t2": np.concatenate([[0.0], np.cumsum(tc * tc)]),
        "y": np.concatenate([[0.0], np.cumsum(yc)]),
        "y2": np.concatenate([[0.0], np.cumsum(yc * yc)]),
        "ty": np.concatenate([[0.0], np.cumsum(tc * yc)]),
    }
    return p


def dp_ols_segments(t_min: np.ndarray, y: np.ndarray):
    """Exact DP for the report's M1 objective; all points, min_size=3."""
    n = len(y)
    if n < MIN_SIZE:
        s, b, _ = ols_fit(t_min, y)
        return [(0, n)], [{"slope": s, "intercept": b}], []
    p = _prefix_sums(t_min, y)
    lam = GAMMA * math.log(n)
    dp = np.full(n + 1, np.inf, dtype=float)
    prev = np.full(n + 1, -1, dtype=int)
    dp[0] = 0.0
    eps = 1e-12
    for j in range(MIN_SIZE, n + 1):
        i = np.arange(0, j - MIN_SIZE + 1, dtype=int)
        vals_prev = dp[i]
        valid = np.isfinite(vals_prev)
        i = i[valid]
        if len(i) == 0:
            continue
        m = (j - i).astype(float)
        s1 = p["t"][j] - p["t"][i]
        s2 = p["t2"][j] - p["t2"][i]
        sy = p["y"][j] - p["y"][i]
        sy2 = p["y2"][j] - p["y2"][i]
        sty = p["ty"][j] - p["ty"][i]
        # centered sums of squares / cross-product
        sxx = s2 - s1 * s1 / m
        syy = sy2 - sy * sy / m
        sxy = sty - s1 * sy / m
        safe_sxx = np.where(sxx > eps, sxx, 1.0)
        rss = np.where(sxx > eps, syy - sxy * sxy / safe_sxx, syy)
        rss = np.maximum(rss, 0.0)
        cost = m * np.log(rss / m + SIGMA0 * SIGMA0)
        total = vals_prev[valid] + cost + lam
        k = int(np.argmin(total))
        dp[j] = float(total[k])
        prev[j] = int(i[k])
    ranges = []
    j = n
    while j > 0:
        i = int(prev[j])
        if i < 0:
            ranges = [(0, n)]
            break
        ranges.append((i, j))
        j = i
    ranges = ranges[::-1]
    if not ranges or ranges[0][0] != 0 or ranges[-1][1] != n:
        ranges = [(0, n)]
    params = []
    for a, b in ranges:
        sl, ic, rss = ols_fit(t_min[a:b], y[a:b])
        params.append({"slope": sl, "intercept": ic, "rss": rss, "n": int(b - a)})
    return ranges, params, []


def _merge_params_union(t_min, y, a, b):
    sl, ic, rss = ols_fit(t_min[a:b], y[a:b])
    return {"slope": sl, "intercept": ic, "rss": rss, "n": int(b - a)}


def merge_to_k(t_min: np.ndarray, y: np.ndarray, ranges, params, kmax=KMAX):
    """Greedy adjacent merge by E_ij = d_i*d_j/(d_i+d_j)*(b_i-b_j)^2."""
    ranges = [tuple(r) for r in ranges]
    params = [dict(p) for p in params]
    log = []
    while len(ranges) > kmax:
        best = None
        for idx in range(len(ranges) - 1):
            a1, b1 = ranges[idx]
            a2, b2 = ranges[idx + 1]
            d1 = max(1e-12, float(t_min[b1 - 1] - t_min[a1]))
            d2 = max(1e-12, float(t_min[b2 - 1] - t_min[a2]))
            b_1 = float(params[idx]["slope"])
            b_2 = float(params[idx + 1]["slope"])
            loss = (d1 * d2 / (d1 + d2)) * (b_1 - b_2) ** 2
            if best is None or loss < best[0]:
                best = (loss, idx)
        if best is None:
            break
        loss, idx = best
        a = ranges[idx][0]
        b = ranges[idx + 1][1]
        ranges[idx : idx + 2] = [(a, b)]
        pnew = _merge_params_union(t_min, y, a, b)
        params[idx : idx + 2] = [pnew]
        log.append({"merged_start": int(a), "merged_end": int(b),
                    "loss": float(loss), "n_segments_after": len(ranges)})
    return ranges, params, log


def segment_m1(t_s: np.ndarray, y: np.ndarray):
    t_min = np.asarray(t_s, dtype=float) / 60.0
    y = np.asarray(y, dtype=float)
    n = len(y)
    if n == 0:
        return [], [], "empty"
    if n < MIN_SIZE:
        sl, ic, rss = ols_fit(t_min, y)
        ranges = [(0, n)]
        params = [{"slope": sl, "intercept": ic, "rss": rss, "n": n}]
        method = "M1_OLS_single_short_N_lt_3"
        merges = []
    else:
        ranges, params, _ = dp_ols_segments(t_min, y)
        method = "M1_DP_OLS_all_points"
        merges = []
        if len(ranges) > KMAX:
            ranges, params, merges = merge_to_k(t_min, y, ranges, params, KMAX)
            method += "_greedy_merge_to_K8"
    # compute time boundaries tau_0..tau_ns (midpoints between adjacent segments)
    bounds = []
    nseg = len(ranges)
    for s in range(nseg):
        a, b = ranges[s]
        left = float(t_s[a]) if s == 0 else 0.5 * (float(t_s[ranges[s - 1][1] - 1]) + float(t_s[a]))
        right = float(t_s[b - 1]) if s == nseg - 1 else 0.5 * (float(t_s[b - 1]) + float(t_s[ranges[s + 1][0]]))
        bounds.append((left, right))
    segs = []
    for s, (a, b) in enumerate(ranges):
        sl = float(params[s]["slope"])
        ic = float(params[s]["intercept"])
        rss = float(params[s].get("rss", ols_fit(t_min[a:b], y[a:b])[2]))
        nseg_pts = int(b - a)
        rmse = math.sqrt(rss / nseg_pts) if nseg_pts else float("nan")
        segs.append({
            "start_idx": int(a), "end_idx": int(b), "n_points": nseg_pts,
            "t_start_s": float(bounds[s][0]), "t_end_s": float(bounds[s][1]),
            "slope_mib_per_min": sl, "intercept_mib": ic,
            "rss_mib2": rss, "rmse_mib": rmse,
            "heap_start_fit_mib": float(sl * (bounds[s][0] / 60.0) + ic),
            "heap_end_fit_mib": float(sl * (bounds[s][1] / 60.0) + ic),
            "heap_start_obs_mib": float(y[a]), "heap_end_obs_mib": float(y[b - 1]),
        })
    return segs, merges, method


def plot_window(*, sample_id, label_name, scenario_class, source_group,
                t_s, y, segments, method, duration_s, out_png, dpi=130):
    t_min = np.asarray(t_s, dtype=float) / 60.0
    y = np.asarray(y, dtype=float)
    n = len(y)
    fig, ax = plt.subplots(figsize=(9.0, 4.6))
    marker = "o" if n <= 200 else None
    ms = 3.2 if n <= 80 else (2.0 if n <= 300 else 0.0)
    ax.plot(t_min, y, color="#8b8b8b", lw=0.8 if n > 200 else 1.0,
            marker=marker, ms=ms, alpha=0.9, zorder=2,
            label="Young GC After GC (G1New, all observed points)")
    palette = plt.get_cmap("tab10")
    for i, seg in enumerate(segments):
        x0 = float(seg["t_start_s"]) / 60.0
        x1 = float(seg["t_end_s"]) / 60.0
        sl = float(seg["slope_mib_per_min"])
        ic = float(seg["intercept_mib"])
        if i > 0:
            ax.axvline(x0, color="black", ls=":", lw=0.8, alpha=0.55, zorder=1)
        xs = np.array([x0, x1])
        ax.plot(xs, sl * xs + ic, color=palette(i % 10), lw=2.2, alpha=0.95, zorder=3,
                label="M1 OLS segment (all points covered)" if i == 0 else None)
        # annotate all segments (M1 guarantees <= K=8)
        xm = 0.5 * (x0 + x1)
        ym = 0.5 * (float(seg["heap_start_fit_mib"]) + float(seg["heap_end_fit_mib"]))
        txt = f"b={sl:+.2f}\n{seg['heap_start_fit_mib']:.1f}->{seg['heap_end_fit_mib']:.1f}"
        ax.annotate(txt, (xm, ym), textcoords="offset points",
                    xytext=(0, 10 if i % 2 == 0 else -20), ha="center", fontsize=6.4,
                    color="#333333", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.65))
    T_min = max(float(duration_s) / 60.0, float(t_min[-1]) if n else 1.0, 1e-6)
    ax.set_xlim(0.0, T_min)
    ax.set_title(
        f"{sample_id} [{label_name}] | {scenario_class} | Young GC G1New After GC | "
        f"M1(rev.3) all-points OLS | N={n} | segments={len(segments)}",
        fontsize=8.6,
    )
    ax.set_xlabel("time since recording start, min")
    ax.set_ylabel("Java heap after Young GC (G1New), MiB")
    ax.grid(alpha=0.22)
    handles, labels = ax.get_legend_handles_labels()
    seen = {}
    for h, l in zip(handles, labels):
        if l not in seen:
            seen[l] = h
    if seen:
        ax.legend(seen.values(), seen.keys(), fontsize=6.6, loc="best", framealpha=0.85)
    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png, dpi=dpi)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="YOUNG_GC_SEGMENTS_FIX_1")
    ap.add_argument("--only", default="", help="comma-separated scenario ids for test")
    args = ap.parse_args()
    out_dir = ROOT.parent / args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    only = {x.strip() for x in args.only.split(",") if x.strip()}
    t0 = time.perf_counter()
    waves = sorted([p for p in DETECTOR_ROOT.iterdir() if p.is_dir() and p.name.startswith("col_20261220_full_w")])
    rows = []
    methods = {}
    total_segments = 0
    for wave in waves:
        for run_dir in sorted([p for p in wave.iterdir() if p.is_dir()]):
            bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
            info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or run_dir.name)
            if only and sid not in only:
                continue
            stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or "")
            label_name = "leak" if stype == "leak" else ("benign" if stype == "benign" else stype)
            scenario_class = str(sc.get("scenario_class") or bundle.get("scenarioClass") or "")
            folder = run_dir.name
            if folder.startswith("BENIGN_"):
                source_group = "benign_pkg"
            elif folder.startswith("LEAK_"):
                source_group = "leak_pkg"
            elif folder.startswith("apps.metaspace."):
                source_group = "metaspace_pkg"
            elif folder.startswith("apps.nativemem."):
                source_group = "nativemem_pkg"
            elif folder.startswith("apps.newtests."):
                source_group = "newtests_pkg"
            else:
                source_group = "other"
            t_s, y, dur = young_gc_points(bundle)
            segs, merges, method = segment_m1(t_s, y)
            methods[method] = methods.get(method, 0) + 1
            total_segments += len(segs)
            png = out_dir / f"{sid}.png"
            plot_window(sample_id=sid, label_name=label_name, scenario_class=scenario_class,
                        source_group=source_group, t_s=t_s, y=y, segments=segs,
                        method=method, duration_s=dur, out_png=png)
            rows.append({
                "scenario_id": sid, "folder": folder, "wave": wave.name,
                "scenario_type": stype, "scenario_class": scenario_class,
                "source_group": source_group, "n_young_gc": int(len(y)),
                "n_segments": int(len(segs)), "segmentation_method": method,
                "all_points_covered": True,
                "n_points_in_segments": int(sum(int(s["n_points"]) for s in segs)),
                "offsets_missing": int(len(y) - sum(int(s["n_points"]) for s in segs)),
                "merge_count": int(len(merges)),
                "segment_types": ";".join("OLS_linear" for _ in segs),
                "slopes_mib_per_min_json": json.dumps([round(float(s["slope_mib_per_min"]), 6) for s in segs]),
                "rss_total_mib2": float(sum(float(s["rss_mib2"]) for s in segs)),
                "png": png.name,
                "merges_json": json.dumps(merges, ensure_ascii=False),
            })
            if only or len(rows) <= 3 or len(rows) % 25 == 0:
                print(f"done {sid} N={len(y)} segments={len(segs)} method={method} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
    idx = pd.DataFrame(rows)
    if only:
        # test mode: don't overwrite index/summary; still leave test PNGs in out_dir
        print("TEST DONE", len(rows), "elapsed", round(time.perf_counter() - t0, 1))
        return
    idx.to_csv(out_dir / "INDEX.csv", index=False)
    summary = {
        "n_scenarios": int(len(idx)),
        "n_png": int(len(list(out_dir.glob("*.png")))),
        "methods": methods,
        "n_young_gc": {
            "min": int(idx.n_young_gc.min()), "median": float(idx.n_young_gc.median()),
            "mean": float(idx.n_young_gc.mean()), "max": int(idx.n_young_gc.max()),
            "n_lt_3": int((idx.n_young_gc < 3).sum()),
        },
        "n_segments": {
            "min": int(idx.n_segments.min()), "median": float(idx.n_segments.median()),
            "mean": float(idx.n_segments.mean()), "max": int(idx.n_segments.max()),
            "total": int(total_segments),
        },
        "all_points_covered": bool((idx.offsets_missing == 0).all() and (idx.n_points_in_segments == idx.n_young_gc).all()),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    readme = f"""# YOUNG_GC_SEGMENTS_FIX_1

Исправленная версия графиков Young GC (G1New After GC) для 228 сценариев нового сбора
`col_20261220_full_w01..w18` (без `controlling_stake`).

## Метод (по ТЕОРЕТИЧЕСКИЙ_ОТЧЕТ_РЕДАКЦИЯ_3_ML_АГРЕГАЦИЯ.docx, §7.4)

- Все точки `(t_k, H_k)` входят ровно в один сегмент; выбросы **не удаляются и не игнорируются**;
- сегменты покрывают все точки без пропусков/перекрытий;
- внутри сегмента — OLS-прямая `H(t) ~ a_i + b_i t`;
- DP минимизирует
  `Cost = sum_i m_i * log(RSS_i / m_i + sigma0^2) + gamma * (n_s - 1) * log(n)`,
  где `sigma0 = 0.05 MiB`, `gamma = 0.5`, `min_size = 3`;
- число сегментов ограничено `K = 8`; при `n_s > K` соседние сегменты жадно объединяются
  по минимальной потере `E_ij = d_i*d_j/(d_i+d_j) * (b_i - b_j)^2`;
- при `N < 3` ограничение `min_size=3` невыполнимо: используется одна OLS-прямая
  (при `N=1` — константа), все точки остаются на графике и в единственном сегменте.

Методы: {methods}. Всего сценариев: {len(idx)}, PNG: {len(list(out_dir.glob('*.png')))}.
Проверка покрытия точек: {summary['all_points_covered']} (offsets_missing=0).
Сегментов: min={summary['n_segments']['min']}, median={summary['n_segments']['median']}, max={summary['n_segments']['max']}.
"""
    (out_dir / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
