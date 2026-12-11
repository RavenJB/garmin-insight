import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Download, Plus, Trash2 } from "lucide-react";
import { Button } from "./components/ui/button";
import {
  createGoal, createPlannedSession, deleteGoal, deletePlannedSession, downloadLocalExport,
  getCalendar, getGoals, getWeeklyReport, getWeeklyReportHistory,
  type Goal, type GoalKind, type GoalType, type RunningPredictions,
} from "./lib/api";

const today = () => {
  const value = new Date();
  return `${value.getFullYear()}-${String(value.getMonth() + 1).padStart(2, "0")}-${String(value.getDate()).padStart(2, "0")}`;
};
const shiftDay = (iso: string, days: number) => {
  const value = new Date(`${iso}T12:00:00`);
  value.setDate(value.getDate() + days);
  return value.toISOString().slice(0, 10);
};
const monday = (iso: string) => {
  const value = new Date(`${iso}T12:00:00`);
  value.setDate(value.getDate() - ((value.getDay() + 6) % 7));
  return value.toISOString().slice(0, 10);
};
const dateLabel = (iso: string, options: Intl.DateTimeFormatOptions = { weekday: "short", day: "numeric", month: "short" }) =>
  new Intl.DateTimeFormat("fr-FR", options).format(new Date(`${iso}T12:00:00`));
const timeLabel = (seconds: number) => {
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  const rest = seconds % 60;
  return `${hours ? `${hours}:` : ""}${String(minutes).padStart(hours ? 2 : 1, "0")}:${String(rest).padStart(2, "0")}`;
};
const valueLabel = (value: number | null, unit: string) => value === null ? "—" : `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 1 }).format(value)} ${unit}`;

function PageTitle({ title, description }: { title: string; description: string }) {
  return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div></div>;
}
function Surface({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`surface ${className}`}>{children}</section>;
}
function ErrorMessage({ children }: { children: React.ReactNode }) {
  return <div className="advice mt-3" role="alert"><p>{children}</p></div>;
}

