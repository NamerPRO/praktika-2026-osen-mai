"""Выгрузка данных из SQLite в CSV/JSONL/Parquet.

Parquet — опциональная зависимость: если ``pyarrow`` не установлен, модуль
поднимает :class:`ParquetUnavailable` и НИЧЕГО не пишет (никаких поддельных
файлов). Остальные форматы работают на стандартной библиотеке.
"""

from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any, Iterable, Sequence

from .storage import connect

SUPPORTED_FORMATS = ("csv", "jsonl", "parquet")


class ExportError(RuntimeError):
    """Ошибка выгрузки (неизвестная таблица, формат и т.п.)."""


class ParquetUnavailable(ExportError):
    """Parquet-выгрузка недоступна: не установлен ``pyarrow``."""


def _resolve_sql(conn: sqlite3.Connection, table_or_query: str) -> str:
    """Превратить имя таблицы или готовый SQL в запрос ``SELECT``.

    Строка считается SQL, если содержит пробелы или слово ``select``.
    """
    text = table_or_query.strip()
    if not text:
        raise ExportError("Пустой запрос/таблица")
    lowered = text.lower()
    if " " in text or "\n" in text or lowered.startswith("select"):
        return text
    exists = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type IN ('table','view') AND name = ?", (text,)
    ).fetchone()
    if not exists:
        raise ExportError(f"Таблица не найдена: {text}")
    return f'SELECT * FROM "{text}"'


def _open(db_path: str | Path) -> sqlite3.Connection:
    return connect(db_path)


def export_jsonl(
    db_path: str | Path,
    out: str | Path,
    table_or_query: str,
    *,
    params: Sequence[Any] | None = None,
) -> Path:
    """Выгрузить строки запроса в JSONL (по объекту на строку)."""
    conn = _open(db_path)
    try:
        sql = _resolve_sql(conn, table_or_query)
        cursor = conn.execute(sql, tuple(params or ()))
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
    finally:
        conn.close()
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8") as fh:
        for row in rows:
            record = {col: row[i] for i, col in enumerate(columns)}
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")
    return out_path


def export_csv(
    db_path: str | Path,
    out: str | Path,
    sql: str,
    *,
    params: Sequence[Any] | None = None,
) -> Path:
    """Выгрузить строки запроса в CSV (заголовок из описания курсора)."""
    conn = _open(db_path)
    try:
        query = _resolve_sql(conn, sql)
        cursor = conn.execute(query, tuple(params or ()))
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
    finally:
        conn.close()
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([row[i] for i in range(len(columns))])
    return out_path


def export_parquet(
    db_path: str | Path,
    out: str | Path,
    sql: str,
    *,
    params: Sequence[Any] | None = None,
) -> Path:
    """Выгрузить строки запроса в Parquet через ``pyarrow``.

    Если ``pyarrow`` не установлен — поднимается :class:`ParquetUnavailable`.
    """
    try:
        import pyarrow as pa  # noqa: PLC0415 - импорт опционален
        import pyarrow.parquet as pq  # noqa: PLC0415
    except ImportError as exc:
        raise ParquetUnavailable(
            "Parquet недоступен: не установлен pyarrow (pip install pyarrow)"
        ) from exc

    conn = _open(db_path)
    try:
        query = _resolve_sql(conn, sql)
        cursor = conn.execute(query, tuple(params or ()))
        columns = [d[0] for d in cursor.description]
        rows = cursor.fetchall()
    finally:
        conn.close()
    data = {col: [row[i] for row in rows] for i, col in enumerate(columns)}
    table = pa.table(data)
    out_path = Path(out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(table, out_path)
    return out_path


# Логические выгрузки прогона: (имя, SQL, нужен ли run_id).
_RUN_EXPORTS: tuple[tuple[str, str], ...] = (
    ("run", "SELECT * FROM runs WHERE run_id = ?"),
    ("samples", "SELECT * FROM run_telemetry_raw WHERE run_id = ? ORDER BY seq"),
    ("detector_results", "SELECT * FROM detector_results WHERE run_id = ? ORDER BY id"),
    ("detector_channels", "SELECT * FROM detector_channels WHERE run_id = ?"),
    ("detector_candidates", "SELECT * FROM detector_candidates WHERE run_id = ?"),
    ("collection_events", "SELECT * FROM collection_events WHERE run_id = ? ORDER BY id"),
    ("bundle_documents", "SELECT * FROM bundle_documents WHERE run_id = ?"),
)


def export_run(
    db_path: str | Path,
    run_id: str,
    out_dir: str | Path,
    formats: Iterable[str] = ("csv", "jsonl"),
) -> dict[str, list[Path]]:
    """Выгрузить все таблицы одного прогона в указанных форматах.

    Возвращает словарь ``{имя_логической_таблицы: [пути файлов]}``.
    """
    wanted = [f.strip().lower() for f in formats if f and f.strip()]
    for fmt in wanted:
        if fmt not in SUPPORTED_FORMATS:
            raise ExportError(f"Неизвестный формат: {fmt} (доступны: {', '.join(SUPPORTED_FORMATS)})")

    out_root = Path(out_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    written: dict[str, list[Path]] = {}
    for name, sql in _RUN_EXPORTS:
        paths: list[Path] = []
        for fmt in wanted:
            if fmt == "csv":
                paths.append(export_csv(db_path, out_root / f"{name}.csv", sql, params=(run_id,)))
            elif fmt == "jsonl":
                paths.append(export_jsonl(db_path, out_root / f"{name}.jsonl", sql, params=(run_id,)))
            elif fmt == "parquet":
                paths.append(
                    export_parquet(db_path, out_root / f"{name}.parquet", sql, params=(run_id,))
                )
        written[name] = paths
    return written


def parquet_available() -> bool:
    """Установлен ли ``pyarrow`` (проверка без исключений)."""
    try:
        import pyarrow  # noqa: F401,PLC0415
    except ImportError:
        return False
    return True
