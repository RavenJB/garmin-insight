from datetime import date, timedelta

from backend.garmin_insight.planning import (
    build_weekly_report,
    calculate_goal_progress,
    encode_csv,
    predict_running_performances,
)


def activity(day: date, sport: str, *, distance_m=None, duration_s=3600):
    return {
        "sport_type": sport,
        "name": sport,
        "started_at_local": f"{day.isoformat()}T18:00:00",
        "distance_m": distance_m,
        "duration_s": duration_s,
    }


def test_weekly_report_prioritizes_strength_and_keeps_unknown_fields_empty():
    week_start = date(2026, 12, 7)
    metrics = [
        {"calendar_date": week_start - timedelta(days=7), "sleep_duration_s": 7 * 3600},
        {"calendar_date": week_start, "sleep_duration_s": 8 * 3600, "sleep_score": 80},
        {"calendar_date": week_start + timedelta(days=1), "sleep_duration_s": 6 * 3600},
        {"calendar_date": week_start + timedelta(days=1), "hrv_last_night_avg_ms": 52},
    ]
    activities = [
        activity(week_start, "strength_training", duration_s=5400),
        activity(week_start + timedelta(days=2), "cycling", distance_m=24_000),
    ]

    report = build_weekly_report(
        metrics, activities, week_start, today=week_start + timedelta(days=3)
    )

    assert report["training_volume"]["strength_sessions"] == 1
    assert report["training_volume"]["strength_duration_hours"] == 1.5
    assert report["training_volume"]["cycling_distance_km"] == 24
    assert report["training_volume"]["running_distance_km"] is None
    assert report["training_volume"]["sleep_average_hours"] == 7
    assert "charge Garmin normalisée" in report["limitations"][0]


def test_goals_use_this_week_actual_data_and_report_missing_sleep_regularity():
    today = date(2026, 12, 11)
    sessions = [
        activity(today - timedelta(days=1), "strength_training"),
        activity(today, "strength_training"),
        activity(today, "cycling", distance_m=10_000),
    ]

    strength = calculate_goal_progress("strength_sessions_week", 4, [], sessions, today=today)
    regularity = calculate_goal_progress("sleep_regularity", 5, [], sessions, today=today)

    assert strength["current_value"] == 2
    assert strength["progress_percent"] == 50
    assert regularity["state"] == "insufficient_data"
    assert regularity["current_value"] is None
    no_history = calculate_goal_progress(
        "strength_sessions_week", 4, [], [], today=today, activity_data_available=False
    )
    assert no_history["state"] == "insufficient_data"


def test_running_predictions_require_recent_evidence_and_explain_riegel_model():
    today = date(2026, 12, 11)
    empty = predict_running_performances([], today=today)
    assert all(item["state"] == "insufficient_data" for item in empty["results"])

    runs = [
        activity(today - timedelta(days=offset), "running", distance_m=5_000, duration_s=1500)
        for offset in (2, 10, 25)
    ]
    predictions = predict_running_performances(runs, today=today)
    five_k = next(item for item in predictions["results"] if item["code"] == "5k")
    half = next(item for item in predictions["results"] if item["code"] == "half_marathon")

    assert five_k["estimate_seconds"] == 1500
    assert five_k["confidence"] == "faible"
    assert "Riegel" in five_k["method"]
    assert half["state"] == "insufficient_data"


def test_csv_export_quotes_commas_and_accents():
    content = encode_csv([{"type": "activité", "name": "Tractions, séance"}])
    assert content.splitlines()[0] == "type,name"
    assert '"Tractions, séance"' in content


def test_csv_export_neutralizes_spreadsheet_formulas():
    content = encode_csv([{"name": '=HYPERLINK("https://example.test")', "note": "  @SUM(A1:A2)"}])
    assert "'=HYPERLINK" in content
    assert "'  @SUM" in content
