from concurrent.futures import Future
from datetime import UTC, date, datetime

from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select

from backend.garmin_insight.config import AppSettings
from backend.garmin_insight.db import Activity, DailyMetrics, Preferences, SyncRun
from backend.garmin_insight.main import create_app


class MemoryCredentialStore:
    def __init__(self):
        self.api_key = None

    def is_configured(self):
        return self.api_key is not None

    def ensure_available(self):
        return None

    def save_api_key(self, api_key):
        self.api_key = api_key

    def get_api_key(self):
        return self.api_key

    def delete_api_key(self):
        existed = self.api_key is not None
        self.api_key = None
        return existed


def make_client(tmp_path):
    settings = AppSettings(data_dir=tmp_path)
    app = create_app(settings, migrate=False, credential_store=MemoryCredentialStore())
    return app, TestClient(app, base_url="http://127.0.0.1:8000")


def test_health_and_environment_are_local_only(tmp_path):
    _, client = make_client(tmp_path)
    with client:
        assert client.get("/api/v1/health").json() == {
            "status": "ok",
            "version": "0.3.0",
            "local_only": True,
        }
        environment = client.get("/api/v1/environment").json()
        assert environment["backend"] is True
        assert environment["database"] is True


def test_fresh_database_is_initialized_by_alembic(tmp_path):
    settings = AppSettings(data_dir=tmp_path)
    app = create_app(settings, migrate=True)
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        assert client.get("/api/v1/health").status_code == 200
        tables = inspect(app.state.engine).get_table_names()
        assert "preferences" in tables
        assert "activities" in tables
        assert "daily_metrics" in tables
        assert "sync_runs" in tables
        assert "alembic_version" in tables


