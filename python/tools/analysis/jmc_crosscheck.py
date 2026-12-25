"""Independent (Python) re-derivation of JMC's leastSquares + mapExp100 from the
JSON series exported by tools/JmcRecompute.java. Confirms the Java tool's numbers
with a second implementation of the same formulas."""
import json
import math
from pathlib import Path

K = math.log(1 - 75 / 100) / 0.01  # mapExp100 k for x1 = 0.01


def load(p):
    raw = Path(p).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return json.loads(raw.decode(enc))


def least_squares(series):
    # series: [t_seconds (int, relative), mem MiB (float)]. JMC truncates memory to
    # whole MiB and time to whole seconds (clampedLongValueIn).
    xs = [int(t) for t, _ in series]
    ys = [int(m) for _, m in series]  # floor toward zero for positive values
    n = len(xs)
    sx = sum(xs)
    sy = sum(ys)
    sxx = sum(x * x for x in xs)
    sxy = sum(x * y for x, y in zip(xs, ys))
    denom = n * sxx - sx * sx
    if denom == 0:
        return 0.0
    v = (n * sxy - sx * sy) / denom
    return 0.0 if math.isnan(v) else v


def score(slope, heap_mib):
    rel = slope / heap_mib
    if rel < 0:  # RulesToolkit.mapExp: negative values treated as zero
        return 0.0, rel
    return 100 * (1 - math.exp(K * rel)), rel


def main():
    files = [
        ("reports/v9_stage1/jmc_recompute.json", "slopeMiBps"),
        ("reports/v9_stage1/jmc_recompute_retention.json", "slopeMiBps"),
        ("reports/v9_stage1/jmc_recompute_benign.json", "slopeMiBps"),
    ]
    worst_slope = 0.0
    worst_score = 0.0
    n = 0
    for path, _ in files:
        for r in load(path):
            s = least_squares(r["series"])
            worst_slope = max(worst_slope, abs(s - r["regression"]["slopeMiBps"]))
            heap = r["warmup"]["postWarmupHeapMiBRecon"]
            sc, rel = score(s, heap)
            worst_score = max(worst_score, abs(sc - r["score"]["toPostWarmupHeapRecon"]["score"]))
            n += 1
    print(f"files checked: {n}")
    print(f"max |python slope - java slope|  = {worst_slope:.3e}")
    print(f"max |python score - java score|  = {worst_score:.3e}")
    ok = worst_slope < 1e-9 and worst_score < 1e-6
    print("CROSS-CHECK", "PASSED" if ok else "FAILED")


if __name__ == "__main__":
    main()
