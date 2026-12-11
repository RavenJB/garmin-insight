"""Fail when the backend, Python package and npm package versions diverge."""

from __future__ import annotations

import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    frontend = json.loads((ROOT / "frontend" / "package.json").read_text(encoding="utf-8"))
    lock = json.loads((ROOT / "frontend" / "package-lock.json").read_text(encoding="utf-8"))
    backend_source = (ROOT / "backend" / "garmin_insight" / "__init__.py").read_text(
        encoding="utf-8"
    )
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']\s*$', backend_source, re.M)
    versions = {
        "pyproject": pyproject["project"]["version"],
        "backend": match.group(1) if match else None,
        "frontend": frontend["version"],
        "package-lock": lock["version"],
        "package-lock root": lock["packages"][""]["version"],
    }
    if None in versions.values() or len(set(versions.values())) != 1:
        details = ", ".join(f"{name}={version or 'absente'}" for name, version in versions.items())
        print(f"Versions du projet incohérentes : {details}")
        return 1
    print(f"Versions cohérentes : {next(iter(versions.values()))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
