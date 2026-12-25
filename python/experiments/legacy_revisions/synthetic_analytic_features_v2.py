"""v2 synthetic analytic features: add synthetic ObjectCount/OldObjectSample telemetry.

The v1 synthetic analytic extraction had G2/G3 missing (status_missing) because
minimal Full-GC bundles lacked ObjectSample/ObjectCount telemetry.  Here each
synthetic scenario gets a synthetic telemetry bundle derived from its own heap
trajectory and known leak/benign mechanism semantics:

* objectCount slices every 60 s: for leak the retained class grows with the
  trajectory (size/count increase), for benign retained size/count remains
  bounded;
* oldSamples every 60 s: for leak the share of samples of the retained class
  increases with normalized growth, for benign the class shares stay constant.

G1 stays from the exact Full-GC After-GC points.  All features are computed by
the existing Java DetectorCli and updated result.json (no detector code changes).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from ingestion.paths import PROJECT_ROOT  # noqa: E402

DETECTOR_CLASSES = PROJECT_ROOT.parent / "proof" / "build" / "classes"
SYN_DIR = ROOT / "data" / "synthetic"
OUT_DIR = SYN_DIR / "v2"
TMP = SYN_DIR / "_tmp_v2_bundles"


def build_bundle(sid: str, row, s: pd.DataFrame) -> dict:
    label = int(row.label)
    t = s["t_rel_s"].to_numpy(float)
    y = s["heap_mib"].to_numpy(float)
    yt = s["heap_true_mib"].to_numpy(float)
    duration = float(row.window_duration_s)
    grid = np.arange(0.0, duration, 60.0)
    yg = np.interp(grid, t, y)
    ytg = np.interp(grid, t, yt)
    y0 = float(y[0])
    base = float(np.median(y[: min(3, len(y))]))
    ytrue0 = float(yt[0])
    span_true = max(1e-6, float(np.max(yt) - ytrue0))
    rng = np.random.default_rng(int(row.seed) if "seed" in row and not pd.isna(row.seed) else 1)

    object_count = []
    old_samples = []
    for wi, (wt, val, tval) in enumerate(zip(grid, yg, ytg)):
        progress = float(np.clip((tval - ytrue0) / span_true, 0.0, 1.0)) if label == 1 else 0.0
        if label == 1:
            retained = max(0.5, float(max(0.0, val - base)))
            retained_count = int(max(10, retained * 8))
            entries = [
                {"objectClass": "synthetic.Retained", "count": retained_count, "totalSizeMiB": float(retained)},
                {"objectClass": "synthetic.Working", "count": 500, "totalSizeMiB": float(max(0.5, base))},
            ]
            n_total = 200
            n_ret = int(round(n_total * (0.12 + 0.78 * progress)))
            n_work = n_total - n_ret
            size_ret = float(512.0 * (1.0 + 8.0 * progress))
            size_work = 256.0
        else:
            retained = float(max(0.5, val))
            entries = [
                {"objectClass": "synthetic.Working", "count": 500, "totalSizeMiB": retained},
                {"objectClass": "synthetic.Retained", "count": 200, "totalSizeMiB": float(max(0.5, base))},
            ]
            n_total = 200
            n_ret = 100
            n_work = 100
            size_ret = 512.0
            size_work = 512.0
        object_count.append({"t": float(wt), "entries": entries})
        for j in range(n_total):
            tt = float(min(duration - 0.01, wt + rng.uniform(0.0, 60.0)))
            age = float(rng.uniform(10.0, 300.0) if j < n_ret else rng.uniform(0.0, 20.0))
            cls = "synthetic.Retained" if j < n_ret else "synthetic.Working"
            size_b = size_ret if j < n_ret else size_work
            old_samples.append(
                {
                    "t": tt, "objectClass": cls, "allocationTime": tt - age,
                    "objectAgeSec": age, "lastKnownHeapUsageBytes": float(size_b),
                }
            )
    gc = [
        {
            "t": float(r.t_rel_s), "gcId": k, "when": "After GC",
            "heapUsedMiB": float(r.heap_mib), "heapCommittedMiB": None,
            "heapMaxMiB": 512.0, "name": "G1Full", "space": None,
            "oldUsedMiB": None, "oldMaxMiB": None,
        }
        for k, r in enumerate(s.itertuples())
    ]
    return {
        "runId": f"{sid}_synthetic_v2", "appId": sid, "scenarioId": sid,
        "scenarioType": "leak" if label == 1 else "benign",
        "scenarioClass": str(row.family), "expectedGrowthPattern": "synthetic",
        "seed": 1, "leakTypes": [], "expectedMemoryDomain": ["heap"],
        "recording": {"startSec": 0.0, "endSec": duration, "durationSec": duration, "jvmStartSec": -620.0},
        "gc": gc, "pauses": [], "metaspace": [],
        "classLoad": [
            {"t": 0.0, "classCount": 0, "classesLoaded": 0},
            {"t": 1.0, "classCount": 0, "classesLoaded": 0},
        ],
        "classUnload": [], "oldSamples": old_samples, "retention": [],
        "objectCount": object_count, "container": [], "heap": [], "load": [], "allocRate": [],
        "sampling": {"enabled": True, "intervalMs": 1000, "cutoffMiB": None, "configChanged": False},
        "collectionWarnings": [], "collectionErrors": [],
    }


def main() -> None:
    series = pd.read_csv(SYN_DIR / "synthetic_series.csv")
    manifest = pd.read_csv(SYN_DIR / "synthetic_manifest.csv")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    TMP.mkdir(parents=True, exist_ok=True)
    rows = []
    statuses = {k: {} for k in ["G1", "G2", "G3"]}
    for i, mrow in enumerate(manifest.itertuples()):
        sid = str(mrow.sample_id)
        s = series[series["sample_id"] == sid].sort_values("point_index")
        bundle = build_bundle(sid, mrow, s)
        bp = TMP / f"{sid}.bundle.json"
        op = TMP / f"{sid}.result.json"
        bp.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
        rr = subprocess.run(
            ["java", "-cp", str(DETECTOR_CLASSES), "lab.detector.DetectorCli", "--bundle", str(bp), "--out", str(op)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        if rr.returncode != 0 or not op.exists():
            raise RuntimeError(f"DetectorCli v2 failed for {sid}: {rr.stderr[-1000:]}")
        result = json.loads(op.read_text(encoding="utf-8"))
        ch = result.get("channels", {})
        for k in statuses:
            st = str(ch.get(k, {}).get("status"))
            statuses[k][st] = statuses[k].get(st, 0) + 1
        feat = extract_analytic_features(result)
        rows.append({
            "sample_id": sid, "label": int(mrow.label), "label_name": str(mrow.label_name),
            "family": str(mrow.family), "scenario_class": str(mrow.family), **feat,
        })
        if (i + 1) % 50 == 0:
            print(f"synthetic v2 {i + 1}/{len(manifest)} statuses={statuses}", flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
    df = pd.DataFrame(rows)
    for c in ANALYTIC_FEATURE_COLUMNS:
        if c not in df.columns:
            df[c] = 0.0
    df = df.fillna(0.0)
    assert len(df) == 200 and not df[ANALYTIC_FEATURE_COLUMNS].isna().any().any()
    df.to_csv(OUT_DIR / "synthetic_analytic_features_v2.csv", index=False)
    df.to_parquet(OUT_DIR / "synthetic_analytic_features_v2.parquet", index=False)
    summary = {
        "n_rows": int(len(df)), "n_features": len(ANALYTIC_FEATURE_COLUMNS),
        "source": "synthetic Full-GC + synthetic ObjectCount/OldObjectSample bundles run through existing DetectorCli v2",
        "statuses": statuses,
        "g1_status_valid": int(df["g1_status_valid"].sum()),
        "g2_status_valid": int(df["g2_status_valid"].sum()),
        "g3_status_valid": int(df["g3_status_valid"].sum()),
        "g2_status_missing": int(df["g2_status_missing"].sum()),
        "g3_status_missing": int(df["g3_status_missing"].sum()),
        "leak_mean_S_g1": float(df.loc[df.label == 1, "g1_S_g1"].mean()),
        "benign_mean_S_g1": float(df.loc[df.label == 0, "g1_S_g1"].mean()),
        "leak_mean_S_g2": float(df.loc[df.label == 1, "g2_S_g2"].mean()),
        "benign_mean_S_g2": float(df.loc[df.label == 0, "g2_S_g2"].mean()),
        "leak_mean_x31": float(df.loc[df.label == 1, "g3_x31"].mean()),
        "benign_mean_x31": float(df.loc[df.label == 0, "g3_x31"].mean()),
    }
    (OUT_DIR / "synthetic_analytic_features_v2_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