def test_pairing_is_one_use_and_mutations_require_csrf(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        code = app.state.pairing._pairing_code
        response = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        )
        assert response.status_code == 200
        csrf = response.json()["csrf_token"]
        assert "httponly" in response.headers["set-cookie"].lower()
        assert (
            client.post(
                "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
            ).status_code
            == 401
        )
        assert (
            client.put(
                "/api/v1/preferences",
                json={"sports": ["course"]},
                headers={"Origin": "http://127.0.0.1:8000"},
            ).status_code
            == 403
        )
        saved = client.put(
            "/api/v1/preferences",
            json={"sports": ["course", "vélo"], "weekly_goal_km": 32},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        assert saved.status_code == 200
        assert client.get("/api/v1/preferences").json()["sports"] == ["course", "vélo"]


def test_garmin_key_is_stored_locally_and_never_returned(tmp_path, monkeypatch):
    from backend.garmin_insight.garmin import GarminService

    monkeypatch.setattr(GarminService, "test_api_key", lambda self, api_key: None)
    app, client = make_client(tmp_path)
    with client:
        code = app.state.pairing._pairing_code
        pair = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        )
        csrf = pair.json()["csrf_token"]
        api_key = "garmin-private-key-never-returned"
        response = client.post(
            "/api/v1/garmin/connect",
            json={"api_key": api_key},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )

        assert response.status_code == 200
        assert response.json() == {"connected": True}
        assert api_key not in response.text
        assert app.state.garmin_credentials.get_api_key() == api_key
        assert client.get("/api/v1/garmin/status").json() == {"connected": True}
        assert "garmin_connected" not in client.get("/api/v1/preferences").json()

        app.state.garmin_sync_coordinator._future = Future()
        busy_disconnect = client.delete(
            "/api/v1/garmin/connect",
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        assert busy_disconnect.status_code == 409
        assert app.state.garmin_credentials.get_api_key() == api_key
        app.state.garmin_sync_coordinator._future = None

        disconnected = client.delete(
            "/api/v1/garmin/connect",
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        assert disconnected.status_code == 200
        assert disconnected.json() == {"connected": False}
        assert app.state.garmin_credentials.get_api_key() is None


def test_garmin_secret_is_not_reflected_by_validation_or_csrf_errors(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        code = app.state.pairing._pairing_code
        csrf = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        ).json()["csrf_token"]
        secret = "short-secret-sentinel"
        invalid = client.post(
            "/api/v1/garmin/connect",
            json={"api_key": "bad-key"},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        csrf_failure = client.post(
            "/api/v1/garmin/connect",
            json={"api_key": secret},
            headers={"Origin": "http://127.0.0.1:8000"},
        )

        assert invalid.status_code == 422
        assert "bad-key" not in invalid.text
        assert csrf_failure.status_code == 403
        assert secret not in csrf_failure.text


def test_rejects_untrusted_origin_and_host(tmp_path):
    _, client = make_client(tmp_path)
    with client:
        assert (
            client.get("/api/v1/health", headers={"Origin": "https://attacker.example"}).status_code
            == 403
        )
        assert client.get("/api/v1/health", headers={"Host": "garmin.localhost"}).status_code == 421


def test_demo_is_synthetic_and_not_saved_in_user_database(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        demo = client.get("/api/v1/demo").json()
        assert demo["synthetic"] is True
        assert len(demo["days"]) == 30
        assert demo["as_of"] == date.today().isoformat()
        assert demo["activities"][0]["date"] == date.today().isoformat()
        assert demo["activities"][0]["distance_km"] == 7.2
        with app.state.session_factory() as session:
            assert session.scalars(select(Preferences)).all() == []


def test_data_deletion_removes_saved_preferences(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        code = app.state.pairing._pairing_code
        csrf = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        ).json()["csrf_token"]
        client.put(
            "/api/v1/preferences",
            json={"sports": ["course"]},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        app.state.garmin_credentials.save_api_key("disposable-test-key")
        with app.state.session_factory() as session:
            session.add(
                Activity(garmin_activity_id="test-activity", updated_at="2026-12-10T00:00:00Z")
            )
            session.add(
                DailyMetrics(calendar_date=date(2026, 12, 10), updated_at="2026-12-10T00:00:00Z")
            )
            session.add(
                SyncRun(
                    started_at=datetime.now(UTC).isoformat(),
                    status="success",
                    from_date=date(2026, 12, 1),
                    to_date=date(2026, 12, 10),
                )
            )
            session.commit()
        response = client.delete(
            "/api/v1/data", headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf}
        )
        assert response.status_code == 200
        assert response.json()["deleted"] == "preferences_and_garmin_credentials"
        assert client.get("/api/v1/preferences").status_code == 401
        assert app.state.garmin_credentials.get_api_key() is None
        with app.state.session_factory() as session:
            assert session.scalar(select(func.count()).select_from(Activity)) == 0
            assert session.scalar(select(func.count()).select_from(DailyMetrics)) == 0
            assert session.scalar(select(func.count()).select_from(SyncRun)) == 0


def test_sync_endpoint_requires_csrf_and_connected_key(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        code = app.state.pairing._pairing_code
        csrf = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        ).json()["csrf_token"]
        no_csrf = client.post(
            "/api/v1/garmin/sync",
            json={},
            headers={"Origin": "http://127.0.0.1:8000"},
        )
        no_key = client.post(
            "/api/v1/garmin/sync",
            json={},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        status = client.get("/api/v1/garmin/sync")
        data = client.get("/api/v1/garmin/data")

        assert no_csrf.status_code == 403
        assert no_key.status_code == 409
        assert status.status_code == 200
        assert status.json() == {"latest": None, "last_successful": None, "history": []}
        assert data.status_code == 200
        assert data.json() == {
            "source": "garmin_personal_api",
            "activities": [],
            "daily_metrics": [],
        }


def test_recovery_analysis_is_local_session_protected_and_uses_saved_metrics(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        assert client.get("/api/v1/garmin/analysis/recovery").status_code == 401
        assert client.get("/api/v1/garmin/analysis/sleep").status_code == 401
        code = app.state.pairing._pairing_code
        client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        )
        with app.state.session_factory() as session:
            session.add(
                DailyMetrics(
                    calendar_date=date(2026, 12, 10),
                    hrv_last_night_avg_ms=52,
                    sleep_duration_s=7 * 3600,
                    updated_at="2026-12-10T00:00:00Z",
                )
            )
            session.add(
                Activity(
                    garmin_activity_id="utc-date-activity",
                    started_at_utc="2026-12-10T08:00:00+00:00",
                    updated_at="2026-12-10T08:00:00Z",
                )
            )
            session.commit()
        response = client.get("/api/v1/garmin/analysis/recovery")
        assert response.status_code == 200
        assert response.json()["source"] == "application_analysis"
        assert response.json()["state"] == "insufficient_data"
        sleep = client.get("/api/v1/garmin/analysis/sleep")
        assert sleep.status_code == 200
        assert sleep.json()["state"] == "available"
        assert sleep.json()["indicators"][0]["key"] == "sleep_duration_s"
        dated_data = client.get("/api/v1/garmin/data?from_date=2026-12-10&to_date=2026-12-10")
        assert [item["id"] for item in dated_data.json()["activities"]] == ["utc-date-activity"]
