import json
from pathlib import Path

p = Path("reports/v9_stage1/jmc_recompute.json")
raw = p.read_bytes()
enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
data = json.loads(raw.decode(enc))

print("scenario | afterGC | slope MiB/s | warmupMiB | rel/s | score | sev | gateStrict | gateRecon | young/old recon | oos bal | first/last MiB")
for r in data:
    name = Path(r["file"]).parent.name
    w = r["warmup"]
    reg = r["regression"]
    sc = r["score"]["toPostWarmupHeapRecon"]
    g = r["gate"]
    s = r["series"]
    first = s[0][1] if s else None
    last = s[-1][1] if s else None
    print(f"{name} | {r['events']['afterGc']} | {reg['slopeMiBps']:.4f} | "
          f"{w['postWarmupHeapMiBRecon']:.3f} | {sc['relativePerSec']:.5f} | {sc['score']:.1f} | {sc['severity']} | "
          f"{g['tooFewEvents_gcGate']} | {g['tooFewEvents_gcGateRecon']} | {g['youngRecon']}/{g['oldRecon']} | "
          f"{r['oos']['balanceScore']:.4f} | {first:.1f}/{last:.1f}")

print()
# Show the series shape for one leak: first 12 after-GC points relative time
r = data[0]
print("LEAK_004 series (t rel s, MiB), first 15:")
print(", ".join(f"({t},{m:.1f})" for t, m in r["series"][:15]))
print("last 8:")
print(", ".join(f"({t},{m:.1f})" for t, m in r["series"][-8:]))

print()
print("thresholds (score=25 INFO, score=75 WARNING), absolute MiB/s at warmup heap:")
import math
k = math.log(1 - 75/100) / 0.01
def inv(score):
    return math.log(1 - score/100) / k
for r in data:
    name = Path(r["file"]).parent.name
    heap = r["warmup"]["postWarmupHeapMiBRecon"]
    print(f"{name}: heap={heap:.3f} MiB, INFO@={inv(25)*heap:.4f} MiB/s, WARN@={inv(75)*heap:.4f} MiB/s, slope={r['regression']['slopeMiBps']:.4f}")