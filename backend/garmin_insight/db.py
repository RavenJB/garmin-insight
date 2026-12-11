from __future__ import annotations

from datetime import UTC, date, datetime

from sqlalchemy import JSON, Boolean, Date, Float, Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


class Base(DeclarativeBase):
    pass


class Preferences(Base):
    __tablename__ = "preferences"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    setup_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    sports: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    unit_system: Mapped[str] = mapped_column(String(8), default="metric", nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="Europe/Paris", nullable=False)
    weekly_goal_km: Mapped[float] = mapped_column(default=25, nullable=False)
    language: Mapped[str] = mapped_column(String(8), default="fr", nullable=False)


class AIConfiguration(Base):
    __tablename__ = "ai_configuration"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    provider: Mapped[str] = mapped_column(String(16), default="none", nullable=False)
    model: Mapped[str | None] = mapped_column(String(128))
    ollama_url: Mapped[str] = mapped_column(
        String(256), default="http://127.0.0.1:11434", nullable=False
    )


class Goal(Base):
    __tablename__ = "goals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    target_value: Mapped[float] = mapped_column(Float, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[str] = mapped_column(
        String(40), default=lambda: datetime.now(UTC).isoformat(), nullable=False
    )


class PlannedSession(Base):
    __tablename__ = "planned_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    planned_date: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    sport: Mapped[str] = mapped_column(String(16), nullable=False)
    session_type: Mapped[str] = mapped_column(String(24), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    notes: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[str] = mapped_column(
        String(40), default=lambda: datetime.now(UTC).isoformat(), nullable=False
    )


class WeeklyReport(Base):
    __tablename__ = "weekly_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    week_start: Mapped[date] = mapped_column(Date, unique=True, index=True, nullable=False)
    report_data: Mapped[dict] = mapped_column(JSON, nullable=False)
    generated_at: Mapped[str] = mapped_column(
        String(40), default=lambda: datetime.now(UTC).isoformat(), nullable=False
    )


class Activity(Base):
    __tablename__ = "activities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    garmin_activity_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    name: Mapped[str | None] = mapped_column(String(256))
    sport_type: Mapped[str | None] = mapped_column(String(64))
    sport_sub_type: Mapped[str | None] = mapped_column(String(64))
    started_at_utc: Mapped[str | None] = mapped_column(String(40))
    started_at_local: Mapped[str | None] = mapped_column(String(40))
    distance_m: Mapped[float | None] = mapped_column(Float)
    duration_s: Mapped[float | None] = mapped_column(Float)
    elapsed_duration_s: Mapped[float | None] = mapped_column(Float)
    elevation_gain_m: Mapped[float | None] = mapped_column(Float)
    average_speed_mps: Mapped[float | None] = mapped_column(Float)
    calories_kcal: Mapped[float | None] = mapped_column(Float)
    average_hr_bpm: Mapped[float | None] = mapped_column(Float)
    max_hr_bpm: Mapped[float | None] = mapped_column(Float)
    average_cadence: Mapped[float | None] = mapped_column(Float)
    average_power_w: Mapped[float | None] = mapped_column(Float)
    vo2_max: Mapped[float | None] = mapped_column(Float)
    aerobic_training_effect: Mapped[float | None] = mapped_column(Float)
    anaerobic_training_effect: Mapped[float | None] = mapped_column(Float)
    updated_at: Mapped[str] = mapped_column(String(40), nullable=False)


class DailyMetrics(Base):
    __tablename__ = "daily_metrics"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    calendar_date: Mapped[date] = mapped_column(Date, unique=True, index=True)
    steps: Mapped[int | None] = mapped_column(Integer)
    distance_m: Mapped[float | None] = mapped_column(Float)
    calories_total_kcal: Mapped[float | None] = mapped_column(Float)
    calories_active_kcal: Mapped[float | None] = mapped_column(Float)
    resting_hr_bpm: Mapped[float | None] = mapped_column(Float)
    stress_average: Mapped[float | None] = mapped_column(Float)
    body_battery_latest: Mapped[float | None] = mapped_column(Float)
    body_battery_charged: Mapped[float | None] = mapped_column(Float)
    body_battery_drained: Mapped[float | None] = mapped_column(Float)
    intensity_moderate_minutes: Mapped[float | None] = mapped_column(Float)
    intensity_vigorous_minutes: Mapped[float | None] = mapped_column(Float)
    sleep_duration_s: Mapped[float | None] = mapped_column(Float)
    sleep_deep_s: Mapped[float | None] = mapped_column(Float)
    sleep_light_s: Mapped[float | None] = mapped_column(Float)
    sleep_rem_s: Mapped[float | None] = mapped_column(Float)
    sleep_awake_s: Mapped[float | None] = mapped_column(Float)
    sleep_score: Mapped[float | None] = mapped_column(Float)
    sleep_avg_hr_bpm: Mapped[float | None] = mapped_column(Float)
    hrv_weekly_avg_ms: Mapped[float | None] = mapped_column(Float)
    hrv_last_night_avg_ms: Mapped[float | None] = mapped_column(Float)
    hrv_baseline_low_ms: Mapped[float | None] = mapped_column(Float)
    hrv_baseline_high_ms: Mapped[float | None] = mapped_column(Float)
    hrv_status: Mapped[str | None] = mapped_column(String(40))
    updated_at: Mapped[str] = mapped_column(String(40), nullable=False)


class SyncRun(Base):
    __tablename__ = "sync_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    started_at: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    finished_at: Mapped[str | None] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    from_date: Mapped[date] = mapped_column(Date, nullable=False)
    to_date: Mapped[date] = mapped_column(Date, nullable=False)
    activities_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    metric_days_synced: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_summary: Mapped[str | None] = mapped_column(String(240))


def make_engine(database_url: str):
    return create_engine(database_url, connect_args={"check_same_thread": False})


def get_preferences(session: Session) -> Preferences:
    value = session.scalar(select(Preferences).where(Preferences.id == 1))
    if value is None:
        value = Preferences(id=1)
        session.add(value)
        session.commit()
        session.refresh(value)
    return value


def make_session_factory(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
