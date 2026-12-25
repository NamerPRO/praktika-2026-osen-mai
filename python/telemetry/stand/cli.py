"""Командная строка стенда: ``python -m stand.cli <подкоманда>``.

Подкоманды:

* ``catalog list|show|export-tsv`` — работа с каталогом сценариев;
* ``db init|load-catalog|stats``  — подготовка и обзор SQLite;
* ``import-run``                  — импорт каталога прогона в БД;
* ``export-run``                  — выгрузка прогона в CSV/JSONL/Parquet;
* ``detect``                      — прогон детектора по ``bundle.json``;
* ``run``                         — одиночный прогон (каркас, есть ``--dry-run``);
* ``version``                     — версия пакета.

Корень стенда по умолчанию — родитель каталога ``python/``; его можно
переопределить флагом ``--root``.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .catalog import export_tsv, filter_catalog, load_catalog, read_scenario
from .collector import load_run_artifacts
from .control import ControlError
from .detector import DetectorError, run_detector, verdict
from .export import ParquetUnavailable, export_run
from .runner import default_root, run_one
from . import storage


def build_parser() -> argparse.ArgumentParser:
    """Собрать парсер аргументов."""
    parser = argparse.ArgumentParser(
        prog="stand.cli",
        description="Python-обвязка стенда LEAKLAB (каталог, БД, сбор, детектор).",
    )
    parser.add_argument(
        "--root",
        default=None,
        help="Корень стенда (по умолчанию — родитель каталога python/).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # --------------------------------------------------------------- catalog
    catalog = sub.add_parser("catalog", help="Работа с каталогом сценариев.")
    catalog_sub = catalog.add_subparsers(dest="catalog_command", required=True)

    p_list = catalog_sub.add_parser("list", help="Список сценариев.")
    p_list.add_argument("--type", choices=["leak", "benign", "resource_exhaustion"], default=None)
    p_list.add_argument("--limit", type=int, default=20, help="Сколько строк показать (по умолчанию 20).")
    p_list.add_argument("--all", action="store_true", help="Показать все сценарии.")
    p_list.add_argument("--json", action="store_true", help="Вывести JSON вместо таблицы.")

    p_show = catalog_sub.add_parser("show", help="Показать сценарий целиком.")
    p_show.add_argument("scenario_id", help="Идентификатор, например LEAK_001.")
    p_show.add_argument("--json", action="store_true", help="Вывести JSON.")

    p_tsv = catalog_sub.add_parser("export-tsv", help="Выгрузить каталог в TSV.")
    p_tsv.add_argument("out", help="Путь к выходному TSV.")

    # -------------------------------------------------------------------- db
    db = sub.add_parser("db", help="Работа с базой SQLite.")
    db_sub = db.add_subparsers(dest="db_command", required=True)

    p_init = db_sub.add_parser("init", help="Создать базу по схеме.")
    p_init.add_argument("db", help="Путь к файлу БД.")

    p_load = db_sub.add_parser("load-catalog", help="Загрузить каталог в БД.")
    p_load.add_argument("db", help="Путь к файлу БД.")
    p_load.add_argument("--catalog-version", default=None, help="Метка версии каталога.")

    p_stats = db_sub.add_parser("stats", help="Сводка по содержимому БД.")
    p_stats.add_argument("db", help="Путь к файлу БД.")
    p_stats.add_argument("--json", action="store_true", help="Вывести JSON.")

    # ------------------------------------------------------------ import-run
    p_import = sub.add_parser("import-run", help="Импортировать каталог прогона в БД.")
    p_import.add_argument("db", help="Путь к файлу БД.")
    p_import.add_argument("run_dir", help="Каталог прогона (info.json, bundle.json, ...).")
    p_import.add_argument("--run-id", default=None, help="Переопределить run_id.")
    p_import.add_argument("--scenario-id", default=None, help="Переопределить scenario_id.")
    p_import.add_argument("--block-id", default=None, help="Идентификатор блока.")

    # ------------------------------------------------------------ export-run
    p_export = sub.add_parser("export-run", help="Выгрузить прогон из БД.")
    p_export.add_argument("db", help="Путь к файлу БД.")
    p_export.add_argument("run_id", help="Идентификатор прогона.")
    p_export.add_argument("out_dir", help="Каталог для выгрузки.")
    p_export.add_argument("--formats", default="csv,jsonl", help="Список форматов через запятую.")

    # ---------------------------------------------------------------- detect
    p_detect = sub.add_parser("detect", help="Прогнать детектор по bundle.json.")
    p_detect.add_argument("bundle", help="Путь к bundle.json.")
    p_detect.add_argument("--out", default=None, help="Куда записать result.json.")
    p_detect.add_argument("--classes", default=None, help="Каталог с классами (по умолчанию <root>/build/classes).")
    p_detect.add_argument("--params", default=None, help="Файл параметров детектора.")
    p_detect.add_argument("--calibration", default=None, help="Файл калибровки.")
    p_detect.add_argument("--java", default="java", help="Команда запуска Java.")

    # ------------------------------------------------------------------- run
    p_run = sub.add_parser("run", help="Одиночный прогон сценария (каркас).")
    p_run.add_argument("entrypoint", help="Главный класс, например apps.leak.Leak001.")
    p_run.add_argument("--scenario-id", required=True, help="Идентификатор сценария.")
    p_run.add_argument("--port", type=int, default=8080, help="Порт контрольного API.")
    p_run.add_argument("--out-root", default=None, help="Каталог прогонов (по умолчанию <root>/python/runs).")
    p_run.add_argument("--run-id", default=None, help="Идентификатор прогона.")
    p_run.add_argument("--duration-sec", type=int, default=60, help="Длительность сбора, с.")
    p_run.add_argument("--db", default=None, help="Путь к БД для сохранения.")
    p_run.add_argument("--block-id", default=None, help="Идентификатор блока.")
    p_run.add_argument("--no-detect", action="store_true", help="Не запускать детектор.")
    p_run.add_argument("--dry-run", action="store_true", help="Только собрать план, ничего не запускать.")
    p_run.add_argument("--java", default="java", help="Команда запуска Java.")

    # --------------------------------------------------------------- version
    sub.add_parser("version", help="Показать версию пакета.")

    return parser


# ------------------------------------------------------------------ команды
def cmd_catalog(args: argparse.Namespace, root: Path) -> int:
    if args.catalog_command == "list":
        scenarios = load_catalog(root)
        scenarios = filter_catalog(scenarios, args.type)
        shown = scenarios if args.all else scenarios[: max(0, args.limit)]
        if args.json:
            print(json.dumps([s.to_dict() for s in shown], ensure_ascii=False, indent=2))
            return 0
        print(f"{'scenario_id':<12} {'type':<20} {'class':<24} {'entrypoint':<24} growth")
        for s in shown:
            print(
                f"{s.scenario_id:<12} {s.scenario_type:<20} {s.scenario_class:<24} "
                f"{s.entrypoint:<24} {s.expected_growth_pattern}"
            )
        total = len(scenarios)
        if not args.all and total > len(shown):
            print(f"... показано {len(shown)} из {total} (--all — показать все)")
        else:
            print(f"всего: {total}")
        return 0

    if args.catalog_command == "show":
        scenario = read_scenario(root, args.scenario_id)
        if args.json:
            print(json.dumps(scenario.to_dict(), ensure_ascii=False, indent=2))
            return 0
        for key, value in scenario.to_dict().items():
            print(f"{key}: {value}")
        return 0

    if args.catalog_command == "export-tsv":
        out = export_tsv(load_catalog(root), args.out)
        print(f"TSV записан: {out}")
        return 0

    return 2


def cmd_db(args: argparse.Namespace, root: Path) -> int:
    if args.db_command == "init":
        conn = storage.init_db(args.db)
        tables = storage.list_tables(conn)
        conn.close()
        print(f"БД инициализирована: {args.db}")
        print(f"таблиц: {len(tables)} — {', '.join(tables)}")
        return 0

    if args.db_command == "load-catalog":
        conn = storage.init_db(args.db)
        scenarios = load_catalog(root)
        count = storage.upsert_scenarios(conn, scenarios, catalog_version=args.catalog_version)
        conn.close()
        print(f"Загружено сценариев: {count}")
        return 0

    if args.db_command == "stats":
        conn = storage.init_db(args.db)
        data = storage.stats(conn)
        conn.close()
        if args.json:
            print(json.dumps(data, ensure_ascii=False, indent=2))
            return 0
        print(f"journal_mode: {data['journal_mode']}")
        for table, count in data["tables"].items():
            print(f"  {table:<24} {count}")
        if data["runs_by_status"]:
            print(f"прогоны по статусу: {data['runs_by_status']}")
        if data["verdicts"]:
            print(f"вердикты: {data['verdicts']}")
        return 0

    return 2


def cmd_import_run(args: argparse.Namespace, root: Path) -> int:
    run_dir = Path(args.run_dir)
    if not run_dir.is_dir():
        print(f"Каталог прогона не найден: {run_dir}", file=sys.stderr)
        return 1
    artifacts = load_run_artifacts(run_dir)
    info = artifacts.get("info") or {}
    scenario_block = info.get("scenario") if isinstance(info.get("scenario"), dict) else {}
    run_id = args.run_id or info.get("run_id") or run_dir.name
    scenario_id = args.scenario_id or (scenario_block or {}).get("scenario_id")

    conn = storage.init_db(args.db)
    try:
        storage.start_run(
            conn,
            run_id,
            scenario_id=scenario_id,
            block_id=args.block_id,
            app_id=scenario_id,
            status="imported",
            seed=(scenario_block or {}).get("seed"),
            notes=f"imported from {run_dir}",
        )
        raw_lines = []
        raw_path = run_dir / "raw_samples.jsonl"
        if raw_path.is_file():
            raw_lines = [ln for ln in raw_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if raw_lines:
            storage.insert_samples(conn, run_id, raw_lines)
        bundle_path = run_dir / "bundle.json"
        if bundle_path.is_file():
            storage.insert_bundle(
                conn, run_id, bundle_path, sha=storage.sha256_file(bundle_path), path=bundle_path
            )
        result_path = run_dir / "result.json"
        if result_path.is_file() and isinstance(artifacts.get("result"), dict):
            storage.insert_result(conn, run_id, artifacts["result"])
            storage.record_detector_document(conn, run_id, path=result_path)
        storage.finish_run(conn, run_id, "imported")
    finally:
        conn.close()
    print(
        f"Импортировано: run_id={run_id} scenario_id={scenario_id} "
        f"сэмплов={len(raw_lines)}"
    )
    return 0


def cmd_export_run(args: argparse.Namespace, root: Path) -> int:
    formats = [f.strip() for f in args.formats.split(",") if f.strip()]
    try:
        written = export_run(args.db, args.run_id, args.out_dir, formats=formats)
    except ParquetUnavailable as exc:
        print(f"Parquet недоступен: {exc}", file=sys.stderr)
        return 3
    for name, paths in written.items():
        for path in paths:
            print(f"{name}: {path}")
    return 0


def cmd_detect(args: argparse.Namespace, root: Path) -> int:
    classes = Path(args.classes) if args.classes else root / "build" / "classes"
    try:
        result = run_detector(
            classes,
            args.bundle,
            out_path=args.out,
            params_path=args.params,
            calibration_path=args.calibration,
            java=args.java,
        )
    except DetectorError as exc:
        print(f"Ошибка детектора: {exc}", file=sys.stderr)
        return 1
    print(f"verdict = {verdict(result)}")
    if not args.out:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


def cmd_run(args: argparse.Namespace, root: Path) -> int:
    out_root = Path(args.out_root) if args.out_root else root / "python" / "runs"
    run_id = args.run_id or f"run_{args.scenario_id}"
    try:
        summary = run_one(
            args.entrypoint,
            args.scenario_id,
            args.port,
            out_root,
            run_id,
            args.duration_sec,
            root=root,
            db_path=args.db,
            block_id=args.block_id,
            detect=not args.no_detect,
            dry_run=args.dry_run,
            java=args.java,
        )
    except ControlError as exc:
        print(f"Ошибка контрольного API: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary.get("status") in ("ok", "dry_run") else 1


# -------------------------------------------------------------------- вход
def main(argv: list[str] | None = None) -> int:
    """Точка входа CLI. Возвращает код возврата процесса."""
    parser = build_parser()
    args = parser.parse_args(argv)
    root = Path(args.root) if args.root else default_root()

    try:
        if args.command == "catalog":
            return cmd_catalog(args, root)
        if args.command == "db":
            return cmd_db(args, root)
        if args.command == "import-run":
            return cmd_import_run(args, root)
        if args.command == "export-run":
            return cmd_export_run(args, root)
        if args.command == "detect":
            return cmd_detect(args, root)
        if args.command == "run":
            return cmd_run(args, root)
        if args.command == "version":
            print(__version__)
            return 0
    except Exception as exc:  # noqa: BLE001 - CLI обязан показать причину
        print(f"Ошибка: {exc}", file=sys.stderr)
        return 1
    parser.error(f"Неизвестная команда: {args.command}")
    return 2


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
