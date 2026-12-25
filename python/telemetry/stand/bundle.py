"""Модель данных телеметрии: сэмпл контрольного API и пакет ``bundle.json``.

Модуль общий для сборщика, хранилища и экспортёров. Все поля, которые в JSON
могут отсутствовать или быть ``null``, объявлены как ``Optional``: модуль
никогда не подменяет отсутствующие значения нулём.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any

# Поля сэмпла из GET /telemetry/samples (порядок совпадает с Java-ответом).
SAMPLE_FIELDS: tuple[str, ...] = (
    "seq",
    "t",
    "heapUsedMiB",
    "heapCommittedMiB",
    "heapMaxMiB",
    "nonHeapUsedMiB",
    "metaUsedMiB",
    "metaCommittedMiB",
    "metaReservedMiB",
    "metaMaxMiB",
    "threadCount",
    "gcYoungCount",
    "gcYoungMs",
    "gcFullCount",
    "gcFullMs",
    "gcCount",
    "gcTimeMs",
    "directCount",
    "directMemoryMiB",
    "mappedCount",
    "mappedMemoryMiB",
    "memCurMiB",
    "memLimitMiB",
    "anonMiB",
    "fileMiB",
    "rssMiB",
    "allocRateMiBps",
    "rps",
    "conc",
    "queue",
)

# Поля-списки пакета телеметрии (все элементы — словари).
BUNDLE_LIST_FIELDS: tuple[str, ...] = (
    "gc",
    "pauses",
    "metaspace",
    "classLoad",
    "classUnload",
    "oldSamples",
    "retention",
    "stateStats",
    "objectCount",
    "container",
    "heap",
    "load",
    "allocRate",
)

_INT_FIELDS = frozenset(
    {"seq", "threadCount", "gcYoungCount", "gcFullCount", "gcCount", "directCount", "mappedCount"}
)


@dataclass
class Sample:
    """Один сэмпл телеметрии.

    Недоступные числовые значения — ``None`` (в Java они приходят как ``null``).
    """

    seq: int | None = None
    t: float | None = None
    heapUsedMiB: float | None = None
    heapCommittedMiB: float | None = None
    heapMaxMiB: float | None = None
    nonHeapUsedMiB: float | None = None
    metaUsedMiB: float | None = None
    metaCommittedMiB: float | None = None
    metaReservedMiB: float | None = None
    metaMaxMiB: float | None = None
    threadCount: int | None = None
    gcYoungCount: int | None = None
    gcYoungMs: float | None = None
    gcFullCount: int | None = None
    gcFullMs: float | None = None
    gcCount: int | None = None
    gcTimeMs: float | None = None
    directCount: int | None = None
    directMemoryMiB: float | None = None
    mappedCount: int | None = None
    mappedMemoryMiB: float | None = None
    memCurMiB: float | None = None
    memLimitMiB: float | None = None
    anonMiB: float | None = None
    fileMiB: float | None = None
    rssMiB: float | None = None
    allocRateMiBps: float | None = None
    rps: float | None = None
    conc: float | None = None
    queue: int | None = None

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Sample":
        """Собрать сэмпл, игнорируя неизвестные и отсутствующие поля."""
        kwargs: dict[str, Any] = {}
        for name in SAMPLE_FIELDS:
            if name not in data:
                continue
            kwargs[name] = _coerce(name, data[name])
        return cls(**kwargs)

    def to_dict(self) -> dict[str, Any]:
        """Вернуть словарь со всеми полями (порядок фиксирован)."""
        return {name: getattr(self, name) for name in SAMPLE_FIELDS}


def _coerce(name: str, value: Any) -> Any:
    """Привести значение к ожидаемому типу, сохранив ``None`` как ``None``."""
    if value is None:
        return None
    try:
        if name in _INT_FIELDS:
            return int(value)
        return float(value)
    except (TypeError, ValueError):
        return None


@dataclass
class TelemetryBundle:
    """Пакет телеметрии (``bundle.json``), собранный Java-сборщиком.

    Модель «сырая»: списки хранятся как списки словарей, потому что детектор и
    экспортёры работают именно с исходной формой записей. Отсутствующие ключи
    заменяются пустыми контейнерами, но значения внутри не подменяются.
    """

    runId: str = ""
    appId: str = ""
    scenarioId: str = ""
    scenarioType: str = ""
    scenarioClass: str = ""
    expectedGrowthPattern: str = ""
    seed: int | None = None
    leakTypes: list[str] = field(default_factory=list)
    expectedMemoryDomain: list[str] = field(default_factory=list)
    recording: dict[str, Any] = field(default_factory=dict)
    sampling: dict[str, Any] = field(default_factory=dict)
    collectionWarnings: list[Any] = field(default_factory=list)
    collectionErrors: list[Any] = field(default_factory=list)
    gc: list[dict[str, Any]] = field(default_factory=list)
    pauses: list[dict[str, Any]] = field(default_factory=list)
    metaspace: list[dict[str, Any]] = field(default_factory=list)
    classLoad: list[dict[str, Any]] = field(default_factory=list)
    classUnload: list[dict[str, Any]] = field(default_factory=list)
    oldSamples: list[dict[str, Any]] = field(default_factory=list)
    retention: list[dict[str, Any]] = field(default_factory=list)
    # Диагностический ряд состояния приложения (/state): заполнение механизмов
    # и request_errors по секундам; в каналы детектора не входит.
    stateStats: list[dict[str, Any]] = field(default_factory=list)
    objectCount: list[dict[str, Any]] = field(default_factory=list)
    container: list[dict[str, Any]] = field(default_factory=list)
    heap: list[dict[str, Any]] = field(default_factory=list)
    load: list[dict[str, Any]] = field(default_factory=list)
    allocRate: list[dict[str, Any]] = field(default_factory=list)

    # --------------------------------------------------------------- разбор
    @classmethod
    def from_json(cls, data: dict[str, Any]) -> "TelemetryBundle":
        """Построить пакет из словаря (лишние ключи игнорируются)."""
        if not isinstance(data, dict):
            raise TypeError(f"TelemetryBundle.from_json ожидает dict, получено {type(data).__name__}")
        kwargs: dict[str, Any] = {}
        for f in fields(cls):
            name = f.name
            if name not in data:
                continue
            value = data[name]
            if name in BUNDLE_LIST_FIELDS:
                kwargs[name] = list(value) if isinstance(value, (list, tuple)) else []
            elif name in ("leakTypes", "expectedMemoryDomain", "collectionWarnings", "collectionErrors"):
                kwargs[name] = list(value) if isinstance(value, (list, tuple)) else []
            elif name in ("recording", "sampling"):
                kwargs[name] = dict(value) if isinstance(value, dict) else {}
            elif name == "seed":
                try:
                    kwargs[name] = None if value is None else int(value)
                except (TypeError, ValueError):
                    kwargs[name] = None
            else:
                kwargs[name] = "" if value is None else str(value)
        return cls(**kwargs)

    @classmethod
    def load(cls, path: str | Path) -> "TelemetryBundle":
        """Прочитать пакет из файла ``bundle.json``."""
        with Path(path).open("r", encoding="utf-8") as fh:
            return cls.from_json(json.load(fh))

    def to_json(self) -> dict[str, Any]:
        """Сериализовать пакет в словарь формы ``bundle.json``."""
        return {f.name: getattr(self, f.name) for f in fields(self)}

    def dump(self, path: str | Path) -> Path:
        """Записать пакет в файл (UTF-8, без ASCII-экранирования)."""
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(self.to_json(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return out

    # ----------------------------------------------------------- удобства
    def heap_series(self) -> list[tuple[float, float | None]]:
        """Пары ``(t, heapUsedMiB)`` из секции ``heap``."""
        out: list[tuple[float, float | None]] = []
        for row in self.heap:
            if not isinstance(row, dict) or "t" not in row:
                continue
            out.append((float(row["t"]), _opt_float(row.get("heapUsedMiB"))))
        return out

    def duration_sec(self) -> float | None:
        """Длительность записи из секции ``recording``."""
        return _opt_float(self.recording.get("durationSec"))


def _opt_float(value: Any) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
