from datetime import date, timedelta

from backend.garmin_insight.coach import analyze_period, compute_correlations


def metrics(count: int = 12):
    end = date(2026, 12, 10)
    return [
        {
            "calendar_date": end - timedelta(days=count - index - 1),
            "sleep_duration_s": (6 + index / 10) * 3600,
            "sleep_score": 65 + index,
            "hrv_last_night_avg_ms": 40 + index * 2,
            "resting_hr_bpm": 65 - index / 2,
            "body_battery_latest": 50 + index * 2,
            "stress_average": 50 - index,
        }
        for index in range(count)
    ]


def test_daily_and_weekly_summary_use_available_personal_data_and_strength_first():
    rows = metrics(35)
    activities = [
        {
            "sport_type": "strength_training",
            "name": "Powerlifting",
            "started_at_local": (date(2026, 12, 10) - timedelta(days=offset)).isoformat()
            + "T18:00:00",
            "duration_s": 3600,
            "distance_m": None,
        }
        for offset in (1, 3, 5)
    ]

    daily = analyze_period(rows, activities, period="daily")
    weekly = analyze_period(rows, activities, period="weekly")

    assert daily["source"] == "deterministic_engine"
    assert daily["period"] == "daily"
    assert daily["observation_period"]["through"] == "2026-12-10"
    assert weekly["state"] == "available"
    assert weekly["activities"][0] == {
        "sport": "renforcement",
        "sessions": 3,
        "duration_hours": 3.0,
        "distance_m": None,
        "average_hr_bpm": None,
        "measured_durations": 3,
        "measured_distances": 0,
    }
    assert weekly["powerlifting_detail_available"] is False
    assert any(item["code"] == "strength_detail_gap" for item in weekly["recommendations"])


def test_correlations_return_pearson_and_spearman_for_sufficient_paired_data():
    result = compute_correlations(metrics())
    sleep_hrv = next(item for item in result["results"] if item["code"] == "sleep_hrv")

    assert sleep_hrv["state"] == "available"
    assert sleep_hrv["observations"] == 12
    assert sleep_hrv["pearson"] == 1
    assert sleep_hrv["spearman"] == 1
    assert "ne signifie pas causalité" in sleep_hrv["limitation"]


def test_correlations_hide_coefficients_below_the_minimum_sample():
    result = compute_correlations(metrics(7))
    sleep_hrv = next(item for item in result["results"] if item["code"] == "sleep_hrv")

    assert sleep_hrv["state"] == "insufficient_data"
    assert sleep_hrv["observations"] == 7
    assert sleep_hrv["pearson"] is None
    assert sleep_hrv["spearman"] is None


def test_summary_does_not_invent_metrics_for_an_empty_database():
    result = analyze_period([], [], period="weekly")

    assert result["state"] == "insufficient_data"
    assert result["metrics"] == []
    assert result["activities"] == []
    assert "Aucune métrique Garmin locale" in result["limitations"][0]
