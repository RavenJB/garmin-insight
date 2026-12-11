from __future__ import annotations

import ipaddress
import os
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "GarminInsight"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "garmin-insight"


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GARMIN_INSIGHT_", env_file=".env", extra="ignore")

    data_dir: Path = default_data_dir()
    dev_origin: str | None = None
    local_port: int = Field(default=8000, ge=1024, le=65535)

    @field_validator("dev_origin")
    @classmethod
    def validate_dev_origin(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            parsed = urlsplit(value.strip())
            host = (parsed.hostname or "").lower()
            port = parsed.port
            loopback = host == "localhost" or ipaddress.ip_address(host).is_loopback
        except ValueError:
            loopback = False
            host = ""
            port = None
            parsed = urlsplit("")
        if (
            parsed.scheme.lower() != "http"
            or not parsed.netloc
            or not loopback
            or port is None
            or not 1 <= port <= 65535
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("L’origine de développement doit être une URL HTTP de boucle locale.")
        netloc = f"[{host}]:{port}" if ":" in host else f"{host}:{port}"
        return f"http://{netloc}"

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(self.data_dir / 'garmin-insight.sqlite3').as_posix()}"

    @property
    def allowed_origins(self) -> set[str]:
        origins = {
            f"http://127.0.0.1:{self.local_port}",
            f"http://localhost:{self.local_port}",
        }
        if self.dev_origin:
            origins.add(self.dev_origin.rstrip("/"))
        return origins
