"""Compute analytic G1/G2/G3/Q/F features for the 200 synthetic scenarios.

The synthetic corpus has Full-GC heap series but no JVM telemetry bundle.
For each scenario we construct a minimal bundle containing the same
Full-GC After-GC points and run the existing Java DetectorCli unchanged to
obtain the G1/Q/F aggregation outputs.  G2/G3 (requiring ObjectSample /
ObjectCount telemetry absent in synthetic data) are marked unavailable by the
detector and represented by status_missing flags; no values are fabricated.

Output:
    data/synthetic/synthetic_analytic_features.csv/.parquet
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import ANALYTIC_FEATURE_COLUMNS, extract_analytic_features  # noqa: E402
from ingestion.paths import PROJECT_ROOT  # noqa: E402

DETECTOR_CLASSES = PROJECT_ROOT.parent / "proof" / "build" / "classes"
SYN_DIR = ROOT / "data" / "synthetic"
TMP = SYN_DIR / "_tmp_analytic"


def main() -> None:
    series = pd.read_csv(SYN_DIR / "synthetic_series.csv")
    manifest = pd.read_csv(SYN_DIR / "synthetic_manifest.csv")
    TMP.mkdir(parents=True, exist_ok=True)
    rows = []
    status_counts = {"VALID": 0, "DEGRADED": 0, "other": 0}
    for i, mrow in enumerate(manifest.itertuples()):
        sid = str(mrow.sample_id)
        s = series[series["sample_id"] == sid].sort_values("point_index")
        gc = []
        for k, r in enumerate(s.itertuples()):
            gc.append(
                {
                    "t": float(r.t_rel_s), "gcId": k, "when": "After GC",
                    "heapUsedMiB": float(r.heap_mib), "heapCommittedMiB": None,
                    "heapMaxMiB": 512.0, "name": "G1Full", "space": None,
                    "oldUsedMiB": None, "oldMaxMiB": None,
                }
            )
        duration = float(mrow.window_duration_s)
        bundle = {
            "runId": f"{sid}_synthetic", "appId": sid, "scenarioId": sid,
            "scenarioType": "leak" if int(mrow.label) == 1 else "benign",
            "scenarioClass": str(mrow.family), "expectedGrowthPattern": "synthetic",
            "seed": 1, "leakTypes": [], "expectedMemoryDomain": ["heap"],
            "recording": {"startSec": 0.0, "endSec": duration, "durationSec": duration, "jvmStartSec": -620.0},
            "gc": gc, "pauses": [], "metaspace": [],
            "classLoad": [
                {"t": 0.0, "classCount": 0, "classesLoaded": 0},
                {"t": 1.0, "classCount": 0, "classesLoaded": 0},
            ],
            "classUnload": [], "oldSamples": [], "retention": [], "objectCount": [],
            "container": [], "heap": [], "load": [], "allocRate": [],
            "sampling": {"enabled": False, "intervalMs": None, "cutoffMiB": None, "configChanged": False},
            "collectionWarnings": [], "collectionErrors": [],
        }
        bpath = TMP / f"{sid}.bundle.json"
        opath = TMP / f"{sid}.result.json"
        bpath.write_text(json.dumps(bundle, ensure_ascii=False), encoding="utf-8")
        rr = subprocess.run(
            ["java", "-cp", str(DETECTOR_CLASSES), "lab.detector.DetectorCli",
             "--bundle", str(bpath), "--out", str(opath)],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60,
        )
        if rr.returncode != 0 or not opath.exists():
            raise RuntimeError(f"DetectorCli failed for {sid}: {rr.stderr[-1000:]}")
        result = json.loads(opath.read_text(encoding="utf-8"))
        status = str(result.get("channels", {}).get("G1", {}).get("status"))
        status_counts[status if status in ("VALID", "DEGRADED") else "other"] += 1
        feat = extract_analytic_features(result)
        rows.append(
            {
                "sample_id": sid, "label": int(mrow.label), "label_name": str(mrow.label_name),
                "family": str(mrow.family), "scenario_class": str(mrow.family),
                **feat,
            }
        )
        if (i + 1) % 50 == 0:
            print(f"synthetic analytic {i + 1}/{len(manifest)}", flush=True)
    shutil.rmtree(TMP, ignore_errors=True)
    df = pd.DataFrame(rows)
    for c in ANALYTIC_FEATURE_COLUMNS:
        if c not in df.columns:
            df[c] = 0.0
    df = df.fillna(0.0)
    assert len(df) == 200 and not df[ANALYTIC_FEATURE_COLUMNS].isna().any().any()
    df.to_csv(SYN_DIR / "synthetic_analytic_features.csv", index=False)
    df.to_parquet(SYN_DIR / "synthetic_analytic_features.parquet", index=False)
    summary = {
        "n_rows": int(len(df)),
        "n_features": len(ANALYTIC_FEATURE_COLUMNS),
        "source": "existing Java DetectorCli run on minimal synthetic Full-GC bundles (G1/Q/F computed; G2/G3 unavailable due to absent ObjectSample/ObjectCount telemetry; status_missing flags reflect that)",
        "g1_status_counts": status_counts,
        "g1_status_missing": int(df["g1_status_missing"].sum()) if "g1_status_missing" in df.columns else None,
        "g2_status_missing": int(df["g2_status_missing"].sum()) if "g2_status_missing" in df.columns else None,
        "g3_status_missing": int(df["g3_status_missing"].sum()) if "g3_status_missing" in df.columns else None,
    }
    (SYN_DIR / "synthetic_analytic_features_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
