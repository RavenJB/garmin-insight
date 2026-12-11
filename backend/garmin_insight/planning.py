"""Local weekly reports, goal progress, calendar views, exports and running estimates."""

from __future__ import annotations

import csv
import io
from collections.abc import Iterable, Mapping
from datetime import UTC, date, datetime, timedelta
from math import isfinite
from typing import Any

from .analysis import assess_recovery

GOAL_TYPES = {
    "strength_sessions_week": ("Séances de renforcement / semaine", "séances", True),
    "cycling_sessions_week": ("Sorties vélo / semaine", "séances", True),
    "running_sessions_week": ("Courses / semaine", "séances", True),
    "running_distance_km_week": ("Distance de course / semaine", "km", True),
    "sleep_hours_weekly_avg": ("Sommeil moyen", "heures", True),
    "sleep_regularity": ("Régularité du sommeil", "indisponible", False),
    "race_5k_seconds": ("Objectif 5 km", "secondes", True),
    "race_10k_seconds": ("Objectif 10 km", "secondes", True),
    "race_half_seconds": ("Objectif semi-marathon", "secondes", True),
}

PREDICTION_TARGETS = (("5k", 5_000, 0.04), ("10k", 10_000, 0.05), ("half_marathon", 21_097.5, 0.07))
RIEGEL_EXPONENT = 1.06


def _read(row: Any, key: str) -> Any:
    return row.get(key) if isinstance(row, Mapping) else getattr(row, key, None)


