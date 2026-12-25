"""Extract analytic Stage-1 detector features from result.json.

The existing Java detector in ``доказательство`` computes channels G1, G2, G3,
the experimental Q block attached to G1, and aggregation operators F0..F3.
This module reads those outputs (without changing the Java code) and turns
them into a flat, model-ready numeric table with explicit feature blocks:

* ``g1_*`` - G1 heap live-set trend channel (Theil-Sen slope, f1, S_g1,
  confidence bounds, flags);
* ``g2_*`` - G2 OldObjectSample retention channel (g_c, f21/f22/f24/f25,
  candidate aggregates);
* ``g3_*`` - G3 ObjectCount attribution channel (x31, deltaH_live,
  candidate aggregates);
* ``q_*``  - experimental trend-uncertainty block ``channels.G1.Q``
  (phi1, inflation, CI bounds/state, collapsed/discordant counts);
* ``f_*``  - aggregation scores F0..F3, S_g1/S_g2/S_g1_proj/S_heap, deltas.

All features are numeric (booleans become 0/1). Missing numeric values are
filled with 0.0 and accompanied by availability/status flags where relevant.
"""
from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd

CI_STATES = [
    "FLAT_WITHIN_NOISE",
    "DIRECTION_UNRESOLVED",
    "GROWTH_RULED_OUT",
    "GROWTH_CONFIRMED",
    "INSUFFICIENT_FOR_INFERENCE",
]

G1_LABELS = [
    "EARLY_BASE_UNSTABLE_H",
    "CI_AUTOCORR_SUSPECT",
    "COLLAPSE_DISCORDANT",
    "CI_DEGENERATE",
]


def _num(v: Any, default: float = 0.0) -> float:
    if v is None:
        return float(default)
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    try:
        x = float(v)
        return x if math.isfinite(x) else float(default)
    except (TypeError, ValueError):
        return float(default)


def _flag(v: Any) -> float:
    if v is None:
        return 0.0
    if isinstance(v, bool):
        return 1.0 if v else 0.0
    if isinstance(v, (int, float)):
        return 1.0 if float(v) != 0.0 else 0.0
    return 1.0 if str(v).strip().lower() in ("true", "1", "yes", "valid", "degraded") else 0.0


def _status_flags(prefix: str, status: Any) -> dict[str, float]:
    s = str(status or "").upper()
    return {
        f"{prefix}_status_valid": 1.0 if s == "VALID" else 0.0,
        f"{prefix}_status_degraded": 1.0 if s == "DEGRADED" else 0.0,
        f"{prefix}_status_ok": 1.0 if s in ("VALID", "DEGRADED") else 0.0,
        f"{prefix}_status_missing": 1.0 if s in ("", "UNAVAILABLE", "INSUFFICIENT", "UNCERTAIN") else 0.0,
    }


def _candidate_stats(cands: Any, prefix: str, keys: list[str]) -> dict[str, float]:
    out: dict[str, float] = {f"{prefix}_n_candidates": float(len(cands)) if isinstance(cands, list) else 0.0}
    if not isinstance(cands, list) or not cands:
        for k in keys:
            out[f"{prefix}_max_{k}"] = 0.0
            out[f"{prefix}_sum_{k}"] = 0.0
        return out
    for k in keys:
        vals = [
            _num(c.get(k), 0.0)
            for c in cands
            if isinstance(c, dict) and c.get(k) is not None
        ]
        out[f"{prefix}_max_{k}"] = float(max(vals)) if vals else 0.0
        out[f"{prefix}_sum_{k}"] = float(sum(vals)) if vals else 0.0
    return out


