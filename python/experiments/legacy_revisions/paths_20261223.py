"""Path configuration for the ML Stage-1 research prototype.

All outputs stay inside ``ml-research/``.  The experimental corpus is read
only from the four explicitly allowed locations under ``v10_batches``.
"""
from __future__ import annotations

import os
from pathlib import Path

# .../верхнеуровневый анализатор/ml-research/src/ingestion/paths.py
SRC_DIR = Path(__file__).resolve().parents[1]
ML_ROOT = Path(__file__).resolve().parents[2]
PROJECT_ROOT = Path(__file__).resolve().parents[3]

# The corpus lives next to the project directory inside the thesis folder.
DEFAULT_DATA_ROOT = (
    PROJECT_ROOT.parent / "proof" / "runs" / "v10_batches"
)

ALLOWED_SOURCES = tuple(
    [f"benign_v10a_c{i:02d}" for i in range(1, 9)]
    + ["controlling-stake", "newtests_full"]
)

# Only these directories are allowed to be read.  Any other directory under
# v10_batches (smoke tests, old full runs, pilot runs, fix* runs, ...) is
# explicitly forbidden by the task specification.
FORBIDDEN_HINT = (
    "Only benign_v10a_c01..c08, controlling-stake and newtests_full are "
    "allowed corpus sources."
)

DATA_DIR = ML_ROOT / "data"
PROCESSED_DIR = DATA_DIR / "processed"
DATASETS_DIR = DATA_DIR / "datasets"
REPORTS_DIR = ML_ROOT / "reports"
TABLES_DIR = REPORTS_DIR / "tables"
FIGURES_DIR = REPORTS_DIR / "figures"
MODELS_DIR = ML_ROOT / "models"
EXPERIMENTS_DIR = ML_ROOT / "experiments"


def get_data_root() -> Path:
    root = os.environ.get("MLSTAGE1_DATA_ROOT")
    return Path(root) if root else DEFAULT_DATA_ROOT


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
