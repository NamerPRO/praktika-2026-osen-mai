# -*- coding: utf-8 -*-
"""Inference CLI for the HEAPHERO-12 final model package.

Author: Avdiyants Petr Stanislavovich, group M8O-206SV-25.

Identical component files are stored once in the repository. If a component is
not present in a model folder, it is resolved from a sibling model folder.

Examples:
  python predict.py --model logreg --input features.csv --output predictions.csv
  python predict.py --model logreg_xgboost --input features.csv --output predictions.jsonl --jsonl
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from xgboost import XGBClassifier

PKG = Path(__file__).resolve().parent
CONFIG = PKG / "config" / "feature_columns.json"
MODELS = PKG / "models"

ALIASES = {
    "logreg": "HEAPHERO_LOGREG__HH12",
    "HEAPHERO_LOGREG__HH12": "HEAPHERO_LOGREG__HH12",
    "logreg_xgboost": "HEAPHERO_LOGREG_XGBOOST_50_50__HH12",
    "HEAPHERO_LOGREG_XGBOOST_50_50__HH12": "HEAPHERO_LOGREG_XGBOOST_50_50__HH12",
    "logreg_random_forest": "HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12",
    "HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12": "HEAPHERO_LOGREG_RANDOM_FOREST_50_50__HH12",
    "logreg_catboost": "HEAPHERO_LOGREG_CATBOOST_50_50__HH12",
    "HEAPHERO_LOGREG_CATBOOST_50_50__HH12": "HEAPHERO_LOGREG_CATBOOST_50_50__HH12",
}


def resolve_component(folder: Path, comp_file: str) -> Path:
    """Return the component path, falling back to a sibling folder if the file is shared."""
    local = folder / comp_file
    if local.exists():
        return local
    names = [comp_file]
    if comp_file == "model.joblib":
        names.append("logreg.joblib")
    for name in names:
        for candidate in sorted(MODELS.glob(f"*/{name}")):
            if candidate.is_file():
                return candidate
    raise FileNotFoundError(f"model component not found: {comp_file}")


def load_predictor(model_name: str):
    model_id = ALIASES.get(model_name, model_name)
    folder = MODELS / model_id
    if not folder.exists():
        raise FileNotFoundError(f"model folder not found: {folder}")
    meta = json.loads((folder / "model_metadata.json").read_text(encoding="utf-8"))
    features = json.loads(CONFIG.read_text(encoding="utf-8"))["columns"]
    components = meta["components"]
    weights = meta["weights"]
    loaded = {}
    for comp_file, weight_key in zip(components, weights.keys()):
        path = resolve_component(folder, comp_file)
        if comp_file.endswith(".joblib"):
            model = joblib.load(path)
            if weight_key == "logreg":
                loaded["logreg"] = (model, float(weights["logreg"]))
            elif weight_key == "random_forest":
                loaded["random_forest"] = (model, float(weights["random_forest"]))
        elif comp_file.endswith(".cbm"):
            model = CatBoostClassifier()
            model.load_model(str(path))
            loaded["catboost"] = (model, float(weights["catboost"]))
        elif comp_file.endswith(".json"):
            model = XGBClassifier()
            model.load_model(str(path))
            loaded["xgboost"] = (model, float(weights["xgboost"]))
        else:
            raise ValueError(f"unsupported component: {comp_file}")
    return meta, features, loaded


def predict_frame(df: pd.DataFrame, model_name: str):
    meta, features, loaded = load_predictor(model_name)
    missing = [c for c in features if c not in df.columns]
    if missing:
        raise ValueError(f"missing features: {missing}")
    X = df[features].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    prob = np.zeros(len(X), dtype=float)
    for model, weight in loaded.values():
        prob += weight * np.asarray(model.predict_proba(X)[:, 1], dtype=float)
    pred = (prob >= float(meta["threshold"])).astype(int)
    return prob, pred, meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--input", required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--id-column", default="sample_id")
    ap.add_argument("--jsonl", action="store_true")
    args = ap.parse_args()
    df = pd.read_csv(args.input)
    prob, pred, meta = predict_frame(df, args.model)
    ids = df[args.id_column].astype(str).tolist() if args.id_column in df.columns else [str(i + 1) for i in range(len(df))]
    rows = []
    for sid, p, y in zip(ids, prob, pred):
        rows.append({
            "sample_id": sid,
            "model_id": meta["model_id"],
            "probability": float(p),
            "threshold": float(meta["threshold"]),
            "prediction": int(y),
            "verdict": "leak" if int(y) == 1 else "benign",
        })
    out = Path(args.output)
    out.parent.mkdir(parents=True, exist_ok=True)
    if args.jsonl:
        with out.open("w", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    else:
        pd.DataFrame(rows).to_csv(out, index=False)
    print(f"wrote {len(rows)} predictions -> {out}")


if __name__ == "__main__":
    main()
