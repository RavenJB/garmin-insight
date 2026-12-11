from concurrent.futures import Future
from datetime import UTC, date, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select

from backend.garmin_insight.config import AppSettings
from backend.garmin_insight.db import (
    Activity,
    AIConfiguration,
    DailyMetrics,
    Goal,
    PlannedSession,
    Preferences,
    SyncRun,
    WeeklyReport,
)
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


class MemoryAISecretStore:
    def __init__(self):
        self.api_key = None

    def get_openai_key(self):
        return self.api_key

    def save_openai_key(self, value):
        self.api_key = value

    def delete_openai_key(self):
        existed = self.api_key is not None
        self.api_key = None
        return existed


def make_client(tmp_path):
    settings = AppSettings(data_dir=tmp_path)
    app = create_app(
        settings,
        migrate=False,
        credential_store=MemoryCredentialStore(),
        ai_secret_store=MemoryAISecretStore(),
    )
    return app, TestClient(app, base_url="http://127.0.0.1:8000")


def test_health_and_environment_are_local_only(tmp_path):
    _, client = make_client(tmp_path)
    with client:
        assert client.get("/api/v1/health").json() == {
            "status": "ok",
            "version": "0.8.0",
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
        assert "ai_configuration" in tables
        assert "goals" in tables
        assert "planned_sessions" in tables
        assert "weekly_reports" in tables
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
        preflight = client.options(
            "/api/v1/preferences",
            headers={
                "Origin": "https://attacker.example",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        assert preflight.status_code == 400
        assert "access-control-allow-origin" not in preflight.headers
        assert "access-control-allow-private-network" not in preflight.headers


def test_allowed_development_origin_never_grants_private_network_access(tmp_path):
    settings = AppSettings(data_dir=tmp_path, dev_origin="http://127.0.0.1:5173")
    app = create_app(
        settings,
        migrate=False,
        credential_store=MemoryCredentialStore(),
        ai_secret_store=MemoryAISecretStore(),
    )
    with TestClient(app, base_url="http://127.0.0.1:8000") as client:
        preflight = client.options(
            "/api/v1/preferences",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Private-Network": "true",
            },
        )
        assert preflight.status_code == 400
        assert preflight.headers["access-control-allow-origin"] == "http://127.0.0.1:5173"
        assert "access-control-allow-private-network" not in preflight.headers


def test_ai_config_is_local_csrf_protected_and_never_returns_the_key(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        assert client.get("/api/v1/ai/config").status_code == 401
        csrf = client.post(
            "/api/v1/pair",
            json={"code": app.state.pairing._pairing_code},
            headers={"Origin": "http://127.0.0.1:8000"},
        ).json()["csrf_token"]
        key = "sk-test-sensitive-openai-key"
        denied = client.put(
            "/api/v1/ai/config",
            json={"provider": "openai", "model": "gpt-test", "openai_api_key": key},
            headers={"Origin": "http://127.0.0.1:8000"},
        )
        assert denied.status_code == 403
        saved = client.put(
            "/api/v1/ai/config",
            json={"provider": "openai", "model": "gpt-test", "openai_api_key": key},
            headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf},
        )
        assert saved.status_code == 200
        assert key not in saved.text
        assert app.state.ai_secret_store.api_key == key
        config = client.get("/api/v1/ai/config").json()
        assert config == {
            "provider": "openai",
            "model": "gpt-test",
            "ollama_url": "http://127.0.0.1:11434",
            "openai_key_configured": True,
        }
        assert key not in client.get("/api/v1/ai/config").text


def test_ai_summary_requires_explicit_external_consent_and_sends_minimum_summary(
    tmp_path, monkeypatch
):
    from backend.garmin_insight.ai import AIResult, OpenAIProvider

    app, client = make_client(tmp_path)
    sent = []

    def summarize(self, payload, **kwargs):
        sent.append(payload)
        return AIResult(
            period_summary="Résumé basé sur les données présentes.",
            key_observations=["Le sommeil moyen est disponible."],
            possible_relationships=[],
            training_suggestion="Ajustez selon votre récupération.",
            general_nutrition_hydration="Conseils généraux, sans quantité personnalisée.",
        )

    monkeypatch.setattr(OpenAIProvider, "summarize", summarize)
    with TestClient(app, base_url="http://127.0.0.1:8000") as unauthenticated:
        assert (
            unauthenticated.post(
                "/api/v1/ai/summary",
                json={},
                headers={"Origin": "http://127.0.0.1:8000"},
            ).status_code
            == 401
        )

    with client:
        csrf = client.post(
            "/api/v1/pair",
            json={"code": app.state.pairing._pairing_code},
            headers={"Origin": "http://127.0.0.1:8000"},
        ).json()["csrf_token"]
        app.state.ai_secret_store.api_key = "sk-test-sensitive-openai-key"
        with app.state.session_factory() as session:
            session.add(AIConfiguration(id=1, provider="openai", model="gpt-test"))
            session.add(
                DailyMetrics(
                    calendar_date=date(2026, 12, 10),
                    sleep_duration_s=7 * 3600,
                    hrv_last_night_avg_ms=50,
                    updated_at="2026-12-10T00:00:00Z",
                )
            )
            session.commit()
        headers = {"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf}
        denied = client.post("/api/v1/ai/summary", json={"period": "daily"}, headers=headers)
        assert denied.status_code == 403
        assert not sent
        result = client.post(
            "/api/v1/ai/summary",
            json={"period": "daily", "confirm_external": True},
            headers=headers,
        )
        assert result.status_code == 200, result.text
        assert result.json()["period_summary"] == "Résumé basé sur les données présentes."
        assert "metrics" in sent[0] and "activities" in sent[0]
        assert "garmin_activity_id" not in str(sent[0])
        no_csrf = client.post(
            "/api/v1/ai/summary",
            json={"period": "daily", "confirm_external": True},
            headers={"Origin": "http://127.0.0.1:8000"},
        )
        assert no_csrf.status_code == 403
        assert len(sent) == 1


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
        app.state.ai_secret_store.save_openai_key("sk-disposable-test-key")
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
            session.add(Goal(kind="strength_sessions_week", title="Force", target_value=4))
            session.add(
                PlannedSession(
                    planned_date=date(2026, 12, 12),
                    sport="strength",
                    session_type="strength",
                    title="Séance locale",
                )
            )
            session.add(
                WeeklyReport(
                    week_start=date(2026, 12, 7),
                    report_data={"week_start": "2026-12-07"},
                    generated_at=datetime.now(UTC).isoformat(),
                )
            )
            session.commit()
        response = client.delete(
            "/api/v1/data", headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf}
        )
        assert response.status_code == 200
        assert response.json()["deleted"] == "all_local_records_and_credentials"
        assert client.get("/api/v1/preferences").status_code == 401
        assert app.state.garmin_credentials.get_api_key() is None
        assert app.state.ai_secret_store.get_openai_key() is None
        with app.state.session_factory() as session:
            assert session.scalar(select(func.count()).select_from(Activity)) == 0
            assert session.scalar(select(func.count()).select_from(DailyMetrics)) == 0
            assert session.scalar(select(func.count()).select_from(SyncRun)) == 0
            assert session.scalar(select(func.count()).select_from(Goal)) == 0
            assert session.scalar(select(func.count()).select_from(PlannedSession)) == 0
            assert session.scalar(select(func.count()).select_from(WeeklyReport)) == 0
            assert session.scalar(select(func.count()).select_from(AIConfiguration)) == 0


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


def test_v04_coach_and_correlations_routes_are_local_session_protected(tmp_path):
    app, client = make_client(tmp_path)
    with client:
        routes = (
            "/api/v1/garmin/coach/daily",
            "/api/v1/garmin/coach/weekly",
            "/api/v1/garmin/analysis/correlations",
        )
        assert [client.get(path).status_code for path in routes] == [401, 401, 401]
        code = app.state.pairing._pairing_code
        paired = client.post(
            "/api/v1/pair", json={"code": code}, headers={"Origin": "http://127.0.0.1:8000"}
        )
        assert paired.status_code == 200
        with app.state.session_factory() as session:
            session.add(
                DailyMetrics(
                    calendar_date=date(2026, 12, 10),
                    sleep_duration_s=7 * 3600,
                    hrv_last_night_avg_ms=50,
                    updated_at="2026-12-10T00:00:00Z",
                )
            )
            session.commit()
        daily = client.get(routes[0])
        weekly = client.get(routes[1])
        correlations = client.get(routes[2])
        assert daily.status_code == weekly.status_code == correlations.status_code == 200
        assert daily.json()["source"] == "deterministic_engine"
        assert weekly.json()["period"] == "weekly"
        assert correlations.json()["minimum_observations"] == 8


def test_v05_goals_calendar_reports_predictions_and_exports_are_local_and_protected(tmp_path):
    app, client = make_client(tmp_path)
    today = date.today()
    with client:
        assert client.get("/api/v1/goals").status_code == 401
        pair = client.post(
            "/api/v1/pair",
            json={"code": app.state.pairing._pairing_code},
            headers={"Origin": "http://127.0.0.1:8000"},
        ).json()
        headers = {"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": pair["csrf_token"]}
        with app.state.session_factory() as session:
            session.add(
                Activity(
                    garmin_activity_id="strength-v05",
                    sport_type="strength_training",
                    name="Powerlifting",
                    started_at_local=f"{today.isoformat()}T18:00:00",
                    duration_s=3600,
                    updated_at=f"{today.isoformat()}T20:00:00Z",
                )
            )
            session.add(
                DailyMetrics(
                    calendar_date=today,
                    sleep_duration_s=7 * 3600,
                    updated_at=f"{today.isoformat()}T00:00:00Z",
                )
            )
            session.commit()

        created_goal = client.post(
            "/api/v1/goals",
            json={"kind": "strength_sessions_week", "title": "Musculation", "target_value": 4},
            headers=headers,
        )
        assert created_goal.status_code == 201
        goals = client.get("/api/v1/goals").json()["goals"]
        assert goals[0]["current_value"] == 1
        assert goals[0]["progress_percent"] == 25
        available_types = client.get("/api/v1/goals").json()["available_types"]
        assert any(
            item["kind"] == "sleep_regularity" and not item["available"] for item in available_types
        )

        planned = client.post(
            "/api/v1/calendar/planned",
            json={
                "planned_date": today.isoformat(),
                "sport": "strength",
                "session_type": "strength",
                "title": "Bas du corps",
            },
            headers=headers,
        )
        assert planned.status_code == 201
        calendar = client.get(f"/api/v1/calendar?from_date={today}&to_date={today}").json()
        assert len(calendar["planned"]) == len(calendar["completed"]) == 1
        assert calendar["planned"][0]["source"] == "planned"
        assert calendar["completed"][0]["source"] == "garmin"

        monday = today - timedelta(days=today.weekday())
        report = client.get(f"/api/v1/reports/weekly?week_start={monday}")
        assert report.status_code == 200
        assert report.json()["training_volume"]["strength_sessions"] == 1
        history = client.get("/api/v1/reports/weekly/history").json()["reports"]
        assert history[0]["week_start"] == monday.isoformat()
        predictions = client.get("/api/v1/performance/predictions").json()
        assert all(item["state"] == "insufficient_data" for item in predictions["results"])

        exported = client.get(
            f"/api/v1/export?format=json&from_date={today}&to_date={today}&categories=activities,health_metrics"
        )
        assert exported.status_code == 200
        assert len(exported.json()["records"]) == 2
        csv_export = client.get(
            f"/api/v1/export?format=csv&from_date={today}&to_date={today}&categories=activities"
        )
        assert csv_export.headers["content-type"].startswith("text/csv")
        assert "strength-v05" in csv_export.text
        assert (
            client.post(
                "/api/v1/goals",
                json={"kind": "strength_sessions_week", "title": "No CSRF", "target_value": 3},
                headers={"Origin": "http://127.0.0.1:8000"},
            ).status_code
            == 403
        )
