"""Запуск Java-детектора и разбор ``result.json``.

Детектор — внешний процесс ``lab.detector.DetectorCli``. Python-слой только
запускает его и извлекает поля вердикта; логика обнаружения целиком на Java.

Важно: JSON-результат содержит ключи, различающиеся только регистром (например
``M`` и ``m``), поэтому разбираем его строго через :func:`json.loads` и никогда
не нормализуем регистр ключей.
"""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any


class DetectorError(RuntimeError):
    """Сбой запуска Java-детектора."""

    def __init__(self, message: str, *, returncode: int | None = None, stderr: str = ""):
        super().__init__(message)
        self.returncode = returncode
        self.stderr = stderr


def build_detector_command(
    classes_dir: str | Path,
    bundle_path: str | Path,
    *,
    out_path: str | Path | None = None,
    params_path: str | Path | None = None,
    calibration_path: str | Path | None = None,
    java: str = "java",
) -> list[str]:
    """Собрать командную строку ``lab.detector.DetectorCli``."""
    cmd = [
        java,
        "-cp",
        str(classes_dir),
        "lab.detector.DetectorCli",
        "--bundle",
        str(bundle_path),
    ]
    if params_path:
        cmd += ["--params", str(params_path)]
    if calibration_path:
        cmd += ["--calibration", str(calibration_path)]
    if out_path:
        cmd += ["--out", str(out_path)]
    return cmd


def run_detector(
    classes_dir: str | Path,
    bundle_path: str | Path,
    *,
    out_path: str | Path | None = None,
    params_path: str | Path | None = None,
    calibration_path: str | Path | None = None,
    java: str = "java",
    timeout_s: float | None = None,
) -> dict[str, Any]:
    """Запустить детектор и вернуть разобранный результат.

    Если ``out_path`` задан, результат берётся из записанного файла; иначе
    разбирается JSON из stdout. При ненулевом коде возврата поднимается
    :class:`DetectorError`.
    """
    cmd = build_detector_command(
        classes_dir,
        bundle_path,
        out_path=out_path,
        params_path=params_path,
        calibration_path=calibration_path,
        java=java,
    )
    proc = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout_s,
    )
    if proc.returncode != 0:
        raise DetectorError(
            f"Детектор завершился с кодом {proc.returncode}",
            returncode=proc.returncode,
            stderr=proc.stderr or "",
        )
    if out_path is not None:
        return parse_result(out_path)
    return _parse_stdout(proc.stdout)


def _parse_stdout(stdout: str) -> dict[str, Any]:
    """Выделить JSON-объект из stdout детектора.

    DetectorCli при выводе в stdout печатает только JSON, но на всякий случай
    берём от первой ``{`` до последней ``}``.
    """
    start = stdout.find("{")
    end = stdout.rfind("}")
    if start < 0 or end < 0 or end < start:
        raise DetectorError("В stdout детектора не найден JSON-объект")
    # Детектор печатает JSON с отступами; json.loads корректно съедает хвост.
    return parse_text(stdout[start : end + 1])


def parse_result(path: str | Path) -> dict[str, Any]:
    """Прочитать ``result.json`` без нормализации ключей."""
    file_path = Path(path)
    if not file_path.is_file():
        raise DetectorError(f"Файл результата не найден: {file_path}")
    with file_path.open("r", encoding="utf-8") as fh:
        return parse_text(fh.read())


def parse_text(text: str) -> dict[str, Any]:
    """Разобрать JSON-текст в словарь."""
    value = json.loads(text)
    if not isinstance(value, dict):
        raise DetectorError(f"Ожидался JSON-объект, получено {type(value).__name__}")
    return value


# ------------------------------------------------------- извлечение полей
def verdict(result: dict[str, Any]) -> Any:
    """Вердикт по куче (``verdicts.H_heap.verdict``)."""
    return _dig(result, "verdicts", "H_heap", "verdict")


def s_g1(result: dict[str, Any]) -> Any:
    """Оценка канала G1 (``channels.G1.S_g1``)."""
    return _dig(result, "channels", "G1", "S_g1")


def s_g2(result: dict[str, Any]) -> Any:
    """Оценка канала G2 (``channels.G2.S_g2``)."""
    return _dig(result, "channels", "G2", "S_g2")


def summarize_result(result: dict[str, Any]) -> dict[str, Any]:
    """Извлечь из результата агрегаты для карточки прогона в SQLite.

    Отсутствующие поля дают ``None`` (не подменяются нулём).
    """
    h_heap = _map(result.get("verdicts")).get("H_heap") if isinstance(result.get("verdicts"), dict) else None
    h_heap = h_heap if isinstance(h_heap, dict) else {}
    aggregation = _map(result.get("aggregation"))
    data_quality = _map(result.get("dataQuality"))
    stage2 = _map(result.get("stage2"))
    stage2_run = stage2.get("runStage2")
    return {
        "detector_version": result.get("detectorVersion"),
        "verdict": h_heap.get("verdict"),
        "path_used": h_heap.get("path"),
        "k": _as_int(h_heap.get("k")),
        "score": _as_float(h_heap.get("score")),
        "s_g1": _as_float(s_g1(result)),
        "s_g2": _as_float(s_g2(result)),
        "f0": _as_float(aggregation.get("f0")),
        "f1": _as_float(aggregation.get("f1")),
        "f2": _as_float(aggregation.get("f2")),
        "global_status": data_quality.get("globalStatus"),
        "stage2_run": None if stage2_run is None else int(bool(stage2_run)),
        "stage2_reason": stage2.get("reason"),
    }


def channels(result: dict[str, Any]) -> dict[str, Any]:
    """Словарь каналов (``G1``, ``G2``, ``G3``, ``H_meta``, ``H_native``)."""
    return _map(result.get("channels"))


def candidates(result: dict[str, Any]) -> dict[str, Any]:
    """Кандидаты детектора (``candidates.G2``/``G3``)."""
    return _map(result.get("candidates"))


# ---------------------------------------------------------------- утилиты
def _dig(data: Any, *keys: str) -> Any:
    current = data
    for key in keys:
        if not isinstance(current, dict):
            return None
        current = current.get(key)
    return current


def _map(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_int(value: Any) -> int | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None
