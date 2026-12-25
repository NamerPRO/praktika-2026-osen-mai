"""Каркас одиночного прогона — основа будущего оркестратора.

:func:`run_one` описывает полный жизненный цикл одного сценария:

1. запустить JVM приложения (``java -cp <classes> <entrypoint>``);
2. дождаться готовности ``/health``;
3. запустить сценарий (``POST /scenario/start``);
4. прогнать Java-сборщик телеметрии (``lab.telemetry.Collector``);
5. прогнать детектор (внутри сборщика при ``detect=true`` или отдельным вызовом);
6. сохранить результаты в SQLite;
7. остановить сценарий и корректно погасить процесс.

Модуль намеренно НЕ выдумывает результаты: если JVM или сборщик падает, прогон
помечается ``failed``, а причина пишется в ``collection_events`` и в возвращаемую
сводку. Это заготовка: реальный оркестратор добавит очереди, ретраи и
параллелизм, но точки расширения здесь уже расставлены.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from . import storage
from .collector import ARTIFACTS, CollectorError, load_run_artifacts, run_java_collector
from .control import ControlClient, ControlError
from .detector import DetectorError, run_detector, verdict


class RunnerError(RuntimeError):
    """Ошибка оркестрации прогона (на старте, до записи событий)."""


def default_root() -> Path:
    """Корень стенда: родитель каталога ``python/``."""
    return Path(__file__).resolve().parents[2]


def run_one(
    entrypoint: str,
    scenario_id: str,
    port: int,
    out_root: str | Path,
    run_id: str,
    duration_sec: int,
    *,
    classes_dir: str | Path | None = None,
    root: str | Path | None = None,
    db_path: str | Path | None = None,
    block_id: str | None = None,
    detect: bool = True,
    dry_run: bool = False,
    java: str = "java",
    host: str = "127.0.0.1",
    ready_timeout_s: float = 60.0,
    shutdown_timeout_s: float = 10.0,
    env_extra: dict[str, str] | None = None,
    interval_ms: int | None = None,
    app_args: list[str] | None = None,
) -> dict[str, Any]:
    """Выполнить один прогон и вернуть сводку.

    Параметры
    ---------
    entrypoint:
        Главный класс Java-приложения (например ``apps.leak.Leak001``).
    scenario_id:
        Идентификатор сценария из каталога (для связи прогона и метаданных).
    port:
        Порт контрольного API приложения (передаётся через ``LEAKLAB_PORT``).
    out_root:
        Каталог, в котором создаётся подкаталог ``<run_id>`` с артефактами.
    run_id:
        Идентификатор прогона (PK в таблице ``runs``).
    duration_sec:
        Длительность сбора телеметрии.
    classes_dir:
        Classpath с классами стенда (по умолчанию ``<root>/build/classes``).
    db_path:
        Путь к SQLite. Если ``None`` — результаты не сохраняются в БД.
    dry_run:
        Если ``True`` — только собрать план (команды) и вернуть его, ничего не
        запуская.

    Возвращаемая сводка содержит ``status`` (``dry_run``/``ok``/``failed``),
    пути артефактов, вердикт детектора и текст ошибки (``error``) при сбое.
    """
    root_path = Path(root) if root is not None else default_root()
    classes = Path(classes_dir) if classes_dir is not None else root_path / "build" / "classes"
    run_dir = Path(out_root) / run_id
    base_url = f"http://{host}:{int(port)}"

    # ----------------------------------------------------------- план (dry-run)
    if dry_run:
        return {
            "status": "dry_run",
            "run_id": run_id,
            "scenario_id": scenario_id,
            "entrypoint": entrypoint,
            "run_dir": str(run_dir),
            "classes_dir": str(classes),
            "port": int(port),
            "duration_sec": int(duration_sec),
            "base_url": base_url,
            "plan": {
                "app_command": _app_command(java, classes, entrypoint, app_args),
                "collector": [
                    java,
                    "-cp",
                    str(classes),
                    "lab.telemetry.Collector",
                    "--port",
                    str(int(port)),
                    "--out",
                    str(run_dir),
                    "--run-id",
                    str(run_id),
                    "--duration-sec",
                    str(int(duration_sec)),
                    "--detect",
                    "true" if detect else "false",
                ],
                "env": {"LEAKLAB_PORT": str(int(port))},
            },
        }

    # -------------------------------------------------------------- подготовка
    run_dir.mkdir(parents=True, exist_ok=True)
    conn = storage.init_db(db_path) if db_path is not None else None
    summary: dict[str, Any] = {
        "status": "failed",
        "run_id": run_id,
        "scenario_id": scenario_id,
        "entrypoint": entrypoint,
        "run_dir": str(run_dir),
        "base_url": base_url,
        "verdict": None,
        "error": None,
        "artifacts": {},
    }

    if conn is not None:
        storage.start_run(
            conn,
            run_id,
            scenario_id=scenario_id,
            block_id=block_id,
            app_id=scenario_id,
            host=host,
            notes=f"entrypoint={entrypoint}",
        )

    def fail(message: str, code: str = "RUN_FAILED", exit_code: int | None = None) -> dict[str, Any]:
        """Зафиксировать сбой: событие, статус и текст ошибки."""
        summary["status"] = "failed"
        summary["error"] = message
        if conn is not None:
            storage.insert_events(
                conn,
                run_id,
                [{"severity": "error", "code": code, "message": message, "t": None}],
            )
            storage.finish_run(conn, run_id, "failed", exit_code=exit_code, notes=message)
        return summary

    # ----------------------------------------------------------- запуск JVM
    env = dict(os.environ)
    env["LEAKLAB_PORT"] = str(int(port))
    if env_extra:
        env.update({k: str(v) for k, v in env_extra.items()})
    app_stdout = (run_dir / "app.stdout.log").open("w", encoding="utf-8")
    app_stderr = (run_dir / "app.stderr.log").open("w", encoding="utf-8")
    app_cmd = _app_command(java, classes, entrypoint, app_args)
    try:
        proc = subprocess.Popen(app_cmd, env=env, stdout=app_stdout, stderr=app_stderr, text=True)
    except OSError as exc:
        app_stdout.close()
        app_stderr.close()
        return fail(f"Не удалось запустить JVM: {exc}", code="APP_SPAWN_FAILED")
    summary["pid"] = proc.pid
    if conn is not None:
        storage.insert_events(
            conn, run_id, [{"severity": "info", "code": "APP_STARTED", "message": entrypoint, "t": None}]
        )

    client = ControlClient(base_url, timeout=5.0)
    try:
        # ----------------------------------------------------- ожидание старта
        if not client.wait_ready(ready_timeout_s):
            _stop_app(client, proc, shutdown_timeout_s)
            return fail(
                f"Приложение не стало готовым за {ready_timeout_s} с ({base_url}/health)",
                code="APP_NOT_READY",
                exit_code=proc.returncode,
            )

        # ---------------------------------------------------------- сценарий
        try:
            client.start_scenario()
        except ControlError as exc:
            _stop_app(client, proc, shutdown_timeout_s)
            return fail(f"Не удалось запустить сценарий: {exc}", code="SCENARIO_START_FAILED")

        # --------------------------------------------------------- сбор данных
        try:
            run_java_collector(
                classes,
                port,
                run_dir,
                run_id,
                duration_sec,
                app_id=scenario_id,
                detect=detect,
                jfr=None,
                java=java,
                host=host,
                interval_ms=interval_ms,
                timeout_s=float(duration_sec) + ready_timeout_s + 120.0,
            )
        except CollectorError as exc:
            message = f"Сборщик телеметрии упал: {exc}"
            if exc.stderr:
                message += f"; stderr: {exc.stderr.strip()[:1000]}"
            _stop_app(client, proc, shutdown_timeout_s)
            return fail(message, code="COLLECTOR_FAILED", exit_code=exc.returncode)

        artifacts = load_run_artifacts(run_dir)
        summary["artifacts"] = {
            name: (str(p) if p is not None else None) for name, p in artifacts["paths"].items()
        }

        # --------------------------------------------------- сохранение в БД
        if conn is not None:
            _persist(conn, run_id, run_dir, artifacts, duration_sec)
            warnings = []
            bundle = artifacts.get("bundle") or {}
            for key, code in (("collectionWarnings", "COLLECTION_WARNING"), ("collectionErrors", "COLLECTION_ERROR")):
                for item in bundle.get(key, []) or []:
                    severity = "error" if key == "collectionErrors" else "warning"
                    warnings.append(
                        {
                            "severity": severity,
                            "code": code,
                            "message": item if isinstance(item, str) else json.dumps(item, ensure_ascii=False),
                            "t": None,
                        }
                    )
            if warnings:
                storage.insert_events(conn, run_id, warnings)

        # --------------------------------------------------------- детектор
        result = artifacts.get("result")
        if result is None and detect:
            try:
                result = run_detector(classes, run_dir / ARTIFACTS["bundle"], out_path=run_dir / ARTIFACTS["result"])
                if conn is not None:
                    storage.insert_result(conn, run_id, result)
            except DetectorError as exc:
                _stop_app(client, proc, shutdown_timeout_s)
                return fail(f"Детектор упал: {exc}", code="DETECTOR_FAILED", exit_code=exc.returncode)
        if isinstance(result, dict):
            summary["verdict"] = verdict(result)

        # -------------------------------------------------------- завершение
        _stop_app(client, proc, shutdown_timeout_s)
        summary["status"] = "ok"
        if conn is not None:
            storage.finish_run(conn, run_id, "ok", exit_code=proc.returncode)
        return summary
    finally:
        app_stdout.close()
        app_stderr.close()
        if conn is not None:
            conn.close()


def _app_command(
    java: str, classes: Path, entrypoint: str, app_args: list[str] | None
) -> list[str]:
    """Командная строка запуска приложения."""
    cmd = [java, "-cp", str(classes), entrypoint]
    if app_args:
        cmd += [str(a) for a in app_args]
    return cmd


def _persist(
    conn: Any,
    run_id: str,
    run_dir: Path,
    artifacts: dict[str, Any],
    duration_sec: int,
) -> None:
    """Сохранить артефакты прогона в SQLite (сырые сэмплы — дословно)."""
    # Сырые сэмплы: читаем строки файла как есть, не пересобирая JSON.
    raw_path = run_dir / ARTIFACTS["raw_samples"]
    if raw_path.is_file():
        lines = [ln for ln in raw_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        storage.insert_samples(conn, run_id, lines)

    bundle_path = run_dir / ARTIFACTS["bundle"]
    if bundle_path.is_file():
        storage.insert_bundle(
            conn,
            run_id,
            bundle_path,
            sha=storage.sha256_file(bundle_path),
            path=bundle_path,
        )

    result_path = run_dir / ARTIFACTS["result"]
    if result_path.is_file():
        storage.insert_result(conn, run_id, artifacts["result"])
        storage.record_detector_document(conn, run_id, path=result_path)


def _stop_app(client: ControlClient, proc: "subprocess.Popen[str]", timeout_s: float) -> None:
    """Остановить сценарий и погасить процесс приложения."""
    try:
        client.stop_scenario()
    except ControlError:
        pass
    try:
        client.shutdown()
    except ControlError:
        pass
    deadline = time.monotonic() + float(timeout_s)
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.2)
    if proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


__all__ = ("run_one", "RunnerError", "default_root")
