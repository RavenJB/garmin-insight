from __future__ import annotations

from contextlib import contextmanager
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from backend.garmin_insight.db import Activity, Base, DailyMetrics, SyncRun
from backend.garmin_insight.sync import GarminSyncService, normalize_activity


class FakeGarmin:
    def __init__(self, client):
        self.client = client

    @contextmanager
    def authenticated_client(self):
        yield self.client


class FakeClient:
    def __init__(self, *, sleep_fails=False):
        self.sleep_fails = sleep_fails
        self.activities = [
            {
                "activityId": 123,
                "activityName": "Sortie longue",
                "activityType": {"typeKey": "running"},
                "startTimeGMT": "2026-12-08 08:15:00",
                "startTimeLocal": "2026-12-08 09:15:00",
                "distance": 12000.0,
                "duration": 3600.0,
                "averageHR": 147,
                "elevationGain": 80,
            }
        ]

    def search_activities(self, **kwargs):
        return self.activities if kwargs["start"] == 0 else []

    def get_daily_summaries(self, start, end):
        return {
            "data": [
                {
                    "calendarDate": "2026-12-08",
                    "movement": {"steps": {"value": 9000, "distanceInMeters": 7200}},
                    "calories": {"burnedTotal": 2400, "burnedActive": 650},
                    "heartRate": {"restingValue": 52},
                    "stress": {"avgLevel": 27},
                    "bodyBattery": {"latestValue": 74, "chargedValue": 66, "drainedValue": 49},
                    "intensityMinutes": {"moderate": 30, "vigorous": 25},
                }
            ]
        }

    def get_daily_sleep_summaries(self, start, end):
        if self.sleep_fails:
            raise RuntimeError("response unexpectedly included secret-data")
        return [
            {
                "calendarDate": "2026-12-08",
                "sleepTimeSeconds": 27000,
                "deepSleepSeconds": 5400,
                "lightSleepSeconds": 16200,
                "remSleepSeconds": 4500,
                "awakeSleepSeconds": 900,
                "avgHeartRate": 51,
                "sleepScores": {"overall": {"value": 84}},
            }
        ]

    def get_daily_hrv_summaries(self, start, end):
        return {
            "hrvSummaries": [
                {
                    "calendarDate": "2026-12-08",
                    "weeklyAvg": 48,
                    "lastNightAvg": 46,
                    "baseline": {"lowUpper": 39, "balancedUpper": 55},
                    "status": "BALANCED",
                }
            ]
        }


class RangeLimitedSleepClient(FakeClient):
    def __init__(self):
        super().__init__()
        self.sleep_ranges: list[tuple[date, date]] = []

    def get_daily_sleep_summaries(self, start, end):
        window = (date.fromisoformat(start), date.fromisoformat(end))
        self.sleep_ranges.append(window)
        if (window[1] - window[0]).days > 31:
            error = RuntimeError("range rejected")
            error.status_code = 400
            raise error
        return super().get_daily_sleep_summaries(start, end)


def make_service(tmp_path, client):
    engine = create_engine(f"sqlite:///{tmp_path / 'sync-test.db'}")
    Base.metadata.create_all(engine)
    return GarminSyncService(FakeGarmin(client), sessionmaker(bind=engine, expire_on_commit=False))


def test_normalize_activity_uses_documented_units_and_rejects_bad_ids():
    normalized = normalize_activity(
        {
            "activityId": 42,
            "activityName": "Footing",
            "activityType": {"typeKey": "running"},
            "startTimeGMT": "2026-12-08 08:15:00",
            "distance": 5000,
            "duration": 1500,
            "averageHR": 145,
        },
        "2026-12-10T09:00:00+00:00",
    )
    assert normalized is not None
    assert normalized["distance_m"] == 5000
    assert normalized["sport_type"] == "running"
    assert normalized["started_at_utc"] == "2026-12-08T08:15:00+00:00"
    assert normalize_activity({"activityName": "sans identifiant"}, "now") is None


def test_sync_persists_normalized_activities_and_daily_metrics_without_duplicates(tmp_path):
    client = FakeClient()
    client.activities = [client.activities[0], client.activities[0]]
    service = make_service(tmp_path, client)

    first = service.start(date(2026, 12, 1), date(2026, 12, 10))
    client.activities = [{**client.activities[0], "averageHR": None, "distance": None}]
    second = service.start(date(2026, 12, 1), date(2026, 12, 10))

    with service._sessions() as session:
        assert session.scalar(select(func.count()).select_from(Activity)) == 1
        assert session.scalar(select(func.count()).select_from(DailyMetrics)) == 1
        activity = session.scalar(select(Activity))
        metrics = session.scalar(select(DailyMetrics))
        assert activity.distance_m == 12000
        assert activity.average_hr_bpm == 147
        assert activity.sport_type == "running"
        assert metrics.steps == 9000
        assert metrics.sleep_score == 84
        assert metrics.hrv_last_night_avg_ms == 46
        assert metrics.body_battery_latest == 74
        assert session.scalar(select(func.count()).select_from(SyncRun)) == 2
    assert first.status == second.status == "success"
    assert second.activities_synced == 1
    assert second.metric_days_synced == 1


def test_partial_sync_keeps_successful_data_and_sanitizes_provider_errors(tmp_path):
    service = make_service(tmp_path, FakeClient(sleep_fails=True))

    run = service.start(date(2026, 12, 1), date(2026, 12, 10))

    with service._sessions() as session:
        metric = session.scalar(select(DailyMetrics))
        assert session.scalar(select(func.count()).select_from(Activity)) == 1
        assert metric.steps == 9000
        assert metric.sleep_score is None
    assert run.status == "partial"
    assert "secret-data" not in (run.error_summary or "")
    assert "sommeil" in (run.error_summary or "")


def test_sleep_sync_splits_ranges_to_fit_garmin_limit_without_gaps(tmp_path):
    client = RangeLimitedSleepClient()
    service = make_service(tmp_path, client)
    start = date(2026, 9, 1)
    end = date(2026, 12, 10)

    run = service.start(start, end)

    assert run.status == "success"
    assert client.sleep_ranges[0][0] == start
    assert client.sleep_ranges[-1][1] == end
    assert all(
        (window_end - window_start).days <= 31
        for window_start, window_end in client.sleep_ranges
    )
    assert all(
        previous_end + timedelta(days=1) == next_start
        for (_, previous_end), (next_start, _) in zip(
            client.sleep_ranges, client.sleep_ranges[1:], strict=False
        )
    )


def test_normalized_fields_only_capture_known_payload_properties():
    normalized = normalize_activity(
        {"activityId": "7", "activityName": "Run", "privateGarminField": "do not store"},
        "2026-12-10T09:00:00+00:00",
    )
    assert normalized is not None
    assert "privateGarminField" not in normalized


def test_stale_running_sync_is_marked_failed_for_recovery(tmp_path):
    service = make_service(tmp_path, FakeClient())
    with service._sessions() as session:
        run = SyncRun(
            started_at=(datetime.now(UTC) - timedelta(hours=3)).isoformat(),
            status="running",
            from_date=date(2026, 12, 1),
            to_date=date(2026, 12, 10),
        )
        session.add(run)
        session.commit()

    service.recover_stale_runs()

    with service._sessions() as session:
        run = session.scalar(select(SyncRun))
        assert run.status == "failed"
        assert run.finished_at is not None
        assert run.error_summary == "Synchronisation interrompue avant sa fin."
