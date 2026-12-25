"""Проверка выгрузки данных (CSV/JSONL/Parquet с деградацией)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from stand.export import (
    ParquetUnavailable,
    export_csv,
    export_jsonl,
    export_run,
    parquet_available,
)
from stand.storage import init_db, insert_result, insert_samples, start_run, upsert_scenarios

RESULT = {
    "detectorVersion": "stage1-1.0",
    "channels": {"G1": {"status": "VALID"}},
    "aggregation": {"k": 0, "f0": 0.9},
    "verdicts": {"H_heap": {"verdict": "POTENTIAL_LEAK", "path": "G1_PRIMARY", "k": 0, "score": 0.9}},
    "dataQuality": {"globalStatus": "OK"},
    "stage2": {"runStage2": True, "reason": "LEAK_SUSPICION_PRELIMINARY"},
}


@pytest.fixture()
def populated_db(tmp_path: Path, catalog):
    path = tmp_path / "export.db"
    conn = init_db(path)
    upsert_scenarios(conn, catalog)
    start_run(conn, "run-1", scenario_id="LEAK_001")
    insert_samples(
        conn,
        "run-1",
        [{"seq": 1, "t": 10.0, "heapUsedMiB": 11.0}, {"seq": 2, "t": 11.0, "heapUsedMiB": 12.0}],
    )
    insert_result(conn, "run-1", RESULT)
    conn.close()
    return path


def test_export_jsonl(populated_db, tmp_path: Path):
    out = export_jsonl(populated_db, tmp_path / "samples.jsonl", "run_telemetry_raw")
    lines = out.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    obj = json.loads(lines[0])
    assert "sample_json" in obj


def test_export_csv(populated_db, tmp_path: Path):
    out = export_csv(
        populated_db,
        tmp_path / "runs.csv",
        "SELECT run_id, scenario_id, status FROM runs",
    )
    rows = list(csv.reader(out.read_text(encoding="utf-8").splitlines()))
    assert rows[0] == ["run_id", "scenario_id", "status"]
    assert rows[1][0] == "run-1"


def test_export_run_writes_all_logical_tables(populated_db, tmp_path: Path):
    written = export_run(populated_db, "run-1", tmp_path / "out", formats=("csv", "jsonl"))
    assert set(written) == {
        "run",
        "samples",
        "detector_results",
        "detector_channels",
        "detector_candidates",
        "collection_events",
        "bundle_documents",
    }
    for name, paths in written.items():
        assert len(paths) == 2, name
        for path in paths:
            assert path.is_file(), path
    assert (tmp_path / "out" / "samples.csv").stat().st_size > 0


def test_export_unknown_format_rejected(populated_db, tmp_path: Path):
    with pytest.raises(Exception):
        export_run(populated_db, "run-1", tmp_path / "x", formats=("xml",))


def test_parquet_degrades_honestly(populated_db, tmp_path: Path):
    if parquet_available():
        from stand.export import export_parquet

        out = export_parquet(populated_db, tmp_path / "runs.parquet", "runs")
        assert out.is_file() and out.stat().st_size > 0
    else:
        from stand.export import export_parquet

        with pytest.raises(ParquetUnavailable):
            export_parquet(populated_db, tmp_path / "runs.parquet", "runs")