def _finite(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if isfinite(result) else None


def _activity_date(activity: Any) -> date | None:
    value = _read(activity, "started_at_local") or _read(activity, "started_at_utc")
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _sport(activity: Any) -> str:
    value = " ".join(
        str(_read(activity, field) or "").casefold()
        for field in ("sport_type", "sport_sub_type", "name")
    )
    if any(
        token in value
        for token in ("strength", "renforcement", "musculation", "powerlift", "weight")
    ):
        return "strength"
    if any(token in value for token in ("cycl", "bike", "vélo", "velo")):
        return "cycling"
    if any(token in value for token in ("run", "course", "trail")):
        return "running"
    return "other"


def _week_bounds(week_start: date, today: date) -> tuple[date, date]:
    return week_start, min(week_start + timedelta(days=6), today)


def _week_values(
    metrics: list[Any], activities: list[Any], start: date, end: date
) -> dict[str, Any]:
    week_metrics = [row for row in metrics if start <= _read(row, "calendar_date") <= end]
    week_activities = [
        row for row in activities if (day := _activity_date(row)) and start <= day <= end
    ]
    by_sport = {_sport(item): [] for item in week_activities}
    for item in week_activities:
        by_sport.setdefault(_sport(item), []).append(item)
    sleep = [_finite(_read(row, "sleep_duration_s")) for row in week_metrics]
    sleep = [value / 3600 for value in sleep if value is not None]
    sleep_score = [_finite(_read(row, "sleep_score")) for row in week_metrics]
    sleep_score = [value for value in sleep_score if value is not None]
    hrv_rows = [
        (day, value)
        for row in week_metrics
        if (day := _read(row, "calendar_date")) is not None
        and (value := _finite(_read(row, "hrv_last_night_avg_ms"))) is not None
    ]
    hrv_rows.sort(key=lambda item: item[0])
    durations = [_finite(_read(item, "duration_s")) for item in week_activities]
    durations = [value for value in durations if value is not None]

    def sport_distance(sport: str) -> float | None:
        values = [_finite(_read(item, "distance_m")) for item in by_sport.get(sport, [])]
        known = [value for value in values if value is not None]
        return round(sum(known) / 1000, 2) if known else None

    strength = by_sport.get("strength", [])
    strength_durations = [_finite(_read(item, "duration_s")) for item in strength]
    strength_durations = [value for value in strength_durations if value is not None]
    return {
        "activity_count": len(week_activities),
        "total_duration_hours": round(sum(durations) / 3600, 2) if durations else None,
        "strength_sessions": len(strength),
        "strength_duration_hours": round(sum(strength_durations) / 3600, 2)
        if strength_durations
        else None,
        "cycling_distance_km": sport_distance("cycling"),
        "running_distance_km": sport_distance("running"),
        "cycling_sessions": len(by_sport.get("cycling", [])),
        "running_sessions": len(by_sport.get("running", [])),
        "sleep_average_hours": round(sum(sleep) / len(sleep), 2) if sleep else None,
        "sleep_score_average": round(sum(sleep_score) / len(sleep_score), 1)
        if sleep_score
        else None,
        "hrv_first_ms": hrv_rows[0][1] if hrv_rows else None,
        "hrv_last_ms": hrv_rows[-1][1] if hrv_rows else None,
        "hrv_change_ms": round(hrv_rows[-1][1] - hrv_rows[0][1], 1) if len(hrv_rows) > 1 else None,
        "hrv_observations": len(hrv_rows),
        "sleep_observations": len(sleep),
        "sessions_by_sport": {key: len(value) for key, value in by_sport.items()},
    }


def build_weekly_report(
    metrics: Iterable[Any], activities: Iterable[Any], week_start: date, *, today: date
) -> dict[str, Any]:
    """Build a reproducible report for a Monday-starting week from stored records."""
    if week_start.weekday() != 0:
        raise ValueError("La semaine doit commencer un lundi.")
    metrics = list(metrics)
    activities = list(activities)
    start, end = _week_bounds(week_start, today)
    current = _week_values(metrics, activities, start, end)
    previous_start = start - timedelta(days=7)
    previous = _week_values(metrics, activities, previous_start, start - timedelta(days=1))
    previous_rows = [row for row in metrics if _read(row, "calendar_date") <= end]
    previous_activities = [
        row
        for row in activities
        if (activity_day := _activity_date(row)) is not None and activity_day <= end
    ]
    recovery = assess_recovery(previous_rows, previous_activities, as_of=end)

    positive = []
    improvements = []
    for key, label, higher_is_better in (
        ("sleep_average_hours", "Sommeil moyen", True),
        ("sleep_score_average", "Indice de sommeil moyen", True),
    ):
        now, before = current[key], previous[key]
        if now is not None and before is not None and now != before:
            delta = round(now - before, 1)
            improved = delta > 0 if higher_is_better else delta < 0
            movement = "en hausse" if delta > 0 else "en baisse"
            phrase = f"{label} {movement} de {abs(delta)} par rapport à la semaine précédente."
            (positive if improved else improvements).append(phrase)
    if current["hrv_change_ms"] is not None:
        phrase = (
            f"La VFC a varié de {current['hrv_change_ms']:+g} ms entre les mesures disponibles."
        )
        (positive if current["hrv_change_ms"] > 0 else improvements).append(phrase)
    if not positive:
        positive.append(
            "Aucune évolution positive comparable n’est établie avec les mesures disponibles."
        )
    if not improvements:
        improvements.append(
            "Aucun point de vigilance supplémentaire n’est établi sur les champs disponibles."
        )

    recovery_state = recovery["state"]
    if recovery_state == "high_fatigue":
        recommendations = [
            "Prévoir une séance plus légère et observer l’évolution des signaux personnels."
        ]
    elif recovery_state == "moderate_fatigue":
        recommendations = [
            "Garder une marge de récupération et ajuster l’intensité selon le ressenti."
        ]
    else:
        recommendations = [
            "Planifier les séances selon le ressenti et les repères personnels, "
            "puis poursuivre le suivi."
        ]
    if current["strength_sessions"]:
        recommendations.append(
            "Garmin ne fournit pas ici les détails d’exercices, séries, répétitions "
            "ou charges de "
            "powerlifting; consignez-les séparément."
        )
    return {
        "week_start": start.isoformat(),
        "week_end": (start + timedelta(days=6)).isoformat(),
        "observed_through": end.isoformat(),
        "generated_at": datetime.now(UTC).isoformat(),
        "training_volume": current,
        "recovery_state": recovery_state,
        "recovery_confidence": recovery.get("confidence", "insuffisante"),
        "positive_developments": positive,
        "areas_to_watch": improvements,
        "recommendations": recommendations,
        "limitations": [
            "La durée des séances est un volume observé, pas une charge Garmin normalisée.",
            "Les évolutions sont descriptives et ne démontrent pas de causalité.",
            "Les champs absents, dont les détails de powerlifting, ne sont pas estimés.",
        ],
    }


def calculate_goal_progress(
    kind: str,
    target: float,
    metrics: Iterable[Any],
    activities: Iterable[Any],
    *,
    today: date,
    predictions: list[dict[str, Any]] | None = None,
    activity_data_available: bool = False,
) -> dict[str, Any]:
    """Calculate this week's goal progress; return unavailable where source data is absent."""
    if kind not in GOAL_TYPES:
        raise ValueError("Type d’objectif inconnu.")
    start = today - timedelta(days=today.weekday())
    metrics = list(metrics)
    activities = list(activities)
    relevant = [row for row in activities if (day := _activity_date(row)) and start <= day <= today]
    current: float | None
    lower_is_better = kind.startswith("race_")
    if kind == "strength_sessions_week":
        count = sum(_sport(row) == "strength" for row in relevant)
        current = float(count) if count or activity_data_available else None
    elif kind == "cycling_sessions_week":
        count = sum(_sport(row) == "cycling" for row in relevant)
        current = float(count) if count or activity_data_available else None
    elif kind == "running_sessions_week":
        count = sum(_sport(row) == "running" for row in relevant)
        current = float(count) if count or activity_data_available else None
    elif kind == "running_distance_km_week":
        distances = [
            _finite(_read(row, "distance_m")) for row in relevant if _sport(row) == "running"
        ]
        known = [value for value in distances if value is not None]
        current = sum(known) / 1000 if known else 0.0 if activity_data_available else None
    elif kind == "sleep_hours_weekly_avg":
        values = [
            value / 3600
            for row in metrics
            if start <= _read(row, "calendar_date") <= today
            and (value := _finite(_read(row, "sleep_duration_s"))) is not None
        ]
        current = sum(values) / len(values) if values else None
    elif kind == "sleep_regularity":
        current = None
    else:
        target_code = {
            "race_5k_seconds": "5k",
            "race_10k_seconds": "10k",
            "race_half_seconds": "half_marathon",
        }[kind]
        prediction = next((item for item in predictions or [] if item["code"] == target_code), None)
        current = (
            prediction["estimate_seconds"]
            if prediction and prediction["state"] == "available"
            else None
        )
    progress = (
        None
        if current is None or target <= 0
        else min(100.0, target / current * 100 if lower_is_better else current / target * 100)
    )
    return {
        "current_value": round(current, 2) if current is not None else None,
        "target_value": target,
        "progress_percent": round(progress, 1) if progress is not None else None,
        "state": "available" if current is not None else "insufficient_data",
        "period_start": start.isoformat(),
        "period_end": today.isoformat(),
    }


def predict_running_performances(activities: Iterable[Any], *, today: date) -> dict[str, Any]:
    """Estimate race times with Riegel (T2=T1*(D2/D1)^1.06), with explicit evidence gates."""
    cutoff = today - timedelta(days=90)
    runs = []
    for activity in activities:
        day = _activity_date(activity)
        if day is None or day < cutoff or day > today or _sport(activity) != "running":
            continue
        distance = _finite(_read(activity, "distance_m"))
        duration = _finite(_read(activity, "duration_s")) or _finite(
            _read(activity, "elapsed_duration_s")
        )
        if distance and duration and distance > 0 and duration > 0:
            runs.append({"date": day.isoformat(), "distance_m": distance, "duration_s": duration})
    result = []
    for code, target_m, margin in PREDICTION_TARGETS:
        min_distance = {"5k": 3_000, "10k": 5_000, "half_marathon": 10_000}[code]
        candidates = [run for run in runs if run["distance_m"] >= min_distance]
        longest = max((run["distance_m"] for run in runs), default=0)
        enough = len(runs) >= 3 and bool(candidates)
        estimate = (
            min(
                (
                    run["duration_s"] * (target_m / run["distance_m"]) ** RIEGEL_EXPONENT
                    for run in candidates
                ),
                default=None,
            )
            if enough
            else None
        )
        if estimate is None:
            reason = (
                "Au moins trois courses mesurées sur les 90 derniers jours sont nécessaires."
                if len(runs) < 3
                else (
                    f"Aucune sortie récente n’atteint {min_distance / 1000:g} km "
                    "pour cette estimation."
                )
            )
            result.append(
                {
                    "code": code,
                    "distance_m": target_m,
                    "state": "insufficient_data",
                    "reason": reason,
                }
            )
            continue
        estimate = round(estimate)
        result.append(
            {
                "code": code,
                "distance_m": target_m,
                "state": "available",
                "estimate_seconds": estimate,
                "range_low_seconds": round(estimate * (1 - margin)),
                "range_high_seconds": round(estimate * (1 + margin)),
                "confidence": "élevée"
                if len(runs) >= 8
                else "modérée"
                if len(runs) >= 5
                else "faible",
                "calculated_on": today.isoformat(),
                "observation_period": {
                    "from": min(run["date"] for run in runs),
                    "through": max(run["date"] for run in runs),
                },
                "activities_used": len(candidates),
                "longest_activity_m": longest,
                "method": "Riegel: T2 = T1 × (D2 / D1)^1,06",
                "limitation": (
                    "Projection indicative depuis les meilleures allures observées; "
                    "ce n’est pas une garantie de course."
                ),
            }
        )
    return {"source": "local_activity_records", "lookback_days": 90, "results": result}


def encode_csv(rows: list[dict[str, Any]]) -> str:
    """Serialize local export rows without spreadsheet formula injection."""
    output = io.StringIO(newline="")
    fields = list(dict.fromkeys(key for row in rows for key in row))
    writer = csv.DictWriter(output, fieldnames=fields or ["type"], extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        safe_row = {}
        for key, value in row.items():
            if isinstance(value, str) and value.lstrip(" \t\r\n").startswith(("=", "+", "-", "@")):
                value = "'" + value
            safe_row[key] = value
        writer.writerow(safe_row)
    return output.getvalue()
