from __future__ import annotations

import math
import threading
from concurrent.futures import Future, ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from .db import Activity, DailyMetrics, Preferences, SyncRun
from .garmin import CredentialStoreUnavailable, GarminAuthenticationError, GarminService

MAX_SYNC_DAYS = 366
INITIAL_SYNC_DAYS = 90
ACTIVITY_PAGE_SIZE = 99
ACTIVITY_PAGE_LIMIT = 500
SLEEP_SUMMARY_MAX_SPAN_DAYS = 31
ACTIVITY_FIELDS = {
    "name": "activityName",
    "distance_m": "distance",
    "duration_s": "duration",
    "elapsed_duration_s": "elapsedDuration",
    "elevation_gain_m": "elevationGain",
    "average_speed_mps": "averageSpeed",
    "calories_kcal": "calories",
    "average_hr_bpm": "averageHR",
    "max_hr_bpm": "maxHR",
    "average_cadence": "averageRunningCadenceInStepsPerMinute",
    "average_power_w": "avgPower",
    "vo2_max": "vO2MaxValue",
    "aerobic_training_effect": "aerobicTrainingEffect",
    "anaerobic_training_effect": "anaerobicTrainingEffect",
}
METRIC_FIELDS = (
    "steps",
    "distance_m",
    "calories_total_kcal",
    "calories_active_kcal",
    "resting_hr_bpm",
    "stress_average",
    "body_battery_latest",
    "body_battery_charged",
    "body_battery_drained",
    "intensity_moderate_minutes",
    "intensity_vigorous_minutes",
    "sleep_duration_s",
    "sleep_deep_s",
    "sleep_light_s",
    "sleep_rem_s",
    "sleep_awake_s",
    "sleep_score",
    "sleep_avg_hr_bpm",
    "hrv_weekly_avg_ms",
    "hrv_last_night_avg_ms",
    "hrv_baseline_low_ms",
    "hrv_baseline_high_ms",
    "hrv_status",
)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if math.isfinite(result) and result >= 0 else None


def _nested(value: Any, *path: str) -> Any:
    for key in path:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


def _activity_datetime(raw: dict[str, Any]) -> tuple[str | None, str | None]:
    utc_value = raw.get("startTimeGMT")
    timestamp = _number(raw.get("beginTimestamp"))
    if timestamp is not None:
        try:
            utc_value = datetime.fromtimestamp(timestamp / 1000, tz=UTC).isoformat()
        except (OverflowError, OSError, ValueError):
            pass
    elif isinstance(utc_value, str):
        try:
            parsed = datetime.strptime(utc_value, "%Y-%m-%d %H:%M:%S").replace(tzinfo=UTC)
            utc_value = parsed.isoformat()
        except ValueError:
            utc_value = None
    else:
        utc_value = None
    local_value = raw.get("startTimeLocal")
    if not isinstance(local_value, str) or len(local_value) > 40:
        local_value = None
    return utc_value, local_value


def normalize_activity(raw: Any, updated_at: str) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    activity_id = raw.get("activityId")
    if not isinstance(activity_id, (int, str)) or isinstance(activity_id, bool):
        return None
    activity_id = str(activity_id).strip()
    if not activity_id or len(activity_id) > 64:
        return None
    activity_type = raw.get("activityType")
    sport_type = _nested(activity_type, "typeKey")
    values: dict[str, Any] = {
        "garmin_activity_id": activity_id,
        "sport_type": sport_type[:64] if isinstance(sport_type, str) else None,
        "sport_sub_type": None,
        "updated_at": updated_at,
    }
    for model_key, api_key in ACTIVITY_FIELDS.items():
        value = raw.get(api_key)
        if model_key == "name":
            values[model_key] = value[:256] if isinstance(value, str) else None
        else:
            values[model_key] = _number(value)
    values["started_at_utc"], values["started_at_local"] = _activity_datetime(raw)
    if values["average_hr_bpm"] is not None and values["average_hr_bpm"] > 300:
        values["average_hr_bpm"] = None
    if values["max_hr_bpm"] is not None and values["max_hr_bpm"] > 300:
        values["max_hr_bpm"] = None
    return values


