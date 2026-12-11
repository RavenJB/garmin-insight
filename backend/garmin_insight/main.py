from __future__ import annotations

import logging
import secrets
import sys
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Literal

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import func
from sqlalchemy.orm import Session

from .ai import (
    AIError,
    AIResult,
    AISecretStore,
    OllamaProvider,
    OpenAIProvider,
    validate_local_ollama_model,
)
from .analysis import assess_recovery, assess_sleep
from .coach import analyze_period, compute_correlations
from .config import AppSettings
from .db import (
    Activity,
    AIConfiguration,
    DailyMetrics,
    Preferences,
    SyncRun,
    get_preferences,
    make_engine,
    make_session_factory,
)
from .garmin import (
    CredentialStoreUnavailable,
    GarminAuthenticationError,
    GarminCredentialStore,
    GarminService,
)
from .security import SESSION_COOKIE, PairingManager
from .sync import (
    MAX_SYNC_DAYS,
    GarminSyncService,
    SyncCoordinator,
    serialize_sync_run,
)

logger = logging.getLogger("garmin_insight")
LOCAL_PORT = 8000
logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


class PairRequest(BaseModel):
    code: str = Field(min_length=30, max_length=128)


class GarminConnectInput(BaseModel):
    api_key: SecretStr = Field(min_length=16, max_length=4096)


class SyncInput(BaseModel):
    from_date: date | None = None
    to_date: date | None = None


class PreferencesInput(BaseModel):
    sports: list[str] = Field(default_factory=list, max_length=8)
    unit_system: str = Field(default="metric", pattern="^(metric|imperial)$")
    timezone: str = Field(default="Europe/Paris", min_length=1, max_length=64)
    weekly_goal_km: float = Field(default=25, ge=0, le=500)
    language: str = Field(default="fr", pattern="^(fr|en)$")


class AIConfigurationInput(BaseModel):
    provider: Literal["none", "openai", "ollama"]
    model: str | None = Field(default=None, max_length=128)
    ollama_url: str = Field(default="http://127.0.0.1:11434", max_length=256)
    openai_api_key: SecretStr | None = Field(default=None, min_length=16, max_length=4096)


class AIAnalysisInput(BaseModel):
    period: Literal["daily", "weekly"] = "daily"
    confirm_external: bool = False


def _session_dependency(request: Request) -> Session:
    factory = request.app.state.session_factory
    with factory() as session:
        yield session


def _authenticated(request: Request) -> tuple[str, str]:
    session_id = request.cookies.get(SESSION_COOKIE)
    browser_session = request.app.state.pairing.get(session_id)
    if not browser_session:
        raise HTTPException(
            status_code=401, detail="Session locale expirée. Reconnectez l’application."
        )
    return session_id, browser_session.csrf_token


