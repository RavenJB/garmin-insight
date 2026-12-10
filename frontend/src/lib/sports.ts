import type { GarminActivity, GarminDay } from "./api";

export type StrengthWeek = { week: string; sessions: number; durationHours: number | null };
export type CyclingWeek = { week: string; distanceM: number | null; sessions: number };
export type StrengthRecoveryComparison = {
  available: boolean;
  note: string;
  indicators: Array<{
    key: "hrv_last_night_avg_ms" | "resting_hr_bpm" | "sleep_score";
    label: string;
    unit: string;
    afterStrength: number;
    afterOtherDays: number;
    difference: number;
    strengthDays: number;
    otherDays: number;
  }>;
};

function localDate(activity: GarminActivity): string | null {
  const value = activity.started_at_local || activity.started_at_utc;
  return value && /^\d{4}-\d{2}-\d{2}/.test(value) ? value.slice(0, 10) : null;
}

function monday(date: string): string {
  const day = new Date(`${date}T00:00:00Z`);
  day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
  return day.toISOString().slice(0, 10);
}

export function weeklyStrength(activities: GarminActivity[]): StrengthWeek[] {
  const groups = new Map<string, { sessions: number; seconds: number; durationCount: number }>();
  for (const activity of activities) {
    const date = localDate(activity);
    if (!date) continue;
    const week = monday(date);
    const group = groups.get(week) ?? { sessions: 0, seconds: 0, durationCount: 0 };
    group.sessions += 1;
    if (activity.duration_s != null) {
      group.seconds += activity.duration_s;
      group.durationCount += 1;
    }
    groups.set(week, group);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([week, group]) => ({
    week,
    sessions: group.sessions,
    durationHours: group.durationCount ? group.seconds / 3600 : null,
  }));
}

export function weeklyCycling(activities: GarminActivity[]): CyclingWeek[] {
  const groups = new Map<string, { sessions: number; distanceM: number; distanceCount: number }>();
  for (const activity of activities) {
    const date = localDate(activity);
    if (!date) continue;
    const week = monday(date);
    const group = groups.get(week) ?? { sessions: 0, distanceM: 0, distanceCount: 0 };
    group.sessions += 1;
    if (activity.distance_m != null) {
      group.distanceM += activity.distance_m;
      group.distanceCount += 1;
    }
    groups.set(week, group);
  }
  return [...groups.entries()].sort(([a], [b]) => a.localeCompare(b)).map(([week, group]) => ({
    week,
    sessions: group.sessions,
    distanceM: group.distanceCount === group.sessions ? group.distanceM : null,
  }));
}

export function compareRecoveryAfterStrength(
  activities: GarminActivity[],
  days: GarminDay[],
): StrengthRecoveryComparison {
  const strengthDates = new Set(activities.map(localDate).filter((value): value is string => value !== null));
  const observations: Record<"hrv_last_night_avg_ms" | "resting_hr_bpm" | "sleep_score", { afterStrength: number[]; afterOtherDays: number[] }> = {
    hrv_last_night_avg_ms: { afterStrength: [], afterOtherDays: [] },
    resting_hr_bpm: { afterStrength: [], afterOtherDays: [] },
    sleep_score: { afterStrength: [], afterOtherDays: [] },
  };
  for (const day of days) {
    const previousDate = new Date(`${day.calendar_date}T00:00:00Z`);
    previousDate.setUTCDate(previousDate.getUTCDate() - 1);
    const group = strengthDates.has(previousDate.toISOString().slice(0, 10)) ? "afterStrength" : "afterOtherDays";
    const keys: Array<keyof typeof observations> = ["hrv_last_night_avg_ms", "resting_hr_bpm", "sleep_score"];
    for (const key of keys) {
      const value = day[key];
      if (value != null && Number.isFinite(value)) observations[key][group].push(value);
    }
  }
  const definitions = [
    ["hrv_last_night_avg_ms", "VFC nocturne", "ms"],
    ["resting_hr_bpm", "FC au repos", "bpm"],
    ["sleep_score", "Indice de sommeil Garmin", "/100"],
  ] as const;
  const indicators = definitions.flatMap(([key, label, unit]) => {
    const sample = observations[key];
    if (sample.afterStrength.length < 3 || sample.afterOtherDays.length < 3) return [];
    const afterStrength = sample.afterStrength.reduce((sum, value) => sum + value, 0) / sample.afterStrength.length;
    const afterOtherDays = sample.afterOtherDays.reduce((sum, value) => sum + value, 0) / sample.afterOtherDays.length;
    return [{
      key,
      label,
      unit,
      afterStrength: Number(afterStrength.toFixed(1)),
      afterOtherDays: Number(afterOtherDays.toFixed(1)),
      difference: Number((afterStrength - afterOtherDays).toFixed(1)),
      strengthDays: sample.afterStrength.length,
      otherDays: sample.afterOtherDays.length,
    }];
  });
  return {
    available: indicators.length > 0,
    note: "Comparaison descriptive des journées suivantes; elle ne démontre ni causalité ni impact individuel. Chaque indicateur requiert au moins 3 journées dans chaque groupe.",
    indicators,
  };
}
