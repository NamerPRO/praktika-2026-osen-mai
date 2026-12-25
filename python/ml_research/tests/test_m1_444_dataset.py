from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from features.analytic import ANALYTIC_FEATURE_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
D444 = ROOT / "data" / "datasets" / "m1_444"


def test_combined_444_dataset_composition_and_invariants():
    svc = pd.read_csv(D444 / "dataset_444_service_fields.csv")
    C2 = pd.read_csv(D444 / "dataset_444_C2_bdmask.csv")
    D = pd.read_csv(D444 / "dataset_444_D_b_d_hs_he_mask.csv")
    an = pd.read_csv(D444 / "dataset_444_analytic_features.csv")
    assert len(svc) == len(C2) == len(D) == len(an) == 444
    assert svc["sample_id"].is_unique
    assert svc["label"].value_counts().to_dict() == {0: 230, 1: 214}
    assert svc["source_group"].value_counts().to_dict() == {"real_160": 160, "synthetic": 200, "leak_tests": 84}
    assert svc["group_key"].nunique() == 169
    assert svc["data_quality"].value_counts().to_dict() == {
        "OK_M1": 437, "MERGED_DENSE_M1": 6, "SHORT_M1_SINGLE_SEGMENT": 1,
    }
    assert (svc["sample_id"].str.startswith("LEAK_") & (svc["label"] == 1)).sum() == 84
    assert "LEAK_048" in set(svc.loc[svc["data_quality"] == "SHORT_M1_SINGLE_SEGMENT", "sample_id"])
    for df, dim in [(C2, 24), (D, 42)]:
        fcols = [c for c in df.columns if c.startswith(("b_", "d_", "m_", "hs_", "he_")) or c.startswith("H_window")]
        assert len(fcols) == dim
        assert not df[fcols].isna().any().any()
    assert an["sample_id"].tolist() == svc["sample_id"].tolist()
    assert not an[ANALYTIC_FEATURE_COLUMNS].isna().any().any()
    # synthetic analytic: G1 computed, G2/G3 unavailable flags
    syn = an[an["source_group"] == "synthetic"]
    assert len(syn) == 200
    assert syn["g1_status_valid"].sum() == 200
    assert syn["g2_status_missing"].sum() == 200
    assert syn["g3_status_missing"].sum() == 200
    # mask/duration invariants
    b_cols = [f"b_{i}" for i in range(1, 9)]
    d_cols = [f"d_{i}" for i in range(1, 9)]
    m_cols = [f"m_{i}" for i in range(1, 9)]
    for _, row in D.iterrows():
        n_real = int(row["original_segment_count"] - row["merge_count"])
        assert 1 <= n_real <= 8
        m = row[m_cols].to_numpy(float)
        assert np.all(m[:n_real] == 1) and np.all(m[n_real:] == 0)
        assert np.all(row[d_cols].to_numpy(float)[n_real:] == 0)
        assert np.all(row[b_cols].to_numpy(float)[n_real:] == 0)
        assert abs(row[d_cols].to_numpy(float).sum() - 1.0) < 1e-8
