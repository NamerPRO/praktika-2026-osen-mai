"""Общие фикстуры pytest для Python-слоя стенда."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

PY_ROOT = Path(__file__).resolve().parents[1]
ROOT = PY_ROOT.parent
if str(PY_ROOT) not in sys.path:
    sys.path.insert(0, str(PY_ROOT))


@pytest.fixture(scope="session")
def root() -> Path:
    """Корень проекта (каталог, содержащий ``catalog/``, ``java/``, ``python/``)."""
    return ROOT


@pytest.fixture(scope="session")
def catalog(root: Path):
    """Реальный каталог всех 200 сценариев (index.json + YAML)."""
    from stand.catalog import load_catalog

    return load_catalog(root)