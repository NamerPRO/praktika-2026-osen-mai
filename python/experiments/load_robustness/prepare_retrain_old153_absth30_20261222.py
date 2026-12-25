"""Prepare the fixed retrain/test split (old 153/75 + ABSTH 30) without training.

Outputs under ml-research/data/retrain_old153_absth30_20261222/:
  split_manifest_old228.csv, split_manifest_absth90.csv,
  old_train_ids.json, old_test_ids.json, absth_test_ids.json,
  split_summary.json

No models are fit here; ABSTH is test-only.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.model_selection import StratifiedGroupKFold

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUT = DATA / "retrain_old153_absth30_20261222"
OLD_SVC = DATA / "new_collection_20261220" / "dataset_228_service_fields.csv"
AB_SVC = DATA / "absth_controlling_stake_20261221" / "dataset_service_fields.csv"
SEED_OLD = 42
SEED_AB = 20261222
MOVED_TO_TRAIN = "BENIGN_100"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    old = pd.read_csv(OLD_SVC)
    ab = pd.read_csv(AB_SVC)
    assert len(old) == 228 and old["sample_id"].is_unique
    assert len(ab) == 90 and ab["sample_id"].is_unique
    assert old["label"].value_counts().to_dict() == {0: 127, 1: 101}
    assert ab["label"].value_counts().to_dict() == {0: 45, 1: 45}

    y_old = old["label"].to_numpy(int)
    groups = old["mechanism_id"].astype(str).to_numpy()
    sgkf = StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=SEED_OLD)
    folds = list(sgkf.split(np.arange(len(old)), y_old, groups))
    tr_idx, te_idx = folds[0]
    test_ids = set(old.iloc[te_idx]["sample_id"].astype(str))
    assert len(test_ids) == 76
    assert int(old.iloc[te_idx]["label"].sum()) == 33
    # Move one singleton-mechanism benign scenario from test to train -> exactly 75 test.
    row = old.loc[old["sample_id"] == MOVED_TO_TRAIN]
    assert len(row) == 1 and int(row["label"].iloc[0]) == 0
    mech = str(row["mechanism_id"].iloc[0])
    assert int((old["mechanism_id"].astype(str) == mech).sum()) == 1
    assert MOVED_TO_TRAIN in test_ids
    test_ids.remove(MOVED_TO_TRAIN)
    train_ids = [s for s in old["sample_id"].astype(str) if s not in test_ids]
    assert len(test_ids) == 75 and len(train_ids) == 153
    assert set(train_ids) | set(test_ids) == set(old["sample_id"].astype(str))
    assert not (set(train_ids) & set(test_ids) | (set(train_ids) & set(test_ids)))

    old_manifest = old.copy()
    old_manifest["split"] = np.where(old_manifest["sample_id"].astype(str).isin(test_ids), "test", "train")
    old_manifest["split_note"] = np.where(
        old_manifest["sample_id"] == MOVED_TO_TRAIN,
        "moved_from_fold0_test_to_train_singleton_mechanism",
        "",
    )
    old_manifest.to_csv(OUT / "split_manifest_old228.csv", index=False)

    old_train = old[old["sample_id"].astype(str).isin(train_ids)]
    old_test = old[old["sample_id"].astype(str).isin(test_ids)]
    assert len(old_train) == 153 and len(old_test) == 75
    assert int(old_test["label"].sum()) == 33 and int((old_test["label"] == 0).sum()) == 42
    assert int(old_train["label"].sum()) == 68 and int((old_train["label"] == 0).sum()) == 85
    assert not (set(old_train["mechanism_id"].astype(str)) & set(old_test["mechanism_id"].astype(str)))

    # ABSTH 30: metadata-only deterministic diverse selection, 5 benign + 5 leak per domain.
    rng = np.random.default_rng(SEED_AB)
    ab_work = ab.copy()
    ab_work["_rng"] = rng.random(len(ab_work))
    chosen_records = []
    detail = {}
    for (domain, label), g in ab_work.groupby(["expected_memory_domain", "label"], sort=True):
        candidates = g.to_dict("records")
        got = []
        used_class, used_pattern, used_wave = set(), set(), set()
        for _ in range(5):
            best = max(
                candidates,
                key=lambda r: (
                    1000 * (r["scenario_class"] not in used_class)
                    + 50 * (r["expected_growth_pattern"] not in used_pattern)
                    + 10 * (r["wave"] not in used_wave)
                    + float(r["_rng"])
                ),
            )
            candidates.remove(best)
            got.append(best)
            used_class.add(best["scenario_class"])
            used_pattern.add(best["expected_growth_pattern"])
            used_wave.add(best["wave"])
        assert len(got) == 5
        assert len(set(x["scenario_class"] for x in got)) == 5
        chosen_records.extend(got)
        detail[f"{domain}_{'leak' if label == 1 else 'benign'}"] = {
            "n": len(got),
            "sample_ids": [x["sample_id"] for x in got],
            "scenario_classes": [x["scenario_class"] for x in got],
            "growth_patterns": [x["expected_growth_pattern"] for x in got],
            "waves": [x["wave"] for x in got],
        }
    ab_test_ids = [str(x["sample_id"]) for x in chosen_records]
    assert len(ab_test_ids) == 30 and len(set(ab_test_ids)) == 30
    ab_test = ab[ab["sample_id"].astype(str).isin(set(ab_test_ids))].copy()
    assert len(ab_test) == 30
    assert ab_test.groupby(["expected_memory_domain", "label"]).size().to_dict() == {
        ("heap", 0): 5, ("heap", 1): 5,
        ("metaspace", 0): 5, ("metaspace", 1): 5,
        ("native", 0): 5, ("native", 1): 5,
    }
    ab_manifest = ab.copy()
    ab_manifest["split"] = np.where(ab_manifest["sample_id"].astype(str).isin(set(ab_test_ids)), "test", "not_selected")
    ab_manifest.to_csv(OUT / "split_manifest_absth90.csv", index=False)

    (OUT / "old_train_ids.json").write_text(json.dumps(train_ids, ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "old_test_ids.json").write_text(json.dumps(sorted(test_ids), ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "absth_test_ids.json").write_text(json.dumps(ab_test_ids, ensure_ascii=False, indent=2), encoding="utf-8")

    summary = {
        "old_source": "col_20261220_full_w01..w18 / dataset_228",
        "old_split_method": "StratifiedGroupKFold(n_splits=3, shuffle=True, random_state=42) by mechanism_id, fold 0; BENIGN_100 (singleton mechanism) moved test->train",
        "old_total": 228,
        "old_train": {
            "n": int(len(old_train)), "leak": int(old_train["label"].sum()),
            "benign": int((old_train["label"] == 0).sum()),
            "sources": old_train["analysis_source"].value_counts().to_dict(),
            "scenario_types": old_train["scenario_type"].value_counts().to_dict(),
            "n_mechanisms": int(old_train["mechanism_id"].nunique()),
            "n_families": int(old_train["family_id"].nunique()),
        },
        "old_test": {
            "n": int(len(old_test)), "leak": int(old_test["label"].sum()),
            "benign": int((old_test["label"] == 0).sum()),
            "sources": old_test["analysis_source"].value_counts().to_dict(),
            "scenario_types": old_test["scenario_type"].value_counts().to_dict(),
            "n_mechanisms": int(old_test["mechanism_id"].nunique()),
            "n_families": int(old_test["family_id"].nunique()),
        },
        "old_train_test_mechanism_overlap": 0,
        "moved_to_train": MOVED_TO_TRAIN,
        "absth_test_selection": {
            "source": "col_absth_20261221_w01..w07 / ABSTH 90",
            "seed": SEED_AB,
            "method": "metadata-only greedy diversity (distinct scenario_class > growth_pattern > wave) 5 benign+5 leak per domain",
            "n": int(len(ab_test)),
            "leak": int(ab_test["label"].sum()),
            "benign": int((ab_test["label"] == 0).sum()),
            "domains": ab_test["expected_memory_domain"].value_counts().to_dict(),
            "waves": ab_test["wave"].value_counts().to_dict(),
            "n_scenario_classes": int(ab_test["scenario_class"].nunique()),
            "n_mechanisms": int(ab_test["mechanism_id"].nunique()),
            "strata": detail,
        },
        "absth_in_training": False,
    }
    (OUT / "split_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
