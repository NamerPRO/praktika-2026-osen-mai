"""Проверка HTTP-клиента контрольного API на локальном сервере-заглушке."""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from stand.control import ControlClient, ControlError


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):  # тишина в выводе тестов
        pass

    def _send(self, payload, status=200, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/health":
            self._send({"ready": True, "state": "SERVING"})
        elif path == "/info":
            self._send({"scenario": {"scenario_id": "LEAK_001"}, "run_id": "r1"})
        elif path == "/state":
            self._send({"state": "RUNNING", "scenario_state": "started", "intensity": {"rps": 5}})
        elif path == "/scenario/metadata":
            self._send({"scenario_id": "LEAK_001", "scenario_type": "leak"})
        elif path == "/telemetry/samples":
            self._send({"samples": [{"seq": 1, "t": 1.0}, {"seq": 2, "t": 2.0}]})
        elif path == "/telemetry/snapshot":
            self._send({"seq": 2, "t": 2.0})
        elif path == "/telemetry/prometheus":
            self._send(b"leaklab_heap_used_bytes 1024\n", content_type="text/plain")
        elif path == "/jfr/dump":
            self._send({"dumped": True})
        elif path == "/missing":
            self._send({"error": "not found"}, status=404)
        else:
            self._send({"error": "not found"}, status=404)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b""
        path = self.path.split("?", 1)[0]
        payload = json.loads(raw) if raw else {}
        if path in ("/scenario/start", "/scenario/stop", "/scenario/intensity", "/scenario/load"):
            self._send({"ok": True, "path": path, "payload": payload})
        elif path == "/shutdown":
            self._send({"ok": True, "shutdown": True})
        else:
            self._send({"error": "not found"}, status=404)


@pytest.fixture()
def server():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    yield base
    httpd.shutdown()
    httpd.server_close()


def test_health_and_wait_ready(server):
    client = ControlClient(server)
    assert client.health()["ready"] is True
    assert client.wait_ready(2.0) is True


def test_info_and_metadata(server):
    client = ControlClient(server)
    assert client.info()["run_id"] == "r1"
    assert client.metadata()["scenario_id"] == "LEAK_001"


def test_scenario_control(server):
    client = ControlClient(server)
    assert client.start_scenario()["ok"] is True
    assert client.stop_scenario()["ok"] is True
    resp = client.set_intensity({"rps": 10})
    assert resp["payload"] == {"rps": 10}
    resp = client.set_load({"rps": 20, "concurrency": 4})
    assert resp["payload"]["concurrency"] == 4


def test_samples_and_snapshot(server):
    client = ControlClient(server)
    samples = client.samples(since=0)
    assert [s["seq"] for s in samples] == [1, 2]
    assert client.snapshot()["seq"] == 2


def test_prometheus_returns_text(server):
    client = ControlClient(server)
    text = client.prometheus()
    assert "leaklab_heap_used_bytes" in text


def test_jfr_dump_and_shutdown(server):
    client = ControlClient(server)
    assert client.jfr_dump()["dumped"] is True
    assert client.shutdown()["shutdown"] is True


def test_http_error_raises_control_error(server):
    client = ControlClient(server)
    with pytest.raises(ControlError) as exc:
        client._get("/missing")
    assert exc.value.status == 404


def test_wait_ready_times_out_for_closed_port():
    # Заведомо закрытый порт: wait_ready не должен бросать, только вернуть False.
    client = ControlClient("http://127.0.0.1:1", timeout=0.2)
    assert client.wait_ready(0.6, interval_s=0.1) is False