export function WeeklyReportsPage() {
  const currentMonday = monday(today());
  const [week, setWeek] = useState(currentMonday);
  const [exportFrom, setExportFrom] = useState(shiftDay(currentMonday, -6));
  const [exportTo, setExportTo] = useState(today());
  const [categories, setCategories] = useState(["activities", "health_metrics"]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const report = useQuery({ queryKey: ["weekly-report", week], queryFn: () => getWeeklyReport(week), retry: false });
  const history = useQuery({ queryKey: ["weekly-report-history"], queryFn: getWeeklyReportHistory, retry: false });
  const toggle = (category: string) => setCategories((current) => current.includes(category) ? current.filter((value) => value !== category) : [...current, category]);
  const download = async (format: "csv" | "json") => {
    setBusy(true); setMessage("");
    try { await downloadLocalExport(format, exportFrom, exportTo, categories); setMessage("Export créé sur cet appareil."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Export impossible."); }
    finally { setBusy(false); }
  };
  const volume = report.data?.training_volume;
  return <div className="enter">
    <PageTitle title="Rapports hebdomadaires" description="Récapitulatif des données Garmin locales, avec le renforcement en premier." />
    <div className="range overview-range"><Button size="sm" variant="outline" onClick={() => setWeek(shiftDay(week, -7))}><ArrowLeft size={14} /> Semaine précédente</Button><strong>{dateLabel(week, { day: "numeric", month: "long" })} — {dateLabel(shiftDay(week, 6), { day: "numeric", month: "long", year: "numeric" })}</strong><Button size="sm" variant="outline" disabled={week >= currentMonday} onClick={() => setWeek(shiftDay(week, 7))}>Semaine suivante <ArrowRight size={14} /></Button></div>
    {report.isLoading && <Surface className="mt-3">Calcul du rapport local…</Surface>}
    {(report.isError || history.isError) && <ErrorMessage>Impossible de lire les rapports locaux. Vérifiez le jumelage et réessayez.</ErrorMessage>}
    {report.data && <>
      <Surface className="metric-strip mt-3">
        <div className="metric"><span>Musculation / powerlifting</span><b className="numeric">{volume?.strength_sessions}<small> séances</small></b><i>{valueLabel(volume?.strength_duration_hours ?? null, "h")} mesurées</i></div>
        <div className="metric"><span>Vélo</span><b className="numeric">{valueLabel(volume?.cycling_distance_km ?? null, "km")}</b><i>{volume?.cycling_sessions} sortie(s)</i></div>
        <div className="metric"><span>Sommeil moyen</span><b className="numeric">{valueLabel(volume?.sleep_average_hours ?? null, "h")}</b><i>{volume?.sleep_observations} nuit(s)</i></div>
        <div className="metric"><span>VFC nocturne</span><b className="numeric">{volume?.hrv_change_ms === null ? "—" : `${volume?.hrv_change_ms! > 0 ? "+" : ""}${volume?.hrv_change_ms}`}<small>{volume?.hrv_change_ms === null ? "" : " ms"}</small></b><i>{volume?.hrv_observations} observation(s)</i></div>
      </Surface>
      <Surface className="activity-panel mt-3"><div className="panel-heading"><div><h2>Résumé de la semaine</h2><p>{volume?.activity_count} activité(s) · {valueLabel(volume?.total_duration_hours ?? null, "h")} de durée mesurée · récupération {report.data.recovery_state.replaceAll("_", " ")} ({report.data.recovery_confidence})</p></div><span className="eyebrow">JUSQU’AU {dateLabel(report.data.observed_through)}</span></div><div className="planning-grid"><div><h3>Évolutions positives</h3><ul>{report.data.positive_developments.map((item) => <li key={item}>{item}</li>)}</ul></div><div><h3>À surveiller</h3><ul>{report.data.areas_to_watch.map((item) => <li key={item}>{item}</li>)}</ul></div></div><h3>Pour la semaine suivante</h3><ul>{report.data.recommendations.map((item) => <li key={item}>{item}</li>)}</ul>{report.data.limitations.map((item) => <small className="planning-note" key={item}>{item}</small>)}</Surface>
      <Surface className="activity-panel mt-3"><div className="panel-heading"><div><h2>Rapports enregistrés</h2><p>Les semaines consultées sont conservées localement pour les revoir.</p></div></div><div className="week-history">{history.data?.reports.map((item) => <button key={item.week_start} className={item.week_start === week ? "selected" : ""} onClick={() => setWeek(item.week_start)}>{dateLabel(item.week_start, { day: "numeric", month: "short", year: "numeric" })}</button>)}</div></Surface>
    </>}
    <Surface className="activity-panel mt-3"><div className="panel-heading"><div><h2>Exporter mes données</h2><p>Fichiers créés localement à partir des catégories sélectionnées.</p></div><Download size={16} /></div><div className="export-controls"><label>Du<input type="date" value={exportFrom} onChange={(event) => setExportFrom(event.target.value)} /></label><label>Au<input type="date" value={exportTo} onChange={(event) => setExportTo(event.target.value)} /></label></div><div className="check-row export-categories">{[["activities", "Activités"], ["health_metrics", "Métriques santé"], ["goals", "Objectifs"], ["planned_sessions", "Séances planifiées"], ["reports", "Rapports"]].map(([key, label]) => <label key={key}><input type="checkbox" checked={categories.includes(key)} onChange={() => toggle(key)} />{label}</label>)}</div><div className="settings-actions"><span role="status">{message}</span><div><Button size="sm" variant="outline" onClick={() => download("csv")} disabled={busy || categories.length === 0}>CSV</Button> <Button size="sm" onClick={() => download("json")} disabled={busy || categories.length === 0}>JSON</Button></div></div></Surface>
  </div>;
}

export function GoalsPage({ csrf }: { csrf: string | null }) {
  const client = useQueryClient();
  const query = useQuery({ queryKey: ["goals"], queryFn: getGoals, retry: false });
  const [kind, setKind] = useState<GoalKind>("strength_sessions_week");
  const [title, setTitle] = useState("Objectif de renforcement");
  const [target, setTarget] = useState("4");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const selected = query.data?.available_types.find((item) => item.kind === kind);
  const addGoal = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!csrf) return;
    setBusy(true); setError("");
    try { await createGoal({ kind, title, target_value: Number(target) }, csrf); await client.invalidateQueries({ queryKey: ["goals"] }); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "Création impossible."); }
    finally { setBusy(false); }
  };
  const remove = async (id: number) => {
    if (!csrf) return;
    try { await deleteGoal(id, csrf); await client.invalidateQueries({ queryKey: ["goals"] }); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "Suppression impossible."); }
  };
  return <div className="enter"><PageTitle title="Objectifs personnels" description="Des cibles modestes, suivies à partir des données locales disponibles." />
    <Surface className="activity-panel mt-4"><div className="panel-heading"><div><h2>Ajouter un objectif</h2><p>Les objectifs restent sur cet appareil. Ils ne modifient pas les données Garmin.</p></div></div><form className="planning-form" onSubmit={addGoal}><label>Type<select value={kind} onChange={(event) => { const next = event.target.value as GoalKind; setKind(next); const item = query.data?.available_types.find((value) => value.kind === next); if (item) setTitle(item.label); }}>{query.data?.available_types.map((item: GoalType) => <option key={item.kind} value={item.kind}>{item.label}{item.available ? "" : " · progression indisponible avec les données actuelles"}</option>)}</select></label><label>Nom<input value={title} onChange={(event) => setTitle(event.target.value)} maxLength={120} required /></label><label>Cible {selected?.unit && `(${selected.unit})`}<input type="number" min="0.1" step="0.1" max="100000" value={target} onChange={(event) => setTarget(event.target.value)} required /><small>{kind.startsWith("race_") ? "Temps cible exprimé en secondes." : selected?.available === false ? "L’objectif est enregistré, mais Garmin ne fournit pas encore ces mesures." : "Progression calculée sur la semaine en cours."}</small></label><Button type="submit" disabled={busy || !csrf}><Plus size={14} /> Ajouter</Button></form>{error && <ErrorMessage>{error}</ErrorMessage>}</Surface>
    {query.isLoading && <Surface className="mt-3">Lecture des objectifs…</Surface>}{query.isError && <ErrorMessage>Objectifs locaux indisponibles. Vérifiez le jumelage.</ErrorMessage>}
    {query.data?.goals.length === 0 && <Surface className="empty-inline mt-3">Aucun objectif enregistré. Commence par une fréquence de renforcement réaliste.</Surface>}
    {query.data?.goals.map((goal: Goal) => <GoalCard goal={goal} onRemove={remove} key={goal.id} />)}
  </div>;
}

