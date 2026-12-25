#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CLI: LOADPROOF V3 with abstain/predict wrapper for ONE frozen model.

Usage examples (from CANDIDATE_FINAL_MODEL_1):
  python abstention/run_abstention.py --model catboost --features features.csv --output out.json
  python abstention/run_abstention.py --model random_forest --features features.csv --jsonl --output out.jsonl

Input CSV must contain the 336 selected features (config/selected_features.json) and
optional identifier column (default sample_id). No labels are needed.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from loadproof_guard import LoadProofAbstentionPredictor  # noqa: E402

MODEL_IDS = {
    "catboost": "LOADPROOF_V3__catboost",
    "random_forest": "LOADPROOF_V3__random_forest",
}


def main() -> int:
    ap = argparse.ArgumentParser(description="LOADPROOF V3 single-model abstain/predict JSON runner")
    ap.add_argument("--model", choices=sorted(MODEL_IDS), default="catboost")
    ap.add_argument("--features", required=True, help="CSV/CSV.GZ with 336 selected features")
    ap.add_argument("--id-column", default="sample_id", help="identifier column (default: sample_id)")
    ap.add_argument("--output", default=None, help="output JSON/JSONL path; if omitted prints JSON to stdout")
    ap.add_argument("--jsonl", action="store_true", help="write one JSON object per line")
    ap.add_argument("--policy", default=None, help="optional alternate abstention policy JSON")
    args = ap.parse_args()

    df = pd.read_csv(args.features)
    if args.id_column and args.id_column in df.columns:
        ids = df[args.id_column].astype(str).tolist()
    else:
        ids = [str(i) for i in df.index]
    predictor = LoadProofAbstentionPredictor(
        package_dir=PKG,
        policy_path=args.policy if args.policy else None,
        model_id=MODEL_IDS[args.model],
    )
    results = predictor.predict_batch(df, sample_ids=ids)
    if args.output:
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        if args.jsonl:
            out.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in results) + "\n", encoding="utf-8")
        else:
            out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
        counts = {}
        for r in results:
            key = r["status"] if r["status"] == "predict" else f"abstain:{r['content']['code']}"
            counts[key] = counts.get(key, 0) + 1
        print(json.dumps({"n": len(results), "counts": counts, "output": str(out)}, ensure_ascii=False))
    else:
        if args.jsonl:
            print("\n".join(json.dumps(r, ensure_ascii=False) for r in results))
        else:
            print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
