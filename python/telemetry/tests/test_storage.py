"""Проверка SQLite-хранилища: схема, каталог, прогоны, сырые сэмплы, результаты."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from stand import storage
from stand.storage import (
    connect,
    fetch_result,
    fetch_samples,
    finish_run,
    get_run,
    init_db,
    insert_bundle,
    insert_events,
    insert_result,
    insert_samples,
    journal_mode,
    list_tables,
    start_run,
    stats,
    upsert_scenarios,
)

RESULT = {
    "detectorVersion": "stage1-1.0",
    "runId": "run-1",
    "channels": {
        "G1": {"status": "VALID", "S_g1": 0.95},
        "G2": {"status": "DEGRADED", "S_g2": 0.0},
        "G3": {"status": "INSUFFICIENT"},
    },
    "aggregation": {"k": 0, "f0": 0.95, "f1": 0.95, "f2": 0.95},
    "verdicts": {
        "H_heap": {"verdict": "POTENTIAL_LEAK", "path": "G1_PRIMARY", "k": 0, "score": 0.95}
    },
    "dataQuality": {"globalStatus": "OK"},
    "stage2": {"runStage2": True, "reason": "LEAK_SUSPICION_PRELIMINARY"},
    "candidates": {
        "G2": [],
        "G3": [{"class": "byte[]", "count": 10}],
    },
}


@pytest.fixture()
def db(tmp_path: Path):
    path = tmp_path / "stand_test.db"
    conn = init_db(path)
    yield conn
    conn.close()


def test_schema_creates_expected_tables(db):
    tables = set(list_tables(db))
    expected = {
        "scenarios",
        "scenario_leak_types",
        "runs",
        "run_telemetry_raw",
        "bundle_documents",
        "detector_results",
        "detector_channels",
        "detector_candidates",
        "collection_events",
        "calibration",
    }
    assert expected.issubset(tables), expected - tables


def test_journal_mode_is_wal(db):
    assert journal_mode(db) == "wal"


def test_load_real_catalog(db, catalog):
    count = upsert_scenarios(db, catalog, catalog_version="test")
    assert count == 200
    row = db.execute("SELECT COUNT(*) FROM scenarios").fetchone()[0]
    assert row == 200
    leak_types = db.execute("SELECT COUNT(*) FROM scenario_leak_types").fetchone()[0]
    assert leak_types > 0


def test_run_lifecycle_and_raw_samples(db, catalog):
    upsert_scenarios(db, catalog)
    start_run(db, "run-1", scenario_id="LEAK_001", seed=7, host="test")
    run = get_run(db, "run-1")
    assert run["scenario_id"] == "LEAK_001"
    assert run["seed"] == 7
    assert run["status"] == "running"

    samples = [
        {"seq": 1, "t": 10.0, "heapUsedMiB": 12.5},
        {"seq": 2, "t": 11.0, "heapUsedMiB": 13.5, "note": "юникод — сохраняется"},
    ]
    assert insert_samples(db, "run-1", samples) == 2
    raw = fetch_samples(db, "run-1")
    assert len(raw) == 2
    first = json.loads(raw[0])
    assert first["heapUsedMiB"] == 12.5
    assert "note" in json.loads(raw[1])

    # Строка JSON сохраняется дословно.
    verbatim = '{"seq":3,"t":12.0,"heapUsedMiB":14.5}'
    insert_samples(db, "run-1", [verbatim])
    assert fetch_samples(db, "run-1")[2] == verbatim

    finish_run(db, "run-1", "completed", exit_code=0)
    assert get_run(db, "run-1")["status"] == "completed"


def test_insert_result_and_channels(db, catalog):
    upsert_scenarios(db, catalog)
    start_run(db, "run-1", scenario_id="LEAK_001")
    rid = insert_result(db, "run-1", RESULT)
    assert rid > 0
    row = tuple(db.execute(
        "SELECT verdict, s_g1, s_g2, k, global_status FROM detector_results WHERE run_id=?",
        ("run-1",),
    ).fetchone())
    assert row == ("POTENTIAL_LEAK", 0.95, 0.0, 0, "OK")

    channels = {
        r[0]: r[1]
        for r in db.execute(
            "SELECT channel, status FROM detector_channels WHERE run_id=?", ("run-1",)
        ).fetchall()
    }
    assert channels == {"G1": "VALID", "G2": "DEGRADED", "G3": "INSUFFICIENT"}

    candidates = [tuple(r) for r in db.execute(
        "SELECT channel FROM detector_candidates WHERE run_id=?", ("run-1",)
    ).fetchall()]
    assert candidates == [("G3",)]

    assert fetch_result(db, "run-1")["detectorVersion"] == "stage1-1.0"


def test_insert_bundle_and_events(db, catalog):
    upsert_scenarios(db, catalog)
    start_run(db, "run-1", scenario_id="LEAK_001")
    bid = insert_bundle(db, "run-1", {"runId": "run-1", "gc": []})
    assert bid > 0
    n = insert_events(
        db,
        "run-1",
        [
            {"severity": "warning", "code": "NO_OLD_OBJECT_SAMPLES", "message": "нет сэмплов", "t": 1.0},
            ("error", "RUN_FAILED", "процесс упал", 2.0),
        ],
    )
    assert n == 2
    assert db.execute("SELECT COUNT(*) FROM collection_events").fetchone()[0] == 2


def test_stats_summary(db, catalog):
    upsert_scenarios(db, catalog)
    start_run(db, "run-1", scenario_id="LEAK_001")
    finish_run(db, "run-1", "completed")
    insert_result(db, "run-1", RESULT)
    summary = stats(db)
    assert summary["journal_mode"] == "wal"
    assert summary["tables"]["scenarios"] == 200
    assert summary["tables"]["runs"] == 1
    assert summary["runs_by_status"] == {"completed": 1}
    assert summary["verdicts"] == {"POTENTIAL_LEAK": 1}


def test_foreign_keys_are_enforced(db):
    with pytest.raises(Exception):
        insert_samples(db, "missing-run", [{"seq": 1, "t": 1.0}])