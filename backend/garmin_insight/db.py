from __future__ import annotations

from sqlalchemy import JSON, Boolean, Integer, String, create_engine, select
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
