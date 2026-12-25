import json
import math
from pathlib import Path

ROOT = Path(".")
K = math.log(1 - 75 / 100) / 0.01  # mapExp k for x1=0.01


def load(p):
    raw = Path(p).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return json.loads(raw.decode(enc))


def sev(score):
    if score >= 75:
        return "WARNING"
    if score >= 25:
        return "INFO"
    return "OK"


def score_of(r):
    return r["score"]["toPostWarmupHeapRecon"]["score"]


def name(r):
    return Path(r["file"]).parent.name


leaks = load("reports/v9_stage1/jmc_recompute.json")
leaks_ret = load("reports/v9_stage1/jmc_recompute_retention.json")
benign = load("reports/v9_stage1/jmc_recompute_benign.json")
ret_by_name = {name(r): r for r in leaks_ret}

print("### LEAKS (app.jfr) — strict JMC on frozen recording")
print("scenario | slope | warmupMiB | rel/s | score | pureScoreSev | CLS? | gcGateStrict | chains(app) | OOSbranch(app) | strictVerdict")
for r in leaks:
    sc = r["score"]["toPostWarmupHeapRecon"]
    chains = r["oos"]["withReferrer"]
    cls = r["warmup"]["hasClassLoadingStatistics"]
    gate = r["gate"]["tooFewEvents_gcGate"]
    if not cls:
        strict = "NA (TooFewEvents: no ClassLoadingStatistics)"
    elif gate:
        strict = "NA (TooFewEvents: no Young/Old GC)"
    elif r["events"]["nOldObjectSample"] > 0 and chains == 0:
        strict = f"OK (balance branch, min(bal,25)={min(r['oos']['balanceScore'],25):.2f})"
    else:
        strict = sev(score_of(r))
    print(f"{name(r)} | {r['regression']['slopeMiBps']:.4f} | {r['warmup']['postWarmupHeapMiBRecon']:.3f} | "
          f"{sc['relativePerSec']:.5f} | {sc['score']:.1f} | {sc['severity']} | {cls} | {gate} | {chains} | "
          f"{strict}")

print()
print("### LEAKS (app.retention.jfr) — with GC-root referrer chains")
print("scenario | chains | score | pureScoreSev | strictVerdict")
for r in leaks_ret:
    sc = r["score"]["toPostWarmupHeapRecon"]
    print(f"{name(r)} | {r['oos']['withReferrer']} | {sc['score']:.1f} | {sc['severity']} | "
          f"{'NA (TooFewEvents)' }")

print()
print("### BENIGN v7 (n=%d) — JMC under faithful reconstruction" % len(benign))
slopes = [r["regression"]["slopeMiBps"] for r in benign]
scores = [score_of(r) for r in benign]
strict_na = sum(1 for r in benign if not r["warmup"]["hasClassLoadingStatistics"] or r["gate"]["tooFewEvents_gcGate"])
n_info = sum(1 for s in scores if 25 <= s < 75)
n_warn = sum(1 for s in scores if s >= 75)
n_pos = sum(1 for s in slopes if s > 0)
print(f"slopes MiB/s: min={min(slopes):.5f} median={sorted(slopes)[len(slopes)//2]:.6f} max={max(slopes):.5f}  (positive={n_pos}/{len(slopes)})")
print(f"scores: min={min(scores):.2f} median={sorted(scores)[len(scores)//2]:.2f} max={max(scores):.2f}")
print(f"strict (as-recorded) verdict = NA(TooFewEvents): {strict_na}/{len(benign)}")
print(f"reconstructed: OK={len(benign)-n_info-n_warn}, INFO={n_info}, WARNING={n_warn}")
print(f"=> JMC FPR-equivalent (score>=75): {n_warn}/100 ; (score>=25): {n_info+n_warn}/100")

print()
print("### Separation summary (faithful reconstruction, live-set score)")
print("leaks:", ", ".join(f"{name(r)}={score_of(r):.1f}" for r in leaks))
print("benign max score:", f"{max(scores):.2f}")
print("leak min score:", f"{min([score_of(r) for r in leaks]):.1f}")

print()
print("### Top-12 benign by JMC score (is it a genuine bounded growth / warmup artifact?)")
rows = sorted(benign, key=lambda r: -score_of(r))[:12]
print("name | slope | warmupMiB | maxHeapMiB | score | series shape (t,MiB at 0/25/50/75/100%)")
for r in rows:
    s = r["series"]
    def frac(f):
        i = min(len(s) - 1, int(f * (len(s) - 1)))
        return f"{s[i][0]}s:{s[i][1]:.0f}"
    shape = " ".join(frac(f) for f in (0, .25, .5, .75, 1.0))
    print(f"{name(r)} | {r['regression']['slopeMiBps']:.4f} | {r['warmup']['postWarmupHeapMiBRecon']:.2f} | "
          f"{r['regression']['maxAfterGcHeapMiB']} | {score_of(r):.1f} | {shape}")