def extract_analytic_features(result: dict[str, Any]) -> dict[str, float]:
    """Return a flat dict of all analytic features for one detector result.json."""
    if not isinstance(result, dict):
        result = {}
    ch = result.get("channels", {}) or {}
    g1 = ch.get("G1", {}) or {}
    g2 = ch.get("G2", {}) or {}
    g3 = ch.get("G3", {}) or {}
    q = g1.get("Q", {}) or {}
    agg = result.get("aggregation", {}) or {}

    out: dict[str, float] = {}

    # ---------------------------------------------------------------- G1
    out.update(_status_flags("g1", g1.get("status")))
    g1_labels = set(str(x) for x in (g1.get("labels") or []))
    out.update(
        {
            "g1_seriesPriority": _num(g1.get("seriesPriority")),
            "g1_series_major_heap": 1.0 if str(g1.get("seriesType") or "").upper() == "MAJOR_HEAP" else 0.0,
            "g1_series_old_gen": 1.0 if str(g1.get("seriesType") or "").upper() == "OLD_GEN" else 0.0,
            "g1_series_young_heap": 1.0 if str(g1.get("seriesType") or "").upper() == "YOUNG_HEAP" else 0.0,
            "g1_nGc": _num(g1.get("nGc")),
            "g1_tObs": _num(g1.get("tObs")),
            "g1_bH": _num(g1.get("bH")),
            "g1_deltaHatH": _num(g1.get("deltaHatH")),
            "g1_hMaxR": _num(g1.get("hMaxR")),
            "g1_deltaHMin": _num(g1.get("deltaHMin")),
            "g1_hFreeE": _num(g1.get("hFreeE")),
            "g1_headroomFallback": _flag(g1.get("headroomFallback")),
            "g1_f1": _num(g1.get("f1")),
            "g1_S_g1": _num(g1.get("S_g1")),
            "g1_e_g1": _num(g1.get("e_g1")),
            "g1_S_g1_v2": _num(g1.get("S_g1_v2")),
            "g1_verdictScore": _num(g1.get("verdictScore")),
            "g1_S_g1_obs": _num(g1.get("S_g1_obs")),
            "g1_S_g1_ref": _num(g1.get("S_g1_ref")),
            "g1_S_g1_ref_lo": _num(g1.get("S_g1_ref_lo")),
            "g1_S_g1_ref_hi": _num(g1.get("S_g1_ref_hi")),
            "g1_S_ref_width": _num(g1.get("S_g1_ref_hi")) - _num(g1.get("S_g1_ref_lo")),
            "g1_deltaHatRef": _num(g1.get("deltaHatRef")),
            "g1_e_g1_ref": _num(g1.get("e_g1_ref")),
            "g1_extrapolationFactor": _num(g1.get("extrapolationFactor")),
            "g1_verdictEligible": _flag(g1.get("verdictEligible")),
            "g1_ciAutocorrSuspect": _flag(g1.get("ciAutocorrSuspect")),
            "g1_shortObs": _flag(g1.get("shortObs")),
            "g1_V_diff": _num(g1.get("V_diff")),
            "g1_phiFree": _num(g1.get("phiFree")),
            "g1_capacityPressure": _flag(g1.get("capacityPressure")),
            "g1_bOld": _num(g1.get("bOld")),
            "g1_oldGenGrowing": _flag(g1.get("oldGenGrowing")),
            "g1_sigmaOld": _num(g1.get("sigmaOld")),
            "g1_pAvg": _num(g1.get("pAvg")),
            "g1_gcFreedRatio": _num(g1.get("gcFreedRatio")),
            "g1_gcPairs": _num(g1.get("gcPairs")),
            "g1_dMatched": _num(g1.get("dMatched")),
            "g1_labels_count": float(len(g1_labels)),
        }
    )
    for lab in G1_LABELS:
        out[f"g1_label_{lab}"] = 1.0 if lab in g1_labels else 0.0

    # ---------------------------------------------------------------- G2
    g2_cands = g2.get("candidates") or []
    out.update(_status_flags("g2", g2.get("status")))
    g2_labels = [str(x) for x in (g2.get("labels") or [])]
    out.update(
        {
            "g2_W_valid": _num(g2.get("W_valid")),
            "g2_W_total": _num(g2.get("W_total")),
            "g2_W_valid_frac": (
                _num(g2.get("W_valid")) / _num(g2.get("W_total"))
                if _num(g2.get("W_total")) > 0
                else 0.0
            ),
            "g2_deltaW": _num(g2.get("deltaW")),
            "g2_x21": _num(g2.get("x21")),
            "g2_f21": _num(g2.get("f21")),
            "g2_S_g2": _num(g2.get("S_g2")),
            "g2_f22_concentration": _num(g2.get("f22_concentration")),
            "g2_f24_retention_repeatability": _num(g2.get("f24_retention_repeatability")),
            "g2_x23_sampleVolumeTrend": _num(g2.get("x23_sampleVolumeTrend")),
            "g2_ABS_TREND_UNRELIABLE": _flag(g2.get("ABS_TREND_UNRELIABLE")),
            "g2_f25_freshness": _num(g2.get("f25_freshness")),
            "g2_SAMPLING_CONFIG_CHANGED": _flag(g2.get("SAMPLING_CONFIG_CHANGED")),
            "g2_tObs": _num(g2.get("tObs")),
            "g2_nFloor": _num(g2.get("nFloor")),
            "g2_nTilde": _num(g2.get("nTilde")),
            "g2_deltaTauEL": _num(g2.get("deltaTauEL")),
            "g2_ABS_TREND_UNRELIABLE_label": 1.0 if "ABS_TREND_UNRELIABLE" in g2_labels else 0.0,
        }
    )
    out.update(
        _candidate_stats(
            g2_cands,
            "g2_cand",
            ["q_c", "g_c", "s_c", "s_c_abs", "e_c", "R_c", "n_late"],
        )
    )
    out["g2_cand_any_LATE_FLAT"] = (
        1.0 if any(isinstance(c, dict) and bool(c.get("LATE_FLAT")) for c in g2_cands) else 0.0
    )
    out["g2_cand_any_SHARE_ONLY_GROWTH"] = (
        1.0
        if any(isinstance(c, dict) and bool(c.get("SHARE_ONLY_GROWTH")) for c in g2_cands)
        else 0.0
    )
    out["g2_label_share_only_growth"] = (
        1.0 if any("SHARE_ONLY_GROWTH" in lab for lab in g2_labels) else 0.0
    )

    # ---------------------------------------------------------------- G3
    g3_cands = g3.get("candidates") or []
    out.update(_status_flags("g3", g3.get("status")))
    g3_labels = [str(x) for x in (g3.get("labels") or [])]
    out.update(
        {
            "g3_K": _num(g3.get("K")),
            "g3_x31": _num(g3.get("x31")),
            "g3_deltaH_live": _num(g3.get("deltaH_live")),
            "g3_sigma_attr": _num(g3.get("sigma_attr")),
            "g3_deltaS_floor": _num(g3.get("deltaS_floor")),
            "g3_b_min": _num(g3.get("b_min")),
            "g3_ATTRIBUTED": _flag(g3.get("ATTRIBUTED")),
            "g3_COMPOSITION_CHANGE": _flag(g3.get("COMPOSITION_CHANGE")),
            "g3_L31": _num(g3.get("L31")),
            "g3_U31": _num(g3.get("U31")),
            "g3_label_ATTRIBUTED": 1.0 if "ATTRIBUTED" in g3_labels else 0.0,
            "g3_label_COMPOSITION_CHANGE": 1.0 if "COMPOSITION_CHANGE" in g3_labels else 0.0,
        }
    )
    out.update(
        _candidate_stats(
            g3_cands,
            "g3_cand",
            ["b_c", "deltaS_total", "deltaN_total", "persistence"],
        )
    )

    # ---------------------------------------------------------------- Q
    q_state = str(q.get("ciState") or "").upper()
    out.update(
        {
            "q_experimental": _flag(q.get("experimental")),
            "q_n": _num(q.get("n")),
            "q_tObs": _num(q.get("tObs")),
            "q_maxGapSec": _num(q.get("maxGapSec")),
            "q_phi1": _num(q.get("phi1")),
            "q_inflate": _num(q.get("inflate")),
            "q_ciBL": _num(q.get("ciBL")),
            "q_ciBU": _num(q.get("ciBU")),
            "q_ci_width": _num(q.get("ciBU")) - _num(q.get("ciBL")),
            "q_ci_mid": 0.5 * (_num(q.get("ciBL")) + _num(q.get("ciBU"))),
            "q_ciAutocorrSuspect": _flag(q.get("ciAutocorrSuspect")),
            "q_usedAsGate": _flag(q.get("usedAsGate")),
            "q_collapsed": _num(q.get("collapsed")),
            "q_discordant": _num(q.get("discordant")),
            "q_state_known": 1.0 if q_state in CI_STATES else 0.0,
        }
    )
    for st in CI_STATES:
        out[f"q_ciState_{st}"] = 1.0 if q_state == st else 0.0

    # ---------------------------------------------------------------- F
    out.update(
        {
            "f_S_g1": _num(agg.get("S_g1")),
            "f_S_g1_obs": _num(agg.get("S_g1_obs")),
            "f_S_g1_ref": _num(agg.get("S_g1_ref")),
            "f_S_g2": _num(agg.get("S_g2")),
            "f_S_g1_proj": _num(agg.get("S_g1_proj")),
            "f_F0": _num(agg.get("F0")),
            "f_F1": _num(agg.get("F1")),
            "f_F2": _num(agg.get("F2")),
            "f_F3": _num(agg.get("F3")),
            "f_S_heap": _num(agg.get("S_heap")),
            "f_k": _num(agg.get("k")),
            "f_boostAllowed": _flag(agg.get("boostAllowed")),
            "f_delta1_F1_F0": _num(agg.get("delta1_F1_F0")),
            "f_delta2_F2_F0": _num(agg.get("delta2_F2_F0")),
            "f_delta12_F1_F2": _num(agg.get("delta12_F1_F2")),
        }
    )
    return out


