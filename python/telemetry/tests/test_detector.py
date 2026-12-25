"""Проверка адаптера детектора: разбор реального и синтетического результата."""

from __future__ import annotations

from pathlib import Path

import pytest

from stand.detector import (
    build_detector_command,
    candidates,
    channels,
    parse_result,
    s_g1,
    s_g2,
    summarize_result,
    verdict,
)

SYNTHETIC = {
    "detectorVersion": "stage1-1.0",
    "runId": "r1",
    "scenarioId": "UNIT",
    "channels": {
        "G1": {"status": "VALID", "S_g1": 0.9},
        "G2": {"status": "DEGRADED", "S_g2": 0.0},
    },
    "aggregation": {"k": 1, "f0": 0.9, "f1": 0.9, "f2": 0.9},
    "verdicts": {
        "H_heap": {"verdict": "POTENTIAL_LEAK", "path": "G1_PRIMARY", "k": 1, "score": 0.9}
    },
    "dataQuality": {"globalStatus": "OK"},
    "stage2": {"runStage2": True, "reason": "LEAK_SUSPICION_PRELIMINARY"},
    "candidates": {"G2": [], "G3": []},
}


def test_summarize_synthetic_result():
    summary = summarize_result(SYNTHETIC)
    assert summary["verdict"] == "POTENTIAL_LEAK"
    assert summary["path_used"] == "G1_PRIMARY"
    assert summary["k"] == 1
    assert summary["s_g1"] == 0.9
    assert summary["s_g2"] == 0.0
    assert summary["global_status"] == "OK"
    assert summary["stage2_run"] == 1
    assert summary["stage2_reason"] == "LEAK_SUSPICION_PRELIMINARY"


def test_summarize_missing_fields_returns_none():
    summary = summarize_result({})
    assert summary["verdict"] is None
    assert summary["s_g1"] is None
    assert summary["stage2_run"] is None


def test_accessors():
    assert verdict(SYNTHETIC) == "POTENTIAL_LEAK"
    assert s_g1(SYNTHETIC) == 0.9
    assert s_g2(SYNTHETIC) == 0.0
    assert set(channels(SYNTHETIC)) == {"G1", "G2"}
    assert candidates(SYNTHETIC) == {"G2": [], "G3": []}


def test_build_command_shape():
    cmd = build_detector_command("build/classes", "bundle.json", out_path="result.json", java="java")
    assert cmd[0] == "java"
    assert "lab.detector.DetectorCli" in cmd
    assert "--bundle" in cmd and "bundle.json" in cmd
    assert "--out" in cmd and "result.json" in cmd


def test_parse_real_result_if_present(root: Path):
    path = root / "build" / "smoke_run" / "result.json"
    if not path.is_file():
        pytest.skip("нет build/smoke_run/result.json")
    result = parse_result(path)
    summary = summarize_result(result)
    assert summary["verdict"] in {
        "NO_INDICATION",
        "POTENTIAL_LEAK",
        "HIGH_SUSPICION",
        "INSUFFICIENT_DATA",
    }
    # Эталонный smoke-прогон утечки: G1 обязан дать ненулевой сигнал.
    assert summary["s_g1"] is not None
    assert summary["s_g1"] > 0.0
    assert summary["global_status"] is not None