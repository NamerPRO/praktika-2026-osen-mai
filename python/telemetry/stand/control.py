"""HTTP-клиент контрольного API наблюдаемого Java-приложения.

Контракт приложения описан в задании (§8): ``/health``, ``/info``, ``/state``,
``/scenario/*``, ``/telemetry/*``, ``/jfr/dump``, ``/shutdown``. Клиент не
использует сторонних библиотек — только ``urllib.request``.

Соединение открывается на каждый запрос: для локального стенда это дешевле и
проще (никаких Pooling-сюрпризов).
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

DEFAULT_TIMEOUT = 10.0


class ControlError(RuntimeError):
    """Ошибка обращения к контрольному API.

    Содержит HTTP-статус и тело ответа (если они есть) для диагностики.
    """

    def __init__(self, message: str, *, status: int | None = None, body: str | None = None):
        super().__init__(message)
        self.status = status
        self.body = body


class ControlClient:
    """Клиент контрольного API.

    >>> c = ControlClient("http://127.0.0.1:8080")
    >>> c.health()["ready"]
    True
    """

    def __init__(self, base_url: str, timeout: float = DEFAULT_TIMEOUT):
        self.base_url = base_url.rstrip("/")
        self.timeout = float(timeout)

    # ------------------------------------------------------------- служебное
    def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: dict[str, Any] | None = None,
        timeout: float | None = None,
    ) -> Any:
        url = self.base_url + path
        if params:
            query = urllib.parse.urlencode(
                {k: ("" if v is None else v) for k, v in params.items()}
            )
            url = f"{url}?{query}"
        data = None
        headers = {"Accept": "application/json"}
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=timeout or self.timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                status = resp.status
        except urllib.error.HTTPError as exc:  # HTTP-ответ с кодом != 2xx
            detail = exc.read().decode("utf-8", errors="replace") if exc.fp else ""
            raise ControlError(
                f"{method} {url} -> HTTP {exc.code}", status=exc.code, body=detail
            ) from exc
        except urllib.error.URLError as exc:
            raise ControlError(f"{method} {url} -> {exc.reason}") from exc
        if status < 200 or status >= 300:
            raise ControlError(f"{method} {url} -> HTTP {status}", status=status, body=raw)
        return self._decode(raw, url)

    @staticmethod
    def _decode(raw: str, url: str) -> Any:
        text = raw.strip()
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Часть эндпоинтов (Prometheus) возвращает не-JSON: отдаём как есть.
            return raw

    def _get(self, path: str, **params: Any) -> Any:
        return self._request("GET", path, params=params or None)

    def _post_json(self, path: str, body: dict[str, Any] | None = None) -> Any:
        return self._request("POST", path, body=body if body is not None else {})

    # ------------------------------------------------------------- эндпоинты
    def health(self) -> dict[str, Any]:
        """``GET /health`` — готовность приложения."""
        return _as_map(self._get("/health"))

    def info(self) -> dict[str, Any]:
        """``GET /info`` — сведения о процессе и сценарии."""
        return _as_map(self._get("/info"))

    def state(self) -> dict[str, Any]:
        """``GET /state`` — текущее состояние."""
        return _as_map(self._get("/state"))

    def metadata(self) -> dict[str, Any]:
        """``GET /scenario/metadata`` — метаданные сценария."""
        return _as_map(self._get("/scenario/metadata"))

    def start_scenario(self) -> Any:
        """``POST /scenario/start`` — запустить сценарий."""
        return self._post_json("/scenario/start")

    def stop_scenario(self) -> Any:
        """``POST /scenario/stop`` — остановить сценарий."""
        return self._post_json("/scenario/stop")

    def set_intensity(self, payload: dict[str, Any]) -> Any:
        """``POST /scenario/intensity`` — изменить интенсивность нагрузки."""
        return self._post_json("/scenario/intensity", dict(payload))

    def set_load(self, payload: dict[str, Any]) -> Any:
        """``POST /scenario/load`` — изменить профиль нагрузки."""
        return self._post_json("/scenario/load", dict(payload))

    def snapshot(self) -> dict[str, Any]:
        """``GET /telemetry/snapshot`` — один сэмпл телеметрии."""
        return _as_map(self._get("/telemetry/snapshot"))

    def samples(self, since: int = 0) -> list[dict[str, Any]]:
        """``GET /telemetry/samples?since=<seq>`` — новые сэмплы."""
        resp = _as_map(self._get("/telemetry/samples", since=int(since)))
        items = resp.get("samples")
        if items is None:
            return []
        return [i for i in items if isinstance(i, dict)]

    def prometheus(self) -> str:
        """``GET /telemetry/prometheus`` — метрики в формате Prometheus."""
        value = self._get("/telemetry/prometheus")
        return value if isinstance(value, str) else json.dumps(value)

    def jfr_dump(self) -> Any:
        """``GET /jfr/dump`` — инициировать сброс JFR."""
        return self._get("/jfr/dump")

    def shutdown(self) -> Any:
        """Корректно остановить приложение (``POST /shutdown``, иначе ``GET``)."""
        try:
            return self._post_json("/shutdown")
        except ControlError as exc:
            if exc.status in (404, 405):
                return self._get("/shutdown")
            raise

    # ------------------------------------------------------------- ожидание
    def wait_ready(self, timeout_s: float, interval_s: float = 0.5) -> bool:
        """Ждать, пока ``/health`` вернёт ``ready: true``.

        Возвращает ``True`` при готовности и ``False`` по истечении таймаута
        (исключение не поднимается — решение принимает вызывающий код).
        """
        deadline = time.monotonic() + float(timeout_s)
        while True:
            try:
                data = self.health()
                if bool(data.get("ready")):
                    return True
            except ControlError:
                pass
            if time.monotonic() >= deadline:
                return False
            time.sleep(interval_s)

    # Контекстный менеджер: соединения не удерживаются, поэтому закрытие — no-op.
    def __enter__(self) -> "ControlClient":
        return self

    def __exit__(self, *exc: object) -> None:
        return None


def _as_map(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}
