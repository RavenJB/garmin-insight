from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime, timedelta
from statistics import mean, pstdev
from typing import Any

# Indicator directions describe association with readiness, not medical meaning.
INDICATORS: dict[str, tuple[str, str, float]] = {
    "hrv_last_night_avg_ms": ("VFC nocturne", "ms", 1.0),
    "resting_hr_bpm": ("Fréquence cardiaque au repos", "bpm", -1.0),
    "sleep_duration_s": ("Durée de sommeil", "h", 1.0 / 3600),
    "sleep_score": ("Indice de sommeil Garmin", "/100", 1.0),
    "body_battery_latest": ("Body Battery", "/100", 1.0),
    "stress_average": ("Stress moyen Garmin", "/100", -1.0),
}


def _value(row: Any, key: str) -> float | None:
    value = row.get(key) if isinstance(row, dict) else getattr(row, key, None)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def assess_recovery(
    rows: Iterable[Any],
    activities: Iterable[Any] = (),
    *,
    as_of: date | None = None,
) -> dict[str, Any]:
    """Compare the latest 7 calendar days to the preceding 28-day personal baseline."""
    values = sorted(
        rows,
        key=lambda row: row.get("calendar_date") if isinstance(row, dict) else row.calendar_date,
    )
    if not values:
        return _insufficient("Aucune mesure journalière n’est enregistrée.")
    latest = as_of or (
        values[-1].get("calendar_date")
        if isinstance(values[-1], dict)
        else values[-1].calendar_date
    )
    recent_start = latest - timedelta(days=6)
    baseline_start = latest - timedelta(days=34)
    recent_rows = [r for r in values if recent_start <= _date(r) <= latest]
    baseline_rows = [r for r in values if baseline_start <= _date(r) < recent_start]
    training_context = _training_context(activities, recent_start, latest, baseline_start)
    indicators: list[dict[str, Any]] = []
    weighted_changes: list[float] = []

    for key, (label, unit, direction) in INDICATORS.items():
        baseline = [_value(row, key) for row in baseline_rows]
        recent = [_value(row, key) for row in recent_rows]
        baseline = [v for v in baseline if v is not None]
        recent = [v for v in recent if v is not None]
        if len(baseline) < 5 or len(recent) < 2:
            continue
        baseline_mean = mean(baseline)
        recent_mean = mean(recent)
        deviation = pstdev(baseline)
        # A flat personal baseline cannot support a standardized comparison.
        if deviation <= max(abs(baseline_mean) * 1e-6, 1e-9):
            continue
        delta = (recent_mean - baseline_mean) / deviation * direction
        weighted_changes.append(max(-2.0, min(2.0, delta)))
        multiplier = 1.0 / 3600 if key == "sleep_duration_s" else 1.0
        indicators.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "baseline_mean": round(baseline_mean * multiplier, 2),
                "recent_mean": round(recent_mean * multiplier, 2),
                "change_percent": round((recent_mean - baseline_mean) / abs(baseline_mean) * 100, 1)
                if baseline_mean
                else None,
                "baseline_observations": len(baseline),
                "recent_observations": len(recent),
                "direction": "favorable"
                if delta >= 0.25
                else "unfavorable"
                if delta <= -0.25
                else "stable",
                "standardized_change": round(delta, 2),
            }
        )

    if len(weighted_changes) < 2:
        return _insufficient(
            "Au moins deux indicateurs avec 5 jours de référence et 2 jours récents sont requis.",
            indicators=indicators,
            baseline_start=baseline_start,
            recent_start=recent_start,
            as_of=latest,
            training_context=training_context,
        )
    signal = mean(weighted_changes)
    state = (
        "high_fatigue"
        if signal <= -0.75
        else "moderate_fatigue"
        if signal <= -0.25
        else "good_recovery"
    )
    score = round(max(0, min(100, 50 + signal * 20)))
    confidence = "élevée" if len(weighted_changes) >= 4 else "modérée"
    return {
        "state": state,
        "score": score,
        "confidence": confidence,
        "observation_period": {
            "baseline_from": baseline_start.isoformat(),
            "recent_from": recent_start.isoformat(),
            "through": latest.isoformat(),
        },
        "indicators": indicators,
        "training_context": training_context,
        "explanation": (
            "Comparaison descriptive de vos 7 derniers jours à vos 28 jours "
            "personnels précédents. Ce résultat n’est pas une mesure Garmin "
            "ni un avis médical."
        ),
    }


