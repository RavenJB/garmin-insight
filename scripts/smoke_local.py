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
import tomllib
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
with open(ROOT / "pyproject.toml", "rb") as project_file:
    EXPECTED_VERSION = tomllib.load(project_file)["project"]["version"]
BACKEND_PORT = int(os.environ.get("GARMIN_INSIGHT_SMOKE_BACKEND_PORT", "8000"))
FRONTEND_PORT = int(os.environ.get("GARMIN_INSIGHT_SMOKE_FRONTEND_PORT", "5173"))
BACKEND_URL = f"http://127.0.0.1:{BACKEND_PORT}"
FRONTEND_URL = f"http://127.0.0.1:{FRONTEND_PORT}"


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
    if port_is_open(BACKEND_PORT) or port_is_open(FRONTEND_PORT):
        print(
            f"Échec: libérez les ports {BACKEND_PORT} et {FRONTEND_PORT} avant le smoke test.",
            file=sys.stderr,
        )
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
        environment["GARMIN_INSIGHT_LOCAL_PORT"] = str(BACKEND_PORT)
        environment["GARMIN_INSIGHT_DEV_ORIGIN"] = FRONTEND_URL
        environment["VITE_BACKEND_URL"] = BACKEND_URL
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
                        str(BACKEND_PORT),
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
                        str(FRONTEND_PORT),
                        "--strictPort",
                        "--bypass-lock",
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
                    "version": EXPECTED_VERSION,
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
