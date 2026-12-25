from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from features.analytic import (
    ANALYTIC_FEATURE_COLUMNS,
    BLOCK_PREFIXES,
    columns_for_blocks,
    extract_analytic_features,
    extract_analytic_table,
)

ROOT = Path(__file__).resolve().parents[1]


def test_analytic_extraction_schema_and_missing_values():
    dummy = {
        "channels": {
            "G1": {
                "status": "VALID",
                "seriesPriority": 1,
                "seriesType": "MAJOR_HEAP",
                "nGc": 12,
                "tObs": 1600.0,
                "bH": 0.02,
                "deltaHatH": 40.0,
                "hMaxR": 512.0,
                "deltaHMin": 5.0,
                "hFreeE": 470.0,
                "f1": 0.7,
                "S_g1": 0.6,
                "e_g1": 1.2,
                "S_g1_v2": 0.6,
                "verdictScore": 0.6,
                "S_g1_obs": 0.6,
                "S_g1_ref": 0.65,
                "S_g1_ref_lo": 0.55,
                "S_g1_ref_hi": 0.75,
                "deltaHatRef": 45.0,
                "e_g1_ref": 1.3,
                "verdictEligible": True,
                "ciAutocorrSuspect": False,
                "shortObs": False,
                "V_diff": 0.01,
                "phiFree": 0.8,
                "capacityPressure": False,
                "oldGenGrowing": False,
                "pAvg": 0.0001,
                "gcPairs": 2,
                "labels": ["EARLY_BASE_UNSTABLE_H"],
                "Q": {
                    "experimental": True,
                    "n": 12,
                    "tObs": 1600.0,
                    "maxGapSec": 90.0,
                    "phi1": 0.3,
                    "inflate": 1.4,
                    "ciBL": 0.01,
                    "ciBU": 0.05,
                    "ciState": "GROWTH_CONFIRMED",
                    "ciAutocorrSuspect": True,
                    "usedAsGate": False,
                    "collapsed": 0,
                    "discordant": 1,
                },
            },
            "G2": {
                "status": "VALID",
                "W_valid": 30,
                "W_total": 30,
                "deltaW": 60,
                "x21": 0.1,
                "f21": 0.2,
                "S_g2": 0.2,
                "f22_concentration": 0.9,
                "f24_retention_repeatability": 0.95,
                "x23_sampleVolumeTrend": 0.0,
                "ABS_TREND_UNRELIABLE": False,
                "f25_freshness": 1.0,
                "SAMPLING_CONFIG_CHANGED": False,
                "tObs": 1600.0,
                "nFloor": 100.0,
                "nTilde": 500.0,
                "deltaTauEL": 1200.0,
                "candidates": [
                    {
                        "q_c": 0.9, "g_c": 0.02, "s_c": 0.01, "s_c_abs": 0.3,
                        "e_c": 0.02, "R_c": 30, "n_late": 20.0,
                        "LATE_FLAT": False, "SHARE_ONLY_GROWTH": True,
                    }
                ],
                "labels": ["ABS_TREND_UNRELIABLE", "SHARE_ONLY_GROWTH:java.lang.String"],
            },
            "G3": {
                "status": "VALID",
                "K": 20,
                "x31": 10.0,
                "deltaH_live": 30.0,
                "sigma_attr": 0.5,
                "deltaS_floor": 0.256,
                "b_min": 0.0001,
                "ATTRIBUTED": True,
                "COMPOSITION_CHANGE": False,
                "L31": 5.0,
                "U31": 128.0,
                "candidates": [
                    {"b_c": 0.01, "deltaS_total": 20.0, "deltaN_total": 1000, "persistence": 1.0}
                ],
                "labels": ["ATTRIBUTED"],
            },
        },
        "aggregation": {
            "S_g1": 0.6, "S_g1_obs": 0.6, "S_g1_ref": 0.65, "S_g2": 0.2,
            "S_g1_proj": 0.6, "F0": 0.6, "F1": 0.6, "F2": 0.6, "F3": 0.6,
            "S_heap": 0.6, "k": 0, "boostAllowed": False,
            "delta1_F1_F0": 0.0, "delta2_F2_F0": 0.0, "delta12_F1_F2": 0.0,
        },
    }
    feat = extract_analytic_features(dummy)
    assert set(feat.keys()) == set(ANALYTIC_FEATURE_COLUMNS)
    assert all(isinstance(v, float) and np.isfinite(v) for v in feat.values())
    assert feat["g1_status_valid"] == 1.0
    assert feat["g2_cand_any_SHARE_ONLY_GROWTH"] == 1.0
    assert feat["g3_ATTRIBUTED"] == 1.0
    assert feat["q_ciState_GROWTH_CONFIRMED"] == 1.0
    assert feat["f_F0"] == 0.6
    # missing channels are filled with finite zeros/flags, not NaN
    empty = extract_analytic_features({})
    assert len(empty) == len(ANALYTIC_FEATURE_COLUMNS)
    assert all(np.isfinite(v) for v in empty.values())
    assert empty["g1_status_missing"] == 1.0


def test_analytic_blocks_and_real_extracted_table():
    g1_cols = columns_for_blocks(ANALYTIC_FEATURE_COLUMNS, ["G1"])
    assert g1_cols and all(c.startswith("g1_") for c in g1_cols)
    q_cols = columns_for_blocks(ANALYTIC_FEATURE_COLUMNS, ["Q"])
    assert q_cols and all(c.startswith("q_") for c in q_cols)
    gc = columns_for_blocks(ANALYTIC_FEATURE_COLUMNS, ["G1", "G2", "G3"])
    assert set(gc).isdisjoint(q_cols)
    real = ROOT / "data" / "processed" / "analytic" / "analytic_features_real.csv"
    if real.exists():
        df = pd.read_csv(real)
        assert len(df) == 160
        feat_cols = [c for c in df.columns if c in ANALYTIC_FEATURE_COLUMNS]
        assert len(feat_cols) == len(ANALYTIC_FEATURE_COLUMNS)
        assert not df[feat_cols].isna().any().any()
        assert df["sample_id"].is_unique
