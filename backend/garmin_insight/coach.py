"""Deterministic coaching summaries and exploratory correlations."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, datetime, timedelta
from math import sqrt
from statistics import mean
from typing import Any

MIN_CORRELATION_OBSERVATIONS = 8


def _read(row: Any, key: str) -> Any:
    return row.get(key) if isinstance(row, dict) else getattr(row, key, None)


def _day(row: Any) -> date:
    value = _read(row, "calendar_date")
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _finite(row: Any, key: str) -> float | None:
    value = _read(row, key)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    result = float(value)
    return result if result == result and abs(result) != float("inf") else None


def _mean(rows: list[Any], key: str, multiplier: float = 1.0) -> float | None:
    values = [value for row in rows if (value := _finite(row, key)) is not None]
    return round(mean(values) * multiplier, 2) if values else None


def _activity_day(activity: Any) -> date | None:
    value = _read(activity, "started_at_local") or _read(activity, "started_at_utc")
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
    except ValueError:
        return None


def _sport(activity: Any) -> str:
    text = " ".join(
        str(_read(activity, key) or "") for key in ("sport_type", "sport_sub_type", "name")
    ).lower()
    if any(
        token in text
        for token in ("strength", "renforcement", "musculation", "powerlift", "weight")
    ):
        return "renforcement"
    if any(token in text for token in ("cycl", "bike", "vélo", "velo")):
        return "vélo"
    if any(token in text for token in ("run", "course")):
        return "course"
    return "autre"


def _activity_summary(activities: list[Any], start: date, end: date) -> list[dict[str, Any]]:
    grouped: dict[str, list[Any]] = defaultdict(list)
    for activity in activities:
        day = _activity_day(activity)
        if day is not None and start <= day <= end:
            grouped[_sport(activity)].append(activity)
    result = []
    for sport in ("renforcement", "vélo", "course", "autre"):
        items = grouped.get(sport, [])
        if not items:
            continue
        durations = [_finite(item, "duration_s") for item in items]
        durations = [value for value in durations if value is not None]
        distances = [_finite(item, "distance_m") for item in items]
        distances = [value for value in distances if value is not None]
        heart_rates = [_finite(item, "average_hr_bpm") for item in items]
        heart_rates = [value for value in heart_rates if value is not None]
        result.append(
            {
                "sport": sport,
                "sessions": len(items),
                "duration_hours": round(sum(durations) / 3600, 2) if durations else None,
                "distance_m": round(sum(distances), 1) if distances else None,
                "average_hr_bpm": round(mean(heart_rates), 1) if heart_rates else None,
                "measured_durations": len(durations),
                "measured_distances": len(distances),
            }
        )
    return result


def analyze_period(
    daily_metrics: Iterable[Any],
    activities: Iterable[Any],
    *,
    period: str,
) -> dict[str, Any]:
    """Produce explainable daily or weekly summary from local normalized records."""
    if period not in {"daily", "weekly"}:
        raise ValueError("period must be 'daily' or 'weekly'")
    days = sorted(list(daily_metrics), key=_day)
    sessions = list(activities)
    if not days:
        return {
            "source": "deterministic_engine",
            "period": period,
            "state": "insufficient_data",
            "observation_period": None,
            "recovery_state": "insufficient_data",
            "metrics": [],
            "activities": [],
            "recommendations": [],
            "limitations": ["Aucune métrique Garmin locale n’est enregistrée."],
            "powerlifting_detail_available": False,
        }

    end = _day(days[-1])
    span = 1 if period == "daily" else 7
    start = end - timedelta(days=span - 1)
    baseline_start = start - timedelta(days=28)
    current = [row for row in days if start <= _day(row) <= end]
    baseline = [row for row in days if baseline_start <= _day(row) < start]
    activity_summary = _activity_summary(sessions, start, end)
    definitions = (
        ("sleep_duration_s", "Sommeil", "h", 1 / 3600),
        ("sleep_score", "Indice de sommeil Garmin", "points", 1),
        ("hrv_last_night_avg_ms", "VFC nocturne", "ms", 1),
        ("resting_hr_bpm", "FC au repos", "bpm", 1),
        ("body_battery_latest", "Body Battery", "points", 1),
        ("stress_average", "Stress moyen Garmin", "points", 1),
    )
    metrics = []
    for key, label, unit, multiplier in definitions:
        recent_value = _mean(current, key, multiplier)
        baseline_value = (
            _mean(baseline, key, multiplier)
            if len([row for row in baseline if _finite(row, key) is not None]) >= 5
            else None
        )
        observations = sum(_finite(row, key) is not None for row in current)
        baseline_observations = sum(_finite(row, key) is not None for row in baseline)
        if recent_value is None:
            continue
        metrics.append(
            {
                "key": key,
                "label": label,
                "unit": unit,
                "current_mean": recent_value,
                "personal_baseline": baseline_value,
                "observations": observations,
                "baseline_observations": baseline_observations,
            }
        )

    recommendations: list[dict[str, Any]] = []
    limitations = [
        "La durée et la fréquence des séances ne constituent pas une charge Garmin normalisée.",
        "Les corrélations et comparaisons sont descriptives; elles ne démontrent pas de causalité.",
    ]
    recovery = None
    if len(days) >= 1:
        from .analysis import assess_recovery

        recovery = assess_recovery(days, sessions, as_of=end)
    if recovery and recovery["state"] == "high_fatigue":
        recommendations.append(
            {
                "code": "fatigue_signals",
                "title": "Alléger la prochaine séance",
                "explanation": (
                    "Plusieurs indicateurs s’écartent de vos références personnelles. "
                    "Envisagez une séance plus légère et observez les prochains jours."
                ),
                "evidence": [
                    item["label"]
                    for item in recovery.get("indicators", [])
                    if item["direction"] == "unfavorable"
                ],
            }
        )
    elif recovery and recovery["state"] == "moderate_fatigue":
        recommendations.append(
            {
                "code": "moderate_deviation",
                "title": "Garder une marge de récupération",
                "explanation": (
                    "Certains indicateurs s’éloignent de votre référence. "
                    "Ajustez l’intensité selon votre ressenti et vérifiez leur évolution."
                ),
                "evidence": [
                    item["label"]
                    for item in recovery.get("indicators", [])
                    if item["direction"] == "unfavorable"
                ],
            }
        )

    strength = next((item for item in activity_summary if item["sport"] == "renforcement"), None)
    if strength and strength["sessions"]:
        recommendations.append(
            {
                "code": "strength_detail_gap",
                "title": "Compléter le suivi de powerlifting",
                "explanation": (
                    "Garmin fournit ici les résumés. Mouvements, séries, répétitions "
                    "et charges ne sont pas inclus; consignez-les séparément pour suivre la "
                    "progression des mouvements."
                ),
                "evidence": [f"{strength['sessions']} séance(s) de renforcement dans la période"],
            }
        )
    if not recommendations and metrics:
        recommendations.append(
            {
                "code": "maintain_observation",
                "title": "Poursuivre le suivi régulier",
                "explanation": (
                    "Les mesures disponibles ne déclenchent pas de règle d’ajustement. "
                    "Comparez les prochaines séances à vos propres tendances."
                ),
                "evidence": [
                    item["label"] for item in metrics if item["personal_baseline"] is not None
                ],
            }
        )
    if not metrics:
        limitations.append(
            "Aucune des métriques de récupération suivies n’est disponible pour cette période."
        )
    if not baseline:
        limitations.append(
            "Historique personnel insuffisant pour calculer des références sur cette période."
        )

    return {
        "source": "deterministic_engine",
        "period": period,
        "state": "available" if metrics or activity_summary else "insufficient_data",
        "observation_period": {
            "from": start.isoformat(),
            "through": end.isoformat(),
            "baseline_from": baseline_start.isoformat(),
            "baseline_through": (start - timedelta(days=1)).isoformat(),
        },
        "recovery_state": recovery["state"] if recovery else "insufficient_data",
        "metrics": metrics,
        "activities": activity_summary,
        "recommendations": recommendations,
        "limitations": limitations,
        "powerlifting_detail_available": False,
    }


def _ranks(values: list[float]) -> list[float]:
    order = sorted(range(len(values)), key=values.__getitem__)
    ranks = [0.0] * len(values)
    index = 0
    while index < len(order):
        end = index + 1
        while end < len(order) and values[order[end]] == values[order[index]]:
            end += 1
        rank = (index + 1 + end) / 2
        for position in range(index, end):
            ranks[order[position]] = rank
        index = end
    return ranks


def _pearson(left: list[float], right: list[float]) -> float | None:
    if len(left) != len(right) or len(left) < 3:
        return None
    left_mean = mean(left)
    right_mean = mean(right)
    covariance = sum((x - left_mean) * (y - right_mean) for x, y in zip(left, right, strict=True))
    left_sum = sum((x - left_mean) ** 2 for x in left)
    right_sum = sum((y - right_mean) ** 2 for y in right)
    denominator = sqrt(left_sum * right_sum)
    return covariance / denominator if denominator else None


def compute_correlations(
    daily_metrics: Iterable[Any],
    activities: Iterable[Any] = (),
    *,
    min_observations: int = MIN_CORRELATION_OBSERVATIONS,
) -> dict[str, Any]:
    """Compute paired Pearson/Spearman associations without interpolation."""
    rows = sorted(list(daily_metrics), key=_day)
    if not rows:
        return {
            "source": "deterministic_engine",
            "minimum_observations": min_observations,
            "results": [],
            "limitations": ["Aucune mesure locale."],
        }
    metric_by_day = {_day(row): row for row in rows}
    activity_seconds: dict[date, float] = defaultdict(float)
    strength_seconds: dict[date, float] = defaultdict(float)
    for activity in activities:
        day = _activity_day(activity)
        duration = _finite(activity, "duration_s")
        if day is None or duration is None:
            continue
        activity_seconds[day] += duration
        if _sport(activity) == "renforcement":
            strength_seconds[day] += duration

    definitions = (
        (
            "sleep_hrv",
            "Sommeil et VFC nocturne",
            "sleep_duration_s",
            "hrv_last_night_avg_ms",
            "same",
        ),
        (
            "sleep_body_battery",
            "Sommeil et Body Battery",
            "sleep_duration_s",
            "body_battery_latest",
            "same",
        ),
        (
            "sleep_resting_hr",
            "Sommeil et FC au repos",
            "sleep_duration_s",
            "resting_hr_bpm",
            "same",
        ),
        (
            "strength_hrv",
            "Renforcement et VFC du lendemain",
            "strength_duration",
            "hrv_last_night_avg_ms",
            "previous",
        ),
        (
            "activity_hrv",
            "Durée d’activité et VFC du lendemain",
            "activity_duration",
            "hrv_last_night_avg_ms",
            "previous",
        ),
    )
    results = []
    first_day, last_day = rows[0], rows[-1]
    for code, label, left_key, right_key, alignment in definitions:
        left_values: list[float] = []
        right_values: list[float] = []
        for day, row in metric_by_day.items():
            left = (
                _finite(row, left_key) / 3600
                if left_key == "sleep_duration_s" and _finite(row, left_key) is not None
                else _finite(row, left_key)
            )
            previous = day - timedelta(days=1)
            right_row = metric_by_day.get(previous) if alignment == "previous" else row
            if left_key == "strength_duration":
                left = strength_seconds.get(previous, 0) / 60
            elif left_key == "activity_duration":
                left = activity_seconds.get(previous, 0) / 60
            right = _finite(right_row, right_key) if right_row is not None else None
            # A zero-duration day is a measured absence in the synchronized activity list.
            if left is not None and right is not None:
                left_values.append(float(left))
                right_values.append(float(right))
        count = len(left_values)
        pearson = _pearson(left_values, right_values) if count >= min_observations else None
        spearman = (
            _pearson(_ranks(left_values), _ranks(right_values))
            if count >= min_observations
            else None
        )
        results.append(
            {
                "code": code,
                "label": label,
                "pearson": round(pearson, 3) if pearson is not None else None,
                "spearman": round(spearman, 3) if spearman is not None else None,
                "observations": count,
                "period": {
                    "from": _day(first_day).isoformat(),
                    "through": _day(last_day).isoformat(),
                },
                "confidence": "exploratoire" if count >= min_observations else "insuffisante",
                "state": "available"
                if count >= min_observations and pearson is not None and spearman is not None
                else "insufficient_data",
                "limitation": (
                    "Association descriptive; les facteurs externes et les données manquantes ne "
                    "sont pas contrôlés. Corrélation ne signifie pas causalité."
                ),
            }
        )
    return {
        "source": "deterministic_engine",
        "minimum_observations": min_observations,
        "results": results,
        "limitations": [
            "Les paires sont alignées sur les dates exactes; aucune valeur manquante "
            "n’est interpolée.",
            "La durée d’activité est un contexte, pas une charge Garmin ni une mesure d’intensité.",
        ],
    }
