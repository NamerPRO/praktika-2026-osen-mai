# -*- coding: utf-8 -*-
"""Precog-style change-point piecewise-linear segmentation of Young GC post-GC live set.

Input: G1New After GC points (t_rel_s, heapUsedMiB), same point extraction as YOUNG_GC_SEGMENTS_FIX_1.
Logic adapted from Precog (Jindal et al. / ansjin/memory_leak_detection):
  - CPD: first differences of live set, z-score > 3 -> interior change points;
  - boundaries partition ALL points into contiguous segments (half-open [a,b), all points covered);
  - OLS line per segment; R2, slope, RMSE, exit_time to 100% Xmx;
  - Precog flags: R2>=0.75 & slope>0 & exit_time<=critical (7d / scaled 2520s).
No K cap (unlike M1 DP in YOUNG_GC_SEGMENTS_FIX_1). No point removal / no resampling.
Covers all available main corpora: old228, controlling_stake50, absth90, reverse90, loadmatched collected.

Output: workspace/PRECOG_YOUNG_GC_SEGMENTS/
"""
from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
DETECTOR_ROOT = WORKSPACE.parent / "proof" / "runs" / "v10_batches"
DEFAULT_OUT = WORKSPACE / "PRECOG_YOUNG_GC_SEGMENTS"

CPD_Z = 3.0
R2_MIN = 0.75
CRITICAL_DEFAULT_S = 604800.0   # 7 days (paper Precog)
CRITICAL_SCALED_S = 2520.0      # 240x-scaled 30-min critical time
LIMIT_PCT = 100.0


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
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
        return np.array([]), np.array([]), dur, float("nan")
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
    # Xmx from heap records (same as series extraction)
    xmx_vals = [_f(h.get("heapMaxMiB")) for h in bundle.get("heap") or []
                if isinstance(h, dict) and (_f(h.get("heapMaxMiB")) or 0) > 0]
    xmx = max(xmx_vals) if xmx_vals else 512.0
    return t_rel, y, dur, float(xmx)


def ols_fit(t_min, y):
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


def precog_boundaries(y, z_thr=CPD_Z):
    """Return half-open segment boundaries [0,...,n]; interior starts from z>thr on |diff|."""
    n = len(y)
    if n <= 1:
        return [0, n], []
    if n < 3:
        return [0, n], []
    d = np.abs(np.diff(y))
    sd = float(np.std(d))
    if sd <= 1e-12:
        return [0, n], []
    z = (d - float(np.mean(d))) / sd
    starts = [int(i) + 1 for i in np.where(z > z_thr)[0] if 1 <= int(i) + 1 < n]
    starts = sorted(set(starts))
    boundaries = [0] + starts + [n]
    return boundaries, starts


