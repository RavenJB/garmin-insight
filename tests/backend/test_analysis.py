from datetime import date, timedelta

from backend.garmin_insight.analysis import assess_recovery


def rows(as_of: date, recent_delta: float = 0):
    result = []
    for offset in range(35, -1, -1):
        day = as_of - timedelta(days=offset)
        recent = offset <= 6
        variation = ((offset % 5) - 2) * 0.8
        result.append(
            {
                "calendar_date": day,
                "hrv_last_night_avg_ms": 50
                + variation
                + (5 if recent else 0)
                + recent_delta * recent,
                "resting_hr_bpm": 55 + variation / 2 - (2 if recent else 0) - recent_delta * recent,
                "sleep_duration_s": 7 * 3600
                + variation * 60
                + (1800 if recent else 0)
                + recent_delta * 60 * recent,
                "sleep_score": 75 + variation + (8 if recent else 0) + recent_delta * recent,
                "body_battery_latest": 60
                + variation
                + (10 if recent else 0)
                + recent_delta * recent,
                "stress_average": 30 + variation / 2 - (5 if recent else 0) - recent_delta * recent,
            }
        )
    return result


def test_recovery_compares_recent_values_to_personal_baseline():
    result = assess_recovery(rows(date(2026, 12, 10)), as_of=date(2026, 12, 10))

    assert result["state"] == "good_recovery"
    assert result["score"] > 50
    assert result["confidence"] == "élevée"
    assert len(result["indicators"]) == 6
    assert result["indicators"][0]["baseline_observations"] == 28
    assert result["indicators"][0]["recent_observations"] == 7


def test_recovery_detects_personal_deviation_as_fatigue_signal():
    sample = rows(date(2026, 12, 10))
    for item in sample[-7:]:
        item["hrv_last_night_avg_ms"] -= 8
        item["resting_hr_bpm"] += 4
        item["sleep_duration_s"] -= 3600
        item["sleep_score"] -= 12
        item["body_battery_latest"] -= 15
        item["stress_average"] += 10
    result = assess_recovery(sample, as_of=date(2026, 12, 10))

    assert result["state"] == "high_fatigue"
    assert result["score"] < 50


def test_recovery_reports_insufficient_data_when_baseline_is_missing():
    result = assess_recovery(rows(date(2026, 12, 10))[-5:], as_of=date(2026, 12, 10))

    assert result["state"] == "insufficient_data"
    assert result["score"] is None
    assert result["confidence"] == "insuffisante"


def test_recovery_ignores_flat_indicators_and_does_not_invent_values():
    sample = rows(date(2026, 12, 10))
    for item in sample:
        item["hrv_last_night_avg_ms"] = None
        item["resting_hr_bpm"] = 55
        item["sleep_duration_s"] = None
        item["sleep_score"] = None
        item["body_battery_latest"] = None
        item["stress_average"] = None
    result = assess_recovery(sample, as_of=date(2026, 12, 10))

    assert result["state"] == "insufficient_data"
    assert result["indicators"] == []


def test_recovery_reports_training_volume_as_context_not_recovery_score():
    sample = rows(date(2026, 12, 10))
    activities = [
        {"started_at_local": "2026-12-05T08:00:00", "duration_s": 3600},
        {"started_at_local": "2026-12-07T08:00:00", "duration_s": 1800},
    ]

    result = assess_recovery(sample, activities, as_of=date(2026, 12, 10))

    assert result["training_context"]["recent_sessions"] == 2
    assert result["training_context"]["recent_duration_hours"] == 1.5
    assert "pas une charge Garmin" in result["training_context"]["note"]


def test_sleep_analysis_compares_to_personal_baseline_and_flags_unusual_night():
    sample = rows(date(2026, 12, 10))
    for row in sample:
        row["sleep_duration_s"] = 7 * 3600 + row["sleep_duration_s"] % 240
        row["sleep_score"] = 75 + row["sleep_score"] % 4
    sample[-1]["sleep_duration_s"] = 4 * 3600
    sample[-1]["sleep_score"] = 40

    from backend.garmin_insight.analysis import assess_sleep

    result = assess_sleep(sample, as_of=date(2026, 12, 10))

    assert result["state"] == "available"
    assert any(item["key"] == "hrv_last_night_avg_ms" for item in result["indicators"])
    assert "2026-12-10" in result["unusual_nights"]
    assert any(
        "durée totale" in recommendation.lower() for recommendation in result["recommendations"]
    )


def test_sleep_analysis_does_not_fill_missing_sleep_fields():
    from backend.garmin_insight.analysis import assess_sleep

    result = assess_sleep([{"calendar_date": date(2026, 12, 10), "sleep_score": None}])

    assert result["state"] == "insufficient_data"
    assert result["indicators"] == []


def test_sleep_analysis_does_not_claim_normality_without_a_personal_reference():
    from backend.garmin_insight.analysis import assess_sleep

    result = assess_sleep([{"calendar_date": date(2026, 12, 10), "sleep_duration_s": 7 * 3600}])

    assert result["reference_available"] is False
    assert "Référence personnelle insuffisante" in result["recommendations"][0]
