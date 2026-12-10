import type { DemoData } from "../lib/api";

const now = new Date();
const today = new Date(Date.UTC(now.getFullYear(), now.getMonth(), now.getDate(), 12));
const dateOffset = (days: number) => {
  const date = new Date(today);
  date.setUTCDate(date.getUTCDate() - days);
  return date.toISOString().slice(0, 10);
};
const days: DemoData["days"] = Array.from({ length: 30 }, (_, index) => {
  const date = new Date(today);
  date.setUTCDate(date.getUTCDate() - (29 - index));
  const phase = index / 29;
  const offset = 29 - index;
  const sleep = 6.7 + 0.6 * phase + ((offset * 11) % 9) / 20;
  return {
    date: date.toISOString().slice(0, 10),
    sleep_score: Math.round(72 + 9 * phase + ((offset * 7) % 13) - 6),
    sleep_hours: Math.round(sleep * 10) / 10,
    sleep_deep_hours: Math.round((1.1 + ((offset * 3) % 5) / 10) * 10) / 10,
    sleep_light_hours: Math.round((sleep * 0.52) * 10) / 10,
    sleep_rem_hours: Math.round((sleep * 0.27) * 10) / 10,
    sleep_awake_hours: 0.4,
    hrv_ms: Math.round(47 + 7 * phase + ((offset * 5) % 11) - 5),
    resting_hr_bpm: Math.round(58 - 3 * phase + ((offset * 3) % 5) - 2),
    body_battery: Math.round(61 + 17 * phase + ((offset * 13) % 17) - 8),
    stress: Math.round(34 - 4 * phase + ((offset * 2) % 9) - 4),
    training_load: Math.round(390 + 30 * phase + ((offset * 19) % 80) - 40),
  };
});

export const demoData: DemoData = {
  synthetic: true,
  as_of: dateOffset(0),
  days,
  activities: [
    { date: dateOffset(0), sport: "course", name: "Footing facile", distance_km: 7.2, duration_min: 42, pace_min_km: 5.83, hr_bpm: 142, elevation_m: 46, load: 68 },
    { date: dateOffset(2), sport: "renforcement", name: "Renforcement", distance_km: null, duration_min: 38, pace_min_km: null, hr_bpm: 118, elevation_m: null, load: 31 },
    { date: dateOffset(4), sport: "course", name: "Sortie longue", distance_km: 14.4, duration_min: 84, pace_min_km: 5.83, hr_bpm: 151, elevation_m: 112, load: 122 },
    { date: dateOffset(6), sport: "vélo", name: "Vélo endurance", distance_km: 32.8, duration_min: 76, pace_min_km: null, hr_bpm: 136, elevation_m: 235, load: 73 },
    { date: dateOffset(8), sport: "course", name: "Intervalles", distance_km: 8.1, duration_min: 43, pace_min_km: 5.31, hr_bpm: 163, elevation_m: 38, load: 108 },
  ],
  weekly_distance_km: [24.6, 28.1, 25.3, 29.7],
  summary: { recovery_score: 82, sleep_score: 84, body_battery: 78, hrv_ms: 54, resting_hr_bpm: 55, stress: 29, training_load: 437, today_distance_km: 7.2, week_distance_km: 29.7, week_sessions: 4 },
  insight: "Dans cet exemple synthétique, la régularité du sommeil s’améliore en même temps que la VFC remonte. Cette évolution décrit une association, pas un lien de cause à effet.",
};
