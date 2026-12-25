# -*- coding: utf-8 -*-
"""Pre-register a held-out test split of the load-matched 150 corpus BEFORE seeing its features.

User explicitly authorized using load-matched 150 for training after validation,
but required leaving part for testing. Split is built only from manifest metadata
(domain, label, load_band), seed 20261222, and locked in JSON/CSV.

Allocation:
  per domain total test = 15 (of 50)
  heap: 8 benign + 7 leak; metaspace: 7 benign + 8 leak; native: 8 benign + 7 leak
  per domain-label band counts:
    n_test=8 -> low 2, medium 3, high 3
    n_test=7 -> low 2, medium 2, high 3
  Total test 45 = 23 benign + 22 leak, 15 per domain.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
PROOF = WORKSPACE.parent / "proof"
MANIFEST = PROOF / "a_bullet_load_matched_train_20261222" / "manifest.json"
OUT = ROOT / "data" / "loadmatched150_split_20261222"
OUT.mkdir(parents=True, exist_ok=True)

SEED = 20261222
# domain -> label -> n_test (must sum to 15 per domain)
ALLOC = {
    "heap": {"benign": 8, "leak": 7},
    "metaspace": {"benign": 7, "leak": 8},
    "native": {"benign": 8, "leak": 7},
}
BAND_ALLOC = {8: {"low": 2, "medium": 3, "high": 3}, 7: {"low": 2, "medium": 2, "high": 3}}


def main():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = manifest["scenarios"]
    df = pd.DataFrame(rows)
    assert len(df) == 150
    df["domain"] = df["domain"].astype(str)
    df["label"] = df["label"].astype(str)
    df["load_band"] = df["load_band"].astype(str)
    assert df["scenario_id"].is_unique
    assert df.groupby(["domain", "label"]).size().to_dict() == {
        (d, l): 25 for d in ["heap", "metaspace", "native"] for l in ["benign", "leak"]
    }
    # verify band counts 8/8/9 per group
    for (d, l), g in df.groupby(["domain", "label"]):
        assert g["load_band"].value_counts().to_dict() == {"low": 8, "medium": 8, "high": 9}, (d, l, g["load_band"].value_counts().to_dict())

    rng = np.random.default_rng(SEED)
    df = df.sample(frac=1.0, random_state=SEED).reset_index(drop=True)  # deterministic shuffle for tie-breaking
    df["split"] = "train"
    selected = []
    detail = {}
    for domain in ["heap", "metaspace", "native"]:
        for label in ["benign", "leak"]:
            n_test = ALLOC[domain][label]
            bands = BAND_ALLOC[n_test]
            for band, k in bands.items():
                cand = df[(df["domain"] == domain) & (df["label"] == label) & (df["load_band"] == band)]["scenario_id"].tolist()
                assert len(cand) >= k, (domain, label, band, len(cand), k)
                chosen = sorted(rng.choice(cand, size=k, replace=False).tolist())
                selected.extend(chosen)
                detail[f"{domain}_{label}_{band}"] = {
                    "available": int(len(cand)), "selected": int(k), "test_ids": chosen,
                }
    df.loc[df["scenario_id"].isin(selected), "split"] = "test"
    test = df[df["split"] == "test"]
    train = df[df["split"] == "train"]
    assert len(test) == 45 and len(train) == 105
    assert test.groupby("domain").size().to_dict() == {"heap": 15, "metaspace": 15, "native": 15}
    assert test["label"].value_counts().to_dict() == {"benign": 23, "leak": 22}
    assert train["label"].value_counts().to_dict() == {"benign": 52, "leak": 53}
    for (d, l), g in test.groupby(["domain", "label"]):
        assert len(g) == ALLOC[d][l]
    df[["scenario_id", "class", "fqcn", "domain", "label", "scenario_type", "load_band",
        "scenario_class", "variant", "profile", "target_alloc_mibps", "split"]].to_csv(
        OUT / "split_manifest_150.csv", index=False
    )
    (OUT / "test_ids.json").write_text(json.dumps(sorted(test["scenario_id"].tolist()), ensure_ascii=False, indent=2), encoding="utf-8")
    (OUT / "train_ids.json").write_text(json.dumps(sorted(train["scenario_id"].tolist()), ensure_ascii=False, indent=2), encoding="utf-8")
    summary = {
        "corpus": "a_bullet_load_matched_train_20261222",
        "manifest_path": str(MANIFEST),
        "selection_seed": SEED,
        "selection_uses_only_manifest_metadata": True,
        "n_total": 150, "n_test": 45, "n_train": 105,
        "test_by_domain": test.groupby("domain").size().to_dict(),
        "test_by_label": test["label"].value_counts().to_dict(),
        "test_by_domain_label": {f"{d}_{l}": int(n) for (d, l), n in test.groupby(["domain", "label"]).size().items()},
        "test_by_band": test["load_band"].value_counts().to_dict(),
        "test_by_domain_label_band": {
            f"{d}_{l}": {str(b): int(n) for b, n in g["load_band"].value_counts().items()}
            for (d, l), g in test.groupby(["domain", "label"])
        },
        "train_by_label": train["label"].value_counts().to_dict(),
        "train_by_domain_label": {f"{d}_{l}": int(n) for (d, l), n in train.groupby(["domain", "label"]).size().items()},
        "selection_detail": detail,
        "note": "Locked before any load-matched feature extraction/model evaluation; validation gate required before training.",
    }
    (OUT / "split_summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "selection_detail"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