function GoalCard({ goal, onRemove }: { goal: Goal; onRemove: (id: number) => void }) {
  const race = goal.kind.startsWith("race_");
  const current = goal.current_value;
  const formatted = (value: number) => race ? timeLabel(value) : valueLabel(value, goal.unit);
  return <Surface className="goal-card mt-3"><div className="panel-heading"><div><span className="eyebrow">{goal.label.toUpperCase()}</span><h2>{goal.title}</h2></div><Button variant="ghost" size="sm" aria-label={`Supprimer ${goal.title}`} onClick={() => onRemove(goal.id)}><Trash2 size={15} /></Button></div>{goal.state === "insufficient_data" ? <p className="planning-note">Pas encore assez de données cette semaine pour calculer la progression.</p> : <><div className="goal-progress-line"><b>{formatted(current!)}</b><span>/ {formatted(goal.target_value)}</span><strong>{goal.progress_percent}%</strong></div><i className="goal-track"><b style={{ width: `${goal.progress_percent}%` }} /></i></>}{goal.history.length > 1 && <div className="goal-history" aria-label="Historique hebdomadaire">{goal.history.slice(-8).map((item) => <span key={item.week_start} title={`${dateLabel(item.week_start)} · ${item.progress_percent ?? "—"}%`}><i style={{ height: `${Math.max(3, Math.min(item.progress_percent ?? 0, 100))}%` }} /><small>{dateLabel(item.week_start, { day: "numeric", month: "numeric" })}</small></span>)}</div>}<small className="planning-note">Semaine du {dateLabel(goal.period_start, { day: "numeric", month: "long" })} · mesures jusqu’au {dateLabel(goal.period_end)}</small></Surface>;
}

const sessionOptions = [
  { type: "strength", sport: "strength", label: "Renforcement / powerlifting", title: "Séance de renforcement" },
  { type: "cycling", sport: "cycling", label: "Vélo", title: "Sortie vélo" },
  { type: "easy_run", sport: "running", label: "Course facile", title: "Footing facile" },
  { type: "intervals", sport: "running", label: "Intervalles", title: "Séance d’intervalles" },
  { type: "long_run", sport: "running", label: "Sortie longue", title: "Sortie longue" },
  { type: "recovery", sport: "recovery", label: "Récupération", title: "Jour de récupération" },
];

