"""Start real local services with temporary data and check their boundary."""

from __future__ import annotations

import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"


def port_is_open(port: int) -> bool:
    with socket.socket() as connection:
        connection.settimeout(0.2)
        return connection.connect_ex(("127.0.0.1", port)) == 0


def request(path: str, *, origin: str | None = None, host: str | None = None):
    headers = {}
    if origin:
        headers["Origin"] = origin
    if host:
        headers["Host"] = host
    req = urllib.request.Request(f"{BACKEND_URL}{path}", headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=2) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read()


def wait_for_service(process: subprocess.Popen, url: str, name: str) -> None:
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError(
                f"{name} s’est arrêté avant de démarrer (code {process.returncode})."
            )
        try:
            with urllib.request.urlopen(url, timeout=1):
                return
        except (urllib.error.URLError, TimeoutError, OSError):
            time.sleep(0.25)
    raise TimeoutError(f"{name} n’a pas répondu dans les 30 secondes.")


def stop_process(process: subprocess.Popen | None) -> None:
    if process is None or process.poll() is not None:
        return
    try:
        shutdown_signal = signal.CTRL_BREAK_EVENT if os.name == "nt" else signal.SIGINT
        process.send_signal(shutdown_signal)
    except (OSError, ValueError):
        process.terminate()
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=5)


def main() -> int:
    if port_is_open(8000) or port_is_open(5173):
        print("Échec: libérez les ports 8000 et 5173 avant le smoke test.", file=sys.stderr)
        return 2
    node = shutil.which("node")
    vite = ROOT / "frontend" / "node_modules" / "vite" / "bin" / "vite.js"
    if not node or not vite.is_file():
        print("Échec: Node.js et frontend/node_modules sont requis (npm ci).", file=sys.stderr)
        return 2

    backend = frontend = None
    with tempfile.TemporaryDirectory(prefix="garmin-insight-smoke-") as data_dir:
        environment = os.environ.copy()
        environment["GARMIN_INSIGHT_DATA_DIR"] = data_dir
        environment["GARMIN_INSIGHT_DEV_ORIGIN"] = FRONTEND_URL
        # uvicorn prints the one-use pairing code; keep both server streams private.
        with open(os.devnull, "wb") as null_stream:
            try:
                backend = subprocess.Popen(
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "backend.garmin_insight.main:app",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "8000",
                    ],
                    cwd=ROOT,
                    env=environment,
                    stdout=null_stream,
                    stderr=null_stream,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                )
                frontend = subprocess.Popen(
                    [
                        node,
                        str(vite),
                        "--host",
                        "127.0.0.1",
                        "--port",
                        "5173",
                        "--strictPort",
                    ],
                    cwd=ROOT / "frontend",
                    env=environment,
                    stdout=null_stream,
                    stderr=null_stream,
                    creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
                )
                wait_for_service(backend, f"{BACKEND_URL}/api/v1/health", "FastAPI")
                wait_for_service(frontend, FRONTEND_URL, "Vite")

                status, _headers, body = request("/api/v1/health")
                health = json.loads(body)
                assert status == 200 and health == {
                    "status": "ok",
                    "version": "0.8.0",
                    "local_only": True,
                }
                status, _headers, body = request("/api/v1/environment")
                environment_status = json.loads(body)
                assert status == 200 and environment_status["database"] is True
                assert environment_status["frontend"] is True
                assert request("/api/v1/preferences")[0] == 401
                assert json.loads(request("/api/v1/demo")[2])["synthetic"] is True
                assert request("/api/v1/health", origin="https://attacker.example")[0] == 403
                assert request("/api/v1/health", host="garmin.localhost")[0] == 421
                with urllib.request.urlopen(FRONTEND_URL, timeout=2) as response:
                    assert response.status == 200 and b"Garmin Insight" in response.read()
                print(
                    "Smoke test local réussi: migration SQLite, health, environnement, démo, "
                    "session, Host/Origin et Vite."
                )
                return 0
            except Exception as error:
                print(
                    f"Échec du smoke test local: {type(error).__name__}: {error}", file=sys.stderr
                )
                return 1
            finally:
                stop_process(frontend)
                stop_process(backend)


if __name__ == "__main__":
    raise SystemExit(main())
