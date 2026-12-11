from __future__ import annotations

from unittest.mock import patch

import pytest
from pydantic import ValidationError

from backend.garmin_insight.config import AppSettings
from backend.garmin_insight.security import (
    PAIRING_TTL_SECONDS,
    SESSION_TTL_SECONDS,
    PairingManager,
)


@pytest.mark.parametrize(
    "origin, expected",
    [
        ("http://127.0.0.1:5173", "http://127.0.0.1:5173"),
        ("http://localhost:5173/", "http://localhost:5173"),
        ("http://[::1]:5173", "http://[::1]:5173"),
    ],
)
def test_development_origin_accepts_only_canonical_loopback_http(tmp_path, origin, expected):
    assert AppSettings(data_dir=tmp_path, dev_origin=origin).dev_origin == expected


@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example:5173",
        "http://evil.example:5173",
        "http://192.168.1.20:5173",
        "http://user@127.0.0.1:5173",
        "http://127.0.0.1:5173/path",
        "http://127.0.0.1:5173?x=1",
        "http://127.0.0.1",
    ],
)
def test_development_origin_rejects_remote_or_ambiguous_urls(tmp_path, origin):
    with pytest.raises(ValidationError):
        AppSettings(data_dir=tmp_path, dev_origin=origin)


def test_custom_local_port_is_used_only_for_loopback_origins(tmp_path):
    settings = AppSettings(data_dir=tmp_path, local_port=18000)

    assert settings.allowed_origins == {
        "http://127.0.0.1:18000",
        "http://localhost:18000",
    }
    with pytest.raises(ValidationError):
        AppSettings(data_dir=tmp_path, local_port=80)


def test_pairing_code_is_single_use_and_expires():
    with patch("backend.garmin_insight.security.time.time", return_value=1000):
        manager = PairingManager()
        code = manager._pairing_code
    with patch(
        "backend.garmin_insight.security.time.time",
        return_value=1000 + PAIRING_TTL_SECONDS + 1,
    ):
        assert manager.pair(code) is None


def test_pairing_code_can_be_used_once_and_session_expires_or_is_revoked():
    with patch("backend.garmin_insight.security.time.time", return_value=1000):
        manager = PairingManager()
        paired = manager.pair(manager._pairing_code)
        assert paired is not None
        session_id, _csrf = paired
        assert manager.pair(manager._pairing_code) is None
        assert manager.get(session_id) is not None
    with patch(
        "backend.garmin_insight.security.time.time",
        return_value=1000 + SESSION_TTL_SECONDS + 1,
    ):
        assert manager.get(session_id) is None

    with patch("backend.garmin_insight.security.time.time", return_value=2000):
        manager = PairingManager()
        paired = manager.pair(manager._pairing_code)
        assert paired is not None
        session_id, _csrf = paired
        manager.revoke(session_id)
        assert manager.get(session_id) is None
