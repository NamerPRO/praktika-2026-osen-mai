# -*- coding: utf-8 -*-
"""Build features for the 66 completed train scenarios of loadmatched150 (w01-w07).

The 25 completed frozen test45 scenarios are NOT read for features or labels.
Uses the same feature extractor/column ordering as process_loadmatched_20261222.py.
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
from build_lif_features_20261222 import LIF_MAIN, LIF_FLAGS, LIF_DIAG  # noqa: E402
from compute_work_descriptors_20261222 import _bundle_descriptor  # noqa: E402

OUT = ROOT / "data" / "loadmatched_train66_20261223"
OUT.mkdir(parents=True, exist_ok=True)


def main():
    t0 = time.perf_counter()
    manifest = json.loads(plm.MANIFEST.read_text(encoding="utf-8"))
    specs = {str(s["scenario_id"]): s for s in manifest["scenarios"]}
    split = pd.read_csv(plm.LM_SPLIT / "split_manifest_150.csv")
    train_ids = split.loc[split["split"] == "train", "scenario_id"].astype(str).tolist()
    # Do not call validate_all(): full 150/150 validation is not the gate for this partial train-only build.
    runs, dups = plm.discover_runs()
    print("discovered runs:", len(runs), "duplicates:", len(dups), flush=True)
    train_runs = {sid: runs[sid] for sid in train_ids if sid in runs}
    invalid = {}
    for sid, item in train_runs.items():
        ok, reasons, _ = plm.validate_one(item["run_dir"])
        if not ok:
            invalid[sid] = reasons
    print("completed train runs:", len(train_runs), "invalid:", len(invalid), flush=True)
    assert len(invalid) == 0, invalid
    assert len(train_runs) == 66, len(train_runs)

    common = json.loads((plm.U / "common_features.json").read_text(encoding="utf-8"))
    lif_cols = list(LIF_MAIN) + list(LIF_FLAGS) + list(LIF_DIAG)
    ref_cols = pd.read_csv(plm.U / "unified_features_reverse.csv", nrows=1).columns.tolist()
    assert ref_cols[0] == "sample_id"
    assert set(common) | set(lif_cols) <= set(ref_cols), (len(common), len(lif_cols), len(ref_cols))
    # use exact columns used by reverse/old unified features (all 943)
    unified_feature_cols = ref_cols[1:]
    print("unified feature columns:", len(unified_feature_cols), "common:", len(common), "LIF:", len(lif_cols), flush=True)

    rows, svc_rows, work_rows = [], [], []
    for i, sid in enumerate(sorted(train_runs), 1):
        item = train_runs[sid]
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
        # service metadata from split manifest + spec; no test rows
        srow = split[split["scenario_id"] == sid].iloc[0].to_dict()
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
            "split": str(srow.get("split", "")),
        })
        bundle = json.loads((item["run_dir"] / "bundle.json").read_text(encoding="utf-8"))
        wd = _bundle_descriptor(bundle)
        work_rows.append({"sample_id": sid, **wd})
        if i % 10 == 0 or i == len(train_runs):
            print(f"extracted {i}/{len(train_runs)} elapsed={time.perf_counter()-t0:.1f}s", flush=True)

    feat_df = pd.DataFrame(rows)
    svc_df = pd.DataFrame(svc_rows)
    work_df = pd.DataFrame(work_rows)
    assert len(feat_df) == 66 and feat_df["sample_id"].is_unique
    assert set(feat_df["sample_id"]) == set(svc_df["sample_id"]) == set(work_df["sample_id"])
    assert (svc_df["split"] == "train").all()
    assert len(svc_df) == 66
    assert not (set(feat_df.columns) & set(svc_df.columns) - {"sample_id"})
    # no test IDs
    test_ids = set(split.loc[split["split"] == "test", "scenario_id"].astype(str))
    assert not (set(feat_df["sample_id"]) & test_ids)
    feat_df.to_csv(OUT / "unified_features_loadmatched_train66.csv", index=False)
    svc_df.to_csv(OUT / "service_fields_train66.csv", index=False)
    work_df.to_csv(OUT / "work_descriptors_train66.csv", index=False)
    checks = {
        "n_rows": int(len(feat_df)), "n_feature_columns": int(feat_df.shape[1] - 1),
        "label_counts": svc_df["label"].value_counts().to_dict(),
        "domain_label_counts": {f"{k[0]}_{k[1]}": int(v) for k, v in svc_df.groupby(["expected_memory_domain", "label_name"]).size().items()},
        "load_band_label_counts": {f"{k[0]}_{k[1]}": int(v) for k, v in svc_df.groupby(["load_band", "label_name"]).size().items()},
        "waves": svc_df["wave"].value_counts().to_dict(),
        "frozen_test25_used": False,
        "nan_fraction": float(feat_df.drop(columns=["sample_id"]).isna().to_numpy().mean()),
        "elapsed_sec": round(time.perf_counter() - t0, 1),
    }
    (OUT / "build_checks.json").write_text(json.dumps(checks, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(checks, ensure_ascii=False, indent=2), flush=True)
    print("saved", OUT, flush=True)


if __name__ == "__main__":
    main()
