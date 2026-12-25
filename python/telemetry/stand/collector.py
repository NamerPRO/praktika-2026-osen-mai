"""Запуск Java-сборщика телеметрии и разбор его артефактов.

Сборщик — внешний процесс ``lab.telemetry.Collector``: он сам опрашивает
контрольный API приложения и складывает результат в каталог ``--out``. Python-слой
не дублирует его работу, а лишь запускает и читает артефакты.

Артефакты каталога прогона: ``info.json``, ``metadata.json``,
``raw_samples.jsonl``, ``bundle.json`` и (при ``--detect``) ``result.json``.
"""

from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path
from typing import Any, Iterator

from .bundle import Sample


class CollectorError(RuntimeError):
    """Сбой запуска Java-сборщика (ненулевой код возврата и т.п.)."""

    def __init__(self, message: str, *, returncode: int | None = None, stderr: str = ""):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


# Имена артефактов и соответствующие ключи результата.
ARTIFACTS: dict[str, str] = {
    "info": "info.json",
    "metadata": "metadata.json",
    "raw_samples": "raw_samples.jsonl",
    "bundle": "bundle.json",
    "result": "result.json",
}


def build_collector_command(
    classes_dir: str | Path,
    port: int,
    out_dir: str | Path,
    run_id: str,
    duration_sec: int,
    *,
    app_id: str | None = None,
    detect: bool = True,
    jfr: str | Path | None = None,
    java: str = "java",
    host: str = "127.0.0.1",
    interval_ms: int | None = None,
) -> list[str]:
    """Собрать командную строку ``lab.telemetry.Collector``."""
    cmd = [
        java,
        "-cp",
        str(classes_dir),
        "lab.telemetry.Collector",
        "--host",
        str(host),
        "--port",
        str(int(port)),
        "--out",
        str(out_dir),
        "--run-id",
        str(run_id),
        "--duration-sec",
        str(int(duration_sec)),
        "--detect",
        "true" if detect else "false",
    ]
    if app_id:
        cmd += ["--app-id", str(app_id)]
    if jfr:
        cmd += ["--jfr", str(jfr)]
    if interval_ms:
        cmd += ["--interval-ms", str(int(interval_ms))]
    return cmd


def run_java_collector(
    classes_dir: str | Path,
    port: int,
    out_dir: str | Path,
    run_id: str,
    duration_sec: int,
    *,
    app_id: str | None = None,
    detect: bool = True,
    jfr: str | Path | None = None,
    java: str = "java",
    host: str = "127.0.0.1",
    interval_ms: int | None = None,
    timeout_s: float | None = None,
) -> dict[str, Any]:
    """Запустить Java-сборщик и вернуть пути к артефактам.

    Возвращает словарь с ключами ``info``, ``metadata``, ``raw_samples``,
    ``bundle``, ``result`` (значение — :class:`pathlib.Path` или ``None``, если
    файл не создан) и служебными ``returncode``, ``command``, ``stdout``,
    ``stderr``.

    При ненулевом коде возврата поднимается :class:`CollectorError`.
    """
    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    cmd = build_collector_command(
        classes_dir,
        port,
        out_path,
        run_id,
        duration_sec,
        app_id=app_id,
        detect=detect,
        jfr=jfr,
        java=java,
        host=host,
        interval_ms=interval_ms,
    )
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
    )
    result: dict[str, Any] = {
        "command": cmd,
        "returncode": proc.returncode,
        "stdout": proc.stdout,
        "stderr": proc.stderr,
        "out_dir": out_path,
    }
    for key, filename in ARTIFACTS.items():
        path = out_path / filename
        result[key] = path if path.is_file() else None
    if proc.returncode != 0:
        raise CollectorError(
            f"Сборщик завершился с кодом {proc.returncode}",
            returncode=proc.returncode,
            stderr=proc.stderr or "",
        )
    return result


# ------------------------------------------------------------------- разбор
def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    """Прочитать JSONL-файл в список словарей (пустые строки пропускаются)."""
    items: list[dict[str, Any]] = []
    file_path = Path(path)
    if not file_path.is_file():
        return items
    with file_path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            value = json.loads(line)
            if isinstance(value, dict):
                items.append(value)
    return items


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    with path.open("r", encoding="utf-8") as fh:
        value = json.load(fh)
    return value if isinstance(value, dict) else None


def load_run_artifacts(out_dir: str | Path) -> dict[str, Any]:
    """Прочитать все артефакты каталога прогона.

    Отсутствующие файлы дают ``None`` (для JSON) или пустой список
    (для ``raw_samples``) — это не ошибка: например, ``result.json`` есть только
    при ``--detect``.
    """
    base = Path(out_dir)
    return {
        "dir": base,
        "info": _read_json(base / ARTIFACTS["info"]),
        "metadata": _read_json(base / ARTIFACTS["metadata"]),
        "bundle": _read_json(base / ARTIFACTS["bundle"]),
        "result": _read_json(base / ARTIFACTS["result"]),
        "raw_samples": read_jsonl(base / ARTIFACTS["raw_samples"]),
        "paths": {key: (base / name) for key, name in ARTIFACTS.items()},
    }


# ------------------------------------------------------ чистый Python-опрос
def poll_samples(
    client: Any,
    interval_ms: int,
    duration_sec: float,
    since: int = 0,
) -> Iterator[dict[str, Any]]:
    """Опрашивать ``/telemetry/samples`` и отдавать новые сэмплы.

    Генератор для тестов и будущего использования: он не знает про JVM и просто
    вызывает :meth:`ControlClient.samples`. Курсор ``since`` продвигается по
    максимальному полученному ``seq``.

    >>> for s in poll_samples(client, 1000, 10):  # doctest: +SKIP
    ...     ...
    """
    interval_s = max(0.0, interval_ms / 1000.0)
    deadline = time.monotonic() + float(duration_sec)
    cursor = int(since)
    while True:
        for raw in client.samples(since=cursor):
            seq = raw.get("seq")
            if isinstance(seq, int) and seq > cursor:
                cursor = seq
            yield raw
        if time.monotonic() >= deadline:
            return
        if interval_s > 0:
            time.sleep(interval_s)


def samples_as_models(samples: list[dict[str, Any]]) -> list[Sample]:
    """Преобразовать сырые словари сэмплов в :class:`~stand.bundle.Sample`."""
    return [Sample.from_dict(s) for s in samples]
