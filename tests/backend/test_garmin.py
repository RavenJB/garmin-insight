from __future__ import annotations

import base64
import json
import time
from pathlib import Path

import pytest
from garmin_personal_api.auth import PersonalApiAuthenticator

from backend.garmin_insight.garmin import (
    GARMIN_API_BASE_URL,
    CredentialStoreUnavailable,
    GarminAuthenticationError,
    GarminCredentialStore,
    GarminService,
)


class MemoryBackend:
    def __init__(self):
        self.values: dict[tuple[str, str], str] = {}

    def get_password(self, service: str, username: str) -> str | None:
        return self.values.get((service, username))

    def set_password(self, service: str, username: str, password: str) -> None:
        self.values[(service, username)] = password

    def delete_password(self, service: str, username: str) -> None:
        self.values.pop((service, username), None)


def test_credential_store_saves_and_deletes_only_through_backend():
    backend = MemoryBackend()
    store = GarminCredentialStore(backend)

    store.save_api_key("private-garmin-key")

    assert store.is_configured() is True
    assert store.get_api_key() == "private-garmin-key"
    assert store.delete_api_key() is True
    assert store.is_configured() is False


def test_credential_store_sanitizes_backend_errors():
    class BrokenBackend(MemoryBackend):
        def set_password(self, service: str, username: str, password: str) -> None:
            raise RuntimeError(f"backend error contains {password}")

    with pytest.raises(CredentialStoreUnavailable) as error:
        GarminCredentialStore(BrokenBackend()).save_api_key("must-not-be-reflected")
    assert "must-not-be-reflected" not in str(error.value)


def test_credential_store_rejects_non_system_backends(monkeypatch):
    monkeypatch.setattr("backend.garmin_insight.garmin.keyring.get_keyring", MemoryBackend)
    store = GarminCredentialStore()

    with pytest.raises(CredentialStoreUnavailable) as error:
        store.save_api_key("private-garmin-key")
    assert "private-garmin-key" not in str(error.value)
    assert "système" in str(error.value)


def test_connect_does_not_send_key_when_secure_storage_is_unavailable(tmp_path):
    class UnavailableStore:
        tested = False

        def ensure_available(self):
            raise CredentialStoreUnavailable("Coffre indisponible")

        def save_api_key(self, api_key: str):
            raise AssertionError("Should not save a credential without secure storage")

    store = UnavailableStore()

    class NeverCalledAuthenticator:
        base_url = GARMIN_API_BASE_URL

        def __init__(self, **kwargs):
            store.tested = True

        def obtain_token(self, api_key: str):
            store.tested = True

        def close(self):
            pass

    service = GarminService(store, tmp_path, authenticator_factory=NeverCalledAuthenticator)

    with pytest.raises(CredentialStoreUnavailable):
        service.connect("private-garmin-key")
    assert store.tested is False


def test_authentication_uses_official_host_and_deletes_temporary_cache(tmp_path):
    calls: list[tuple[str, Path]] = []

    class FakeAuthenticator:
        base_url = GARMIN_API_BASE_URL

        def __init__(self, *, bearer_token_cache_file: Path, timeout: float):
            assert timeout == 15
            self.cache_file = bearer_token_cache_file
            self.closed = False

        def obtain_token(self, api_key: str):
            calls.append((api_key, self.cache_file))
            self.cache_file.write_text('{"access_token":"temporary"}', encoding="utf-8")
            return object()

        def close(self):
            self.closed = True

    service = GarminService(
        GarminCredentialStore(MemoryBackend()),
        tmp_path,
        authenticator_factory=FakeAuthenticator,
    )

    service.test_api_key("sensitive-test-key")

    assert calls[0][0] == "sensitive-test-key"
    assert not calls[0][1].exists()
    assert list(tmp_path.iterdir()) == []


def test_official_authenticator_sends_key_only_to_garmin_token_endpoint(tmp_path):
    payload = (
        base64.urlsafe_b64encode(json.dumps({"exp": int(time.time()) + 3600}).encode())
        .decode()
        .rstrip("=")
    )
    token = f"header.{payload}.signature"

    class Response:
        ok = True
        text = token

    class FakeSession:
        def __init__(self):
            self.request = None
            self.closed = False

        def post(self, url, *, headers, timeout):
            self.request = (url, headers, timeout)
            return Response()

        def close(self):
            self.closed = True

    session = FakeSession()

    def factory(**kwargs):
        return PersonalApiAuthenticator(session=session, **kwargs)

    service = GarminService(
        GarminCredentialStore(MemoryBackend()),
        tmp_path,
        authenticator_factory=factory,
    )

    service.test_api_key("one-time-local-test-key")

    assert session.request[0].startswith(f"{GARMIN_API_BASE_URL}/personalapitoken-service/")
    assert session.request[1]["Authorization"] == "ApiKey one-time-local-test-key"
    assert session.closed is True
    assert list(tmp_path.iterdir()) == []


def test_authentication_fails_closed_for_non_garmin_override(tmp_path, monkeypatch):
    monkeypatch.setenv("GARMIN_PERSONAL_API_BASE_URL", "https://attacker.example")

    service = GarminService(GarminCredentialStore(MemoryBackend()), tmp_path)

    with pytest.raises(GarminAuthenticationError, match="hôte officiel"):
        service.test_api_key("sensitive-test-key")


def test_authentication_maps_http_error_without_reflecting_response_body(tmp_path):
    class RejectedAuthenticator:
        base_url = GARMIN_API_BASE_URL

        def __init__(self, **kwargs):
            pass

        def obtain_token(self, api_key: str):
            error = RuntimeError(f"server echoed {api_key}")
            error.status_code = 401
            raise error

        def close(self):
            pass

    service = GarminService(
        GarminCredentialStore(MemoryBackend()),
        tmp_path,
        authenticator_factory=RejectedAuthenticator,
    )

    with pytest.raises(GarminAuthenticationError) as error:
        service.test_api_key("sensitive-test-key")
    assert "sensitive-test-key" not in str(error.value)


def test_authentication_maps_garmin_http_400_as_rejected_key(tmp_path):
    class RejectedAuthenticator:
        base_url = GARMIN_API_BASE_URL

        def __init__(self, **kwargs):
            pass

        def obtain_token(self, api_key: str):
            error = RuntimeError(f"server echoed {api_key}")
            error.status_code = 400
            raise error

        def close(self):
            pass

    service = GarminService(
        GarminCredentialStore(MemoryBackend()),
        tmp_path,
        authenticator_factory=RejectedAuthenticator,
    )

    with pytest.raises(GarminAuthenticationError, match="Garmin a refusé la clé") as error:
        service.test_api_key("sensitive-test-key")
    assert "sensitive-test-key" not in str(error.value)


def test_key_validation_rejects_empty_value_before_network(tmp_path):
    service = GarminService(GarminCredentialStore(MemoryBackend()), tmp_path)

    with pytest.raises(GarminAuthenticationError, match="Saisissez"):
        service.test_api_key("  ")
