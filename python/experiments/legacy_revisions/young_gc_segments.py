"""Young-GC piecewise-linear segmentation figures for all 228 new-collection scenarios.

Reads ONLY runs/v10_batches/col_20261220_full_w01..w18 (not controlling_stake).
For each scenario: takes G1New After-GC heap points from bundle.json['gc'],
fits piecewise-linear segmentation (Attempt-2 robust Tukey DP when N>=6;
exact piecewise-linear interpolation fallback for sparse N<6), and saves PNGs
to <workspace>/YOUNG_GC_SEGMENTS/.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]  # ml-research
sys.path.insert(0, str(ROOT / "src"))

from segmentation.attempt2 import (  # noqa: E402
    DEFAULT_ATTEMPT2_CONFIG,
    adaptive_tukey_c,
    segment_window_attempt2,
)

DETECTOR_ROOT = ROOT.parent.parent / "proof" / "runs" / "v10_batches"
OUT_DIR = ROOT.parent / "YOUNG_GC_SEGMENTS"
OUT_DIR.mkdir(parents=True, exist_ok=True)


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
    # keep strictly increasing time (drop exact duplicates)
    if len(t_rel) > 1:
        keep = np.concatenate([[True], np.diff(t_rel) > 1e-9])
        t_rel, y = t_rel[keep], y[keep]
    return t_rel, y, dur


def sparse_polyline_segments(t_s: np.ndarray, y: np.ndarray, dur_s: float):
    """Exact piecewise-linear interpolation for N<6 (or fallback)."""
    n = len(y)
    T = float(dur_s) if dur_s and dur_s > 0 else max(float(t_s[-1]) if n else 1.0, 1.0)
    if n == 0:
        return []
    if n == 1:
        return [{
            "start_idx": 0, "end_idx": 1, "segment_type": "sparse_constant",
            "slope_mib_per_min": 0.0, "intercept_mib": float(y[0]),
            "t_start_s": 0.0, "t_end_s": T,
            "heap_start_obs_mib": float(y[0]), "heap_end_obs_mib": float(y[0]),
            "heap_start_inlier_mib": float(y[0]), "heap_end_inlier_mib": float(y[0]),
            "inlier_start_idx": 0, "inlier_end_idx": 0,
            "osc_low_mib": float("nan"), "osc_high_mib": float("nan"),
            "n_outliers": 0,
        }]
    segs = []
    for i in range(n - 1):
        dt_min = (float(t_s[i + 1]) - float(t_s[i])) / 60.0
        if dt_min <= 1e-12:
            continue
        slope = (float(y[i + 1]) - float(y[i])) / dt_min
        intercept = float(y[i]) - slope * (float(t_s[i]) / 60.0)
        segs.append({
            "start_idx": i, "end_idx": i + 1, "segment_type": "sparse_polyline",
            "slope_mib_per_min": float(slope), "intercept_mib": float(intercept),
            "t_start_s": float(t_s[i]), "t_end_s": float(t_s[i + 1]),
            "heap_start_obs_mib": float(y[i]), "heap_end_obs_mib": float(y[i + 1]),
            "heap_start_inlier_mib": float(y[i]), "heap_end_inlier_mib": float(y[i + 1]),
            "inlier_start_idx": i, "inlier_end_idx": i + 1,
            "osc_low_mib": float("nan"), "osc_high_mib": float("nan"),
            "n_outliers": 0,
        })
    return segs


def attempt2_to_dicts(segs):
    out = []
    for s in segs:
        out.append({
            "start_idx": int(s.start_idx), "end_idx": int(s.end_idx),
            "segment_type": str(s.segment_type),
            "slope_mib_per_min": float(s.slope_mib_per_min),
            "intercept_mib": float(s.intercept_mib),
            "t_start_s": float(s.t_start_s), "t_end_s": float(s.t_end_s),
            "heap_start_obs_mib": float(s.heap_start_obs_mib),
            "heap_end_obs_mib": float(s.heap_end_obs_mib),
            "heap_start_inlier_mib": float(s.heap_start_inlier_mib),
            "heap_end_inlier_mib": float(s.heap_end_inlier_mib),
            "inlier_start_idx": int(s.inlier_start_idx),
            "inlier_end_idx": int(s.inlier_end_idx),
            "osc_low_mib": float(s.osc_low_mib),
            "osc_high_mib": float(s.osc_high_mib),
            "n_outliers": int(s.n_outliers),
        })
    return out


def plot_young_gc(
    *, sample_id: str, label_name: str, scenario_class: str, source_group: str,
    t_rel_s: np.ndarray, y: np.ndarray, segments: list[dict], method: str,
    duration_s: float, output_path: Path, dpi: int = 130,
):
    t_min = np.asarray(t_rel_s, dtype=float) / 60.0
    y = np.asarray(y, dtype=float)
    n = len(y)
    fig, ax = plt.subplots(figsize=(9.0, 4.6))
    marker = "o" if n <= 80 else None
    ms = 3.0 if n <= 60 else (1.6 if n <= 200 else 0.0)
    ax.plot(t_min, y, color="#9a9a9a", lw=0.8 if n > 200 else 1.0,
            marker=marker, ms=ms, alpha=0.85, zorder=2,
            label="Young GC After GC (G1New, observed)")
    palette = plt.get_cmap("tab10")
    c_global = adaptive_tukey_c(y, DEFAULT_ATTEMPT2_CONFIG) if n >= 2 else DEFAULT_ATTEMPT2_CONFIG.tukey_c_floor_mib
    osc_band_drawn = False
    first_osc = True
    for i, seg in enumerate(segments):
        x0p = float(seg["t_start_s"]) / 60.0
        x1p = float(seg["t_end_s"]) / 60.0
        if i > 0:
            ax.axvline(x0p, color="black", ls=":", lw=0.8, alpha=0.55, zorder=1)
        typ = str(seg["segment_type"])
        sl = float(seg["slope_mib_per_min"])
        ic = float(seg["intercept_mib"])
        if typ.startswith("oscillation"):
            if np.isfinite(seg["osc_low_mib"]) and np.isfinite(seg["osc_high_mib"]):
                ax.fill_between([x0p, x1p], seg["osc_low_mib"], seg["osc_high_mib"],
                                color="#ff7f0e", alpha=0.14, zorder=0,
                                label="oscillation band" if not osc_band_drawn else None)
                osc_band_drawn = True
            xs = np.array([x0p, x1p])
            ax.plot(xs, sl * xs + ic, color="#d62728", lw=2.3, zorder=4,
                    label="oscillation centre" if first_osc else None)
            first_osc = False
            idx = np.arange(seg["start_idx"], seg["end_idx"])
            if len(idx):
                ax.scatter(t_min[idx], y[idx], s=18, marker="^", color="#ff7f0e",
                           edgecolor="#b35900", zorder=5, label="oscillation observations" if i == 0 else None)
        elif typ.startswith("sparse"):
            xs = np.array([x0p, x1p])
            ax.plot(xs, sl * xs + ic, color=palette(i % 10), lw=2.0, alpha=0.95, zorder=3,
                    label="piecewise-linear (sparse fallback)" if i == 0 else None)
        else:
            i0 = int(seg["inlier_start_idx"]) if int(seg["inlier_start_idx"]) >= 0 else int(seg["start_idx"])
            i1 = int(seg["inlier_end_idx"]) if int(seg["inlier_end_idx"]) >= 0 else int(seg["end_idx"]) - 1
            i0 = max(0, min(n - 1, i0))
            i1 = max(0, min(n - 1, i1))
            x0 = float(t_min[i0]) if n else x0p
            x1 = float(t_min[i1]) if n else x1p
            if x1 <= x0:
                x1 = x0 + 1e-6
            xs = np.array([x0, x1])
            ax.plot(xs, sl * xs + ic, color=palette(i % 10), lw=2.1, alpha=0.95, zorder=3,
                    label="piecewise-linear segment (Attempt 2)" if i == 0 else None)
            idx = np.arange(seg["start_idx"], seg["end_idx"])
            if len(idx) and n >= 6:
                resid = y[idx] - (sl * t_min[idx] + ic)
                out_mask = np.abs(resid) > c_global
                if out_mask.any():
                    ax.scatter(t_min[idx[out_mask]], y[idx[out_mask]], s=32, marker="x",
                               color="#b22222", linewidths=1.4, zorder=6,
                               label="ignored outlier point" if i == 0 else None)
        if len(segments) <= 8:
            if typ.startswith("oscillation"):
                idx = np.arange(seg["start_idx"], seg["end_idx"])
                xm = 0.5 * (x0p + x1p)
                ym = float(np.median(y[idx])) if len(idx) else float(sl * xm + ic)
                txt = f"osc {sl:+.2f}\n{seg['osc_low_mib']:.1f}..{seg['osc_high_mib']:.1f}"
            elif typ.startswith("sparse"):
                xm = 0.5 * (x0p + x1p)
                ym = 0.5 * (float(seg["heap_start_obs_mib"]) + float(seg["heap_end_obs_mib"]))
                txt = f"b={sl:+.2f}\n{seg['heap_start_obs_mib']:.1f}->{seg['heap_end_obs_mib']:.1f}"
            else:
                i0 = int(seg["inlier_start_idx"]) if int(seg["inlier_start_idx"]) >= 0 else int(seg["start_idx"])
                i1 = int(seg["inlier_end_idx"]) if int(seg["inlier_end_idx"]) >= 0 else int(seg["end_idx"]) - 1
                i0 = max(0, min(n - 1, i0))
                i1 = max(0, min(n - 1, i1))
                xm = 0.5 * (float(t_min[i0]) + float(t_min[i1]))
                ym = float(np.median(y[i0:i1 + 1])) if i1 >= i0 else float(y[i0])
                txt = f"b={sl:+.2f}\n{seg['heap_start_inlier_mib']:.1f}->{seg['heap_end_inlier_mib']:.1f}"
            ax.annotate(txt, (xm, ym), textcoords="offset points",
                        xytext=(0, 9 if i % 2 == 0 else -19), ha="center", fontsize=6.5,
                        color="#333333", bbox=dict(boxstyle="round,pad=0.15", fc="white", ec="none", alpha=0.6))

    T_min = max(float(duration_s) / 60.0, float(t_min[-1]) if n else 1.0, 1e-6)
    ax.set_xlim(0.0, T_min)
    title = (f"{sample_id} [{label_name}] | {scenario_class} | Young GC G1New After GC | "
             f"{method} | N={n} | segments={len(segments)}")
    ax.set_title(title, fontsize=8.6)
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
    output_path.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=dpi)
    plt.close(fig)


def main():
    t_start = time.perf_counter()
    waves = sorted([p for p in DETECTOR_ROOT.iterdir() if p.is_dir() and p.name.startswith("col_20261220_full_w")])
    rows = []
    counts_method = {"attempt2": 0, "sparse": 0, "empty": 0}
    for wi, wave in enumerate(waves, 1):
        for run_dir in sorted([p for p in wave.iterdir() if p.is_dir()]):
            bundle = json.loads((run_dir / "bundle.json").read_text(encoding="utf-8"))
            info = json.loads((run_dir / "info.json").read_text(encoding="utf-8"))
            sc = info.get("scenario") or {}
            sid = str(sc.get("scenario_id") or bundle.get("scenarioId") or run_dir.name)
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

            t_rel, y, dur = young_gc_points(bundle)
            n = len(y)
            if n == 0:
                segs = []
                method = "empty"
                counts_method["empty"] += 1
            elif n >= 6:
                try:
                    segs_obj, _ = segment_window_attempt2(t_rel, y, float(dur), DEFAULT_ATTEMPT2_CONFIG)
                    segs = attempt2_to_dicts(segs_obj)
                    method = "attempt2_robust_tukey_dp"
                    counts_method["attempt2"] += 1
                except Exception as exc:
                    segs = sparse_polyline_segments(t_rel, y, dur)
                    method = f"sparse_fallback:{type(exc).__name__}"
                    counts_method["sparse"] += 1
            else:
                segs = sparse_polyline_segments(t_rel, y, dur)
                method = "sparse_polyline_interpolation"
                counts_method["sparse"] += 1

            out_png = OUT_DIR / f"{sid}.png"
            plot_young_gc(
                sample_id=sid, label_name=label_name, scenario_class=scenario_class,
                source_group=source_group, t_rel_s=t_rel, y=y, segments=segs,
                method=method, duration_s=dur, output_path=out_png,
            )
            rows.append({
                "scenario_id": sid,
                "folder": folder,
                "wave": wave.name,
                "scenario_type": stype,
                "scenario_class": scenario_class,
                "source_group": source_group,
                "n_young_gc": int(n),
                "n_segments": int(len(segs)),
                "segmentation_method": method,
                "segment_types": ";".join(str(s["segment_type"]) for s in segs),
                "slopes_mib_per_min_json": json.dumps([round(float(s["slope_mib_per_min"]), 6) for s in segs]),
                "png": out_png.name,
            })
        print(f"wave {wi}/{len(waves)} done elapsed={time.perf_counter()-t_start:.1f}s", flush=True)

    idx = pd.DataFrame(rows)
    idx.to_csv(OUT_DIR / "INDEX.csv", index=False)
    summary = {
        "n_scenarios": int(len(idx)),
        "n_png": int(len(list(OUT_DIR.glob("*.png")))),
        "methods": counts_method,
        "n_young_gc": {
            "min": int(idx["n_young_gc"].min()), "median": float(idx["n_young_gc"].median()),
            "mean": float(idx["n_young_gc"].mean()), "max": int(idx["n_young_gc"].max()),
            "n_lt_6": int((idx["n_young_gc"] < 6).sum()),
            "n_ge_6": int((idx["n_young_gc"] >= 6).sum()),
        },
        "n_segments": {
            "min": int(idx["n_segments"].min()), "median": float(idx["n_segments"].median()),
            "mean": float(idx["n_segments"].mean()), "max": int(idx["n_segments"].max()),
        },
        "elapsed_sec": round(time.perf_counter() - t_start, 1),
    }
    (OUT_DIR / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    readme = f"""# YOUNG_GC_SEGMENTS

