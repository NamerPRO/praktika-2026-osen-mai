"""Python-слой экспериментального стенда LEAKLAB.

Пакет ``stand`` — тонкая обвязка вокруг уже собранного Java-стенда:

* :mod:`stand.catalog`   — чтение каталога сценариев (``catalog/index.json`` и YAML);
* :mod:`stand.control`   — HTTP-клиент контрольного API приложения;
* :mod:`stand.bundle`    — модель пакета телеметрии ``TelemetryBundle``;
* :mod:`stand.collector` — запуск Java-сборщика телеметрии и разбор артефактов;
* :mod:`stand.detector`  — запуск Java-детектора и разбор ``result.json``;
* :mod:`stand.storage`   — SQLite-хранилище прогонов (схема в ``schema.sql``);
* :mod:`stand.export`    — выгрузка данных (CSV/JSONL/Parquet);
* :mod:`stand.runner`    — каркас одиночного прогона (основа будущего оркестратора);
* :mod:`stand.cli`       — командная строка ``python -m stand.cli``.

Идентификаторы — на английском, комментарии и docstrings — на русском, как и
остальной проект.
"""

__all__ = [
    "catalog",
    "control",
    "bundle",
    "collector",
    "detector",
    "storage",
    "export",
    "runner",
    "cli",
]

__version__ = "0.1.0"
