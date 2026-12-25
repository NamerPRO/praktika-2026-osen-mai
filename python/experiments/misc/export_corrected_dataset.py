"""Create corrected dataset folder DATASET_444_<timestamp> with DATA, IMAGES, EVALUATION, MODELS.

Run after corrected_444_dataset.py, corrected_444_eval.py (6 runs) and
corrected_444_source_diagnostics.py, plus optional corrected final models.
"""
from __future__ import annotations

import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent
CORR = ROOT / "data" / "corrected_444"
TABLES = ROOT / "reports" / "tables" / "corrected_444"
OLD_DATASET = PROJECT / "DATASET_444"


def copy_files(src: Path, dst: Path, pattern: str = "*") -> int:
    dst.mkdir(parents=True, exist_ok=True)
    n = 0
    for p in sorted(src.glob(pattern)):
        if p.is_file():
            shutil.copy2(p, dst / p.name)
            n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--timestamp", default=datetime.now().strftime("%Y%m%d_%H%M%S"))
    args = ap.parse_args()
    ts = args.timestamp
    out = PROJECT / f"DATASET_444_{ts}"
    if out.exists():
        raise FileExistsError(out)
    DATA = out / "DATA"
    EVAL = out / "EVALUATION"
    IMAGES = out / "IMAGES"
    MODELS = out / "MODELS"
    DATA.mkdir(parents=True)
    EVAL.mkdir(parents=True)
    IMAGES.mkdir(parents=True)
    MODELS.mkdir(parents=True)

    # model-ready corrected combined data
    copy_files(CORR, DATA)
    # source tables
    src_data = DATA / "sources"
    copy_files(ROOT / "data" / "datasets" / "m1", src_data / "real_160")
    copy_files(ROOT / "data" / "processed" / "analytic", src_data / "real_160" / "analytic")
    copy_files(ROOT / "data" / "leak_tests", src_data / "leak_tests_84")
    copy_files(ROOT / "data" / "synthetic", src_data / "synthetic_200", "synthetic_m1_dataset_*")
    copy_files(ROOT / "data" / "synthetic", src_data / "synthetic_200", "synthetic_manifest.*")
    copy_files(ROOT / "data" / "synthetic", src_data / "synthetic_200", "synthetic_series.csv")
    copy_files(ROOT / "data" / "synthetic", src_data / "synthetic_200", "synthetic_m1_segments.csv")
    copy_files(ROOT / "data" / "synthetic" / "v2", src_data / "synthetic_v2")

    # images: copy existing 444 images from DATASET_444
    if (OLD_DATASET / "IMAGES").exists():
        shutil.copytree(OLD_DATASET / "IMAGES", IMAGES, dirs_exist_ok=True)
    # corrected image index with family/mechanism/source metadata
    svc = pd.read_csv(CORR / "dataset_444_service_fields.csv")
    old_idx = pd.read_csv(OLD_DATASET / "IMAGES_INDEX.csv")
    idx = old_idx.merge(
        svc[["sample_id", "label", "provenance_source", "analysis_source", "family_id", "mechanism_id"]],
        on="sample_id", how="left",
    )
    idx.to_csv(out / "IMAGES_INDEX.csv", index=False)
    assert idx["provenance_source"].notna().all() and idx["exists"].all()

    # evaluation tables: all corrected_444 outputs
    n_eval = copy_files(TABLES, EVAL)
    # original v1 OOF evidence (prove OOF files existed in the old archive context)
    v1 = EVAL / "original_v1_oof_evidence"
    v1.mkdir(parents=True, exist_ok=True)
    old_t = ROOT / "reports" / "tables" / "m1_444"
    for f in ["m1_444_oof_predictions.csv", "m1_444_rf_oof_predictions.csv",
              "m1_444_all_metrics_wide.csv", "m1_444_by_source_metrics.csv",
              "m1_444_outer_folds.csv"]:
        if (old_t / f).exists():
            shutil.copy2(old_t / f, v1 / f)
    # model metadata (old + corrected final models if present)
    old_meta = EVAL / "old_models_metadata"
    old_meta.mkdir(parents=True, exist_ok=True)
    for f in ["m1_444_experiments_metadata.json", "m1_444_rf_metadata.json"]:
        p = ROOT / "models" / "m1_444_models" / f
        if p.exists():
            shutil.copy2(p, old_meta / f)
    for f in sorted((ROOT / "models" / "m1_444_models").glob("*_final.*")):
        shutil.copy2(f, old_meta / f.name)
    # corrected final models if trained
    corr_models_src = ROOT / "models" / "m1_corrected_444"
    n_models = 0
    if corr_models_src.exists():
        n_models = copy_files(corr_models_src, MODELS)
    # copy original metadata from models/m1_444_models as reference in old_models_metadata done
    info = {
        "dataset_folder": str(out),
        "name": out.name,
        "timestamp": ts,
        "n_rows": int(len(svc)),
        "n_eval_files_copied": n_eval,
        "n_model_files_copied": n_models,
        "n_images": int(len(idx)),
    }
    (out / "EXPORT_INFO.json").write_text(json.dumps(info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(info, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