def assess_sleep(rows: Iterable[Any], *, as_of: date | None = None) -> dict[str, Any]:
    """Summarize available sleep fields and flag large deviations from a personal baseline."""
    values = sorted(
        rows,
        key=lambda row: row.get("calendar_date") if isinstance(row, dict) else row.calendar_date,
    )
    if not values:
        return {
            "state": "insufficient_data",
            "observation_period": None,
            "indicators": [],
            "unusual_nights": [],
            "recommendations": ["Aucune mesure de sommeil n’est enregistrée."],
        }
    latest = as_of or _date(values[-1])
    recent_start = latest - timedelta(days=6)
    baseline_start = latest - timedelta(days=34)
    baseline_rows = [row for row in values if baseline_start <= _date(row) < recent_start]
    recent_rows = [row for row in values if recent_start <= _date(row) <= latest]
    fields = (
        ("sleep_duration_s", "Durée totale", "h", 1 / 3600, "lower"),
        ("sleep_deep_s", "Sommeil profond", "h", 1 / 3600, "neutral"),
        ("sleep_light_s", "Sommeil léger", "h", 1 / 3600, "neutral"),
        ("sleep_rem_s", "Sommeil REM", "h", 1 / 3600, "neutral"),
        ("sleep_awake_s", "Temps éveillé", "h", 1 / 3600, "neutral"),
        ("sleep_score", "Indice de sommeil Garmin", "/100", 1, "lower"),
        ("sleep_avg_hr_bpm", "FC moyenne pendant le sommeil", "bpm", 1, "neutral"),
        ("hrv_last_night_avg_ms", "VFC nocturne", "ms", 1, "neutral"),
    )
    indicators: list[dict[str, Any]] = []
    unusual_nights: set[date] = set()
    recommendations: list[str] = []
    reference_available = False
    for key, label, unit, multiplier, direction in fields:
        baseline = [v for row in baseline_rows if (v := _value(row, key)) is not None]
        recent = [v for row in recent_rows if (v := _value(row, key)) is not None]
        if not recent:
            continue
        average = mean(recent)
        reference = mean(baseline) if len(baseline) >= 5 else None
        deviation = pstdev(baseline) if reference is not None else None
        indicators.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "recent_mean": round(average * multiplier, 2),
                "reference_mean": round(reference * multiplier, 2)
                if reference is not None
                else None,
                "recent_observations": len(recent),
                "reference_observations": len(baseline),
            }
        )
        if deviation and deviation > max(abs(reference or 0) * 1e-6, 1e-9):
            reference_available = True
            for row in recent_rows:
                value = _value(row, key)
                if value is None:
                    continue
                deviation_direction = (value - (reference or 0)) / deviation
                is_unusual = (
                    deviation_direction <= -1.5
                    if direction == "lower"
                    else abs(deviation_direction) >= 2.5
                )
                if is_unusual:
                    unusual_nights.add(_date(row))
            if (
                direction == "lower"
                and reference is not None
                and average < reference - 0.75 * deviation
            ):
                recommendations.append(
                    f"Votre {label.lower()} moyenne est inférieure à votre repère récent; "
                    "observez la tendance sur plusieurs nuits."
                )

    if not any(item["key"] == "sleep_duration_s" for item in indicators):
        recommendations.insert(
            0, "La durée de sommeil n’est pas disponible dans les données synchronisées."
        )
    if indicators and not reference_available:
        recommendations.insert(
            0,
            "Référence personnelle insuffisante pour comparer les nuits; au moins "
            "cinq mesures historiques variables sont requises.",
        )
    if not recommendations:
        recommendations.append(
            "Aucun écart moyen important n’est détecté par rapport aux données "
            "disponibles; cela ne garantit pas une récupération particulière."
        )
    return {
        "state": "available" if indicators else "insufficient_data",
        "reference_available": reference_available,
        "observation_period": {
            "reference_from": baseline_start.isoformat(),
            "recent_from": recent_start.isoformat(),
            "through": latest.isoformat(),
        },
        "indicators": indicators,
        "unusual_nights": sorted(day.isoformat() for day in unusual_nights),
        "recommendations": recommendations,
    }


def _training_context(
    activities: Iterable[Any], recent_start: date, latest: date, baseline_start: date
) -> dict[str, Any]:
    recent_seconds = 0.0
    recent_count = 0
    baseline_seconds = 0.0
    baseline_count = 0
    for activity in activities:
        started = (
            activity.get("started_at_local") or activity.get("started_at_utc")
            if isinstance(activity, dict)
            else (activity.started_at_local or activity.started_at_utc)
        )
        if not isinstance(started, str):
            continue
        try:
            activity_day = datetime.fromisoformat(started.replace("Z", "+00:00")).date()
        except ValueError:
            continue
        duration = _value(activity, "duration_s") or 0.0
        if recent_start <= activity_day <= latest:
            recent_seconds += duration
            recent_count += 1
        elif baseline_start <= activity_day < recent_start:
            baseline_seconds += duration
            baseline_count += 1
    return {
        "recent_sessions": recent_count,
        "recent_duration_hours": round(recent_seconds / 3600, 1),
        "baseline_weekly_sessions": round(baseline_count / 4, 1),
        "baseline_weekly_duration_hours": round(baseline_seconds / 4 / 3600, 1),
        "note": (
            "Contexte descriptif; il n’est pas intégré au score de récupération et "
            "ne représente pas une charge Garmin."
        ),
    }


def _date(row: Any) -> date:
    return row.get("calendar_date") if isinstance(row, dict) else row.calendar_date


def _insufficient(message: str, **extra: Any) -> dict[str, Any]:
    return {
        "state": "insufficient_data",
        "score": None,
        "confidence": "insuffisante",
        "indicators": [],
        "explanation": message,
        **extra,
    }
