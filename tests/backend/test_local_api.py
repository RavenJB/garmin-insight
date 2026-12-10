from fastapi.testclient import TestClient
from sqlalchemy import inspect, select

from backend.garmin_insight.config import AppSettings
from backend.garmin_insight.db import Preferences
from backend.garmin_insight.main import create_app


def make_client(tmp_path):
    settings = AppSettings(data_dir=tmp_path)
    app = create_app(settings, migrate=False)
    return app, TestClient(app, base_url="http://127.0.0.1:8000")


def test_health_and_environment_are_local_only(tmp_path):
    _, client = make_client(tmp_path)
    with client:
        assert client.get("/api/v1/health").json() == {
            "status": "ok",
            "version": "0.1.0",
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
        response = client.delete(
            "/api/v1/data", headers={"Origin": "http://127.0.0.1:8000", "X-GI-CSRF": csrf}
        )
        assert response.status_code == 200
        assert response.json()["deleted"] == "preferences"
        assert client.get("/api/v1/preferences").status_code == 401
