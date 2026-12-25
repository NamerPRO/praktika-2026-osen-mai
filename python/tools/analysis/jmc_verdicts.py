import re
from pathlib import Path

path = Path("reports/v9_stage1/jmc_real_all_rules.tsv")
raw = path.read_bytes()
enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
lines = raw.decode(enc, errors="replace").splitlines()
rows = []
for ln in lines[1:]:
    parts = ln.split("\t")
    if len(parts) >= 5 and parts[2] in ("OK", "INFO", "WARNING", "NA", "IGNORE", "ERROR"):
        rows.append(parts)
    elif rows:
        rows[-1][-1] += " " + ln  # continuation of a multi-line summary

order = []
for r in rows:
    if r[0] not in order:
        order.append(r[0])

MEM = ["IncreasingLiveSet", "IncreasingMetaSpaceLiveSet", "ClassLeak", "HeapContent"]
print("=== memory-leak-relevant JMC rules (real JMC 9.1.2) ===")
print(f"{'scenario':12s} {'rule':26s} {'sev':8s} {'score':>8s}  summary")
for sid in order:
    for r in rows:
        if r[0] == sid and r[1] in MEM:
            print(f"{sid:12s} {r[1]:26s} {r[2]:8s} {r[3]:>8s}  {r[4][:100]}")

print()
print("=== every non-OK result (INFO/WARNING/ERROR) ===")
for sid in order:
    bad = [r for r in rows if r[0] == sid and r[2] in ("INFO", "WARNING", "ERROR")]
    print(f"-- {sid}: {len(bad)} non-OK")
    for r in bad:
        print(f"     {r[1]:32s} {r[2]:8s} {r[3]:>8s}  {r[4][:90]}")

print()
print("=== severity histogram of the leak rule IncreasingLiveSet ===")
for sid in order:
    for r in rows:
        if r[0] == sid and r[1] == "IncreasingLiveSet":
            print(f"{sid:12s} {r[2]:8s} score={r[3]:>6s}  {r[4][:80]}")
