# -*- coding: utf-8 -*-
"""Train LOADPROOF V4: two models (CatBoost + RandomForest) on the FULL
load-matched 150 corpus + extended 150 corpus (300 rows total), WITHOUT synthetic.

Train rows (300 total = 150 leak / 150 non-leak):
  - 150 real load-matched scenarios from a_bullet_load_matched_train_20261222
    (w01-w12: 75 leak / 75 benign; w01-w07 = 91 and w08-w12 = 59 are all in train now);
  - 150 extended load-matched scenarios from a_bullet_load_matched_extended_20261223
    (75 leak / 75 non-leak: 45 benign, 15 resource_exhaustion, 9 transient, 6 bounded).

Feature contract: the same 336 load-proof features as LOADPROOF V3.
Model configs and fixed threshold 0.5 are identical; only the training corpus changes
(full 150 + 150, no synthetic). External test rows are not used for training.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.pipeline import FeatureUnion, Pipeline

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PACKAGE1 = WORKSPACE / "CANDIDATE_FINAL_MODEL_1"
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "experiments"))
from models import make_catboost, make_random_forest  # noqa: E402

SEED = 42
THRESHOLD = 0.5
DATA = ROOT / "data"
U = DATA / "unified_features_20261222"
ALL91 = DATA / "loadmatched_all91_20261223"
HELD59 = DATA / "loadproof_v3_heldout59_20261223"
EXT = DATA / "loadproof_v3_extended_all150_20261223"
OUT = DATA / "loadproof_v4_20261224"
MODELS = ROOT / "models" / "loadproof_v4_20261224"
for d in (OUT, MODELS):
    d.mkdir(parents=True, exist_ok=True)


def make_rf():
    prep = FeatureUnion([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("missing", MissingIndicator(features="all")),
    ])
    return Pipeline([
        ("prep", prep),
        ("rf", make_random_forest(seed=SEED)),
    ])


def main():
    t0 = time.perf_counter()
    sel_doc = json.loads((PACKAGE1 / "config" / "selected_features.json").read_text(encoding="utf-8"))
    selected = list(sel_doc["selected_columns"])
    assert len(selected) == 336

    f91 = pd.read_csv(ALL91 / "unified_features_loadmatched_all91.csv").set_index("sample_id")
    svc91 = pd.read_csv(ALL91 / "service_fields_all91.csv").set_index("sample_id").loc[f91.index]
    fh = pd.read_csv(HELD59 / "unified_features_heldout59.csv").set_index("sample_id")
    svch = pd.read_csv(HELD59 / "service_fields_heldout59.csv").set_index("sample_id").loc[fh.index]
    ext = pd.read_csv(EXT / "features_extended_all150.csv.gz").set_index("sample_id")
    svcext = pd.read_csv(EXT / "service_fields_extended_all150.csv").set_index("sample_id").loc[ext.index]
    assert len(f91) == 91 and len(fh) == 59 and len(ext) == 150
    assert set(f91.index).isdisjoint(fh.index) and set(f91.index).isdisjoint(ext.index) and set(fh.index).isdisjoint(ext.index)
    assert set(selected) <= set(f91.columns) and set(selected) <= set(fh.columns) and set(selected) <= set(ext.columns)
    assert int(svc91["label"].sum()) == 47 and int(svch["label"].sum()) == 28 and int(svcext["label"].sum()) == 75

    flm = pd.concat([f91, fh], axis=0)
    svc_lm = pd.concat([
        pd.DataFrame({
            "label": svc91["label"].astype(int),
            "label_name": svc91.get("label_name", pd.Series("", index=svc91.index)),
            "scenario_type": svc91.get("scenario_type", pd.Series("", index=svc91.index)),
            "group": svc91.get("scenario_class", pd.Series("", index=svc91.index)),
            "domain": svc91.get("expected_memory_domain", pd.Series("", index=svc91.index)),
            "load_band": svc91.get("load_band", pd.Series("", index=svc91.index)),
            "wave": svc91.get("wave", pd.Series("", index=svc91.index)),
            "corpus_part": "w01_w07",
        }),
        pd.DataFrame({
            "label": svch["label"].astype(int),
            "label_name": svch.get("label_name", pd.Series("", index=svch.index)),
            "scenario_type": svch.get("scenario_type", pd.Series("", index=svch.index)),
            "group": svch.get("scenario_class", pd.Series("", index=svch.index)),
            "domain": svch.get("domain", pd.Series("", index=svch.index)),
            "load_band": svch.get("load_band", pd.Series("", index=svch.index)),
            "wave": svch.get("wave", pd.Series("", index=svch.index)),
            "corpus_part": "w08_w12",
        }),
    ]).loc[flm.index]
    assert len(flm) == 150 and int(svc_lm["label"].sum()) == 75

    Xlm = flm[selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    Xext = ext[selected].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    X_train = pd.concat([Xlm, Xext], axis=0)
    y_train = np.r_[svc_lm["label"].to_numpy(int), svcext["label"].astype(int).to_numpy()]
    row_ids = [f"LM150__{s}" for s in flm.index.astype(str)] + [f"EXT150__{s}" for s in ext.index.astype(str)]
    source_ids = list(flm.index.astype(str)) + list(ext.index.astype(str))
    row_type = ["loadmatched150"] * len(flm) + ["extended150"] * len(ext)
    assert len(X_train) == 300 and int(y_train.sum()) == 150
    assert len(set(row_ids)) == 300 and len(set(source_ids)) == 300

    train_out = pd.DataFrame(X_train.to_numpy(dtype=float), columns=selected)
    train_out.insert(0, "row_type", row_type)
    train_out.insert(0, "label", y_train)
    train_out.insert(0, "source_sample_id", source_ids)
    train_out.insert(0, "row_id", row_ids)
    train_out.to_csv(OUT / "train_loadproof_v4.csv.gz", index=False, compression="gzip")
    meta_rows = []
    for sid, src in zip(source_ids, row_type):
        if src == "loadmatched150":
            r = svc_lm.loc[sid]
            meta_rows.append({
                "row_id": f"LM150__{sid}", "source_sample_id": sid, "row_type": src,
                "label": int(r["label"]), "label_name": r.get("label_name", ""),
                "scenario_type": r.get("scenario_type", ""), "group": r.get("group", ""),
                "domain": r.get("domain", ""), "load_band": r.get("load_band", ""),
                "wave": r.get("wave", ""), "corpus_part": r.get("corpus_part", ""),
            })
        else:
            r = svcext.loc[sid]
            meta_rows.append({
                "row_id": f"EXT150__{sid}", "source_sample_id": sid, "row_type": src,
                "label": int(r["label"]), "label_name": r.get("label_name", ""),
                "scenario_type": r.get("scenario_type", ""), "group": r.get("group", ""),
                "domain": r.get("domain", ""), "load_band": r.get("load_band", ""),
                "wave": r.get("wave", ""), "corpus_part": "extended",
            })
    meta_df = pd.DataFrame(meta_rows)
    meta_df.to_csv(OUT / "training_metadata.csv", index=False)
    (OUT / "selected_features.json").write_text(json.dumps(sel_doc, ensure_ascii=False, indent=2), encoding="utf-8")

    # Verify disjointness from all external tests still used for audit.
    train_source_set = set(source_ids)
    old_all = pd.read_csv(U / "unified_features_old.csv", usecols=["sample_id"])["sample_id"].astype(str)
    rev = pd.read_csv(U / "unified_features_reverse.csv", usecols=["sample_id"])["sample_id"].astype(str)
    ab = pd.read_csv(U / "unified_features_absth.csv", usecols=["sample_id"])["sample_id"].astype(str)
    cs_new = pd.read_csv(DATA / "loadproof_v3_controlling_stake_20261223" / "new_schema2_20261221" / "features_controlling_stake.csv.gz", usecols=["sample_id"])["sample_id"].astype(str)
    cs_leg = pd.read_csv(DATA / "loadproof_v3_controlling_stake_20261223" / "legacy_20261216" / "features_controlling_stake.csv.gz", usecols=["sample_id"])["sample_id"].astype(str)
    test_sets = {
        "old228_all": set(old_all),
        "reverse90": set(rev),
        "ABSTH90": set(ab),
        "controlling_stake_new_schema2": set(cs_new),
        "controlling_stake_legacy_16_12": set(cs_leg),
    }
    for name, ids in test_sets.items():
        overlap = train_source_set & ids
        assert not overlap, (name, sorted(overlap)[:5])
        print(f"disjoint train vs {name}: {len(ids)} rows", flush=True)

    train_manifest = {
        "release": "LOADPROOF_V4_20261224",
        "n_train": 300,
        "sources": {
            "loadmatched150": {
                "n": 150, "n_leak": 75, "n_benign": 75,
                "corpus": "a_bullet_load_matched_train_20261222",
                "waves": "col_absth_loadmatched_20261222_w01..w12",
                "n_w01_w07": 91, "n_w08_w12": 59,
                "scenario_ids": list(flm.index.astype(str)),
            },
            "extended150": {
                "n": 150, "n_leak": 75, "n_benign": 75,
                "corpus": "a_bullet_load_matched_extended_20261223",
                "scenario_ids": list(ext.index.astype(str)),
                "scenario_type_counts": svcext["scenario_type"].value_counts().to_dict(),
                "group_counts": svcext["group"].value_counts().to_dict(),
            },
        },
        "n_synthetic": 0,
        "n_features": 336,
        "feature_contract_source": "CANDIDATE_FINAL_MODEL_1/config/selected_features.json",
        "external_tests_disjoint_from_train": {k: len(v) for k, v in test_sets.items()},
        "note": "Full original load-matched 150 (w01-w12) + extended 150; w08-w12 no longer held out.",
    }
    (OUT / "training_manifest.json").write_text(json.dumps(train_manifest, ensure_ascii=False, indent=2), encoding="utf-8")

    Xtr = X_train.apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    model_meta = {}
    for kind, mid in [("catboost", "LOADPROOF_V4__catboost"), ("random_forest", "LOADPROOF_V4__random_forest")]:
        t1 = time.perf_counter()
        if kind == "catboost":
            model = make_catboost(seed=SEED)
            model.fit(Xtr, y_train, verbose=False)
            fname = f"{mid}.cbm"
            path = MODELS / fname
            model.save_model(str(path))
        else:
            model = make_rf()
            model.fit(Xtr, y_train)
            fname = f"{mid}.joblib"
            path = MODELS / fname
            joblib.dump(model, path)
        prob = np.asarray(model.predict_proba(Xtr)[:, 1], dtype=float)
        assert np.all(np.isfinite(prob))
        model_meta[mid] = {
            "model_id": mid,
            "model_kind": kind,
            "release": "LOADPROOF_V4_20261224",
            "n_features": len(selected),
            "n_train": int(len(Xtr)),
            "n_train_leak": int(y_train.sum()),
            "n_train_benign": int((y_train == 0).sum()),
            "n_loadmatched150": int(len(flm)),
            "n_loadmatched_w01_w07": int(len(f91)),
            "n_loadmatched_w08_w12": int(len(fh)),
            "n_extended150": int(len(ext)),
            "n_synthetic_old153": 0,
            "threshold": THRESHOLD,
            "seed": int(SEED),
            "model_path": f"models/loadproof_v4_20261224/{fname}",
            "feature_columns": selected,
            "train_row_ids": row_ids,
            "training_sources": [
                "a_bullet_load_matched_train_20261222: full 150 (w01-w12)",
                "a_bullet_load_matched_extended_20261223: all 150",
            ],
            "feature_contract": {
                "source": "CANDIDATE_FINAL_MODEL_1/config/selected_features.json",
                "n_features": len(selected),
                "note": "same 336 load-proof features; no external test rows used for training or feature selection",
            },
        }
        print(f"trained {mid} in {time.perf_counter()-t1:.1f}s; prob range {prob.min():.4f}..{prob.max():.4f}", flush=True)

    (MODELS / "model_metadata.json").write_text(json.dumps(model_meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", OUT, MODELS, "elapsed", round(time.perf_counter() - t0, 1), flush=True)


if __name__ == "__main__":
    main()
