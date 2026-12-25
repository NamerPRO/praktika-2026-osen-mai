"""Postprocess clean-419 (Heap+Metaspace) evaluation outputs."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from evaluation import binary_metrics_from_pred  # noqa: E402
from ingestion import TABLES_DIR  # noqa: E402

T = TABLES_DIR / "clean_419"
DATA = ROOT / "data" / "clean_419"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    frames = []
    for prot in ["family", "mechanism", "loso"]:
        for mod in ["catboost", "rf"]:
            p = T / f"clean_{prot}_{mod}_metrics.csv"
            d = pd.read_csv(p)
            frames.append(d)
    allm = pd.concat(frames, ignore_index=True)
    allm.to_csv(T / "clean_419_metrics_all.csv", index=False)

    svc = pd.read_csv(DATA / "dataset_419_service_fields.csv")
    rows = []
    for mod in ["catboost", "rf"]:
        pred = pd.read_csv(T / f"clean_loso_{mod}_oof_predictions.csv").merge(
            svc[["sample_id", "analysis_source", "provenance_source", "family_id", "mechanism_id"]],
            on="sample_id", how="left",
        )
        for (exp, src), g in pred.groupby(["experiment", "analysis_source"]):
            m = binary_metrics_from_pred(g["label"], g["pred_raw_05"], g["prob_raw"])
            rows.append({
                "model_family": "catboost" if mod == "catboost" else "random_forest",
                "experiment": exp, "held_out_source": src,
                "n": len(g), "n_benign": int((g["label"] == 0).sum()), "n_leak": int((g["label"] == 1).sum()),
                **{k: m[k] for k in ["TP", "FP", "TN", "FN", "TPR", "FPR", "Precision", "F1", "BalancedAccuracy", "PR_AUC", "ROC_AUC", "Brier"]},
            })
    pd.DataFrame(rows).to_csv(T / "clean_419_loso_by_source.csv", index=False)

    audit = {}
    for prot, gcol in [("family", "family_id"), ("mechanism", "mechanism_id")]:
        f = pd.read_csv(T / f"{prot}_folds.csv")
        overlaps = 0
        fold_sizes = {}
        for fold, g in f.groupby("fold"):
            tr = set(g.loc[g["split"] == "train", gcol])
            te = set(g.loc[g["split"] == "test", gcol])
            if tr & te:
                overlaps += len(tr & te)
            fold_sizes[int(fold)] = {
                "test_n": int((g["split"] == "test").sum()),
                "test_leaks": int(g.loc[g["split"] == "test", "label"].sum()),
                "test_groups": len(te),
                "train_groups": len(tr),
            }
        audit[prot] = {"group_column": gcol, "overlap_groups": overlaps, "fold_sizes": fold_sizes}
    lf = pd.read_csv(T / "loso_folds.csv")
    audit["loso"] = {
        "sources": sorted(lf.loc[lf["split"] == "test", "analysis_source"].unique().tolist()),
        "folds": {
            int(fold): {
                "test_n": int(len(g) // 2),
                "test_leaks": int(g.loc[g["split"] == "test", "label"].sum()),
                "test_source": g.loc[g["split"] == "test", "analysis_source"].iloc[0],
            }
            for fold, g in lf.groupby("fold")
        },
    }
    (T / "clean_419_fold_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")

    hashes = {}
    for name in ["dataset_419_service_fields.csv", "dataset_419_C2_bdmask.csv",
                 "dataset_419_D_b_d_hs_he_mask.csv", "dataset_419_analytic_features.csv"]:
        p = DATA / name
        hashes[name] = {"sha256": sha256(p), "bytes": p.stat().st_size}
    (T / "clean_419_data_hashes.json").write_text(json.dumps(hashes, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"metrics_rows": len(allm), "loso_source_rows": len(rows), "fold_audit": audit}, ensure_ascii=False, indent=2)[:2500])


if __name__ == "__main__":
    main()
