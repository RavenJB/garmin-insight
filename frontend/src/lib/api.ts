export type Day = {
  date: string;
  sleep_score: number;
  sleep_hours: number;
  sleep_deep_hours: number;
  sleep_light_hours: number;
  sleep_rem_hours: number;
  sleep_awake_hours: number;
  hrv_ms: number;
  resting_hr_bpm: number;
  body_battery: number;
  stress: number;
  training_load: number;
};

export type Activity = {
  date: string;
  sport: string;
  name: string;
  distance_km: number | null;
  duration_min: number;
  pace_min_km: number | null;
  hr_bpm: number | null;
  elevation_m: number | null;
  load: number;
};

export type DemoData = {
  synthetic: true;
  as_of: string;
  days: Day[];
  activities: Activity[];
  weekly_distance_km: number[];
  summary: Record<string, number>;
  insight: string;
};

export type Preferences = {
  setup_complete: boolean;
  sports: string[];
  unit_system: "metric" | "imperial";
  timezone: string;
  weekly_goal_km: number;
  language: "fr" | "en";
};

export type SyncRun = {
  id: number;
  status: "running" | "success" | "partial" | "failed";
  started_at: string;
  finished_at: string | null;
  from_date: string;
  to_date: string;
  activities_synced: number;
  metric_days_synced: number;
  error_summary: string | null;
};

export type GarminActivity = {
  id: string;
  name: string | null;
  sport_type: string | null;
  sport_sub_type: string | null;
  started_at_utc: string | null;
  started_at_local: string | null;
  distance_m: number | null;
  duration_s: number | null;
  elapsed_duration_s: number | null;
  elevation_gain_m: number | null;
  average_speed_mps: number | null;
  calories_kcal: number | null;
  average_hr_bpm: number | null;
  max_hr_bpm: number | null;
  average_cadence: number | null;
  average_power_w: number | null;
  vo2_max: number | null;
  aerobic_training_effect: number | null;
  anaerobic_training_effect: number | null;
};

export type GarminDay = {
  calendar_date: string;
  steps: number | null;
  distance_m: number | null;
  calories_total_kcal: number | null;
  calories_active_kcal: number | null;
  resting_hr_bpm: number | null;
  stress_average: number | null;
  body_battery_latest: number | null;
  body_battery_charged: number | null;
  body_battery_drained: number | null;
  intensity_moderate_minutes: number | null;
  intensity_vigorous_minutes: number | null;
  sleep_duration_s: number | null;
  sleep_deep_s: number | null;
  sleep_light_s: number | null;
  sleep_rem_s: number | null;
  sleep_awake_s: number | null;
  sleep_score: number | null;
  sleep_avg_hr_bpm: number | null;
  hrv_weekly_avg_ms: number | null;
  hrv_last_night_avg_ms: number | null;
  hrv_baseline_low_ms: number | null;
  hrv_baseline_high_ms: number | null;
  hrv_status: string | null;
};

export type GarminData = {
  source: "garmin_personal_api";
  activities: GarminActivity[];
  daily_metrics: GarminDay[];
};

export type RecoveryAnalysis = {
  source: "application_analysis";
  state: "good_recovery" | "moderate_fatigue" | "high_fatigue" | "insufficient_data";
  score: number | null;
  confidence: string;
  observation_period?: { baseline_from: string; recent_from: string; through: string };
  indicators: Array<{
    key: string; label: string; unit: string; baseline_mean: number; recent_mean: number;
    change_percent: number | null; baseline_observations: number; recent_observations: number;
    direction: "favorable" | "unfavorable" | "stable"; standardized_change: number;
  }>;
  training_context?: {
    recent_sessions: number;
    recent_duration_hours: number;
    baseline_weekly_sessions: number;
    baseline_weekly_duration_hours: number;
    note: string;
  };
  explanation: string;
};

export type SleepAnalysis = {
  source: "application_analysis";
  state: "available" | "insufficient_data";
  reference_available: boolean;
  observation_period: { reference_from: string; recent_from: string; through: string } | null;
  indicators: Array<{
    key: string; label: string; unit: string; recent_mean: number;
    reference_mean: number | null; recent_observations: number; reference_observations: number;
  }>;
  unusual_nights: string[];
  recommendations: string[];
};

export type CoachSummary = {
  source: "deterministic_engine";
  period: "daily" | "weekly";
  state: "available" | "insufficient_data";
  observation_period: { from: string; through: string; baseline_from: string; baseline_through: string } | null;
  recovery_state: "good_recovery" | "moderate_fatigue" | "high_fatigue" | "insufficient_data";
  metrics: Array<{
    key: string; label: string; unit: string; current_mean: number;
    personal_baseline: number | null; observations: number; baseline_observations: number;
  }>;
  activities: Array<{
    sport: string; sessions: number; duration_hours: number | null; distance_m: number | null;
    average_hr_bpm: number | null; measured_durations: number; measured_distances: number;
  }>;
  recommendations: Array<{ code: string; title: string; explanation: string; evidence: string[] }>;
  limitations: string[];
  powerlifting_detail_available: boolean;
};

