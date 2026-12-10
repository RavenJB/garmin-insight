from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Protocol

import keyring
from garmin_personal_api import GarminPersonalApiClient
from garmin_personal_api.auth import PersonalApiAuthenticator

GARMIN_API_KEY_SERVICE = "garmin-insight"
GARMIN_API_KEY_ACCOUNT = "personal-api-key"
GARMIN_API_BASE_URL = "https://personal.connectapi.garmin.com"


class SecretBackend(Protocol):
    def get_password(self, service: str, username: str) -> str | None: ...

    def set_password(self, service: str, username: str, password: str) -> None: ...

    def delete_password(self, service: str, username: str) -> None: ...


class CredentialStoreUnavailable(RuntimeError):
    """The operating system does not provide a usable private credential store."""


class GarminAuthenticationError(RuntimeError):
    """A Garmin credential was rejected or the official service was unavailable."""


class GarminCredentialStore:
    """Keep the user's Garmin API key in the operating system credential vault."""

    def __init__(self, backend: SecretBackend | None = None) -> None:
        self._backend = backend
        self._injected_backend = backend is not None

    def _backend_for_use(self) -> SecretBackend:
        if self._backend is None:
            try:
                self._backend = keyring.get_keyring()
            except Exception:
                raise CredentialStoreUnavailable(
                    "Le coffre-fort de mots de passe du système est indisponible."
                ) from None

        module = type(self._backend).__module__
        secure_modules = (
            {"keyring.backends.Windows"}
            if os.name == "nt"
            else {"keyring.backends.macOS"}
            if sys.platform == "darwin"
            else {"keyring.backends.SecretService", "keyring.backends.kwallet"}
        )
        if not self._injected_backend and module not in secure_modules:
            raise CredentialStoreUnavailable(
                "Aucun coffre-fort système sécurisé n’est disponible. "
                "Configurez le trousseau de votre système puis réessayez."
            )
        return self._backend

    def ensure_available(self) -> None:
        """Fail closed before sending a key if it cannot be saved securely."""
        self._backend_for_use()

    def is_configured(self) -> bool:
        try:
            value = self._backend_for_use().get_password(
                GARMIN_API_KEY_SERVICE, GARMIN_API_KEY_ACCOUNT
            )
            return value is not None
        except Exception:
            raise CredentialStoreUnavailable(
                "Le coffre-fort de mots de passe du système est indisponible."
            ) from None

    def save_api_key(self, api_key: str) -> None:
        try:
            self._backend_for_use().set_password(
                GARMIN_API_KEY_SERVICE, GARMIN_API_KEY_ACCOUNT, api_key
            )
        except CredentialStoreUnavailable:
            raise
        except Exception:
            raise CredentialStoreUnavailable(
                "Impossible d’enregistrer la clé dans le coffre-fort du système."
            ) from None

    def get_api_key(self) -> str | None:
        try:
            return self._backend_for_use().get_password(
                GARMIN_API_KEY_SERVICE, GARMIN_API_KEY_ACCOUNT
            )
        except Exception:
            raise CredentialStoreUnavailable(
                "Le coffre-fort de mots de passe du système est indisponible."
            ) from None

    def delete_api_key(self) -> bool:
        try:
            self._backend_for_use().delete_password(GARMIN_API_KEY_SERVICE, GARMIN_API_KEY_ACCOUNT)
            return True
        except keyring.errors.PasswordDeleteError:
            return False
        except Exception:
            raise CredentialStoreUnavailable(
                "Impossible de supprimer la clé du coffre-fort du système."
            ) from None


