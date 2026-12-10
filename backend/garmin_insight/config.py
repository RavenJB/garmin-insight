from __future__ import annotations

import os
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


def default_data_dir() -> Path:
    if os.name == "nt":
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "GarminInsight"
    return Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "garmin-insight"


class AppSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="GARMIN_INSIGHT_", env_file=".env", extra="ignore")

    data_dir: Path = default_data_dir()
    dev_origin: str | None = None

    @property
    def database_url(self) -> str:
        return f"sqlite:///{(self.data_dir / 'garmin-insight.sqlite3').as_posix()}"

    @property
    def allowed_origins(self) -> set[str]:
        origins = {"http://127.0.0.1:8000", "http://localhost:8000"}
        if self.dev_origin:
            origins.add(self.dev_origin.rstrip("/"))
        return origins