export type CorrelationAnalysis = {
  source: "deterministic_engine";
  minimum_observations: number;
  results: Array<{
    code: string; label: string; pearson: number | null; spearman: number | null;
    observations: number; period: { from: string; through: string };
    confidence: "exploratoire" | "insuffisante";
    state: "available" | "insufficient_data";
    limitation: string;
  }>;
  limitations: string[];
};

export type AIConfiguration = {
  provider: "none" | "openai" | "ollama";
  model: string | null;
  ollama_url: string;
  openai_key_configured: boolean;
};

export type AISummary = {
  period_summary: string;
  key_observations: string[];
  possible_relationships: string[];
  training_suggestion: string;
  general_nutrition_hydration: string;
};

export type GoalKind =
  | "strength_sessions_week" | "cycling_sessions_week" | "running_sessions_week"
  | "running_distance_km_week" | "sleep_hours_weekly_avg" | "sleep_regularity"
  | "race_5k_seconds" | "race_10k_seconds" | "race_half_seconds";
export type Goal = {
  id: number; kind: GoalKind; title: string; label: string; unit: string;
  target_value: number; current_value: number | null; progress_percent: number | null;
  state: "available" | "insufficient_data"; period_start: string; period_end: string;
  active: boolean; created_at: string;
  history: Array<{ week_start: string; value: number | null; progress_percent: number | null }>;
};
export type GoalType = { kind: GoalKind; label: string; unit: string; available: boolean };
export type GoalsResponse = { goals: Goal[]; available_types: GoalType[] };
export type CalendarEntry = {
  id: number | string; date: string; sport: string; title: string; source: "garmin" | "planned";
  session_type?: string; notes?: string | null; duration_s?: number | null; distance_m?: number | null;
};
export type CalendarResponse = {
  from_date: string; to_date: string; completed: CalendarEntry[]; planned: CalendarEntry[];
};
export type WeeklyReport = {
  report_id?: number; week_start: string; week_end: string; observed_through: string;
  generated_at: string; recovery_state: string; recovery_confidence: string;
  training_volume: {
    activity_count: number; total_duration_hours: number | null; strength_sessions: number;
    strength_duration_hours: number | null; cycling_distance_km: number | null;
    running_distance_km: number | null; cycling_sessions: number; running_sessions: number;
    sleep_average_hours: number | null; sleep_score_average: number | null;
    hrv_first_ms: number | null; hrv_last_ms: number | null; hrv_change_ms: number | null;
    hrv_observations: number; sleep_observations: number;
  };
  positive_developments: string[]; areas_to_watch: string[]; recommendations: string[]; limitations: string[];
};
export type RunningPrediction = {
  code: "5k" | "10k" | "half_marathon"; distance_m: number;
  state: "available" | "insufficient_data"; reason?: string; estimate_seconds?: number;
  range_low_seconds?: number; range_high_seconds?: number; confidence?: string;
  calculated_on?: string; activities_used?: number; longest_activity_m?: number;
  method?: string; limitation?: string;
};
export type RunningPredictions = { source: string; lookback_days: number; results: RunningPrediction[] };

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, { credentials: "include", ...init });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Erreur locale (${response.status})`);
  }
  return response.json() as Promise<T>;
}

export const getEnvironment = () => request<{ python_version: string; backend: boolean; database: boolean; frontend: boolean; frontend_mode: string }>("/api/v1/environment");
export const getSetup = () => request<{ complete: boolean }>("/api/v1/setup");
export const getSession = () => request<{ csrf_token: string }>("/api/v1/session");
export const pairSession = (code: string) => request<{ csrf_token: string }>("/api/v1/pair", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ code }),
});

export const getPreferences = () => request<Preferences & { ai_provider: "none" }>("/api/v1/preferences");
export const getLocalDemo = () => request<DemoData>("/api/v1/demo");
export const getGarminStatus = () => request<{ connected: boolean }>("/api/v1/garmin/status");
export const getGarminSync = () => request<{ latest: SyncRun | null; last_successful: SyncRun | null; history: SyncRun[] }>("/api/v1/garmin/sync");
export const getGarminData = () => request<GarminData>("/api/v1/garmin/data?limit=500");
export const getRecoveryAnalysis = () => request<RecoveryAnalysis>("/api/v1/garmin/analysis/recovery");
export const getSleepAnalysis = () => request<SleepAnalysis>("/api/v1/garmin/analysis/sleep");
export const getCoachSummary = (period: "daily" | "weekly") => request<CoachSummary>(`/api/v1/garmin/coach/${period}`);
export const getCorrelations = () => request<CorrelationAnalysis>("/api/v1/garmin/analysis/correlations");
export const getGoals = () => request<GoalsResponse>("/api/v1/goals");
export const createGoal = (value: { kind: GoalKind; title: string; target_value: number }, csrf: string) => request<{ id: number; ok: boolean }>("/api/v1/goals", {
  method: "POST", headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf }, body: JSON.stringify(value),
});
export const deleteGoal = (id: number, csrf: string) => request<{ ok: boolean }>(`/api/v1/goals/${id}`, {
  method: "DELETE", headers: { "X-GI-CSRF": csrf },
});
export const getCalendar = (from: string, to: string) => request<CalendarResponse>(`/api/v1/calendar?from_date=${from}&to_date=${to}`);
export const createPlannedSession = (value: { planned_date: string; sport: string; session_type: string; title: string; notes: string }, csrf: string) => request<{ id: number; ok: boolean }>("/api/v1/calendar/planned", {
  method: "POST", headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf }, body: JSON.stringify(value),
});
export const deletePlannedSession = (id: number, csrf: string) => request<{ ok: boolean }>(`/api/v1/calendar/planned/${id}`, {
  method: "DELETE", headers: { "X-GI-CSRF": csrf },
});
export const getWeeklyReport = (weekStart: string) => request<WeeklyReport>(`/api/v1/reports/weekly?week_start=${weekStart}`);
export const getWeeklyReportHistory = () => request<{ reports: WeeklyReport[] }>("/api/v1/reports/weekly/history");
export const getRunningPredictions = () => request<RunningPredictions>("/api/v1/performance/predictions");
export async function downloadLocalExport(format: "csv" | "json", from: string, to: string, categories: string[]) {
  const params = new URLSearchParams({ format, from_date: from, to_date: to, categories: categories.join(",") });
  const response = await fetch(`/api/v1/export?${params}`, { credentials: "include" });
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new Error(body?.detail ?? `Erreur locale (${response.status})`);
  }
  const blob = await response.blob();
  const disposition = response.headers.get("content-disposition") ?? "";
  const filename = disposition.match(/filename="([^"]+)"/)?.[1] ?? `garmin-insight.${format}`;
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = filename;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 1000);
}
export const getAIConfiguration = () => request<AIConfiguration>("/api/v1/ai/config");
export const getAIModels = (csrf: string) => request<{ provider: "openai" | "ollama"; models: string[] }>("/api/v1/ai/models", {
  method: "POST",
  headers: { "X-GI-CSRF": csrf },
});
export const deleteOpenAIKey = (csrf: string) => request<{ openai_key_configured: false }>("/api/v1/ai/key", {
  method: "DELETE",
  headers: { "X-GI-CSRF": csrf },
});
export const saveAIConfiguration = (value: { provider: "none" | "openai" | "ollama"; model: string | null; ollama_url: string; openai_api_key?: string }, csrf: string) => request<{ ok: boolean }>("/api/v1/ai/config", {
  method: "PUT",
  headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf },
  body: JSON.stringify(value),
});
export const generateAISummary = (value: { period: "daily" | "weekly"; confirm_external: boolean }, csrf: string) => request<AISummary>("/api/v1/ai/summary", {
  method: "POST",
  headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf },
  body: JSON.stringify(value),
});

export function startGarminSync(csrf: string) {
  return request<{ started: boolean }>("/api/v1/garmin/sync", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf },
    body: JSON.stringify({}),
  });
}

export function connectGarmin(apiKey: string, csrf: string) {
  return request<{ connected: boolean }>("/api/v1/garmin/connect", {
    method: "POST",
    headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf },
    body: JSON.stringify({ api_key: apiKey }),
  });
}

export function disconnectGarmin(csrf: string) {
  return request<{ connected: boolean }>("/api/v1/garmin/connect", {
    method: "DELETE",
    headers: { "X-GI-CSRF": csrf },
  });
}

export function savePreferences(preferences: Preferences, csrf: string) {
  return request<{ ok: boolean }>("/api/v1/preferences", {
    method: "PUT",
    headers: { "Content-Type": "application/json", "X-GI-CSRF": csrf },
    body: JSON.stringify(preferences),
  });
}

export function deleteLocalData(csrf: string) {
  return request<{ ok: boolean; deleted: string }>("/api/v1/data", {
    method: "DELETE",
    headers: { "X-GI-CSRF": csrf },
  });
}