class GarminService:
    """Validate Garmin credentials through Garmin's official Personal API client."""

    def __init__(
        self,
        credential_store: GarminCredentialStore,
        data_dir: Path,
        *,
        authenticator_factory: Callable[..., PersonalApiAuthenticator] = PersonalApiAuthenticator,
        client_factory: Callable[..., GarminPersonalApiClient] = GarminPersonalApiClient,
    ) -> None:
        self._credential_store = credential_store
        self._data_dir = data_dir
        self._authenticator_factory = authenticator_factory
        self._client_factory = client_factory

    def connect(self, api_key: str) -> None:
        self._credential_store.ensure_available()
        self.test_api_key(api_key)
        self._credential_store.save_api_key(api_key)

    def test_api_key(self, api_key: str) -> None:
        """Exchange the key once; the official SDK's temporary token cache is deleted."""
        if not api_key or not api_key.strip():
            raise GarminAuthenticationError("Saisissez une clé Personal API Garmin.")

        self._data_dir.mkdir(parents=True, exist_ok=True)
        # The official client reads this variable. Fail closed if a local override could
        # send the API key or bearer token to a non-Garmin server.
        override = os.environ.get("GARMIN_PERSONAL_API_BASE_URL")
        if override and override.rstrip("/") != GARMIN_API_BASE_URL:
            raise GarminAuthenticationError(
                "L’URL Personal API configurée n’est pas l’hôte officiel Garmin."
            )

        authenticator = None
        try:
            with tempfile.TemporaryDirectory(prefix="garmin-auth-", dir=self._data_dir) as work_dir:
                cache_file = Path(work_dir) / "bearer-token.json"
                if os.name != "nt":
                    os.chmod(work_dir, 0o700)
                authenticator = self._authenticator_factory(
                    bearer_token_cache_file=cache_file,
                    timeout=15,
                )
                if authenticator.base_url.rstrip("/") != GARMIN_API_BASE_URL:
                    raise GarminAuthenticationError(
                        "L’URL Personal API configurée n’est pas l’hôte officiel Garmin."
                    )
                authenticator.obtain_token(api_key)
        except GarminAuthenticationError:
            raise
        except Exception as exc:
            status_code = getattr(exc, "status_code", None)
            if status_code in (400, 401, 403):
                raise GarminAuthenticationError(
                    "Garmin a refusé la clé. Vérifiez qu’elle est active, copiez-la à nouveau "
                    "depuis Garmin Connect ou générez-en une nouvelle."
                ) from None
            if status_code == 429:
                raise GarminAuthenticationError(
                    "Garmin limite temporairement les demandes. Réessayez plus tard."
                ) from None
            raise GarminAuthenticationError(
                "Impossible de vérifier la clé auprès de Garmin. "
                "Vérifiez votre connexion puis réessayez."
            ) from None
        finally:
            if authenticator is not None:
                authenticator.close()

    def disconnect(self) -> bool:
        return self._credential_store.delete_api_key()

    def has_credentials(self) -> bool:
        return self._credential_store.is_configured()

    @contextmanager
    def authenticated_client(self) -> Iterator[GarminPersonalApiClient]:
        """Use the official SDK with a temporary bearer-token cache for one sync run."""
        api_key = self._credential_store.get_api_key()
        if not api_key:
            raise GarminAuthenticationError("Aucune clé Personal API Garmin n’est configurée.")
        self._data_dir.mkdir(parents=True, exist_ok=True)
        override = os.environ.get("GARMIN_PERSONAL_API_BASE_URL")
        if override and override.rstrip("/") != GARMIN_API_BASE_URL:
            raise GarminAuthenticationError(
                "L’URL Personal API configurée n’est pas l’hôte officiel Garmin."
            )
        authenticator = None
        client = None
        try:
            with tempfile.TemporaryDirectory(prefix="garmin-sync-", dir=self._data_dir) as work_dir:
                cache_file = Path(work_dir) / "bearer-token.json"
                if os.name != "nt":
                    os.chmod(work_dir, 0o700)
                authenticator = self._authenticator_factory(
                    bearer_token_cache_file=cache_file,
                    timeout=30,
                )
                if authenticator.base_url.rstrip("/") != GARMIN_API_BASE_URL:
                    raise GarminAuthenticationError(
                        "L’URL Personal API configurée n’est pas l’hôte officiel Garmin."
                    )
                try:
                    token = authenticator.obtain_token(api_key)
                    client = self._client_factory(token.access_token, timeout=30)
                except Exception as exc:
                    status_code = getattr(exc, "status_code", None)
                    if status_code in (400, 401, 403):
                        raise GarminAuthenticationError(
                            "Garmin a refusé la clé ou l’accès aux données. "
                            "Vérifiez la clé dans Garmin Connect ou générez-en une nouvelle."
                        ) from None
                    if status_code == 429:
                        raise GarminAuthenticationError(
                            "Garmin limite temporairement les demandes. Réessayez plus tard."
                        ) from None
                    raise GarminAuthenticationError(
                        "La synchronisation Garmin a échoué. Vérifiez la connexion puis réessayez."
                    ) from None
                yield client
        finally:
            if client is not None:
                client.close()
            if authenticator is not None:
                authenticator.close()
