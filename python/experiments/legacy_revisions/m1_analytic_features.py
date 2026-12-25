"""Extract analytic G1/G2/G3/Q/F features from existing real detector results.

Reads only ``result.json`` files of the 160 real runs in the allowed v10
batches (no Java code or experimental scenario is modified) and writes the
aligned feature table used by the E1-E6 CatBoost experiments.

Run:
    ml-research/.venv/Scripts/python.exe -X utf8 ml-research/experiments/m1_analytic_features.py
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from features.analytic import (  # noqa: E402
    ANALYTIC_FEATURE_COLUMNS,
    BLOCK_PREFIXES,
    extract_analytic_features,
)
from ingestion import PROCESSED_DIR, TABLES_DIR, ensure_dir  # noqa: E402
from ingestion.paths import PROJECT_ROOT  # noqa: E402

DETECTOR_ROOT = PROJECT_ROOT.parent / "proof" / "runs" / "v10_batches"
OUT_DIR = ensure_dir(PROCESSED_DIR / "analytic")
TABLES = ensure_dir(TABLES_DIR / "m1_analytic")


def run_dir_for_row(row) -> Path:
    batch = str(row["source_batch"])
    folder = str(row["folder"]) if batch == "newtests_full" and isinstance(row.get("folder"), str) else str(row["sample_id"])
    return DETECTOR_ROOT / batch / folder


def main() -> None:
    manifest = pd.read_csv(PROCESSED_DIR / "windows_manifest.csv")
    rows = []
    missing = []
    for _, r in manifest.iterrows():
        run_dir = run_dir_for_row(r)
        res_path = run_dir / "result.json"
        if not res_path.exists():
            missing.append(str(res_path))
            continue
        result = json.loads(res_path.read_text(encoding="utf-8"))
        feats = extract_analytic_features(result)
        rows.append(
            {
                "sample_id": r["sample_id"],
                "label": int(r["label"]),
                "label_name": r["label_name"],
                "scenario_class": r["scenario_class"],
                "family": r["family"],
                "source_group": r["source_group"],
                "source_batch": r["source_batch"],
                "run_dir": str(run_dir),
                **feats,
            }
        )
    if missing:
        raise FileNotFoundError(f"{len(missing)} result.json files missing, e.g. {missing[:3]}")
    df = pd.DataFrame(rows)
    assert len(df) == 160
    feat_cols = [c for c in df.columns if c in ANALYTIC_FEATURE_COLUMNS]
    assert len(feat_cols) == len(ANALYTIC_FEATURE_COLUMNS)
    assert not df[feat_cols].isna().any().any()
    df.to_csv(OUT_DIR / "analytic_features_real.csv", index=False)
    df.to_parquet(OUT_DIR / "analytic_features_real.parquet", index=False)

    block_summary = {}
    for block, prefixes in BLOCK_PREFIXES.items():
        cols = [c for c in feat_cols if c.startswith(prefixes)]
        constant = [c for c in cols if df[c].nunique(dropna=False) <= 1]
        block_summary[block] = {
            "n_features": len(cols),
            "n_constant_on_real": len(constant),
            "constant_features": constant,
            "feature_columns": cols,
        }
    dictionary = {
        "source": "result.json of existing Java Stage-1 detector (G1/G2/G3 channels, G1.Q, aggregation F0..F3)",
        "code_unchanged": True,
        "real_runs_root": str(DETECTOR_ROOT),
        "n_rows": int(len(df)),
        "n_features_total": len(feat_cols),
        "blocks": block_summary,
        "feature_order": ANALYTIC_FEATURE_COLUMNS,
    }
    (OUT_DIR / "analytic_features_dictionary.json").write_text(
        json.dumps(dictionary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    summary = {
        "n_rows": int(len(df)),
        "n_features_total": len(feat_cols),
        "block_feature_counts": {b: block_summary[b]["n_features"] for b in block_summary},
        "constant_on_real": {b: block_summary[b]["n_constant_on_real"] for b in block_summary},
        "all_finite": bool(np.isfinite(df[feat_cols].to_numpy(float)).all()),
        "status_counts": {
            p: {c: int(df[c].sum()) for c in [f"{p}_status_valid", f"{p}_status_degraded", f"{p}_status_ok"] if c in df.columns}
            for p in ("g1", "g2", "g3")
        },
    }
    (TABLES / "analytic_feature_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