def normalize_daily_summary(raw: Any, updated_at: str) -> tuple[date, dict[str, Any]] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("calendarDate"), str):
        return None
    try:
        day = date.fromisoformat(raw["calendarDate"])
    except ValueError:
        return None
    movement = raw.get("movement") if isinstance(raw.get("movement"), dict) else {}
    steps = movement.get("steps") if isinstance(movement.get("steps"), dict) else {}
    calories = raw.get("calories") if isinstance(raw.get("calories"), dict) else {}
    heart = raw.get("heartRate") if isinstance(raw.get("heartRate"), dict) else {}
    stress = raw.get("stress") if isinstance(raw.get("stress"), dict) else {}
    battery = raw.get("bodyBattery") if isinstance(raw.get("bodyBattery"), dict) else {}
    intensity = raw.get("intensityMinutes") if isinstance(raw.get("intensityMinutes"), dict) else {}
    values: dict[str, Any] = {
        "steps": _number(steps.get("value")),
        "distance_m": _number(steps.get("distanceInMeters")),
        "calories_total_kcal": _number(calories.get("burnedTotal")),
        "calories_active_kcal": _number(calories.get("burnedActive")),
        "resting_hr_bpm": _number(heart.get("restingValue")),
        "stress_average": _number(stress.get("avgLevel")),
        "body_battery_latest": _number(battery.get("latestValue")),
        "body_battery_charged": _number(battery.get("chargedValue")),
        "body_battery_drained": _number(battery.get("drainedValue")),
        "intensity_moderate_minutes": _number(intensity.get("moderate")),
        "intensity_vigorous_minutes": _number(intensity.get("vigorous")),
        "updated_at": updated_at,
    }
    return day, values


def normalize_sleep(raw: Any, updated_at: str) -> tuple[date, dict[str, Any]] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("calendarDate"), str):
        return None
    try:
        day = date.fromisoformat(raw["calendarDate"])
    except ValueError:
        return None
    score = _number(_nested(raw.get("sleepScores"), "overall", "value"))
    return day, {
        "sleep_duration_s": _number(raw.get("sleepTimeSeconds")),
        "sleep_deep_s": _number(raw.get("deepSleepSeconds")),
        "sleep_light_s": _number(raw.get("lightSleepSeconds")),
        "sleep_rem_s": _number(raw.get("remSleepSeconds")),
        "sleep_awake_s": _number(raw.get("awakeSleepSeconds")),
        "sleep_score": score,
        "sleep_avg_hr_bpm": _number(raw.get("avgHeartRate")),
        "updated_at": updated_at,
    }


def normalize_hrv(raw: Any, updated_at: str) -> tuple[date, dict[str, Any]] | None:
    if not isinstance(raw, dict) or not isinstance(raw.get("calendarDate"), str):
        return None
    try:
        day = date.fromisoformat(raw["calendarDate"])
    except ValueError:
        return None
    baseline = raw.get("baseline") if isinstance(raw.get("baseline"), dict) else {}
    status = raw.get("status")
    return day, {
        "hrv_weekly_avg_ms": _number(raw.get("weeklyAvg")),
        "hrv_last_night_avg_ms": _number(raw.get("lastNightAvg")),
        "hrv_baseline_low_ms": _number(baseline.get("lowUpper")),
        "hrv_baseline_high_ms": _number(baseline.get("balancedUpper")),
        "hrv_status": status[:40] if isinstance(status, str) else None,
        "updated_at": updated_at,
    }


def _date_windows(start: date, end: date, max_span_days: int):
    """Yield inclusive date ranges no wider than a provider's supported span."""
    cursor = start
    while cursor <= end:
        window_end = min(end, cursor + timedelta(days=max_span_days))
        yield cursor, window_end
        cursor = window_end + timedelta(days=1)