export function CalendarPage({ csrf }: { csrf: string | null }) {
  const client = useQueryClient();
  const [week, setWeek] = useState(monday(today()));
  const [date, setDate] = useState(today());
  const [type, setType] = useState("strength");
  const [title, setTitle] = useState("Séance de renforcement");
  const [notes, setNotes] = useState("");
  const [error, setError] = useState("");
  const option = sessionOptions.find((item) => item.type === type)!;
  const to = shiftDay(week, 6);
  const query = useQuery({ queryKey: ["calendar", week], queryFn: () => getCalendar(week, to), retry: false });
  const changeWeek = (next: string) => {
    setWeek(next);
    if (date < next || date > shiftDay(next, 6)) setDate(next);
  };
  const add = async (event: React.FormEvent) => {
    event.preventDefault(); if (!csrf) return;
    setError("");
    try { await createPlannedSession({ planned_date: date, sport: option.sport, session_type: type, title, notes }, csrf); setNotes(""); await client.invalidateQueries({ queryKey: ["calendar", week] }); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "Planification impossible."); }
  };
  const remove = async (id: number) => {
    if (!csrf) return;
    try { await deletePlannedSession(id, csrf); await client.invalidateQueries({ queryKey: ["calendar", week] }); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "Suppression impossible."); }
  };
  return <div className="enter"><PageTitle title="Calendrier d’entraînement" description="Les séances Garmin terminées restent distinctes des séances que vous planifiez." />
    <div className="range overview-range"><Button size="sm" variant="outline" onClick={() => changeWeek(shiftDay(week, -7))}><ArrowLeft size={14} /> Précédente</Button><strong>{dateLabel(week, { day: "numeric", month: "long" })} — {dateLabel(to, { day: "numeric", month: "long", year: "numeric" })}</strong><Button size="sm" variant="outline" onClick={() => changeWeek(shiftDay(week, 7))}>Suivante <ArrowRight size={14} /></Button></div>
    <Surface className="activity-panel mt-3"><div className="panel-heading"><div><h2>Planifier une séance</h2><p>Les détails Garmin absents ne sont pas ajoutés aux activités terminées.</p></div></div><form className="planning-form" onSubmit={add}><label>Date<input type="date" min={week} max={to} value={date} onChange={(event) => setDate(event.target.value)} required /></label><label>Type<select value={type} onChange={(event) => { const next = sessionOptions.find((item) => item.type === event.target.value)!; setType(next.type); setTitle(next.title); }}>{sessionOptions.map((item) => <option key={item.type} value={item.type}>{item.label}</option>)}</select></label><label>Titre<input maxLength={120} value={title} onChange={(event) => setTitle(event.target.value)} required /></label><label>Notes<input maxLength={1000} value={notes} onChange={(event) => setNotes(event.target.value)} placeholder="Facultatif" /></label><Button type="submit" disabled={!csrf}><Plus size={14} /> Planifier</Button></form>{error && <ErrorMessage>{error}</ErrorMessage>}</Surface>
    {query.isLoading && <Surface className="mt-3">Lecture du calendrier…</Surface>}{query.isError && <ErrorMessage>Calendrier local indisponible. Vérifiez le jumelage.</ErrorMessage>}
    {query.data && <div className="calendar-days mt-3">{Array.from({ length: 7 }, (_, index) => shiftDay(week, index)).map((day) => { const planned = query.data.planned.filter((item) => item.date === day); const completed = query.data.completed.filter((item) => item.date === day); return <Surface className="calendar-day" key={day}><span className="eyebrow">{dateLabel(day).toUpperCase()}</span>{!planned.length && !completed.length && <small className="planning-note">Repos / aucune séance</small>}{completed.map((item) => <div className="calendar-entry completed" key={`done-${item.id}`}><b>{item.title}</b><small>Terminée · Garmin</small></div>)}{planned.map((item) => <div className="calendar-entry planned" key={`plan-${item.id}`}><b>{item.title}</b><small>Planifiée · {item.notes || item.sport}</small><Button variant="ghost" size="sm" aria-label={`Supprimer ${item.title}`} onClick={() => remove(Number(item.id))}><Trash2 size={13} /></Button></div>)}</Surface>; })}</div>}
  </div>;
}

export function PredictionsPanel({ predictions, loading, error }: { predictions?: RunningPredictions; loading: boolean; error: boolean }) {
  if (loading) return <Surface className="mt-3">Calcul des estimations…</Surface>;
  if (error || !predictions) return <Surface className="activity-panel mt-3"><h2>Estimations de course</h2><p className="planning-note">Les estimations locales ne sont pas disponibles.</p></Surface>;
  return <Surface className="activity-panel mt-3"><div className="panel-heading"><div><h2>Estimations de performance en course</h2><p>Modèle de Riegel · activités mesurées sur les 90 derniers jours.</p></div></div><div className="prediction-grid">{predictions.results.map((item) => <div className="prediction-card" key={item.code}><span className="eyebrow">{item.code === "half_marathon" ? "SEMI-MARATHON" : item.code.toUpperCase()}</span>{item.state === "available" ? <><b>{timeLabel(item.estimate_seconds!)}</b><small>Fourchette {timeLabel(item.range_low_seconds!)} — {timeLabel(item.range_high_seconds!)}</small><small>Confiance {item.confidence} · {item.activities_used} activité(s)</small></> : <><b>Pas encore estimable</b><small>{item.reason}</small></>}</div>)}</div><p className="planning-note">Les projections ne sont ni des performances garanties ni un avis médical. Le détail de la formule, les données sources et les limites sont décrits dans la documentation.</p></Surface>;
}