def create_app(
    settings: AppSettings | None = None,
    *,
    migrate: bool = True,
    credential_store: GarminCredentialStore | None = None,
    ai_secret_store: AISecretStore | None = None,
) -> FastAPI:
    settings = settings or AppSettings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = make_engine(settings.database_url)
    factory = make_session_factory(engine)
    pairing = PairingManager()
    credential_store = credential_store or GarminCredentialStore()
    ai_secret_store = ai_secret_store or AISecretStore()
    garmin_service = GarminService(credential_store, settings.data_dir)
    sync_service = GarminSyncService(garmin_service, factory)
    sync_coordinator = SyncCoordinator(sync_service)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        if migrate:
            config = Config(str(Path(__file__).parents[2] / "alembic.ini"))
            config.set_main_option("sqlalchemy.url", settings.database_url.replace("%", "%%"))
            command.upgrade(config, "head")
        else:
            from .db import Base

            Base.metadata.create_all(engine)
        with engine.begin() as connection:
            connection.exec_driver_sql("PRAGMA journal_mode=WAL")
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
        # This is a one-time local pairing code, never a Garmin or AI secret.
        print(
            f"\nGarmin Insight — code de jumelage (valide 5 min) : {pairing._pairing_code}\n",
            file=sys.stderr,
        )
        sync_coordinator.start_daily_scheduler()
        yield
        sync_coordinator.stop()
        engine.dispose()

    app = FastAPI(
        title="Garmin Insight",
        version="0.4.0",
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
    )
    app.state.settings = settings
    app.state.engine = engine
    app.state.session_factory = factory
    app.state.pairing = pairing
    app.state.garmin_credentials = credential_store
    app.state.ai_secret_store = ai_secret_store
    app.state.garmin_service = garmin_service
    app.state.garmin_sync = sync_service
    app.state.garmin_sync_coordinator = sync_coordinator

    @app.exception_handler(RequestValidationError)
    async def validation_error_without_input(request: Request, exc: RequestValidationError):
        # Pydantic's default error shape can echo invalid input. Never reflect a submitted
        # Personal API key (or another request value) back through a local HTTP response.
        errors = [
            {key: value for key, value in error.items() if key != "input"} for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    @app.middleware("http")
    async def local_boundary(request: Request, call_next):
        host = request.headers.get("host", "").lower()
        allowed_hosts = {f"127.0.0.1:{LOCAL_PORT}", f"localhost:{LOCAL_PORT}"}
        if settings.dev_origin:
            from urllib.parse import urlparse

            dev = urlparse(settings.dev_origin)
            if dev.netloc:
                allowed_hosts.add(dev.netloc.lower())
        if host not in allowed_hosts:
            return Response(status_code=421, content="Hôte local non autorisé")

        origin = request.headers.get("origin")
        if origin is not None and origin.rstrip("/") not in settings.allowed_origins:
            return Response(status_code=403, content="Origine non autorisée")
        if request.method not in {"GET", "HEAD", "OPTIONS"} and origin is None:
            return Response(status_code=403, content="Origine requise")
        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=sorted(settings.allowed_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-GI-CSRF"],
        max_age=300,
    )

    @app.get("/api/v1/health")
    def health():
        return {"status": "ok", "version": "0.4.0", "local_only": True}

    @app.get("/api/v1/environment")
    def environment(request: Request):
        frontend_dist = Path(__file__).parents[2] / "frontend" / "dist" / "index.html"
        python_version = ".".join(map(str, sys.version_info[:3]))
        return {
            "python_version": python_version,
            "backend": True,
            "backend_dependencies": True,
            "database": request.app.state.engine.dialect.name == "sqlite",
            "frontend": frontend_dist.is_file() or bool(settings.dev_origin),
            "frontend_mode": "serveur Vite autorisé"
            if settings.dev_origin
            else "production"
            if frontend_dist.is_file()
            else "dev-server requis",
        }

    @app.get("/api/v1/setup")
    def setup_status(session: Session = Depends(_session_dependency)):
        value = get_preferences(session)
        return {"complete": value.setup_complete}

    @app.post("/api/v1/pair")
    def pair(body: PairRequest, response: Response, request: Request):
        result = request.app.state.pairing.pair(body.code)
        if result is None:
            raise HTTPException(status_code=401, detail="Code de jumelage invalide ou expiré")
        session_id, csrf = result
        response.set_cookie(
            SESSION_COOKIE,
            session_id,
            httponly=True,
            secure=False,  # Local HTTP loopback; localhost is a browser secure context.
            samesite="strict",
            max_age=12 * 60 * 60,
            path="/",
        )
        return {"csrf_token": csrf}

    @app.get("/api/v1/session")
    def session_info(request: Request):
        _, csrf = _authenticated(request)
        return {"csrf_token": csrf}

    @app.delete("/api/v1/session")
    def logout(
        request: Request,
        response: Response,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        session_id, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        request.app.state.pairing.revoke(session_id)
        response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
        return {"ok": True}

    @app.get("/api/v1/preferences")
    def read_preferences(request: Request, session: Session = Depends(_session_dependency)):
        _authenticated(request)
        value = get_preferences(session)
        return {
            "setup_complete": value.setup_complete,
            "sports": value.sports,
            "unit_system": value.unit_system,
            "timezone": value.timezone,
            "weekly_goal_km": value.weekly_goal_km,
            "language": value.language,
            "ai_provider": "none",
        }

    @app.get("/api/v1/garmin/status")
    def garmin_status(request: Request):
        _authenticated(request)
        try:
            return {"connected": credential_store.is_configured()}
        except CredentialStoreUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None

    @app.post("/api/v1/garmin/connect")
    def connect_garmin(
        body: GarminConnectInput,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        try:
            garmin_service.connect(body.api_key.get_secret_value())
        except GarminAuthenticationError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from None
        except CredentialStoreUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        return {"connected": True}

    @app.delete("/api/v1/garmin/connect")
    def disconnect_garmin(
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        if sync_coordinator.is_running():
            raise HTTPException(
                status_code=409,
                detail="Attendez la fin de la synchronisation avant de déconnecter Garmin.",
            )
        try:
            credential_store.delete_api_key()
        except CredentialStoreUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        return {"connected": False}

    @app.get("/api/v1/garmin/sync")
    def garmin_sync_status(request: Request):
        _authenticated(request)
        latest = sync_service.latest_run()
        return {
            "latest": serialize_sync_run(latest),
            "last_successful": serialize_sync_run(sync_service.latest_success()),
            "history": [serialize_sync_run(item) for item in sync_service.history()],
        }

    @app.post("/api/v1/garmin/sync", status_code=202)
    def start_garmin_sync(
        body: SyncInput,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        try:
            connected = credential_store.is_configured()
        except CredentialStoreUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        if not connected:
            raise HTTPException(status_code=409, detail="Connectez d’abord votre compte Garmin.")
        default_from, default_to = sync_service.default_window()
        from_date = body.from_date or default_from
        to_date = body.to_date or default_to
        if from_date > to_date:
            raise HTTPException(
                status_code=422, detail="La date de début doit précéder la date de fin."
            )
        if (to_date - from_date).days >= MAX_SYNC_DAYS:
            raise HTTPException(
                status_code=422,
                detail=f"La période maximale de synchronisation est de {MAX_SYNC_DAYS} jours.",
            )
        if not sync_coordinator.start(body.from_date, body.to_date):
            raise HTTPException(status_code=409, detail="Une synchronisation est déjà en cours.")
        return {"started": True}

    @app.get("/api/v1/garmin/data")
    def read_garmin_data(
        request: Request,
        from_date: date | None = Query(default=None),
        to_date: date | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        if from_date and to_date and from_date > to_date:
            raise HTTPException(
                status_code=422, detail="La date de début doit précéder la date de fin."
            )
        activity_query = session.query(Activity)
        activity_date = func.coalesce(Activity.started_at_local, Activity.started_at_utc)
        if from_date:
            activity_query = activity_query.filter(activity_date >= from_date.isoformat())
        if to_date:
            activity_query = activity_query.filter(
                activity_date < (to_date + timedelta(days=1)).isoformat()
            )
        metric_query = session.query(DailyMetrics)
        if from_date:
            metric_query = metric_query.filter(DailyMetrics.calendar_date >= from_date)
        if to_date:
            metric_query = metric_query.filter(DailyMetrics.calendar_date <= to_date)
        activity_query = activity_query.order_by(Activity.started_at_utc.desc()).limit(limit)
        metric_query = metric_query.order_by(DailyMetrics.calendar_date.desc()).limit(limit)
        activities = activity_query.all()
        metrics = metric_query.all()
        return {
            "source": "garmin_personal_api",
            "activities": [
                {
                    "id": item.garmin_activity_id,
                    "name": item.name,
                    "sport_type": item.sport_type,
                    "sport_sub_type": item.sport_sub_type,
                    "started_at_utc": item.started_at_utc,
                    "started_at_local": item.started_at_local,
                    "distance_m": item.distance_m,
                    "duration_s": item.duration_s,
                    "elapsed_duration_s": item.elapsed_duration_s,
                    "elevation_gain_m": item.elevation_gain_m,
                    "average_speed_mps": item.average_speed_mps,
                    "calories_kcal": item.calories_kcal,
                    "average_hr_bpm": item.average_hr_bpm,
                    "max_hr_bpm": item.max_hr_bpm,
                    "average_cadence": item.average_cadence,
                    "average_power_w": item.average_power_w,
                    "vo2_max": item.vo2_max,
                    "aerobic_training_effect": item.aerobic_training_effect,
                    "anaerobic_training_effect": item.anaerobic_training_effect,
                }
                for item in activities
            ],
            "daily_metrics": [
                {
                    key: getattr(item, key)
                    for key in DailyMetrics.__table__.columns.keys()
                    if key != "id"
                }
                for item in metrics
            ],
        }

    @app.get("/api/v1/garmin/analysis/recovery")
    def read_recovery_analysis(
        request: Request,
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        result = assess_recovery(metrics, activities)
        result["source"] = "application_analysis"
        return result

    @app.get("/api/v1/garmin/analysis/sleep")
    def read_sleep_analysis(
        request: Request,
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        result = assess_sleep(metrics)
        result["source"] = "application_analysis"
        return result

    @app.get("/api/v1/garmin/coach/daily")
    def read_daily_coach(
        request: Request,
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        return analyze_period(metrics, activities, period="daily")

    @app.get("/api/v1/garmin/coach/weekly")
    def read_weekly_coach(
        request: Request,
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        return analyze_period(metrics, activities, period="weekly")

    @app.get("/api/v1/garmin/analysis/correlations")
    def read_correlations(
        request: Request,
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        return compute_correlations(metrics, activities)

    @app.get("/api/v1/ai/config")
    def read_ai_config(request: Request, session: Session = Depends(_session_dependency)):
        _authenticated(request)
        config = session.get(AIConfiguration, 1)
        try:
            key_configured = ai_secret_store.get_openai_key() is not None
        except AIError:
            key_configured = False
        return {
            "provider": config.provider if config else "none",
            "model": config.model if config else None,
            "ollama_url": config.ollama_url if config else "http://127.0.0.1:11434",
            "openai_key_configured": key_configured,
        }

    @app.put("/api/v1/ai/config")
    def save_ai_config(
        body: AIConfigurationInput,
        request: Request,
        session: Session = Depends(_session_dependency),
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        from .ai import validate_ollama_url

        try:
            ollama_url = validate_ollama_url(body.ollama_url)
            if body.provider == "ollama" and body.model:
                validate_local_ollama_model(body.model)
            if body.openai_api_key is not None and body.openai_api_key.get_secret_value():
                ai_secret_store.save_openai_key(body.openai_api_key.get_secret_value())
        except AIError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from None
        config = session.get(AIConfiguration, 1)
        if config is None:
            config = AIConfiguration(id=1)
            session.add(config)
        config.provider = body.provider
        config.model = body.model.strip() if body.model else None
        config.ollama_url = ollama_url
        session.commit()
        return {"ok": True}

    @app.post("/api/v1/ai/models")
    def list_ai_models(
        request: Request,
        session: Session = Depends(_session_dependency),
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        config = session.get(AIConfiguration, 1)
        provider_name = config.provider if config else "none"
        if provider_name == "none":
            raise HTTPException(status_code=409, detail="Choisissez d’abord OpenAI ou Ollama.")
        try:
            if provider_name == "openai":
                models = OpenAIProvider().list_models(api_key=ai_secret_store.get_openai_key())
            else:
                models = OllamaProvider().list_models(
                    base_url=config.ollama_url if config else None
                )
        except AIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from None
        return {"provider": provider_name, "models": models}

    @app.delete("/api/v1/ai/key")
    def delete_openai_key(
        request: Request, csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        try:
            ai_secret_store.delete_openai_key()
        except AIError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        return {"openai_key_configured": False}

    @app.post("/api/v1/ai/summary", response_model=AIResult)
    def generate_ai_summary(
        body: AIAnalysisInput,
        request: Request,
        session: Session = Depends(_session_dependency),
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        config = session.get(AIConfiguration, 1)
        provider_name = config.provider if config else "none"
        if provider_name == "none" or not config or not config.model:
            raise HTTPException(
                status_code=409, detail="Configurez un fournisseur et un modèle IA."
            )
        if provider_name == "openai" and not body.confirm_external:
            raise HTTPException(
                status_code=403,
                detail="Confirmez l’envoi des indicateurs de cette période à OpenAI.",
            )
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        deterministic = analyze_period(metrics, activities, period=body.period)
        if deterministic["state"] != "available":
            raise HTTPException(
                status_code=422, detail="Données insuffisantes pour une synthèse IA."
            )
        payload = {
            "period": body.period,
            "observation_period": deterministic["observation_period"],
            "recovery_state": deterministic["recovery_state"],
            "metrics": [
                {
                    "label": item["label"],
                    "value": item["current_mean"],
                    "unit": item["unit"],
                    "personal_baseline": item["personal_baseline"],
                    "observations": item["observations"],
                }
                for item in deterministic["metrics"]
            ],
            "activities": [
                {
                    "sport": item["sport"],
                    "sessions": item["sessions"],
                    "duration_hours": item["duration_hours"],
                    "distance_m": item["distance_m"],
                    "average_hr_bpm": item["average_hr_bpm"],
                }
                for item in deterministic["activities"]
            ],
            "correlations": [],
            "rule_based_recommendations": deterministic["recommendations"],
        }
        try:
            if provider_name == "openai":
                result = OpenAIProvider().summarize(
                    payload,
                    model=config.model,
                    api_key=ai_secret_store.get_openai_key(),
                )
            else:
                result = OllamaProvider().summarize(
                    payload,
                    model=config.model,
                    base_url=config.ollama_url,
                )
        except AIError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from None
        return result

    @app.put("/api/v1/preferences")
    def save_preferences(
        body: PreferencesInput,
        request: Request,
        session: Session = Depends(_session_dependency),
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        _, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        value = get_preferences(session)
        value.sports = body.sports
        value.unit_system = body.unit_system
        value.timezone = body.timezone
        value.weekly_goal_km = body.weekly_goal_km
        value.language = body.language
        value.setup_complete = True
        session.commit()
        return {"ok": True}

    @app.get("/api/v1/demo")
    def demo_data():
        # Synthetic data is served separately and is never persisted with personal records.
        from .demo import demo_payload

        return demo_payload()

    @app.delete("/api/v1/data")
    def delete_local_data(
        request: Request,
        response: Response,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
    ):
        session_id, expected = _authenticated(request)
        if not csrf or not secrets.compare_digest(csrf, expected):
            raise HTTPException(status_code=403, detail="Jeton CSRF invalide")
        if sync_coordinator.is_running():
            raise HTTPException(
                status_code=409,
                detail="Attendez la fin de la synchronisation avant d’effacer les données.",
            )
        try:
            garmin_service.disconnect()
            ai_secret_store.delete_openai_key()
        except CredentialStoreUnavailable as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        except AIError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from None
        request.app.state.pairing.revoke(session_id)
        with factory() as session:
            session.query(Activity).delete(synchronize_session=False)
            session.query(DailyMetrics).delete(synchronize_session=False)
            session.query(SyncRun).delete(synchronize_session=False)
            session.query(Preferences).delete()
            session.query(AIConfiguration).delete()
            session.commit()
        response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
        return {"ok": True, "deleted": "preferences_and_local_credentials"}

    frontend_index = Path(__file__).parents[2] / "frontend" / "dist" / "index.html"

    @app.get("/{path:path}", include_in_schema=False)
    def frontend(path: str):
        asset = (frontend_index.parent / path).resolve()
        if (
            frontend_index.is_file()
            and frontend_index.parent.resolve() in asset.parents
            and asset.is_file()
        ):
            return FileResponse(asset)
        if frontend_index.is_file():
            return FileResponse(frontend_index)
        raise HTTPException(status_code=404, detail="Interface de développement indisponible")

    return app


app = create_app()
