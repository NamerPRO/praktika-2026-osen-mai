"""v10-B prototype: multi-window persistence on Full-only G1 points.

Reads a bundle.json, extracts Full-only After-GC points (same rule as v10-A),
splits them into K equal-time windows, and reports per-window Theil-Sen slopes.

This is an OFFLINE PROTOTYPE on existing 1800-s recordings split into K pieces.
It is NOT the planned 4 x 1800-s / 7200-s experiment: sub-windows have few Full
GCs and the plateau of a large bounded cache may not be reachable in 1800 s.
"""
import math
from pathlib import Path

from v10_offline import load, full_series, theil_sen, score, TDURFIX

EPS = 0.005  # illustrative MiB/s floor; NOT a calibrated threshold


def window_slopes(bundle_path, result_path, k):
    b = load(bundle_path)
    r = load(result_path)
    w = r.get("warmup", {})
    tw = w.get("Tw", w.get("tw", 0.0)) or 0.0
    pts = full_series(b, tw)
    if len(pts) < 3:
        return None
    t0, t1 = pts[0][0], pts[-1][0]
    step = (t1 - t0) / k
    out = []
    for i in range(k):
        a = t0 + i * step
        c = t1 + 1e-6 if i == k - 1 else t0 + (i + 1) * step
        seg = [(t, y) for t, y, _ in pts if a <= t < c]
        if len(seg) < 2:
            out.append(dict(n=len(seg), slope=float("nan"), s=float("nan")))
            continue
        st = [p[0] for p in seg]
        sy = [p[1] for p in seg]
        sl = theil_sen(st, sy) if len(seg) >= 3 else (sy[-1] - sy[0]) / (st[-1] - st[0])
        sc = score(st, sy, 512, TDURFIX)
        out.append(dict(n=len(seg), slope=sl, s=sc["s"] if sc else float("nan")))
    return out


def classify(slopes, pooled_b):
    if slopes is None or any(math.isnan(s["slope"]) for s in slopes):
        return "INSUFFICIENT"
    pos = sum(1 for s in slopes if s["slope"] > EPS)
    flat = sum(1 for s in slopes if abs(s["slope"]) <= EPS)
    neg = sum(1 for s in slopes if s["slope"] < -EPS)
    if pos == len(slopes) and pooled_b > EPS:
        return "PERSISTENT_GROWTH"
    if flat + neg > 0:
        return "PLATEAU_OR_FLAT"
    return "MIXED"


if __name__ == "__main__":
    leaks = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
    ben = ["BENIGN_006", "BENIGN_007", "BENIGN_012", "BENIGN_013", "BENIGN_014"]
    print(f"EPS={EPS} MiB/s (illustrative)")
    for k in (4, 2):
        print(f"\n=== K={k} equal-time windows (proxy on 1800-s data) ===")
        print(f"{'scenario':11s} {'n':>3s} {'pooled b':>9s} {'pooled S':>8s}  per-window slopes (MiB/s)                 status")
        for s in leaks:
            bp, rp = f"runs/v9_stage1/{s}/bundle.json", f"runs/v9_stage1/{s}/result.json"
            ws = window_slopes(bp, rp, k)
            b = load(bp); r = load(rp)
            tw = r.get("warmup", {}).get("Tw", 0.0) or 0.0
            pts = full_series(b, tw)
            pooled = theil_sen([p[0] for p in pts], [p[1] for p in pts])
            sc = score([p[0] for p in pts], [p[1] for p in pts], 512, TDURFIX)
            slopes = "" if ws is None else ", ".join(f"{x['slope']:+.4f}" for x in ws)
            print(f"{s:11s} {len(pts):3d} {pooled:+9.4f} {sc['s']:8.3f}  {slopes:40s} {classify(ws, pooled)}")
        for s in ben:
            bp, rp = f"runs/verify_20261203_140113/{s}/bundle.json", f"runs/verify_20261203_140113/{s}/result.json"
            ws = window_slopes(bp, rp, k)
            b = load(bp); r = load(rp)
            tw = r.get("warmup", {}).get("Tw", 0.0) or 0.0
            pts = full_series(b, tw)
            pooled = theil_sen([p[0] for p in pts], [p[1] for p in pts])
            sc = score([p[0] for p in pts], [p[1] for p in pts], 512, TDURFIX)
            slopes = "" if ws is None else ", ".join(f"{x['slope']:+.4f}" for x in ws)
            print(f"{s:11s} {len(pts):3d} {pooled:+9.4f} {sc['s']:8.3f}  {slopes:40s} {classify(ws, pooled)}")