def segment_precog(t_s, y, dur, xmx, boundaries):
    segs = []
    n = len(y)
    for s in range(len(boundaries) - 1):
        a, b = boundaries[s], boundaries[s + 1]
        if b <= a:
            continue
        ts = np.asarray(t_s[a:b], dtype=float)
        ys = np.asarray(y[a:b], dtype=float)
        t_min = ts / 60.0
        sl, ic, rss = ols_fit(t_min, ys)
        m = len(ys)
        if m >= 2:
            ybar = float(np.mean(ys))
            sst = float(np.sum((ys - ybar) ** 2))
            if sst > 1e-12:
                r2 = float(max(0.0, min(1.0, 1.0 - rss / sst)))
            else:
                r2 = 1.0 if rss <= 1e-12 else 0.0
        else:
            r2 = float("nan")
        rmse = math.sqrt(rss / m) if m else float("nan")
        t_start = float(ts[0]); t_end = float(ts[-1])
        duration_s = float(t_end - t_start)
        util_start = float(ys[0] / xmx * 100.0) if xmx > 0 else float("nan")
        util_end = float(ys[-1] / xmx * 100.0) if xmx > 0 else float("nan")
        slope_pct_min = float(sl / xmx * 100.0) if xmx > 0 else float("nan")
        if sl > 1e-12 and xmx > 0 and util_end < LIMIT_PCT:
            exit_s = float((LIMIT_PCT - util_end) / (slope_pct_min / 60.0))
            if exit_s < 0:
                exit_s = 0.0
        elif util_end >= LIMIT_PCT:
            exit_s = 0.0
        else:
            exit_s = float("inf")
        linear_ok = bool(m >= 2 and math.isfinite(r2) and r2 >= R2_MIN)
        critical_7d = bool(linear_ok and sl > 0 and exit_s <= CRITICAL_DEFAULT_S)
        critical_scaled = bool(linear_ok and sl > 0 and exit_s <= CRITICAL_SCALED_S)
        segs.append({
            "segment_idx": s, "start_idx": int(a), "end_idx": int(b - 1),
            "n_points": int(m), "t_start_s": t_start, "t_end_s": t_end,
            "duration_s": duration_s, "slope_mib_per_min": float(sl),
            "intercept_mib": float(ic), "r2": float(r2), "rss_mib2": float(rss),
            "rmse_mib": float(rmse), "heap_start_obs_mib": float(ys[0]),
            "heap_end_obs_mib": float(ys[-1]), "heap_min_obs_mib": float(np.min(ys)),
            "heap_max_obs_mib": float(np.max(ys)),
            "heap_start_util_pct": util_start, "heap_end_util_pct": util_end,
            "slope_pct_per_min": slope_pct_min,
            "exit_time_to_100pct_s": exit_s,
            "precog_linear_ok": linear_ok,
            "precog_critical_7d": critical_7d,
            "precog_critical_scaled": critical_scaled,
        })
    return segs


def plot_window(*, sample_id, corpus, label_name, scenario_class, t_s, y, segments, boundaries,
                xmx, duration_s, out_png, dpi=120):
    t_min = np.asarray(t_s, dtype=float) / 60.0
    y = np.asarray(y, dtype=float)
    n = len(y)
    fig, ax = plt.subplots(figsize=(9.2, 4.7))
    if n == 0:
        ax.text(0.5, 0.5, "no Young GC (G1New After GC) points", transform=ax.transAxes,
                ha="center", va="center", fontsize=11)
        ax.set_title(f"{sample_id} [{corpus}/{label_name}] | {scenario_class} | Precog CPD+OLS | N=0", fontsize=8.6)
        ax.set_xlabel("time since recording start, min")
        ax.set_ylabel("Java heap after Young GC (G1New), MiB")
        ax.grid(alpha=0.22)
        plt.tight_layout(); out_png.parent.mkdir(parents=True, exist_ok=True)
        plt.savefig(out_png, dpi=dpi); plt.close(fig)
        return
    ax.plot(t_min, y, color="#8b8b8b", lw=0.6 if n > 2000 else 0.9,
            marker=None if n > 300 else "o", ms=2.2 if n <= 80 else (1.5 if n <= 300 else 0.0),
            alpha=0.75, zorder=2, label="Young GC After GC points")
    palette = plt.get_cmap("tab10")
    # boundaries vertical at midpoint between previous point and next segment start
    for s in range(1, len(boundaries) - 1):
        a = boundaries[s]
        if 0 < a < n:
            xv = 0.5 * (t_min[a - 1] + t_min[a])
            ax.axvline(xv, color="black", ls=":", lw=0.7, alpha=0.5, zorder=1)
    for i, seg in enumerate(segments):
        x0 = seg["t_start_s"] / 60.0
        x1 = seg["t_end_s"] / 60.0
        sl = seg["slope_mib_per_min"]
        ic = seg["intercept_mib"]
        if x1 - x0 < 1e-9:
            xs = np.array([x0 - 0.2, x0 + 0.2])
        else:
            xs = np.array([x0, x1])
        ys_fit = sl * xs + ic
        color = "#c0392b" if seg["precog_critical_7d"] else palette(i % 10)
        lw = 2.6 if seg["precog_critical_7d"] else 1.8
        ax.plot(xs, ys_fit, color=color, lw=lw, alpha=0.95, zorder=3,
                label=("Precog segment" if i == 0 else None))
        if seg["precog_critical_7d"] and i == 0:
            ax.plot([], [], color="#c0392b", lw=2.6, label="linear R2>=0.75 & exit<=7d (all segments)")
        if len(segments) <= 14 and seg["n_points"] >= 1:
            xm = 0.5 * (x0 + x1)
            ym = 0.5 * (float(seg["heap_start_obs_mib"]) + float(seg["heap_end_obs_mib"]))
            txt = f"b={sl:+.3f} MiB/min\nR2={seg['r2']:.2f} n={seg['n_points']}"
            ax.annotate(txt, (xm, ym), textcoords="offset points",
                        xytext=(0, 9 if i % 2 == 0 else -19), ha="center", fontsize=6.2,
                        color="#333333",
                        bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.68))
    T_min = max(float(duration_s) / 60.0, float(t_min[-1]) if n else 1.0, 1e-6)
    ax.set_xlim(0.0, T_min)
    ncrit = sum(1 for s in segments if s["precog_critical_7d"])
    ax.set_title(
        f"{sample_id} [{corpus} | {label_name}] | {scenario_class} | Young GC G1New After GC | "
        f"Precog CPD(z>{CPD_Z:g})+OLS | N={n} | segments={len(segments)} | critical7d={ncrit}",
        fontsize=8.4,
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
        ax.legend(seen.values(), seen.keys(), fontsize=6.7, loc="best", framealpha=0.85)
    plt.tight_layout()
    out_png.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out_png, dpi=dpi)
    plt.close(fig)


