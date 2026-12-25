# -*- coding: utf-8 -*-
"""Build features for all 91 valid loadmatched w01-w07 bundles (user-approved exception).

Includes both manifest train66 and manifest test25; no manifest split is excluded.
Uses the same feature extractor and column ordering as the earlier LM66 build.
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "experiments"))
sys.path.insert(0, str(ROOT / "src"))

import process_loadmatched_20261222 as plm  # noqa: E402
from compute_work_descriptors_20261222 import _bundle_descriptor  # noqa: E402

OUT = ROOT / "data" / "loadmatched_all91_20261223"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    t0 = time.perf_counter()
    manifest = json.loads(plm.MANIFEST.read_text(encoding="utf-8"))
    specs = {str(s["scenario_id"]): s for s in manifest["scenarios"]}
    split = pd.read_csv(plm.LM_SPLIT / "split_manifest_150.csv").set_index("scenario_id")
    runs_all, dups = plm.discover_runs()
    print("discovered loadmatched runs:", len(runs_all), "duplicates:", len(dups), flush=True)
    # User asked for exactly the 91 scenarios from w01-w07. w08 appeared during the run
    # (13 more valid) but is NOT included to keep the requested 91-scenario scope.
    allowed_waves = {f"col_absth_loadmatched_20261222_w{i:02d}" for i in range(1, 8)}
    runs = {sid: item for sid, item in runs_all.items() if item["wave"] in allowed_waves}
    extra_w08 = sorted(sid for sid, item in runs_all.items() if item["wave"] not in allowed_waves)
    assert len(runs) == 91 and not dups, (len(runs), len(dups))
    print("using exactly w01-w07 runs:", len(runs), "excluded newer w08 runs:", len(extra_w08), flush=True)
    invalid = {}
    for sid, item in runs.items():
        ok, reasons, _ = plm.validate_one(item["run_dir"])
        if not ok:
            invalid[sid] = reasons
    assert not invalid, invalid
    common = json.loads((plm.U / "common_features.json").read_text(encoding="utf-8"))
    ref_cols = pd.read_csv(plm.U / "unified_features_reverse.csv", nrows=1).columns.tolist()
    unified_feature_cols = ref_cols[1:]
    print("unified feature columns:", len(unified_feature_cols), flush=True)

    rows, svc_rows, work_rows = [], [], []
    for i, sid in enumerate(sorted(runs), 1):
        item = runs[sid]
        spec = specs[sid]
        feats = plm.compute_features_for_spec(spec, item["run_dir"])
        row = {"sample_id": sid}
        for c in unified_feature_cols:
            v = feats.get(c, float("nan"))
            try:
                x = float(v)
                row[c] = x if math.isfinite(x) else float("nan")
            except (TypeError, ValueError):
                row[c] = float("nan")
        rows.append(row)
        srow = split.loc[sid].to_dict()
        svc_rows.append({
            "sample_id": sid, "scenario_id": sid,
            "folder": item["run_dir"].name, "wave": item["wave"],
            "scenario_type": str(srow.get("scenario_type", "")),
            "scenario_class": str(srow.get("scenario_class", "")),
            "expected_memory_domain": str(srow.get("domain", "")),
            "expected_growth_pattern": str(srow.get("profile", "")),
            "label": 1 if str(srow.get("label")) == "leak" else 0,
            "label_name": str(srow.get("label")),
            "load_band": str(srow.get("load_band", "")),
            "target_alloc_mibps": float(srow.get("target_alloc_mibps", np.nan)),
            "combination": str(srow.get("variant", "")),
            "manifest_split": str(srow.get("split", "")),
        })
        bundle = json.loads((item["run_dir"] / "bundle.json").read_text(encoding="utf-8"))
        work_rows.append({"sample_id": sid, **_bundle_descriptor(bundle)})
        if i % 10 == 0 or i == len(runs):
            print(f"extracted {i}/{len(runs)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    feat_df = pd.DataFrame(rows)
    svc_df = pd.DataFrame(svc_rows)
    work_df = pd.DataFrame(work_rows)
    assert len(feat_df) == 91 and feat_df["sample_id"].is_unique
    assert set(feat_df["sample_id"]) == set(svc_df["sample_id"]) == set(work_df["sample_id"])
    assert not (set(feat_df.columns) & set(svc_df.columns) - {"sample_id"})
    feat_df.to_csv(OUT / "unified_features_loadmatched_all91.csv", index=False)
    svc_df.to_csv(OUT / "service_fields_all91.csv", index=False)
    work_df.to_csv(OUT / "work_descriptors_all91.csv", index=False)
    checks = {
        "n_rows": int(len(feat_df)), "n_feature_columns": int(feat_df.shape[1] - 1),
        "label_counts": svc_df["label"].value_counts().to_dict(),
        "domain_label_counts": {f"{k[0]}_{k[1]}": int(v) for k, v in svc_df.groupby(["expected_memory_domain", "label_name"]).size().items()},
        "load_band_label_counts": {f"{k[0]}_{k[1]}": int(v) for k, v in svc_df.groupby(["load_band", "label_name"]).size().items()},
        "manifest_split_counts": svc_df["manifest_split"].value_counts().to_dict(),
        "waves": svc_df["wave"].value_counts().to_dict(),
        "nan_fraction": float(feat_df.drop(columns=["sample_id"]).isna().to_numpy().mean()),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (OUT / "build_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2), flush=True)
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
