"""Проверка модели пакета телеметрии ``TelemetryBundle``."""

from __future__ import annotations

from pathlib import Path

from stand.bundle import Sample, TelemetryBundle


def test_from_json_tolerates_missing_fields():
    bundle = TelemetryBundle.from_json({"runId": "r1"})
    assert bundle.runId == "r1"
    assert bundle.gc == []
    assert bundle.recording == {}
    assert bundle.scenarioId == ""


def test_from_json_rejects_non_dict():
    try:
        TelemetryBundle.from_json([])  # type: ignore[arg-type]
    except TypeError:
        return
    raise AssertionError("ожидался TypeError")


def test_round_trip_preserves_lists():
    payload = {
        "runId": "run-x",
        "scenarioId": "LEAK_001",
        "seed": 17,
        "leakTypes": ["DIY Cache"],
        "recording": {"startSec": 1.0, "endSec": 61.0, "durationSec": 60.0},
        "gc": [{"t": 2.0, "gcId": 1, "when": "After GC", "heapUsedMiB": 100.5}],
        "heap": [{"t": 2.0, "heapUsedMiB": 100.5, "threadCount": 12}],
        "collectionWarnings": ["NO_OLD_OBJECT_SAMPLES"],
        "collectionErrors": [],
    }
    bundle = TelemetryBundle.from_json(payload)
    assert bundle.seed == 17
    assert bundle.leakTypes == ["DIY Cache"]
    assert bundle.gc[0]["heapUsedMiB"] == 100.5
    back = bundle.to_json()
    assert back["runId"] == "run-x"
    assert back["gc"] == payload["gc"]
    assert back["recording"] == payload["recording"]


def test_heap_series_extracts_pairs():
    bundle = TelemetryBundle.from_json(
        {"heap": [{"t": 1.0, "heapUsedMiB": 10.0}, {"t": 2.0, "heapUsedMiB": None}]}
    )
    assert bundle.heap_series() == [(1.0, 10.0), (2.0, None)]


def test_sample_round_trip_and_null_handling():
    sample = Sample.from_dict(
        {"seq": 3, "t": 12.5, "heapUsedMiB": 64.0, "memLimitMiB": None, "threadCount": 8}
    )
    assert sample.seq == 3
    assert sample.heapUsedMiB == 64.0
    assert sample.memLimitMiB is None
    assert sample.threadCount == 8
    assert sample.to_dict()["seq"] == 3


def test_load_real_bundle_if_present(root: Path):
    path = root / "build" / "smoke_run" / "bundle.json"
    if not path.is_file():
        import pytest

        pytest.skip("нет build/smoke_run/bundle.json")
    bundle = TelemetryBundle.load(path)
    assert bundle.runId
    assert bundle.scenarioId
    assert bundle.recording.get("startSec") is not None