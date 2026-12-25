"""Entry point: train final CatBoost/RF models on clean 419.

Run from TRAINING/:  python experiments/clean_419_final_models.py
"""
from __future__ import annotations
import runpy
from pathlib import Path

if __name__ == "__main__":
    runpy.run_path(str(Path(__file__).resolve().parent / "experiments" / "clean_419_final_models.py"), run_name="__main__")
