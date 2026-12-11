from __future__ import annotations

import json
import logging
import secrets
import sys
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from alembic import command
from alembic.config import Config
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, SecretStr, model_validator
from sqlalchemy import func
from sqlalchemy.orm import Session

from . import __version__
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
    Goal,
    PlannedSession,
    Preferences,
    SyncRun,
    WeeklyReport,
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
from .planning import (
    GOAL_TYPES,
    build_weekly_report,
    calculate_goal_progress,
    encode_csv,
    predict_running_performances,
)
from .security import SESSION_COOKIE, PairingManager
from .sync import (
    MAX_SYNC_DAYS,
    GarminSyncService,
    SyncCoordinator,
    serialize_sync_run,
)

logger = logging.getLogger("garmin_insight")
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


GoalKind = Literal[
    "strength_sessions_week",
    "cycling_sessions_week",
    "running_sessions_week",
    "running_distance_km_week",
    "sleep_hours_weekly_avg",
    "sleep_regularity",
    "race_5k_seconds",
    "race_10k_seconds",
    "race_half_seconds",
]


class GoalInput(BaseModel):
    kind: GoalKind
    title: str = Field(min_length=1, max_length=120)
    target_value: float = Field(gt=0, le=100_000)
    active: bool = True


class PlannedSessionInput(BaseModel):
    planned_date: date
    sport: Literal["strength", "cycling", "running", "recovery"]
    session_type: Literal["strength", "cycling", "easy_run", "intervals", "long_run", "recovery"]
    title: str = Field(min_length=1, max_length=120)
    notes: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def validate_sport_type(self):
        expected = {
            "strength": "strength",
            "cycling": "cycling",
            "easy_run": "running",
            "intervals": "running",
            "long_run": "running",
            "recovery": "recovery",
        }[self.session_type]
        if self.sport != expected:
            raise ValueError("Le type de séance ne correspond pas au sport sélectionné.")
        return self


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


def _local_today(session: Session) -> date:
    preferences = get_preferences(session)
    try:
        return datetime.now(ZoneInfo(preferences.timezone)).date()
    except (ZoneInfoNotFoundError, ValueError):
        return date.today()


def _require_csrf(request: Request, csrf: str | None) -> None:
    _, expected = _authenticated(request)
    if not csrf or not secrets.compare_digest(csrf, expected):
        raise HTTPException(status_code=403, detail="Jeton CSRF invalide")


def _goal_history(
    goal: Goal,
    metrics: list[DailyMetrics],
    activities: list[Activity],
    *,
    today: date,
    predictions: list[dict],
    sync_runs: list[SyncRun],
) -> list[dict]:
    if goal.kind.startswith("race_") or goal.kind == "sleep_regularity":
        return []
    try:
        created = date.fromisoformat(goal.created_at[:10])
    except (TypeError, ValueError):
        created = today
    current_monday = today - timedelta(days=today.weekday())
    history = []
    for offset in range(11, -1, -1):
        start = current_monday - timedelta(days=7 * offset)
        end = min(start + timedelta(days=6), today)
        if end < created:
            continue
        progress = calculate_goal_progress(
            goal.kind,
            goal.target_value,
            metrics,
            activities,
            today=end,
            predictions=predictions,
            activity_data_available=_activity_coverage(sync_runs, start, end),
        )
        history.append(
            {
                "week_start": start.isoformat(),
                "value": progress["current_value"],
                "progress_percent": progress["progress_percent"],
            }
        )
    return history