class GarminSyncService:
    def __init__(self, garmin: GarminService, sessions: sessionmaker) -> None:
        self._garmin = garmin
        self._sessions = sessions

    def latest_success(self) -> SyncRun | None:
        with self._sessions() as session:
            return session.scalar(
                select(SyncRun)
                .where(SyncRun.status == "success")
                .order_by(SyncRun.id.desc())
                .limit(1)
            )

    def history(self, limit: int = 20) -> list[SyncRun]:
        with self._sessions() as session:
            return list(
                session.scalars(select(SyncRun).order_by(SyncRun.id.desc()).limit(limit)).all()
            )

    def latest_run(self) -> SyncRun | None:
        with self._sessions() as session:
            return session.scalar(select(SyncRun).order_by(SyncRun.id.desc()).limit(1))

    def recover_stale_runs(self) -> None:
        cutoff = datetime.now(UTC) - timedelta(hours=2)
        with self._sessions() as session:
            rows = session.scalars(select(SyncRun).where(SyncRun.status == "running")).all()
            for run in rows:
                try:
                    started = datetime.fromisoformat(run.started_at)
                except ValueError:
                    started = cutoff - timedelta(seconds=1)
                if started.tzinfo is None:
                    started = started.replace(tzinfo=UTC)
                if started < cutoff:
                    run.status = "failed"
                    run.finished_at = datetime.now(UTC).isoformat()
                    run.error_summary = "Synchronisation interrompue avant sa fin."
            session.commit()

    def default_window(self) -> tuple[date, date]:
        with self._sessions() as session:
            prefs = session.scalar(select(Preferences).where(Preferences.id == 1))
            timezone = prefs.timezone if prefs else "Europe/Paris"
        try:
            today = datetime.now(ZoneInfo(timezone)).date()
        except (ZoneInfoNotFoundError, ValueError):
            today = datetime.now(UTC).date()
        latest = self.latest_success()
        start = (
            latest.to_date - timedelta(days=2)
            if latest
            else today - timedelta(days=INITIAL_SYNC_DAYS - 1)
        )
        return start, today

    def start(self, from_date: date | None = None, to_date: date | None = None) -> SyncRun:
        default_from, default_to = self.default_window()
        from_date = from_date or default_from
        to_date = to_date or default_to
        if from_date > to_date:
            raise ValueError("La date de début doit précéder la date de fin.")
        if (to_date - from_date).days >= MAX_SYNC_DAYS:
            raise ValueError(
                f"La période maximale de synchronisation est de {MAX_SYNC_DAYS} jours."
            )

        run = SyncRun(
            started_at=datetime.now(UTC).isoformat(),
            status="running",
            from_date=from_date,
            to_date=to_date,
        )
        with self._sessions() as session:
            session.add(run)
            session.commit()
            session.refresh(run)
            run_id = run.id

        errors: list[str] = []
        activity_ids: set[str] = set()
        metric_days: set[date] = set()
        with self._sessions() as session:
            run = session.get(SyncRun, run_id)
            assert run is not None
            try:
                with self._garmin.authenticated_client() as client:
                    try:
                        offset = 0
                        activity_records: dict[str, Activity] = {}
                        for _ in range(ACTIVITY_PAGE_LIMIT):
                            payload = client.search_activities(
                                start=offset,
                                limit=ACTIVITY_PAGE_SIZE,
                                start_date=from_date.isoformat(),
                                end_date=to_date.isoformat(),
                            )
                            if not isinstance(payload, list):
                                raise ValueError("Réponse activités Garmin inattendue.")
                            if not payload:
                                break
                            timestamp = datetime.now(UTC).isoformat()
                            for item in payload:
                                values = normalize_activity(item, timestamp)
                                if values is None:
                                    errors.append(
                                        "Une activité sans identifiant valide a été ignorée."
                                    )
                                    continue
                                activity_ids.add(values["garmin_activity_id"])
                                record = activity_records.get(values["garmin_activity_id"])
                                if record is None:
                                    record = session.scalar(
                                        select(Activity).where(
                                            Activity.garmin_activity_id
                                            == values["garmin_activity_id"]
                                        )
                                    )
                                if record is None:
                                    record = Activity(
                                        garmin_activity_id=values["garmin_activity_id"]
                                    )
                                    session.add(record)
                                activity_records[values["garmin_activity_id"]] = record
                                for key, value in values.items():
                                    if key != "garmin_activity_id" and value is not None:
                                        setattr(record, key, value)
                            session.flush()
                            if len(payload) < ACTIVITY_PAGE_SIZE:
                                break
                            offset += len(payload)
                        else:
                            errors.append(
                                "La liste d’activités a atteint la limite de pagination sûre."
                            )
                    except Exception as exc:
                        errors.append(_safe_source_error(exc, "les activités"))
                    try:
                        payload = client.get_daily_summaries(
                            from_date.isoformat(), to_date.isoformat()
                        )
                        entries = payload.get("data") if isinstance(payload, dict) else None
                        if not isinstance(entries, list):
                            raise ValueError("Réponse des résumés journaliers Garmin inattendue.")
                        for item in entries:
                            normalized = normalize_daily_summary(
                                item, datetime.now(UTC).isoformat()
                            )
                            if normalized is None:
                                errors.append("Un résumé journalier sans date valide a été ignoré.")
                                continue
                            _merge_metric(session, *normalized)
                            metric_days.add(normalized[0])
                    except Exception as exc:
                        errors.append(_safe_source_error(exc, "les résumés journaliers"))
                    for sleep_start, sleep_end in _date_windows(
                        from_date, to_date, SLEEP_SUMMARY_MAX_SPAN_DAYS
                    ):
                        try:
                            payload = client.get_daily_sleep_summaries(
                                sleep_start.isoformat(), sleep_end.isoformat()
                            )
                            if not isinstance(payload, list):
                                raise ValueError(
                                    "Réponse des données de sommeil Garmin inattendue."
                                )
                            for item in payload:
                                normalized = normalize_sleep(item, datetime.now(UTC).isoformat())
                                if normalized is None:
                                    errors.append("Une nuit sans date valide a été ignorée.")
                                    continue
                                _merge_metric(session, *normalized)
                                metric_days.add(normalized[0])
                        except Exception as exc:
                            errors.append(_safe_source_error(exc, "le sommeil"))
                    try:
                        payload = client.get_daily_hrv_summaries(
                            from_date.isoformat(), to_date.isoformat()
                        )
                        entries = payload.get("hrvSummaries") if isinstance(payload, dict) else None
                        if payload is None:
                            entries = []  # Documented 204: no HRV data for the range.
                        if not isinstance(entries, list):
                            raise ValueError("Réponse HRV Garmin inattendue.")
                        for item in entries:
                            normalized = normalize_hrv(item, datetime.now(UTC).isoformat())
                            if normalized is None:
                                errors.append("Une mesure HRV sans date valide a été ignorée.")
                                continue
                            _merge_metric(session, *normalized)
                            metric_days.add(normalized[0])
                    except Exception as exc:
                        errors.append(_safe_source_error(exc, "la VFC"))
            except GarminAuthenticationError as exc:
                errors.append(str(exc))
            except CredentialStoreUnavailable as exc:
                errors.append(str(exc))
            except Exception:
                errors.append("La synchronisation locale a échoué de façon inattendue.")
            run.finished_at = datetime.now(UTC).isoformat()
            run.activities_synced = len(activity_ids)
            run.metric_days_synced = len(metric_days)
            if not activity_ids and not metric_days and errors:
                run.status = "failed"
            elif errors:
                run.status = "partial"
            else:
                run.status = "success"
            run.error_summary = "; ".join(dict.fromkeys(errors))[:240] or None
            session.commit()
            session.refresh(run)
            return run


