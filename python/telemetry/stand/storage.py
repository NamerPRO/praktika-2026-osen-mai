"""Хранилище прогонов в SQLite.

Схема лежит рядом в ``schema.sql``. Ключевые принципы:

* сырые сэмплы телеметрии сохраняются дословно (TEXT с исходным JSON);
* результирующие документы (bundle/result) пишутся целиком вместе с ``sha256``;
* агрегаты детектора дублируются в колонки ради быстрых запросов, но полный JSON
  остаётся в ``result_json``.

Соединение работает в режиме WAL.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

from .catalog import Scenario
from .bundle import TelemetryBundle
from .detector import summarize_result

SCHEMA_PATH = Path(__file__).with_name("schema.sql")

# Ожидаемый набор таблиц — используется для диагностики в CLI и тестах.
EXPECTED_TABLES: tuple[str, ...] = (
    "scenarios",
    "scenario_leak_types",
    "runs",
    "run_telemetry_raw",
    "bundle_documents",
    "detector_results",
    "detector_channels",
    "detector_candidates",
    "detector_documents",
    "collection_events",
    "calibration",
)


class StorageError(RuntimeError):
    """Ошибка работы с хранилищем."""


def utcnow_iso() -> str:
    """Текущее время в формате ISO-8601 UTC (секундная точность)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: str | Path) -> str | None:
    """SHA-256 файла или ``None``, если файла нет."""
    file_path = Path(path)
    if not file_path.is_file():
        return None
    digest = hashlib.sha256()
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    """SHA-256 строки в UTF-8."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ------------------------------------------------------------- подключение
def connect(path: str | Path) -> sqlite3.Connection:
    """Открыть соединение с БД: WAL, внешние ключи, ``Row``-фабрика."""
    db_path = Path(path)
    if db_path.parent and str(db_path.parent) not in ("", "."):
        db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db(path: str | Path, schema_path: str | Path = SCHEMA_PATH) -> sqlite3.Connection:
    """Создать (или дополнить) БД по ``schema.sql`` и вернуть соединение."""
    sql = Path(schema_path).read_text(encoding="utf-8")
    conn = connect(path)
    conn.executescript(sql)
    conn.commit()
    return conn


def list_tables(conn: sqlite3.Connection) -> list[str]:
    """Имена пользовательских таблиц БД."""
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
    ).fetchall()
    return [r[0] for r in rows]


def journal_mode(conn: sqlite3.Connection) -> str:
    """Текущий режим журнала (ожидается ``wal``)."""
    return str(conn.execute("PRAGMA journal_mode").fetchone()[0]).lower()


# ---------------------------------------------------------------- каталог
def upsert_scenarios(
    conn: sqlite3.Connection,
    scenarios: Iterable[Scenario],
    catalog_version: str | None = None,
) -> int:
    """Вставить/обновить сценарии и их типы утечек. Возвращает число сценариев."""
    count = 0
    for scenario in scenarios:
        metadata_json = json.dumps(scenario.to_dict(), ensure_ascii=False)
        conn.execute(
            """
            INSERT INTO scenarios (
                scenario_id, scenario_type, scenario_class, entrypoint, description,
                combination, expected_growth_pattern, metadata_json, catalog_version
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(scenario_id) DO UPDATE SET
                scenario_type=excluded.scenario_type,
                scenario_class=excluded.scenario_class,
                entrypoint=excluded.entrypoint,
                description=excluded.description,
                combination=excluded.combination,
                expected_growth_pattern=excluded.expected_growth_pattern,
                metadata_json=excluded.metadata_json,
                catalog_version=excluded.catalog_version
            """,
            (
                scenario.scenario_id,
                scenario.scenario_type,
                scenario.scenario_class,
                scenario.entrypoint,
                scenario.description,
                scenario.combination,
                scenario.expected_growth_pattern,
                metadata_json,
                catalog_version,
            ),
        )
        conn.execute(
            "DELETE FROM scenario_leak_types WHERE scenario_id = ?", (scenario.scenario_id,)
        )
        for leak_type in scenario.leak_types:
            conn.execute(
                "INSERT OR IGNORE INTO scenario_leak_types (scenario_id, leak_type) VALUES (?, ?)",
                (scenario.scenario_id, str(leak_type)),
            )
        count += 1
    conn.commit()
    return count


def link_catalog(
    conn: sqlite3.Connection,
    scenarios: Iterable[Scenario],
    catalog_version: str | None = None,
) -> int:
    """Связывание прогонов с каталогом: синоним :func:`upsert_scenarios`."""
    return upsert_scenarios(conn, scenarios, catalog_version)


# ----------------------------------------------------------------- прогоны
def start_run(
    conn: sqlite3.Connection,
    run_id: str,
    *,
    scenario_id: str | None = None,
    block_id: str | None = None,
    app_id: str | None = None,
    started_at: str | None = None,
    status: str = "running",
    seed: int | None = None,
    host: str | None = None,
    container: str | None = None,
    image: str | None = None,
    notes: str | None = None,
) -> None:
    """Создать (или пересоздать) запись прогона."""
    conn.execute(
        """
        INSERT INTO runs (
            run_id, scenario_id, block_id, app_id, started_at, status, seed,
            host, container, image, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(run_id) DO UPDATE SET
            scenario_id=excluded.scenario_id,
            block_id=excluded.block_id,
            app_id=excluded.app_id,
            started_at=excluded.started_at,
            status=excluded.status,
            seed=excluded.seed,
            host=excluded.host,
            container=excluded.container,
            image=excluded.image,
            notes=excluded.notes
        """,
        (
            run_id,
            scenario_id,
            block_id,
            app_id or scenario_id,
            started_at or utcnow_iso(),
            status,
            seed,
            host,
            container,
            image,
            notes,
        ),
    )
    conn.commit()


def finish_run(
    conn: sqlite3.Connection,
    run_id: str,
    status: str,
    *,
    finished_at: str | None = None,
    exit_code: int | None = None,
    notes: str | None = None,
) -> None:
    """Завершить прогон: статус, время окончания, код возврата."""
    fields = ["finished_at = ?", "status = ?"]
    params: list[Any] = [finished_at or utcnow_iso(), status]
    if exit_code is not None:
        fields.append("exit_code = ?")
        params.append(int(exit_code))
    if notes is not None:
        fields.append("notes = ?")
        params.append(notes)
    params.append(run_id)
    conn.execute(f"UPDATE runs SET {', '.join(fields)} WHERE run_id = ?", params)
    conn.commit()


# ------------------------------------------------------------------ сэмплы
def insert_samples(
    conn: sqlite3.Connection, run_id: str, samples: Iterable[Any]
) -> int:
    """Вставить сырые сэмплы.

    Элемент может быть словарём (сериализуется) или уже готовой строкой JSON
    (сохраняется дословно, без изменения). Возвращает число вставленных строк.
    """
    rows: list[tuple[Any, ...]] = []
    for sample in samples:
        if isinstance(sample, str):
            text = sample
            try:
                parsed = json.loads(sample)
            except json.JSONDecodeError:
                parsed = {}
        elif isinstance(sample, dict):
            text = json.dumps(sample, ensure_ascii=False, separators=(",", ":"))
            parsed = sample
        else:
            raise StorageError(f"Неподдерживаемый тип сэмпла: {type(sample).__name__}")
        seq = parsed.get("seq") if isinstance(parsed, dict) else None
        t = parsed.get("t") if isinstance(parsed, dict) else None
        rows.append((run_id, seq, t, text))
    conn.executemany(
        "INSERT INTO run_telemetry_raw (run_id, seq, t, sample_json) VALUES (?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)


# ------------------------------------------------------------------ пакет
def insert_bundle(
    conn: sqlite3.Connection,
    run_id: str,
    bundle: TelemetryBundle | dict[str, Any] | str | Path,
    sha: str | None = None,
    *,
    path: str | Path | None = None,
) -> int:
    """Сохранить документ пакета телеметрии.

    ``bundle`` может быть моделью, словарём, путём к файлу или текстом JSON.
    Возвращает ``id`` записи.
    """
    if isinstance(bundle, (str, Path)) and Path(str(bundle)).is_file():
        file_path = Path(str(bundle))
        text = file_path.read_text(encoding="utf-8")
        path = path or file_path
    elif isinstance(bundle, TelemetryBundle):
        text = json.dumps(bundle.to_json(), ensure_ascii=False)
    elif isinstance(bundle, dict):
        text = json.dumps(bundle, ensure_ascii=False)
    else:
        text = str(bundle)
    digest = sha or sha256_text(text)
    cur = conn.execute(
        """
        INSERT INTO bundle_documents (run_id, path, sha256, bytes, captured_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (run_id, None if path is None else str(path), digest, len(text.encode("utf-8")), utcnow_iso()),
    )
    conn.commit()
    return int(cur.lastrowid)


# ------------------------------------------------------------------ детектор
def insert_result(conn: sqlite3.Connection, run_id: str, result: dict[str, Any]) -> int:
    """Сохранить результат детектора: агрегаты, каналы, кандидаты, калибровку."""
    if not isinstance(result, dict):
        raise StorageError("Результат детектора должен быть словарём")
    summary = summarize_result(result)
    text = json.dumps(result, ensure_ascii=False)
    cur = conn.execute(
        """
        INSERT INTO detector_results (
            run_id, detector_version, verdict, path_used, k, score, s_g1, s_g2,
            f0, f1, f2, global_status, stage2_run, stage2_reason, result_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            run_id,
            summary["detector_version"],
            summary["verdict"],
            summary["path_used"],
            summary["k"],
            summary["score"],
            summary["s_g1"],
            summary["s_g2"],
            summary["f0"],
            summary["f1"],
            summary["f2"],
            summary["global_status"],
            summary["stage2_run"],
            summary["stage2_reason"],
            text,
            utcnow_iso(),
        ),
    )
    result_id = int(cur.lastrowid)

    # Каналы.
    channels = result.get("channels")
    if isinstance(channels, dict):
        for name, payload in channels.items():
            status = payload.get("status") if isinstance(payload, dict) else None
            conn.execute(
                """
                INSERT INTO detector_channels (run_id, channel, status, payload_json)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(run_id, channel) DO UPDATE SET
                    status=excluded.status, payload_json=excluded.payload_json
                """,
                (run_id, str(name), status, json.dumps(payload, ensure_ascii=False)),
            )

    # Кандидаты G2/G3.
    candidates = result.get("candidates")
    if isinstance(candidates, dict):
        for channel, items in candidates.items():
            if not isinstance(items, list):
                continue
            for item in items:
                conn.execute(
                    """
                    INSERT INTO detector_candidates (run_id, channel, object_class, metric_json)
                    VALUES (?, ?, ?, ?)
                    """,
                    (
                        run_id,
                        str(channel),
                        _candidate_class(item),
                        json.dumps(item, ensure_ascii=False),
                    ),
                )

    # Калибровка (если есть).
    calibration = result.get("calibration")
    if isinstance(calibration, dict) and calibration:
        upsert_calibration(conn, f"run:{run_id}", calibration, notes="из result.json")

    conn.commit()
    return result_id


def record_detector_document(
    conn: sqlite3.Connection, run_id: str, path: str | Path | None = None, text: str | None = None
) -> int:
    """Сохранить документ результата детектора (файл или текст)."""
    if text is None:
        if path is None:
            raise StorageError("Нужен либо path, либо text")
        file_path = Path(path)
        text = file_path.read_text(encoding="utf-8")
    digest = sha256_text(text)
    cur = conn.execute(
        "INSERT INTO detector_documents (run_id, path, sha256, bytes) VALUES (?, ?, ?, ?)",
        (run_id, None if path is None else str(path), digest, len(text.encode("utf-8"))),
    )
    conn.commit()
    return int(cur.lastrowid)


def insert_calibration(
    conn: sqlite3.Connection,
    name: str,
    payload: dict[str, Any] | str,
    *,
    notes: str | None = None,
) -> None:
    """Алиас :func:`upsert_calibration` (для читаемости вызывающего кода)."""
    upsert_calibration(conn, name, payload, notes=notes)


def upsert_calibration(
    conn: sqlite3.Connection,
    name: str,
    payload: dict[str, Any] | str,
    *,
    notes: str | None = None,
) -> None:
    """Вставить/обновить запись калибровки."""
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    conn.execute(
        """
        INSERT INTO calibration (name, payload_json, sha256, created_at, notes)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(name) DO UPDATE SET
            payload_json=excluded.payload_json,
            sha256=excluded.sha256,
            created_at=excluded.created_at,
            notes=excluded.notes
        """,
        (name, text, sha256_text(text), utcnow_iso(), notes),
    )
    conn.commit()


# ---------------------------------------------------------------- события
def insert_events(conn: sqlite3.Connection, run_id: str, events: Iterable[Any]) -> int:
    """Записать события сбора/прогона.

    Элемент — словарь с ключами ``severity``, ``code``, ``message``, ``t``
    или кортеж ``(severity, code, message, t)``.
    """
    rows: list[tuple[Any, ...]] = []
    for event in events:
        if isinstance(event, dict):
            rows.append(
                (
                    run_id,
                    event.get("severity"),
                    event.get("code"),
                    event.get("message"),
                    event.get("t"),
                )
            )
        elif isinstance(event, (tuple, list)):
            padded = list(event) + [None] * (4 - len(event))
            rows.append((run_id, padded[0], padded[1], padded[2], padded[3]))
        else:
            raise StorageError(f"Неподдерживаемый тип события: {type(event).__name__}")
    conn.executemany(
        "INSERT INTO collection_events (run_id, severity, code, message, t) VALUES (?, ?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return len(rows)


# ------------------------------------------------------------- статистика
def stats(conn: sqlite3.Connection) -> dict[str, Any]:
    """Сводка по содержимому БД (для ``stand.cli db stats``)."""
    out: dict[str, Any] = {"tables": {}, "journal_mode": journal_mode(conn)}
    for table in EXPECTED_TABLES:
        try:
            count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        except sqlite3.Error:
            count = None
        out["tables"][table] = count
    # Разбивка прогонов по статусу и вердикту.
    out["runs_by_status"] = {
        r[0]: r[1]
        for r in conn.execute("SELECT status, COUNT(*) FROM runs GROUP BY status").fetchall()
    }
    out["verdicts"] = {
        r[0]: r[1]
        for r in conn.execute(
            "SELECT verdict, COUNT(*) FROM detector_results GROUP BY verdict"
        ).fetchall()
    }
    return out


# ------------------------------------------------------------- выборки
def get_run(conn: sqlite3.Connection, run_id: str) -> dict[str, Any] | None:
    """Запись прогона как словарь."""
    row = conn.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,)).fetchone()
    return dict(row) if row else None


def fetch_samples(conn: sqlite3.Connection, run_id: str) -> list[str]:
    """Сырые JSON-строки сэмплов прогона (в порядке ``seq``)."""
    rows = conn.execute(
        "SELECT sample_json FROM run_telemetry_raw WHERE run_id = ? ORDER BY id", (run_id,)
    ).fetchall()
    return [r[0] for r in rows]


def fetch_result(conn: sqlite3.Connection, run_id: str) -> dict[str, Any] | None:
    """Последний результат детектора прогона (разобранный JSON)."""
    row = conn.execute(
        "SELECT result_json FROM detector_results WHERE run_id = ? ORDER BY id DESC LIMIT 1",
        (run_id,),
    ).fetchone()
    return json.loads(row[0]) if row else None


def _candidate_class(item: Any) -> str | None:
    """Извлечь имя класса объекта из кандидата (ключи варьируются)."""
    if not isinstance(item, dict):
        return None
    for key in ("objectClass", "object_class", "class", "className", "klass", "label"):
        value = item.get(key)
        if isinstance(value, str) and value:
            return value
    return None


__all__: Sequence[str] = (
    "init_db",
    "connect",
    "upsert_scenarios",
    "link_catalog",
    "start_run",
    "finish_run",
    "insert_samples",
    "insert_bundle",
    "insert_result",
    "insert_events",
    "insert_calibration",
    "upsert_calibration",
    "record_detector_document",
    "stats",
    "get_run",
    "fetch_samples",
    "fetch_result",
    "sha256_file",
    "sha256_text",
)