def _activity_coverage(sync_runs: list[SyncRun], start: date, end: date) -> bool:
    return any(
        run.status == "success" and run.from_date <= start and run.to_date >= end
        for run in sync_runs
    )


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
        version=__version__,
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
        allowed_hosts = {
            f"127.0.0.1:{settings.local_port}",
            f"localhost:{settings.local_port}",
        }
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
        return {"status": "ok", "version": __version__, "local_only": True}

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

    @app.get("/api/v1/reports/weekly")
    def read_weekly_report(
        request: Request,
        week_start: date | None = Query(default=None),
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        today = _local_today(session)
        start = week_start or today - timedelta(days=today.weekday())
        if start.weekday() != 0:
            raise HTTPException(status_code=422, detail="La semaine doit commencer un lundi.")
        if start > today:
            raise HTTPException(status_code=422, detail="La semaine demandée est dans le futur.")
        metrics = session.query(DailyMetrics).order_by(DailyMetrics.calendar_date.asc()).all()
        activities = session.query(Activity).all()
        report = build_weekly_report(metrics, activities, start, today=today)
        saved = session.query(WeeklyReport).filter(WeeklyReport.week_start == start).one_or_none()
        if saved is None:
            saved = WeeklyReport(week_start=start, report_data=report)
            session.add(saved)
        else:
            saved.report_data = report
            saved.generated_at = report["generated_at"]
        session.commit()
        report["report_id"] = saved.id
        return report

    @app.get("/api/v1/reports/weekly/history")
    def read_weekly_report_history(
        request: Request,
        limit: int = Query(default=52, ge=1, le=104),
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        rows = (
            session.query(WeeklyReport).order_by(WeeklyReport.week_start.desc()).limit(limit).all()
        )
        return {"reports": [{**row.report_data, "report_id": row.id} for row in rows]}

    @app.get("/api/v1/goals")
    def read_goals(request: Request, session: Session = Depends(_session_dependency)):
        _authenticated(request)
        today = _local_today(session)
        metrics = session.query(DailyMetrics).all()
        activities = session.query(Activity).all()
        sync_runs = session.query(SyncRun).all()
        predictions = predict_running_performances(activities, today=today)["results"]
        rows = session.query(Goal).order_by(Goal.created_at.asc(), Goal.id.asc()).all()
        return {
            "goals": [
                {
                    "id": goal.id,
                    "kind": goal.kind,
                    "title": goal.title,
                    "target_value": goal.target_value,
                    "active": goal.active,
                    "created_at": goal.created_at,
                    "label": GOAL_TYPES[goal.kind][0],
                    "unit": GOAL_TYPES[goal.kind][1],
                    "history": _goal_history(
                        goal,
                        metrics,
                        activities,
                        today=today,
                        predictions=predictions,
                        sync_runs=sync_runs,
                    ),
                    **calculate_goal_progress(
                        goal.kind,
                        goal.target_value,
                        metrics,
                        activities,
                        today=today,
                        predictions=predictions,
                        activity_data_available=_activity_coverage(
                            sync_runs, today - timedelta(days=today.weekday()), today
                        ),
                    ),
                }
                for goal in rows
            ],
            "available_types": [
                {"kind": kind, "label": details[0], "unit": details[1], "available": details[2]}
                for kind, details in GOAL_TYPES.items()
            ],
        }

    @app.post("/api/v1/goals", status_code=201)
    def create_goal(
        body: GoalInput,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
        session: Session = Depends(_session_dependency),
    ):
        _require_csrf(request, csrf)
        goal = Goal(
            kind=body.kind,
            title=body.title.strip(),
            target_value=body.target_value,
            active=body.active,
        )
        session.add(goal)
        session.commit()
        session.refresh(goal)
        return {"id": goal.id, "ok": True}

    @app.put("/api/v1/goals/{goal_id}")
    def update_goal(
        goal_id: int,
        body: GoalInput,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
        session: Session = Depends(_session_dependency),
    ):
        _require_csrf(request, csrf)
        goal = session.get(Goal, goal_id)
        if goal is None:
            raise HTTPException(status_code=404, detail="Objectif introuvable.")
        goal.kind = body.kind
        goal.title = body.title.strip()
        goal.target_value = body.target_value
        goal.active = body.active
        session.commit()
        return {"ok": True}

    @app.delete("/api/v1/goals/{goal_id}")
    def delete_goal(
        goal_id: int,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
        session: Session = Depends(_session_dependency),
    ):
        _require_csrf(request, csrf)
        goal = session.get(Goal, goal_id)
        if goal is None:
            raise HTTPException(status_code=404, detail="Objectif introuvable.")
        session.delete(goal)
        session.commit()
        return {"ok": True}

    @app.get("/api/v1/calendar")
    def read_calendar(
        request: Request,
        from_date: date | None = Query(default=None),
        to_date: date | None = Query(default=None),
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        today = _local_today(session)
        start = from_date or today - timedelta(days=today.weekday())
        end = to_date or start + timedelta(days=6)
        if start > end or (end - start).days > 92:
            raise HTTPException(
                status_code=422, detail="Choisissez une période valide de 93 jours maximum."
            )
        planned = (
            session.query(PlannedSession)
            .filter(PlannedSession.planned_date >= start, PlannedSession.planned_date <= end)
            .order_by(PlannedSession.planned_date.asc(), PlannedSession.id.asc())
            .all()
        )
        activities = session.query(Activity).all()
        completed = []
        for item in activities:
            started = item.started_at_local or item.started_at_utc
            day = date.fromisoformat(started[:10]) if started else None
            if day is not None and start <= day <= end:
                completed.append(
                    {
                        "id": item.garmin_activity_id,
                        "date": day.isoformat(),
                        "sport": item.sport_type or "autre",
                        "title": item.name or "Activité Garmin",
                        "duration_s": item.duration_s,
                        "distance_m": item.distance_m,
                        "source": "garmin",
                    }
                )
        return {
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "completed": sorted(completed, key=lambda value: value["date"]),
            "planned": [
                {
                    "id": item.id,
                    "date": item.planned_date.isoformat(),
                    "sport": item.sport,
                    "session_type": item.session_type,
                    "title": item.title,
                    "notes": item.notes,
                    "source": "planned",
                }
                for item in planned
            ],
        }

    @app.post("/api/v1/calendar/planned", status_code=201)
    def create_planned_session(
        body: PlannedSessionInput,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
        session: Session = Depends(_session_dependency),
    ):
        _require_csrf(request, csrf)
        value = PlannedSession(**body.model_dump())
        session.add(value)
        session.commit()
        session.refresh(value)
        return {"id": value.id, "ok": True}

    @app.delete("/api/v1/calendar/planned/{session_id}")
    def delete_planned_session(
        session_id: int,
        request: Request,
        csrf: Annotated[str | None, Header(alias="X-GI-CSRF")] = None,
        session: Session = Depends(_session_dependency),
    ):
        _require_csrf(request, csrf)
        value = session.get(PlannedSession, session_id)
        if value is None:
            raise HTTPException(status_code=404, detail="Séance planifiée introuvable.")
        session.delete(value)
        session.commit()
        return {"ok": True}

    @app.get("/api/v1/performance/predictions")
    def read_performance_predictions(
        request: Request, session: Session = Depends(_session_dependency)
    ):
        _authenticated(request)
        today = _local_today(session)
        activities = session.query(Activity).all()
        return predict_running_performances(activities, today=today)

    @app.get("/api/v1/export")
    def export_local_data(
        request: Request,
        format: Literal["csv", "json"] = Query(default="json"),
        from_date: date | None = Query(default=None),
        to_date: date | None = Query(default=None),
        categories: str = Query(default="activities,health_metrics"),
        session: Session = Depends(_session_dependency),
    ):
        _authenticated(request)
        today = _local_today(session)
        start = from_date or today - timedelta(days=364)
        end = to_date or today
        if start > end or (end - start).days > 3650:
            raise HTTPException(
                status_code=422, detail="Choisissez une période valide de 10 ans maximum."
            )
        selected = {value.strip() for value in categories.split(",") if value.strip()}
        allowed = {"activities", "health_metrics", "goals", "planned_sessions", "reports"}
        if not selected or not selected <= allowed:
            raise HTTPException(status_code=422, detail="Catégories d’export invalides.")
        rows: list[dict] = []
        if "activities" in selected:
            for item in session.query(Activity).all():
                started = item.started_at_local or item.started_at_utc
                day = date.fromisoformat(started[:10]) if started else None
                if day is not None and start <= day <= end:
                    rows.append(
                        {
                            "type": "activity",
                            **{
                                key: getattr(item, key)
                                for key in Activity.__table__.columns.keys()
                                if key != "id"
                            },
                        }
                    )
        if "health_metrics" in selected:
            for item in (
                session.query(DailyMetrics)
                .filter(DailyMetrics.calendar_date >= start, DailyMetrics.calendar_date <= end)
                .all()
            ):
                rows.append(
                    {
                        "type": "health_metrics",
                        **{
                            key: getattr(item, key)
                            for key in DailyMetrics.__table__.columns.keys()
                            if key != "id"
                        },
                    }
                )
        if "goals" in selected:
            for item in session.query(Goal).all():
                rows.append(
                    {
                        "type": "goal",
                        **{key: getattr(item, key) for key in Goal.__table__.columns.keys()},
                    }
                )
        if "planned_sessions" in selected:
            for item in (
                session.query(PlannedSession)
                .filter(PlannedSession.planned_date >= start, PlannedSession.planned_date <= end)
                .all()
            ):
                rows.append(
                    {
                        "type": "planned_session",
                        **{
                            key: getattr(item, key)
                            for key in PlannedSession.__table__.columns.keys()
                        },
                    }
                )
        if "reports" in selected:
            for item in (
                session.query(WeeklyReport)
                .filter(WeeklyReport.week_start >= start, WeeklyReport.week_start <= end)
                .all()
            ):
                rows.append(
                    {
                        "type": "weekly_report",
                        "week_start": item.week_start,
                        "report_data": item.report_data,
                        "generated_at": item.generated_at,
                    }
                )
        export = {
            "from_date": start.isoformat(),
            "to_date": end.isoformat(),
            "categories": sorted(selected),
            "records": rows,
        }
        if format == "json":
            filename = f"garmin-insight-{start}-{end}.json"
            return Response(
                content=json.dumps(export, ensure_ascii=False, default=str),
                media_type="application/json; charset=utf-8",
                headers={"Content-Disposition": f'attachment; filename="{filename}"'},
            )
        flattened = [
            {
                key: value
                if not isinstance(value, (dict, list))
                else json.dumps(value, ensure_ascii=False, default=str)
                for key, value in row.items()
            }
            for row in rows
        ]
        return Response(
            content=encode_csv(flattened),
            media_type="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="garmin-insight-{start}-{end}.csv"'
            },
        )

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
            session.query(Goal).delete(synchronize_session=False)
            session.query(PlannedSession).delete(synchronize_session=False)
            session.query(WeeklyReport).delete(synchronize_session=False)
            session.query(Preferences).delete()
            session.query(AIConfiguration).delete()
            session.commit()
        response.delete_cookie(SESSION_COOKIE, path="/", httponly=True, samesite="strict")
        return {"ok": True, "deleted": "all_local_records_and_credentials"}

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
