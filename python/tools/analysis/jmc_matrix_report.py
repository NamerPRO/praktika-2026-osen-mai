import json
from pathlib import Path
from collections import defaultdict


def load(p):
    raw = Path(p).read_bytes()
    enc = "utf-16" if raw[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    return json.loads(raw.decode(enc))


data = load("reports/v9_stage1/jmc_recompute_matrix.json")
groups = defaultdict(list)
for r in data:
    parts = Path(r["file"]).parts
    if "v9-matrix" in parts:
        i = parts.index("v9-matrix")
        grp = "matrix/" + parts[i + 1]
    elif "run3" in parts:
        grp = "calib/run3"
    else:
        grp = "other"
    s = r["score"]["toPostWarmupHeapRecon"]
    sc = None if s is None else s["score"]
    groups[grp].append((parts[-2], r["regression"]["slopeMiBps"], sc,
                        r["series"][-1][0] if r["series"] else 0,
                        r["events"]["afterGc"], r["events"]["nOldObjectSample"]))

for g, rows in sorted(groups.items()):
    warn = sum(1 for _, _, sc, *_ in rows if sc is not None and sc >= 75)
    info = sum(1 for _, _, sc, *_ in rows if sc is not None and 25 <= sc < 75)
    nul = sum(1 for _, _, sc, *_ in rows if sc is None)
    print(f"{g}: n={len(rows)}  WARNING={warn}  INFO={info}  OK={len(rows)-warn-info-nul}  noScore={nul}")
    for name, slope, sc, dur, agc, oos in sorted(rows):
        scs = "None" if sc is None else f"{sc:5.1f}"
        print(f"   {name:9s} dur={dur:5d}s afterGC={agc:4d} oos={oos:6d} slope={slope:+.4f} score={scs}")
