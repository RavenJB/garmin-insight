import { describe, expect, it } from "vitest";
import type { GarminActivity, GarminDay } from "./api";
import { compareRecoveryAfterStrength, weeklyCycling, weeklyStrength } from "./sports";

const activity = (id: string, sport: string, date: string, duration: number | null, distance: number | null = 10000): GarminActivity => ({
  id, name: null, sport_type: sport, sport_sub_type: null, started_at_utc: null,
  started_at_local: `${date}T08:00:00`, distance_m: distance, duration_s: duration,
  elapsed_duration_s: null, elevation_gain_m: sport === "cycling" ? 100 : null,
  average_speed_mps: null, calories_kcal: null, average_hr_bpm: null, max_hr_bpm: null,
  average_cadence: null, average_power_w: null, vo2_max: null,
  aerobic_training_effect: null, anaerobic_training_effect: null,
});

const day = (date: string, hrv: number, restingHr: number, sleepScore: number): GarminDay => ({
  calendar_date: date, steps: null, distance_m: null, calories_total_kcal: null,
  calories_active_kcal: null, resting_hr_bpm: restingHr, stress_average: null,
  body_battery_latest: null, body_battery_charged: null, body_battery_drained: null,
  intensity_moderate_minutes: null, intensity_vigorous_minutes: null,
  sleep_duration_s: null, sleep_deep_s: null, sleep_light_s: null, sleep_rem_s: null,
  sleep_awake_s: null, sleep_score: sleepScore, sleep_avg_hr_bpm: null,
  hrv_weekly_avg_ms: null, hrv_last_night_avg_ms: hrv,
  hrv_baseline_low_ms: null, hrv_baseline_high_ms: null, hrv_status: null,
});

describe("strength and cycling summaries", () => {
  it("groups real strength sessions by local week without filling missing duration", () => {
    expect(weeklyStrength([
      activity("a", "strength_training", "2026-12-07", 3600),
      activity("b", "strength_training", "2026-12-09", null),
      activity("c", "strength_training", "2026-12-14", 1800),
    ])).toEqual([
      { week: "2026-12-07", sessions: 2, durationHours: 1 },
      { week: "2026-12-14", sessions: 1, durationHours: 0.5 },
    ]);
  });

  it("groups cycling distance but keeps missing distance unavailable", () => {
    const result = weeklyCycling([
      activity("a", "cycling", "2026-12-07", 3600, 30000),
      activity("b", "cycling", "2026-12-08", 3600, 20000),
      activity("c", "cycling", "2026-12-14", 3600, null),
      activity("d", "cycling", "2026-12-14", 1800, 5000),
    ]);
    expect(result).toEqual([
      { week: "2026-12-07", sessions: 2, distanceM: 50000 },
      { week: "2026-12-14", sessions: 2, distanceM: null },
    ]);
  });

  it("compares next-day recovery indicators only with adequate samples", () => {
    const strengths = [
      activity("a", "strength_training", "2026-12-01", 3600),
      activity("b", "strength_training", "2026-12-03", 3600),
      activity("c", "strength_training", "2026-12-05", 3600),
    ];
    const days = [
      day("2026-12-02", 45, 60, 65), day("2026-12-04", 46, 59, 66), day("2026-12-06", 44, 61, 64),
      day("2026-12-08", 50, 55, 75), day("2026-12-10", 51, 54, 76), day("2026-12-12", 49, 56, 74),
    ];
    const comparison = compareRecoveryAfterStrength(strengths, days);

    expect(comparison.available).toBe(true);
    expect(comparison.indicators[0]).toMatchObject({
      key: "hrv_last_night_avg_ms", afterStrength: 45, afterOtherDays: 50, strengthDays: 3, otherDays: 3,
    });
    expect(comparison.note).toContain("ne démontre ni causalité");
  });
});
