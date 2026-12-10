from __future__ import annotations

from datetime import date, timedelta


def demo_payload() -> dict:
    """Synthetic sample anchored to today, isolated from the SQLite user database."""
    today = date.today()

    def day_offset(days: int) -> str:
        return (today - timedelta(days=days)).isoformat()
    days = []
    for offset in range(29, -1, -1):
        day = today - timedelta(days=offset)
        phase = (29 - offset) / 29
        sleep_hours = 6.7 + 0.6 * phase + ((offset * 11) % 9) / 20
        days.append(
            {
                "date": day.isoformat(),
                "sleep_score": round(72 + 9 * phase + ((offset * 7) % 13) - 6),
                "sleep_hours": round(sleep_hours, 1),
                "sleep_deep_hours": round(1.1 + ((offset * 3) % 5) / 10, 1),
                "sleep_light_hours": round(sleep_hours * 0.52, 1),
                "sleep_rem_hours": round(sleep_hours * 0.27, 1),
                "sleep_awake_hours": 0.4,
                "hrv_ms": round(47 + 7 * phase + ((offset * 5) % 11) - 5),
                "resting_hr_bpm": round(58 - 3 * phase + ((offset * 3) % 5) - 2),
                "body_battery": round(61 + 17 * phase + ((offset * 13) % 17) - 8),
                "stress": round(34 - 4 * phase + ((offset * 2) % 9) - 4),
                "training_load": round(390 + 30 * phase + ((offset * 19) % 80) - 40),
            }
        )
    activities = [
        {
            "date": day_offset(0),
            "sport": "course",
            "name": "Footing facile",
            "distance_km": 7.2,
            "duration_min": 42,
            "pace_min_km": 5.83,
            "hr_bpm": 142,
            "elevation_m": 46,
            "load": 68,
        },
        {
            "date": day_offset(2),
            "sport": "renforcement",
            "name": "Renforcement",
            "distance_km": None,
            "duration_min": 38,
            "pace_min_km": None,
            "hr_bpm": 118,
            "elevation_m": None,
            "load": 31,
        },
        {
            "date": day_offset(4),
            "sport": "course",
            "name": "Sortie longue",
            "distance_km": 14.4,
            "duration_min": 84,
            "pace_min_km": 5.83,
            "hr_bpm": 151,
            "elevation_m": 112,
            "load": 122,
        },
        {
            "date": day_offset(6),
            "sport": "vélo",
            "name": "Vélo endurance",
            "distance_km": 32.8,
            "duration_min": 76,
            "pace_min_km": None,
            "hr_bpm": 136,
            "elevation_m": 235,
            "load": 73,
        },
        {
            "date": day_offset(8),
            "sport": "course",
            "name": "Intervalles",
            "distance_km": 8.1,
            "duration_min": 43,
            "pace_min_km": 5.31,
            "hr_bpm": 163,
            "elevation_m": 38,
            "load": 108,
        },
    ]
    return {
        "synthetic": True,
        "as_of": today.isoformat(),
        "days": days,
        "activities": activities,
        "weekly_distance_km": [24.6, 28.1, 25.3, 29.7],
        "summary": {
            "recovery_score": 82,
            "sleep_score": 84,
            "body_battery": 78,
            "hrv_ms": 54,
            "resting_hr_bpm": 55,
            "stress": 29,
            "training_load": 437,
            "today_distance_km": 7.2,
            "week_distance_km": 29.7,
            "week_sessions": 4,
        },
        "insight": (
            "Dans cet exemple synthétique, la régularité du sommeil s’améliore en même temps que "
            "la VFC remonte. Cette évolution décrit une association, pas un lien de cause à effet."
        ),
    }
