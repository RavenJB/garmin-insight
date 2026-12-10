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
export const getGarminSync = () => request<{ latest: SyncRun | null; history: SyncRun[] }>("/api/v1/garmin/sync");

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