Кусочно-линейная сегментация **Young GC (G1New, After GC)** для всех **228** сценариев нового сбора
`col_20261220_full_w01..w18` (без `controlling_stake`).

- `*.png` — по одному графику на сценарий (`<scenario_id>.png`);
- `INDEX.csv` — метаданные, число young-GC точек, число сегментов, метод, наклоны;
- `summary.json` — сводка.

Метод:
- при `N >= 6` — `Attempt-2` (robust Tukey DP + oscillation regimes) из `ml-research/src/segmentation/attempt2.py`;
- при `N < 6` — точная кусочно-линейная интерполяция по наблюдаемым точкам (для `N=1` — горизонтальная константа);
  это сделано потому, что `Attempt-2` требует минимум 6 точек.

Данные: `bundle.json -> gc[]` с `when == "After GC"` и `name == "G1New"`, `heapUsedMiB` против времени от начала записи.
Всего сценариев: {len(idx)}; PNG: {len(list(OUT_DIR.glob('*.png')))}; N young GC: min={summary['n_young_gc']['min']}, median={summary['n_young_gc']['median']}, max={summary['n_young_gc']['max']}; N<6: {summary['n_young_gc']['n_lt_6']}.
"""
    (OUT_DIR / "README.md").write_text(readme, encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