# Block prefixes used by the experiment builders.
BLOCK_PREFIXES = {
    "G1": ("g1_",),
    "G2": ("g2_",),
    "G3": ("g3_",),
    "Q": ("q_",),
    "F": ("f_",),
}


def columns_for_blocks(columns: list[str], blocks: list[str]) -> list[str]:
    prefixes = tuple(p for b in blocks for p in BLOCK_PREFIXES[b])
    return [c for c in columns if c.startswith(prefixes)]


def _all_columns() -> list[str]:
    # Derive every possible key from a synthetic result with all optional pieces.
    dummy = {
        "channels": {
            "G1": {
                "status": "VALID",
                "labels": G1_LABELS,
                "Q": {
                    "ciState": "FLAT_WITHIN_NOISE",
                    "experimental": True,
                    "usedAsGate": False,
                },
                "matchedLoad": {},
            },
            "G2": {
                "status": "VALID",
                "labels": ["ABS_TREND_UNRELIABLE"],
                "candidates": [
                    {
                        "q_c": 0.0, "g_c": 0.0, "s_c": 0.0, "s_c_abs": 0.0,
                        "e_c": 0.0, "R_c": 0.0, "n_late": 0.0,
                        "LATE_FLAT": False, "SHARE_ONLY_GROWTH": False,
                    }
                ],
            },
            "G3": {
                "status": "VALID",
                "labels": ["ATTRIBUTED", "COMPOSITION_CHANGE"],
                "candidates": [
                    {
                        "b_c": 0.0, "deltaS_total": 0.0,
                        "deltaN_total": 0.0, "persistence": 0.0,
                    }
                ],
            },
        },
        "aggregation": {},
    }
    return list(extract_analytic_features(dummy).keys())


ANALYTIC_FEATURE_COLUMNS: list[str] = _all_columns()


def extract_analytic_table(results: list[dict[str, Any]], ids: list[str] | None = None) -> pd.DataFrame:
    rows = []
    for i, res in enumerate(results):
        feat = extract_analytic_features(res)
        if ids is not None:
            feat = {"sample_id": ids[i], **feat}
        rows.append(feat)
    df = pd.DataFrame(rows)
    # Guarantee stable column order and no missing values/NaN.
    feature_cols = [c for c in ANALYTIC_FEATURE_COLUMNS if c in df.columns]
    extra = [c for c in df.columns if c not in feature_cols and c != "sample_id"]
    ordered = (["sample_id"] if "sample_id" in df.columns else []) + feature_cols + extra
    return df[ordered].fillna(0.0)
