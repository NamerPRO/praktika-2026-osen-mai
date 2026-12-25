# -*- coding: utf-8 -*-
"""Extract utilization time series for Precog from bundle.json (old228/ABSTH90/reverse90).

Views:
  heap_pct      = heapUsedMiB / heapMaxMiB * 100
  container_pct = container.memCurMiB / container.memLimitMiB * 100
  oldgen_pct    = oldGenUsedMiB / (oldGenMaxMiB or Xmx) * 100
Outputs long CSV.gz per corpus under ml-research/data/precog_20261222/.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
BATCH_ROOT = PROOF / "runs" / "v10_batches"
OUT = ROOT / "data" / "precog_20261222"
OUT.mkdir(parents=True, exist_ok=True)


def _f(v):
    try:
        x = float(v)
        return x if math.isfinite(x) else None
    except (TypeError, ValueError):
        return None


def discover(prefix, exclude=("pilot", "smoke", "backup", "failed", "rerun")):
    by_id = {}
    for d in sorted(BATCH_ROOT.iterdir()):
        if not d.is_dir() or not d.name.startswith(prefix):
            continue
        if any(k in d.name for k in exclude):
            continue
        for p in sorted(d.iterdir()):
            if not p.is_dir() or not (p / "bundle.json").exists():
                continue
            sid = None
            info_p = p / "info.json"
            if info_p.exists():
                try:
                    info = json.loads(info_p.read_text(encoding="utf-8"))
                    sid = (info.get("scenario") or {}).get("scenario_id")
                except Exception:
                    pass
            if not sid:
                try:
                    b = json.loads((p / "bundle.json").read_text(encoding="utf-8"))
                    sid = b.get("scenarioId") or p.name
                except Exception:
                    sid = p.name
            by_id.setdefault(str(sid), p)
    return by_id


def extract_scenario(bundle):
    rec = bundle.get("recording") or {}
    start = _f(rec.get("startSec"))
    dur = _f(rec.get("durationSec")) or 1800.0
    common = {}
    rows = []

    # heap / oldgen
    hs = []
    for h in bundle.get("heap") or []:
        if not isinstance(h, dict):
            continue
        t, used = _f(h.get("t")), _f(h.get("heapUsedMiB"))
        if t is None or used is None:
            continue
        hmax = _f(h.get("heapMaxMiB"))
        if hmax is not None and hmax > 0:
            common.setdefault("xmx", []).append(hmax)
        old = _f(h.get("oldGenUsedMiB"))
        omax = _f(h.get("oldGenMaxMiB"))
        if omax is not None and omax > 0:
            common.setdefault("oldmax", []).append(omax)
        hs.append((t, used, old, omax))
    if not hs:
        return pd.DataFrame(columns=["t", "heap_pct", "container_pct", "oldgen_pct"])
    xmx = float(np.median(common.get("xmx", [512.0])))
    oldmax_default = float(np.median(common.get("oldmax", [xmx]))) if common.get("oldmax") else xmx
    for t, used, old, omax in hs:
        tr = t - start if start is not None else t
        hp = used / xmx * 100.0 if xmx > 0 else np.nan
        op = (old / (omax if omax and omax > 0 else oldmax_default) * 100.0) if old is not None else np.nan
        rows.append({"t": tr, "heap_pct": hp, "oldgen_pct": op})
    df_h = pd.DataFrame(rows)

    # container
    cs = []
    for c in bundle.get("container") or []:
        if not isinstance(c, dict):
            continue
        t, cur, lim = _f(c.get("t")), _f(c.get("memCurMiB")), _f(c.get("memLimitMiB"))
        if t is None or cur is None or lim is None or lim <= 0:
            continue
        cs.append((t - start if start is not None else t, cur / lim * 100.0, lim))
    if cs:
        df_c = pd.DataFrame(cs, columns=["t", "container_pct", "cont_limit"])
        df_c = df_c[["t", "container_pct"]]
    else:
        df_c = pd.DataFrame(columns=["t", "container_pct"])

    # merge on exact timestamp via nearest 1s? keep separate; interpolate container onto heap timestamps
    df = df_h.sort_values("t").drop_duplicates("t").reset_index(drop=True)
    if len(df_c):
        df_c = df_c.sort_values("t").drop_duplicates("t")
        df["container_pct"] = np.interp(df["t"].to_numpy(float), df_c["t"].to_numpy(float), df_c["container_pct"].to_numpy(float),
                                        left=np.nan, right=np.nan)
    else:
        df["container_pct"] = np.nan
    df = df[(df["t"] >= -2) & (df["t"] <= dur + 2)].copy()
    return df[["t", "heap_pct", "container_pct", "oldgen_pct"]]


def build(name, prefix, service_csv, expected_n, exclude=("pilot", "smoke", "backup", "failed", "rerun")):
    svc = pd.read_csv(service_csv)
    ids = svc["sample_id"].astype(str).tolist()
    runs = discover(prefix, exclude=exclude)
    parts = []
    missing = []
    for sid in ids:
        if sid not in runs:
            missing.append(sid)
            continue
        b = json.loads((runs[sid] / "bundle.json").read_text(encoding="utf-8"))
        df = extract_scenario(b)
        df.insert(0, "sample_id", sid)
        parts.append(df)
    assert not missing, (name, len(missing), missing[:5])
    out = pd.concat(parts, ignore_index=True)
    out.to_csv(OUT / f"series_{name}.csv.gz", index=False, compression="gzip")
    summary = {
        "name": name, "n_scenarios": len(parts), "n_rows": int(len(out)),
        "columns": {c: {"non_nan_frac": float(out[c].notna().mean()),
                        "min": float(out[c].min()), "median": float(out[c].median()),
                        "max": float(out[c].max())} for c in ["heap_pct", "container_pct", "oldgen_pct"]},
        "t_min": float(out["t"].min()), "t_max": float(out["t"].max()),
        "rows_per_scenario_median": float(out.groupby("sample_id").size().median()),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2), flush=True)
    return summary


def main():
    summaries = {}
    summaries["old228"] = build("old228", "col_20261220_full_w",
                                ROOT / "data/new_collection_20261220/dataset_228_service_fields.csv", 228)
    summaries["absth90"] = build("absth90", "col_absth_20261221_w",
                                 ROOT / "data/absth_controlling_stake_20261221/dataset_service_fields.csv", 90)
    summaries["reverse90"] = build("reverse90", "col_absth_rev_20261222_w",
                                   ROOT / "data/absth_reverse_f6_stress_20261222/dataset_90_service_fields.csv", 90)
    (OUT / "series_summary.json").write_text(json.dumps(summaries, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