def _merge_metric(session, day: date, values: dict[str, Any]) -> None:
    record = session.scalar(select(DailyMetrics).where(DailyMetrics.calendar_date == day))
    if record is None:
        record = DailyMetrics(calendar_date=day)
        session.add(record)
    for key, value in values.items():
        if key == "updated_at":
            if value:
                record.updated_at = value
        elif value is not None:
            setattr(record, key, value)
    session.flush()


def _safe_source_error(exc: Exception, source: str) -> str:
    status_code = getattr(exc, "status_code", None)
    if status_code in (400, 401, 403):
        return f"Garmin a refusé {source} (plage demandée ou droits d’accès, HTTP {status_code})."
    if status_code == 429:
        return f"Garmin limite temporairement {source}; réessayez plus tard."
    if status_code == 412:
        return "Garmin exige une validation supplémentaire du compte avant la synchronisation."
    if status_code in (408, 504) or isinstance(exc, TimeoutError):
        return f"Délai de réponse Garmin dépassé pour {source}; les données reçues sont conservées."
    if isinstance(exc, ValueError):
        return f"La réponse Garmin pour {source} est invalide."
    return f"Une partie des données {source} n’a pas pu être récupérée auprès de Garmin."


class SyncCoordinator:
    """One-worker coordinator shared by startup, daily and manual sync requests."""

    def __init__(self, service: GarminSyncService) -> None:
        self._service = service
        self._executor = ThreadPoolExecutor(max_workers=1, thread_name_prefix="garmin-sync")
        self._lock = threading.Lock()
        self._future: Future[SyncRun] | None = None
        self._stop = threading.Event()
        self._scheduler: threading.Thread | None = None

    def start(self, from_date: date | None = None, to_date: date | None = None) -> bool:
        with self._lock:
            if self._future and not self._future.done():
                return False
            self._future = self._executor.submit(self._service.start, from_date, to_date)
            return True

    def is_running(self) -> bool:
        with self._lock:
            return self._future is not None and not self._future.done()

    def start_daily_scheduler(self) -> None:
        if self._scheduler and self._scheduler.is_alive():
            return
        self._scheduler = threading.Thread(
            target=self._schedule, name="garmin-daily-sync", daemon=True
        )
        self._scheduler.start()

    def stop(self) -> None:
        self._stop.set()
        self._executor.shutdown(wait=False, cancel_futures=False)

    def _schedule(self) -> None:
        while not self._stop.is_set():
            try:
                has_key = self._service._garmin.has_credentials()
                self._service.recover_stale_runs()
                latest = self._service.latest_run()
                stale = (
                    latest is None
                    or (
                        latest.status == "running"
                        and datetime.now(UTC) - datetime.fromisoformat(latest.started_at)
                        >= timedelta(hours=2)
                    )
                    or (
                        latest.status != "running"
                        and latest.finished_at is not None
                        and (datetime.now(UTC) - datetime.fromisoformat(latest.finished_at))
                        >= timedelta(hours=24)
                    )
                )
                if has_key and stale:
                    self.start()
            except Exception:
                # Status will remain available; the next hourly check retries without logs.
                pass
            self._stop.wait(3600)


def serialize_sync_run(run: SyncRun | None) -> dict[str, Any] | None:
    if run is None:
        return None
    return {
        "id": run.id,
        "status": run.status,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "from_date": run.from_date.isoformat(),
        "to_date": run.to_date.isoformat(),
        "activities_synced": run.activities_synced,
        "metric_days_synced": run.metric_days_synced,
        "error_summary": run.error_summary,
    }
