"""Чтение каталога сценариев стенда LEAKLAB.

Источники данных:

* ``<root>/catalog/index.json`` — плоский массив объектов (по одному на сценарий);
* ``<root>/catalog/scenarios/<scenario_id>.yaml`` — расширенное описание сценария.

Модуль намеренно не зависит от структуры Java-кода: он лишь читает уже
сгенерированный каталог.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, fields
from pathlib import Path
from typing import Any, Iterable

import yaml

# Тип сценария, который считается «утечкой». Отдельный тип
# ``resource_exhaustion`` тоже относится к «плохим» сценариям: он исчерпывает
# ресурс, а не является корректным поведением.
LEAK_SCENARIO_TYPES = frozenset({"leak", "resource_exhaustion"})
BENIGN_SCENARIO_TYPE = "benign"

# Поля описания сценария (из YAML). Порядок фиксирован, чтобы dataclass был
# предсказуем.
_SCENARIO_FIELDS = (
    "scenario_id",
    "scenario_type",
    "scenario_class",
    "entrypoint",
    "leak_types",
    "description",
    "expected_behavior",
    "expected_memory_domain",
    "expected_growth_pattern",
    "expected_detection_characteristics",
    "retention_mechanism",
    "classification_rationale",
    "combination",
    "parameters",
    "load",
    "profile",
    "mechanisms",
    "seed",
)


class CatalogError(RuntimeError):
    """Ошибка чтения или целостности каталога."""


@dataclass
class Scenario:
    """Описание одного сценария.

    Объединяет поля ``index.json`` и ``scenarios/<ID>.yaml``. Отсутствующие поля
    остаются ``None``/пустыми, а не выдумываются.
    """

    scenario_id: str
    scenario_type: str = ""
    scenario_class: str = ""
    entrypoint: str = ""
    leak_types: list[str] = field(default_factory=list)
    description: str = ""
    expected_behavior: str = ""
    expected_memory_domain: list[str] = field(default_factory=list)
    expected_growth_pattern: str = ""
    expected_detection_characteristics: str = ""
    retention_mechanism: str = ""
    classification_rationale: str = ""
    combination: str = ""
    parameters: dict[str, Any] = field(default_factory=dict)
    load: dict[str, Any] = field(default_factory=dict)
    profile: str = ""
    mechanisms: list[str] = field(default_factory=list)
    seed: int | None = None
    # Источник, из которого собрано описание (для отладки/трассируемости).
    source: str = "index"

    # -------------------------------------------------------------- удобства
    @property
    def base_rps(self) -> float | None:
        """Базовый RPS нагрузки (из ``load.base_rps``)."""
        return _as_float(self.load.get("base_rps"))

    @property
    def base_concurrency(self) -> float | None:
        """Базовая конкурентность (из ``load.base_concurrency``)."""
        return _as_float(self.load.get("base_concurrency"))

    @property
    def growth(self) -> str:
        """Псевдоним ``expected_growth_pattern`` (ключ ``growth`` в index.json)."""
        return self.expected_growth_pattern

    @property
    def is_leak(self) -> bool:
        return is_leak(self)

    @property
    def is_benign(self) -> bool:
        return is_benign(self)

    def to_index_dict(self) -> dict[str, Any]:
        """Представление в форме записи ``catalog/index.json``."""
        return {
            "scenario_id": self.scenario_id,
            "entrypoint": self.entrypoint,
            "scenario_type": self.scenario_type,
            "scenario_class": self.scenario_class,
            "leak_types": list(self.leak_types),
            "expected_memory_domain": list(self.expected_memory_domain),
            "growth": self.expected_growth_pattern,
            "combination": self.combination,
            "description": self.description,
        }

    def to_dict(self) -> dict[str, Any]:
        """Полный словарь по полям dataclass."""
        return {f.name: getattr(self, f.name) for f in fields(self)}


# ------------------------------------------------------------------ предикаты
def is_leak(scenario: Scenario) -> bool:
    """Является ли сценарий «плохим» (утечка или исчерпание ресурса)."""
    return str(scenario.scenario_type).lower() in LEAK_SCENARIO_TYPES


def is_benign(scenario: Scenario) -> bool:
    """Является ли сценарий корректным (эталонным) поведением."""
    return str(scenario.scenario_type).lower() == BENIGN_SCENARIO_TYPE


# ------------------------------------------------------------------- чтение
def _as_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _clean_str(value: Any) -> str:
    return "" if value is None else str(value)


def _clean_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _clean_map(value: Any) -> dict:
    if isinstance(value, dict):
        return dict(value)
    return {}


def _scenario_from_mapping(data: dict[str, Any], source: str) -> Scenario:
    """Аккуратно собрать :class:`Scenario` из произвольного словаря."""
    known = {f for f in _SCENARIO_FIELDS}
    kwargs: dict[str, Any] = {}
    kwargs["scenario_id"] = _clean_str(data.get("scenario_id"))
    for name in known - {"scenario_id"}:
        if name not in data:
            continue
        value = data[name]
        if name in ("leak_types", "expected_memory_domain", "mechanisms"):
            kwargs[name] = _clean_list(value)
        elif name in ("parameters", "load"):
            kwargs[name] = _clean_map(value)
        elif name == "seed":
            try:
                kwargs[name] = None if value is None else int(value)
            except (TypeError, ValueError):
                kwargs[name] = None
        else:
            kwargs[name] = _clean_str(value)
    # index.json использует ключ `growth` вместо `expected_growth_pattern`.
    if "expected_growth_pattern" not in kwargs and data.get("growth") is not None:
        kwargs["expected_growth_pattern"] = _clean_str(data.get("growth"))
    kwargs["source"] = source
    return Scenario(**kwargs)


def read_scenario(root: str | Path, scenario_id: str) -> Scenario:
    """Прочитать один сценарий из ``catalog/scenarios/<ID>.yaml``."""
    root_path = Path(root)
    path = root_path / "catalog" / "scenarios" / f"{scenario_id}.yaml"
    if not path.is_file():
        raise CatalogError(f"Описание сценария не найдено: {path}")
    with path.open("r", encoding="utf-8") as fh:
        try:
            data = yaml.safe_load(fh)
        except yaml.YAMLError as exc:  # pragma: no cover - защита от битого YAML
            raise CatalogError(f"Не удалось разобрать YAML {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise CatalogError(f"Ожидался объект YAML в {path}, получено {type(data).__name__}")
    scenario = _scenario_from_mapping(data, source="yaml")
    if not scenario.scenario_id:
        scenario.scenario_id = scenario_id
    return scenario


def read_index(root: str | Path) -> list[dict[str, Any]]:
    """Прочитать ``catalog/index.json`` как список словарей."""
    path = Path(root) / "catalog" / "index.json"
    if not path.is_file():
        raise CatalogError(f"Индекс каталога не найден: {path}")
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    if not isinstance(data, list):
        raise CatalogError(f"Ожидался массив в {path}, получено {type(data).__name__}")
    return data


def load_catalog(root: str | Path, enrich: bool = True) -> list[Scenario]:
    """Загрузить весь каталог.

    Параметры
    ---------
    root:
        Корень стенда (родитель каталога ``python/``), содержащий ``catalog/``.
    enrich:
        Если ``True`` (по умолчанию), описание из ``index.json`` дополняется
        полями из соответствующего YAML-файла (если он есть). Если ``False`` —
        используются только поля индекса.
    """
    root_path = Path(root)
    scenarios: list[Scenario] = []
    seen: set[str] = set()
    for entry in read_index(root_path):
        if not isinstance(entry, dict):
            raise CatalogError(f"Запись индекса не является объектом: {entry!r}")
        scenario = _scenario_from_mapping(entry, source="index")
        if not scenario.scenario_id:
            raise CatalogError(f"Запись индекса без scenario_id: {entry!r}")
        if scenario.scenario_id in seen:
            raise CatalogError(f"Дублирующийся scenario_id: {scenario.scenario_id}")
        seen.add(scenario.scenario_id)
        if enrich:
            yaml_path = root_path / "catalog" / "scenarios" / f"{scenario.scenario_id}.yaml"
            if yaml_path.is_file():
                scenario = _merge(scenario, read_scenario(root_path, scenario.scenario_id))
        scenarios.append(scenario)
    return scenarios


def _merge(base: Scenario, override: Scenario) -> Scenario:
    """Наложить значение из YAML поверх записи индекса (только непустые)."""
    merged = Scenario(**base.to_dict())
    for name in _SCENARIO_FIELDS:
        value = getattr(override, name)
        if value in (None, "", [], {}):
            continue
        setattr(merged, name, value)
    merged.source = "index+yaml"
    return merged


def catalog_ids(root: str | Path) -> list[str]:
    """Список идентификаторов сценариев в порядке индекса."""
    return [str(e.get("scenario_id")) for e in read_index(root)]


def filter_catalog(
    scenarios: Iterable[Scenario], scenario_type: str | None = None
) -> list[Scenario]:
    """Отфильтровать сценарии по типу (``leak``|``benign``|``resource_exhaustion``).

    Значение ``leak`` включает и ``resource_exhaustion``.
    """
    items = list(scenarios)
    if scenario_type is None:
        return items
    wanted = scenario_type.strip().lower()
    if wanted == "leak":
        return [s for s in items if is_leak(s)]
    if wanted == "benign":
        return [s for s in items if is_benign(s)]
    return [s for s in items if str(s.scenario_type).lower() == wanted]


def export_tsv(scenarios: Iterable[Scenario], out_path: str | Path) -> Path:
    """Выгрузить каталог в TSV (формат ``catalog/apps.tsv``)."""
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    header = ["scenario_id", "entrypoint", "scenario_type", "scenario_class", "combination"]
    lines = ["\t".join(header)]
    for s in scenarios:
        row = [s.scenario_id, s.entrypoint, s.scenario_type, s.scenario_class, s.combination]
        lines.append("\t".join("" if v is None else str(v) for v in row))
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return out
