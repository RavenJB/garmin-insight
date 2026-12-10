from __future__ import annotations

import secrets
import time
from dataclasses import dataclass

SESSION_COOKIE = "gi_session"
SESSION_TTL_SECONDS = 12 * 60 * 60
PAIRING_TTL_SECONDS = 5 * 60


@dataclass
class LocalSession:
    csrf_token: str
    expires_at: float


class PairingManager:
    """One-use console pairing code and short-lived in-memory browser sessions."""

    def __init__(self) -> None:
        self._pairing_code = secrets.token_urlsafe(32)
        self._pairing_expires_at = time.time() + PAIRING_TTL_SECONDS
        self._sessions: dict[str, LocalSession] = {}

    def pair(self, code: str) -> tuple[str, str] | None:
        if not self._pairing_code or time.time() > self._pairing_expires_at:
            return None
        if not secrets.compare_digest(code, self._pairing_code):
            return None
        self._pairing_code = ""
        session_id = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(32)
        self._sessions[session_id] = LocalSession(csrf, time.time() + SESSION_TTL_SECONDS)
        return session_id, csrf

    def get(self, session_id: str | None) -> LocalSession | None:
        if not session_id:
            return None
        session = self._sessions.get(session_id)
        if session and session.expires_at > time.time():
            return session
        self._sessions.pop(session_id, None)
        return None

    def revoke(self, session_id: str | None) -> None:
        if session_id:
            self._sessions.pop(session_id, None)
