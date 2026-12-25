"""Entry point for reviewer: train final CatBoost/RF models on corrected 444.

Equivalent to ml-research/experiments/corrected_444_final_models.py.
Run from TRAINING/:  python experiments/corrected_444_final_models.py
"""
from __future__ import annotations
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "experiments" / "corrected_444_final_models.py"), run_name="__main__")
