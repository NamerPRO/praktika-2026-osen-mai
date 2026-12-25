"""Offline v10-A evaluation on existing 1800-s bundles.

v10-A = strict Full-only G1 + duration normalization: dH_ref = bH * tDurFix
(v9 uses dH = bH * tObs). Everything else (Theil-Sen, deltaH_min, e, S_v2) is
identical to v9. Validates against v9 result.json, then reports the v10-A
effect and a sub-window persistence probe.
"""
import json
import math
from pathlib import Path

GAMMA = 0.25
NU = 0.02
EPS_H = 0.1
A = 1.5
TDURFIX = 1800.0
MAJOR_WORDS = ("marksweep", "full", "compact", "major")


def load(p):
    raw = Path(p).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return json.loads(raw.decode(enc))


def median(xs):
    xs = sorted(xs)
    n = len(xs)
    if n == 0:
        return float("nan")
    return xs[n // 2] if n % 2 else 0.5 * (xs[n // 2 - 1] + xs[n // 2])


def theil_sen(t, y):
    if len(t) < 3:
        return float("nan")
    slopes = []
    for i in range(len(t)):
        for j in range(i + 1, len(t)):
            dt = t[j] - t[i]
            if dt != 0:
                slopes.append((y[j] - y[i]) / dt)
    return median(slopes) if slopes else float("nan")


def is_major(name):
    n = (name or "").lower()
    return any(w in n for w in MAJOR_WORDS)


def full_series(bundle, tw):
    pts = []
    for e in bundle.get("gc", []):
        if e.get("when") != "After GC":
            continue
        if not is_major(e.get("name")):
            continue
        t = e.get("t")
        y = e.get("heapUsedMiB")
        if t is None or y is None or not math.isfinite(y):
            continue
        if t < tw:
            continue
        pts.append((t, y, e.get("heapMaxMiB")))
    pts.sort(key=lambda p: p[0])
    # dedup: within <= 1 s keep the last (same as G1.dedup)
    out = []
    for p in pts:
        if out and p[0] - out[-1][0] <= 1.0:
            out[-1] = p
        else:
            out.append(p)
    return out


def delta_h_min(t, y, hmax):
    n = len(y)
    k = math.ceil(n / 3.0)
    if k >= 3:
        med_e = median(y[:k])
        hfree = hmax - med_e
        if med_e == 0:
            return NU * hmax
        return NU * max(hfree, EPS_H * hmax)
    return NU * hmax


def score(t, y, hmax, tdur):
    if len(t) < 3:
        return None
    b = theil_sen(t, y)
    t_obs = t[-1] - t[0]
    d_h = b * tdur
    dmin = delta_h_min(t, y, hmax)
    denom = GAMMA * hmax - dmin
    if not (denom > 0) or not math.isfinite(b):
        return dict(b=b, t_obs=t_obs, d_h=d_h, dmin=dmin, e=float("nan"), s=0.0)
    e = d_h / denom
    s = e / math.sqrt(A * A + e * e)
    return dict(b=b, t_obs=t_obs, d_h=d_h, dmin=dmin, e=e, s=s)


def hmax_of(bundle, pts):
    hs = [p[2] for p in pts if p[2] is not None and math.isfinite(p[2]) and p[2] > 0]
    if hs:
        return max(hs)
    hs = [h.get("heapMaxMiB") for h in bundle.get("heap", []) if h.get("heapMaxMiB")]
    return max(hs) if hs else 512.0


def analyse(bundle_path, result_path=None):
    b = load(bundle_path)
    tw = 0.0
    s9 = None
    if result_path and Path(result_path).exists():
        r = load(result_path)
        w = r.get("warmup", {})
        tw = w.get("Tw", w.get("tw", 0.0)) or 0.0
        s9 = r.get("channels", {}).get("G1", {}).get("S_g1_v2")
    pts = full_series(b, tw)
    t = [p[0] for p in pts]
    y = [p[1] for p in pts]
    hmax = hmax_of(b, pts)
    v9 = score(t, y, hmax, t[-1] - t[0]) if len(t) >= 3 else None
    v10 = score(t, y, hmax, TDURFIX) if len(t) >= 3 else None
    return dict(n=len(t), hmax=hmax, tw=tw, s9_file=s9,
                t_obs=(t[-1] - t[0]) if t else 0,
                b=v9["b"] if v9 else float("nan"),
                s9=v9["s"] if v9 else None, s10=v10["s"] if v10 else None)


def subwindow_signs(bundle_path, result_path, k):
    b = load(bundle_path)
    r = load(result_path)
    w = r.get("warmup", {})
    tw = w.get("Tw", w.get("tw", 0.0)) or 0.0
    pts = full_series(b, tw)
    if len(pts) < 3:
        return None
    t0, t1 = pts[0][0], pts[-1][0]
    step = (t1 - t0) / k
    signs = []
    for i in range(k):
        a = t0 + i * step
        c = t1 + 1e-6 if i == k - 1 else t0 + (i + 1) * step
        seg = [(t, y) for t, y, _ in pts if a <= t < c]
        if len(seg) < 2:
            signs.append(None)
            continue
        st = [p[0] for p in seg]
        sy = [p[1] for p in seg]
        sl = theil_sen(st, sy) if len(seg) >= 3 else (sy[-1] - sy[0]) / (st[-1] - st[0])
        signs.append(0 if abs(sl) < 1e-9 else (1 if sl > 0 else -1))
    return signs


if __name__ == "__main__":
    leaks = ["LEAK_004", "LEAK_005", "LEAK_006", "LEAK_023", "LEAK_024", "LEAK_098"]
    print("=== leaks: v9 vs v10-A (Full-only, tDurFix=1800) ===")
    print(f"{'scenario':10s} {'n':>3s} {'tObs':>6s} {'bH':>8s} {'S_v9':>6s} {'S_v10A':>7s} {'recomputed_v9':>13s}")
    for s in leaks:
        a = analyse(f"runs/v9_stage1/{s}/bundle.json", f"runs/v9_stage1/{s}/result.json")
        print(f"{s:10s} {a['n']:3d} {a['t_obs']:6.0f} {a['b']:8.4f} {a['s9']:6.3f} {a['s10']:7.3f} {a['s9_file']:13.3f}")
    print()
    print("=== sub-window slope signs (proxy: 4 and 2 equal pieces of the 1800-s series) ===")
    for s in leaks:
        s4 = subwindow_signs(f"runs/v9_stage1/{s}/bundle.json", f"runs/v9_stage1/{s}/result.json", 4)
        s2 = subwindow_signs(f"runs/v9_stage1/{s}/bundle.json", f"runs/v9_stage1/{s}/result.json", 2)
        print(f"{s:10s} 4-window signs={s4}  2-window signs={s2}")
    print()
    print("=== benign: v9 vs v10-A ===")
    import glob
    rows = []
    for rp in sorted(glob.glob("runs/verify_20261203_140113/BENIGN_*/result.json")):
        bp = rp.replace("result.json", "bundle.json")
        if not Path(bp).exists():
            continue
        a = analyse(bp, rp)
        if a["s9"] is None:
            continue
        rows.append((Path(rp).parent.name, a))
    w9 = sum(1 for _, a in rows if a["s9"] >= 0.7)
    w10 = sum(1 for _, a in rows if a["s10"] >= 0.7)
    print(f"benign n={len(rows)}  v9: S>=0.7 -> {w9}/100   v10-A: S>=0.7 -> {w10}/100")
    for name, a in sorted(rows, key=lambda x: -(x[1]["s10"] or 0))[:6]:
        print(f"  {name} bH={a['b']:.4f} S_v9={a['s9']:.3f} S_v10A={a['s10']:.3f}")
