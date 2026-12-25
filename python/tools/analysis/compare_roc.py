"""Compare our detector vs JMC as ranking scores on the SAME corpus:
  leaks   = 6 v9 frozen scenarios
  benign  = 100 v7 benign windows
Metric: TPR at matched FPR (plus ROC-AUC). Higher score => more leak."""
import csv
import json
from pathlib import Path


def load_json(p):
    raw = Path(p).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return json.loads(raw.decode(enc))


# --- our detector ---
stage = load_json("reports/v9_stage1/stage1_tpr_fpr.json")
our_leak = [(r["scenario"], r["S_g1_v2"]) for r in stage["stage1_rows"]]

our_benign = []
with open("reports/verify_20261203_140113/summary.csv", encoding="utf-8-sig", errors="replace") as f:
    for row in csv.DictReader(f):
        try:
            our_benign.append((row["scenario"], float(row["S_g1"])))
        except (ValueError, KeyError):
            pass

# --- JMC (offline reconstruction of its formula) ---
jmc_leaks_raw = load_json("reports/v9_stage1/jmc_recompute.json")
jmc_leak = [(Path(r["file"]).parent.name, r["score"]["toPostWarmupHeapRecon"]["score"]) for r in jmc_leaks_raw]
jmc_benign_raw = load_json("reports/v9_stage1/jmc_recompute_benign.json")
jmc_benign = [(Path(r["file"]).parent.name, r["score"]["toPostWarmupHeapRecon"]["score"]) for r in jmc_benign_raw]

print(f"our leak n={len(our_leak)}  benign n={len(our_benign)}")
print(f"jmc leak n={len(jmc_leak)}  benign n={len(jmc_benign)}")


def auc(pos, neg):
    # Mann-Whitney rank AUC, ties = 0.5
    pairs = 0
    wins = 0.0
    for p in pos:
        for n in neg:
            pairs += 1
            if p > n:
                wins += 1
            elif p == n:
                wins += 0.5
    return wins / pairs


def tpr_at_fpr(leak, benign, target_fpr):
    # threshold so that (approx) target_fpr fraction of benign >= threshold;
    # count leaks >= threshold. Use the benign value at the cutoff.
    bs = sorted((s for _, s in benign), reverse=True)
    k = int(round(target_fpr * len(bs)))
    # threshold = mid between k-th and (k+1)-th benign (0-indexed k-1)
    if k <= 0:
        thr = bs[0] + 1e-9
    else:
        thr = bs[k - 1] - 1e-9  # include exactly the top-k benign
    tp = sum(1 for _, s in leak if s >= thr)
    fp = sum(1 for _, s in benign if s >= thr)
    return tp / len(leak), fp / len(benign), thr


print()
print(f"{'method':6s} {'AUC':>6s} | " + " | ".join(f"TPR@FPR={int(f*100)}%" for f in (0.03, 0.05, 0.10, 0.12)))
for name, leak, benign in (("ours", our_leak, our_benign), ("JMC", jmc_leak, jmc_benign)):
    a = auc([s for _, s in leak], [s for _, s in benign])
    cells = []
    for f in (0.03, 0.05, 0.10, 0.12):
        tp, fp, thr = tpr_at_fpr(leak, benign, f)
        cells.append(f"{tp:.2f}({int(round(tp*len(leak)))}/{len(leak)})")
    print(f"{name:6s} {a:6.3f} | " + " | ".join(f"{c:>8s}" for c in cells))

print()
print("leak scores:")
print("  ours:", ", ".join(f"{n}={s:.3f}" for n, s in sorted(our_leak, key=lambda x: -x[1])))
print("  JMC :", ", ".join(f"{n}={s:.1f}" for n, s in sorted(jmc_leak, key=lambda x: -x[1])))
print()
print("benign score percentiles (higher = more false positives):")
for name, benign in (("ours", our_benign), ("JMC", jmc_benign)):
    bs = sorted((s for _, s in benign), reverse=True)
    def pct(q):
        i = min(len(bs) - 1, int(q * len(bs)))
        return bs[i]
    print(f"  {name}: p50={pct(0.5):.3f} p90={pct(0.10):.3f} p95={pct(0.05):.3f} p97={pct(0.03):.3f} max={bs[0]:.3f}")