def collect_corpora():
    corpora = []

    def add(name, patterns, exclude=("backup", "pilot", "smoke", "failed", "rerun")):
        dirs = []
        for d in sorted(DETECTOR_ROOT.iterdir()):
            if not d.is_dir():
                continue
            if not any(d.name.startswith(p) for p in patterns):
                continue
            if any(k in d.name for k in exclude):
                continue
            dirs.append(d)
        corpora.append((name, dirs))

    add("old228", ["col_20261220_full_w"])
    add("controlling_stake50", ["col_controlling_stake_20261221"])
    add("absth90", ["col_absth_20261221_w"])
    add("reverse90", ["col_absth_rev_20261222_w"])
    add("loadmatched150_available", ["col_absth_loadmatched_20261222_w"])
    return corpora


def source_group_of(folder):
    if folder.startswith("BENIGN_"):
        return "benign_pkg"
    if folder.startswith("LEAK_"):
        return "leak_pkg"
    if folder.startswith("apps.metaspace."):
        return "metaspace_pkg"
    if folder.startswith("apps.nativemem."):
        return "nativemem_pkg"
    if folder.startswith("apps.newtests."):
        return "newtests_pkg"
    if "ReverseF6Stress" in folder or "a_bullet_reverse_f6" in folder:
        return "reverse_f6_stress"
    if "load_matched" in folder or "loadmatched" in folder:
        return "loadmatched"
    if "straight_to_the_heart" in folder:
        return "absth_controlling_stake"
    if "controlling_stake" in folder:
        return "controlling_stake"
    return "other"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.perf_counter()
    corpora = collect_corpora()
    rows, seg_rows = [], []
    methods = {}
    by_corpus = {}
    total_segments = 0
    n_seen = 0
    for corpus, dirs in corpora:
        n_corpus = 0
        for wave in dirs:
            for run_dir in sorted([p for p in wave.iterdir() if p.is_dir()]):
                bun_p = run_dir / "bundle.json"
                info_p = run_dir / "info.json"
                if not bun_p.exists() or not info_p.exists():
                    continue
                try:
                    bundle = json.loads(bun_p.read_text(encoding="utf-8"))
                    info = json.loads(info_p.read_text(encoding="utf-8"))
                except Exception:
                    continue
                sc = info.get("scenario") or {}
                sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or run_dir.name)
                stype = str(sc.get("scenario_type") or bundle.get("scenarioType") or "")
                label_name = "leak" if stype == "leak" else ("benign" if stype == "benign" else stype)
                scenario_class = str(sc.get("scenario_class") or bundle.get("scenarioClass") or "")
                dom = sc.get("expected_memory_domain") or bundle.get("expectedMemoryDomain") or ""
                if isinstance(dom, list):
                    dom = ";".join(map(str, dom))
                t_s, y, dur, xmx = young_gc_points(bundle)
                boundaries, interior = precog_boundaries(y)
                if len(y) == 0:
                    method = "Precog_empty_no_young_gc"
                    segs = []
                elif len(y) < 3:
                    method = "Precog_single_N_lt_3"
                    segs = segment_precog(t_s, y, dur, xmx, boundaries)
                else:
                    method = "Precog_CPD_z3_OLS" if interior else "Precog_CPD_z3_OLS_no_interior_cp"
                    segs = segment_precog(t_s, y, dur, xmx, boundaries)
                methods[method] = methods.get(method, 0) + 1
                total_segments += len(segs)
                n_corpus += 1
                n_seen += 1
                png = out_dir / corpus / f"{sid}.png"
                if not args.dry_run:
                    plot_window(sample_id=sid, corpus=corpus, label_name=label_name,
                                scenario_class=scenario_class, t_s=t_s, y=y, segments=segs,
                                boundaries=boundaries, xmx=xmx, duration_s=dur, out_png=png)
                # regenerate segment rows with scenario metadata
                for seg in segs:
                    seg_rows.append({
                        "corpus": corpus, "scenario_id": sid, "folder": run_dir.name,
                        "wave": wave.name, **{k: seg[k] for k in [
                            "segment_idx", "start_idx", "end_idx", "n_points", "t_start_s", "t_end_s",
                            "duration_s", "slope_mib_per_min", "intercept_mib", "r2", "rss_mib2", "rmse_mib",
                            "heap_start_obs_mib", "heap_end_obs_mib", "heap_min_obs_mib", "heap_max_obs_mib",
                            "heap_start_util_pct", "heap_end_util_pct", "slope_pct_per_min",
                            "exit_time_to_100pct_s", "precog_linear_ok", "precog_critical_7d",
                            "precog_critical_scaled"]}})
                rows.append({
                    "corpus": corpus, "scenario_id": sid, "folder": run_dir.name, "wave": wave.name,
                    "scenario_type": stype, "scenario_class": scenario_class,
                    "expected_memory_domain": str(dom), "source_group": source_group_of(run_dir.name),
                    "duration_s": float(dur), "xmx_mib": float(xmx),
                    "n_young_gc": int(len(y)), "n_segments": int(len(segs)),
                    "n_interior_change_points": int(len(interior)),
                    "segmentation_method": method,
                    "all_points_covered": bool(sum(int(s["n_points"]) for s in segs) == int(len(y))),
                    "n_points_in_segments": int(sum(int(s["n_points"]) for s in segs)),
                    "offsets_missing": int(len(y) - sum(int(s["n_points"]) for s in segs)),
                    "segment_types": ";".join("Precog_CPD_OLS" for _ in segs),
                    "slopes_mib_per_min_json": json.dumps([round(float(s["slope_mib_per_min"]), 6) for s in segs]),
                    "r2_json": json.dumps([None if not math.isfinite(float(s["r2"])) else round(float(s["r2"]), 6) for s in segs]),
                    "slopes_pct_per_min_json": json.dumps([round(float(s["slope_pct_per_min"]), 6) for s in segs]),
                    "exit_time_to_100pct_s_json": json.dumps([None if not math.isfinite(float(s["exit_time_to_100pct_s"])) else round(float(s["exit_time_to_100pct_s"]), 3) for s in segs]),
                    "precog_linear_segments_n": int(sum(1 for s in segs if s["precog_linear_ok"])),
                    "precog_critical_7d_segments_n": int(sum(1 for s in segs if s["precog_critical_7d"])),
                    "precog_critical_scaled_segments_n": int(sum(1 for s in segs if s["precog_critical_scaled"])),
                    "rss_total_mib2": float(sum(float(s["rss_mib2"]) for s in segs)),
                    "png": str(png.relative_to(out_dir)).replace("\\", "/"),
                })
                if not args.dry_run and (n_seen <= 3 or n_seen % 50 == 0):
                    print(f"done {n_seen} {corpus}/{sid} N={len(y)} segs={len(segs)} cp={len(interior)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)
        by_corpus[corpus] = {"n_scenarios": n_corpus}
    import pandas as pd
    idx = pd.DataFrame(rows)
    segdf = pd.DataFrame(seg_rows)
    if args.dry_run:
        print("DRY RUN: scenarios", len(idx), "by corpus", by_corpus, "methods", methods,
              "segments total", len(segdf), "elapsed", round(time.perf_counter() - t0, 1), flush=True)
        if len(idx):
            print("n_segments stats:", idx["n_segments"].describe().to_dict())
            print("n_young_gc by corpus:", idx.groupby("corpus")["n_young_gc"].agg(["count", "min", "median", "max", "sum"]).to_dict("index"))
            print("n_segments by corpus:", idx.groupby("corpus")["n_segments"].agg(["count", "min", "median", "max", "sum"]).to_dict("index"))
            print("critical7d segs by corpus:", idx.groupby("corpus")["precog_critical_7d_segments_n"].sum().to_dict())
        return
    idx.to_csv(out_dir / "INDEX.csv", index=False)
    segdf.to_csv(out_dir / "INDEX_segments.csv", index=False)
    if len(idx) == 0:
        raise RuntimeError("no scenarios found")
    summary = {
        "n_scenarios": int(len(idx)),
        "n_png": int(len(list(out_dir.rglob("*.png")))),
        "by_corpus": {c: {"n_scenarios": int((idx["corpus"] == c).sum()),
                          "n_segments_total": int(idx.loc[idx["corpus"] == c, "n_segments"].sum()),
                          "n_young_gc_total": int(idx.loc[idx["corpus"] == c, "n_young_gc"].sum()),
                          "n_critical_7d_segments": int(idx.loc[idx["corpus"] == c, "precog_critical_7d_segments_n"].sum()),
                          "n_critical_scaled_segments": int(idx.loc[idx["corpus"] == c, "precog_critical_scaled_segments_n"].sum()),
                          } for c in idx["corpus"].unique()},
        "methods": methods,
        "parameters": {
            "cpd": "abs first differences of heapUsedMiB after G1New After GC; z-score > 3",
            "segment_fit": "OLS heapUsedMiB = slope_mib_per_min * t_min + intercept; all points covered, no K cap",
            "r2_min": R2_MIN, "critical_7d_s": CRITICAL_DEFAULT_S, "critical_scaled_s": CRITICAL_SCALED_S,
            "limit_pct": LIMIT_PCT, "xmx_source": "max heapMaxMiB from bundle heap records (fallback 512)",
        },
        "n_young_gc": {
            "min": int(idx.n_young_gc.min()), "median": float(idx.n_young_gc.median()),
            "mean": float(idx.n_young_gc.mean()), "max": int(idx.n_young_gc.max()),
            "n_lt_3": int((idx.n_young_gc < 3).sum()), "n_zero": int((idx.n_young_gc == 0).sum()),
        },
        "n_segments": {
            "min": int(idx.n_segments.min()), "median": float(idx.n_segments.median()),
            "mean": float(idx.n_segments.mean()), "max": int(idx.n_segments.max()),
            "total": int(idx.n_segments.sum()),
        },
        "n_interior_change_points": {
            "min": int(idx.n_interior_change_points.min()), "median": float(idx.n_interior_change_points.median()),
            "mean": float(idx.n_interior_change_points.mean()), "max": int(idx.n_interior_change_points.max()),
            "total": int(idx.n_interior_change_points.sum()),
        },
        "all_points_covered": bool((idx.offsets_missing == 0).all() and (idx.n_points_in_segments == idx.n_young_gc).all()),
        "n_critical_7d_segments": int(segdf.precog_critical_7d.sum()) if len(segdf) else 0,
        "n_critical_scaled_segments": int(segdf.precog_critical_scaled.sum()) if len(segdf) else 0,
        "excluded": ["pilot", "smoke", "backup", "failed", "rerun batches"],
        "note": "loadmatched150_available is partial (waves completed at run time); rerun script to update.",
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    readme = f"""# PRECOG_YOUNG_GC_SEGMENTS

Precog-сегментация (change points + piecewise-linear OLS) для **Young GC G1New After GC** точек
(`heapUsedMiB` после Young GC) по всем доступным основным корпусам.

## Корпуса
{chr(10).join(f"- `{c}`: {v['n_scenarios']} сценариев, {v['n_segments_total']} сегментов" for c, v in summary['by_corpus'].items())}

Всего сценариев: **{len(idx)}**, PNG: **{summary['n_png']}**, сегментов: **{len(segdf)}**.
Исключены pilot/smoke/backup/rerun. `loadmatched150_available` — только уже собранные волны на момент запуска (частично).

## Логика Precog (адаптация под Young GC точки)
1. Для каждого сценария берутся все точки `G1New After GC`: `(t_rel_s, heapUsedMiB)`,
   дубликаты по `gcId`/времени устраняются; порядок по времени; выбросы не удаляются.
2. **Change points:** `d = abs(diff(heapUsedMiB))`, `z = (d - mean(d)) / std(d)`;
   внутренние границы — точки, где `z > {CPD_Z:g}` (как CPD в Precog/paper), плюс начало и конец.
   Сегменты — полуоткрытые интервалы `[a,b)`, покрывают все точки ровно один раз.
3. В каждом сегменте — **OLS-прямая** `heapUsedMiB = slope_mib_per_min * t_min + intercept_mib`;
   считаются `R²`, `RSS`, `RMSE`, длительность, `slope`, `slope_pct_per_min` (от Xmx), `exit_time_to_100pct_s`.
4. Precog-флаги сегмента (не классификация сценария):
   - `precog_linear_ok`: `R² >= {R2_MIN}`;
   - `precog_critical_7d`: linear_ok & slope>0 & exit_time <= {CRITICAL_DEFAULT_S:.0f} s (7 суток, как в статье);
   - `precog_critical_scaled`: linear_ok & slope>0 & exit_time <= {CRITICAL_SCALED_S:.0f} s (масштаб под 30-мин окно).
5. Ограничения `K=8` нет (в отличие от M1 DP `YOUNG_GC_SEGMENTS_FIX_1`); сегментов столько, сколько дают change points.
   При `N<3` — один сегмент; при `N=1` — константа; при `N=0` — пустой график.

## Файлы
- `INDEX.csv` — по сценарию: корпус, метаданные, `n_young_gc`, `n_segments`, `n_interior_change_points`,
  метод, покрытие, `slopes_*_json`, `r2_json`, `exit_time_to_100pct_s_json`, счётчики Precog-сегментов, путь к PNG.
- `INDEX_segments.csv` — по сегменту: индексы точек, время, slope, intercept, R², RSS, RMSE,
  start/end heap MiB и % Xmx, slope %/min, exit_time, Precog-флаги.
- `summary.json` — сводка по корпусам/методам/сегментам/покрытию.
- PNG лежат в подпапках по корпусам.
- Скрипт: `ml-research/experiments/precog_young_gc_segments.py` (поддерживает `--dry-run`).

Проверка покрытия всех точек: **{summary['all_points_covered']}** (`offsets_missing=0`).
Сегментов: min={summary['n_segments']['min']}, median={summary['n_segments']['median']}, max={summary['n_segments']['max']}.
"""
    (out_dir / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
