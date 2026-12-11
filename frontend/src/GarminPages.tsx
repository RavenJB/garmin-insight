import { useEffect, useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { Activity, Bike, Heart, Moon, ShieldCheck, Sparkles, TrendingUp, Waves } from "lucide-react";
import {
  Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { generateAISummary, getAIConfiguration, getGarminSync, type AISummary, type CoachSummary, type CorrelationAnalysis, type GarminActivity, type GarminData, type GarminDay, type RecoveryAnalysis, type RunningPredictions, type SleepAnalysis } from "./lib/api";
import { Button } from "./components/ui/button";
import { findSimilarActivities } from "./lib/stats";
import { compareRecoveryAfterStrength, weeklyCycling, weeklyStrength } from "./lib/sports";
import { meanAvailable, periodDelta } from "./lib/period";
import { PredictionsPanel } from "./PlanningPages";

const number = (value: number | null | undefined, digits = 0) =>
  value == null || !Number.isFinite(value) ? "—" : value.toFixed(digits);
const hours = (seconds: number | null | undefined) => seconds == null ? null : seconds / 3600;
const dateLabel = (value: string | null) => value
  ? new Intl.DateTimeFormat("fr-FR", { day: "numeric", month: "short", year: "numeric" }).format(new Date(value))
  : "Date inconnue";
const shiftDay = (value: string, amount: number) => {
  const date = new Date(`${value.slice(0, 10)}T12:00:00`);
  date.setDate(date.getDate() + amount);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, "0")}-${String(date.getDate()).padStart(2, "0")}`;
};
type UnitSystem = "metric" | "imperial";
const isRunning = (activity: GarminActivity) => `${activity.sport_type} ${activity.sport_sub_type}`.toLowerCase().includes("run");
const isCycling = (activity: GarminActivity) => `${activity.sport_type} ${activity.sport_sub_type}`.toLowerCase().match(/cycl|bik|velo|vélo/);
const isStrength = (activity: GarminActivity) => `${activity.sport_type} ${activity.sport_sub_type} ${activity.name}`.toLowerCase().match(/strength|renforcement|musculation|weight.?training|weightlifting/);
const distanceDivisor = (unit: UnitSystem) => unit === "metric" ? 1000 : 1609.344;
const distanceUnit = (unit: UnitSystem) => unit === "metric" ? "km" : "mi";
const formatDistance = (distance: number | null, unit: UnitSystem) => distance == null ? "—" : (distance / distanceDivisor(unit)).toFixed(1);
const paceFromSpeed = (speed: number | null | undefined, unit: UnitSystem) => {
  if (!speed || speed <= 0) return "—";
  const seconds = distanceDivisor(unit) / speed;
  return `${Math.floor(seconds / 60)}:${String(Math.round(seconds % 60)).padStart(2, "0")} min/${distanceUnit(unit)}`;
};
const pace = (activity: GarminActivity, unit: UnitSystem) => {
  return paceFromSpeed(activity.average_speed_mps, unit);
};

export function GarminPage({ path, data, recovery, sleepAnalysis, unitSystem, csrf, recoveryError, sleepError, retryRecovery, retrySleep, coach, coachPeriod, setCoachPeriod, coachError, retryCoach, correlations, correlationsError, retryCorrelations, predictions, predictionsLoading, predictionsError }: { path: string; data: GarminData; recovery: RecoveryAnalysis | undefined; sleepAnalysis: SleepAnalysis | undefined; unitSystem: UnitSystem; csrf: string | null; recoveryError: boolean; sleepError: boolean; retryRecovery: () => void; retrySleep: () => void; coach?: CoachSummary; coachPeriod: "daily" | "weekly"; setCoachPeriod: (period: "daily" | "weekly") => void; coachError: boolean; retryCoach: () => void; correlations?: CorrelationAnalysis; correlationsError: boolean; retryCorrelations: () => void; predictions?: RunningPredictions; predictionsLoading: boolean; predictionsError: boolean }) {
  if (path === "/sommeil") return <SleepPage days={data.daily_metrics} analysis={sleepAnalysis} analysisError={sleepError} onRetry={retrySleep} />;
  if (path === "/recuperation") return <RecoveryPage recovery={recovery} analysisError={recoveryError} onRetry={retryRecovery} />;
  if (path === "/activites") return <ActivitiesPage activities={data.activities} unitSystem={unitSystem} />;
  if (path === "/performance") return <PerformancePage data={data} unitSystem={unitSystem} predictions={predictions} predictionsLoading={predictionsLoading} predictionsError={predictionsError} />;
  if (path === "/coach") return <CoachPage csrf={csrf} summary={coach} period={coachPeriod} setPeriod={setCoachPeriod} unitSystem={unitSystem} error={coachError} retry={retryCoach} />;
  if (path === "/correlations") return <CorrelationsPage analysis={correlations} error={correlationsError} retry={retryCorrelations} />;
  return <OverviewPage data={data} recovery={recovery} unitSystem={unitSystem} analysisError={recoveryError} onRetry={retryRecovery} />;
}

function PageTitle({ title, description }: { title: string; description: string }) {
  const sync = useQuery({ queryKey: ["garmin-sync"], queryFn: getGarminSync, retry: false });
  const finishedAt = sync.data?.last_successful?.finished_at;
  return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div><span className="source-mark">GARMIN · SQLITE LOCAL<br />Dernière synchronisation réussie : {finishedAt ? new Date(finishedAt).toLocaleString("fr-FR") : "aucune enregistrée"}</span></div>;
}

function Empty({ children }: { children: string }) {
  return <section className="surface empty-inline" role="status">{children}</section>;
}

function GarminNote({ children }: { children: string }) {
  return <div className="note"><span aria-hidden="true">ⓘ</span><span>{children}</span></div>;
}

function Metric({ title, value, unit, detail, Icon }: { title: string; value: string; unit?: string; detail: string; Icon: typeof Activity }) {
  return <div className="metric"><span><Icon size={14} />{title}</span><b className="numeric">{value}<small>{unit}</small></b><i>{detail}</i></div>;
}

function OverviewPage({ data, recovery, unitSystem, analysisError, onRetry }: { data: GarminData; recovery: RecoveryAnalysis | undefined; unitSystem: UnitSystem; analysisError: boolean; onRetry: () => void }) {
  const [rangeDays, setRangeDays] = useState(7);
  const [customRange, setCustomRange] = useState(false);
  const [customFrom, setCustomFrom] = useState("");
  const [customTo, setCustomTo] = useState("");
  const latestDate = data.daily_metrics[0]?.calendar_date ?? data.activities[0]?.started_at_local?.slice(0, 10) ?? new Date().toISOString().slice(0, 10);
  const fromDate = customRange ? customFrom : shiftDay(latestDate, -(rangeDays - 1));
  const toDate = customRange ? customTo : latestDate;
  const validRange = Boolean(fromDate && toDate && fromDate <= toDate);
  const latest = data.daily_metrics.find((item) => item.calendar_date >= fromDate && item.calendar_date <= toDate);
  const periodMetrics = data.daily_metrics.filter((item) => validRange && item.calendar_date >= fromDate && item.calendar_date <= toDate);
  const periodActivities = data.activities.filter((item) => {
    const date = (item.started_at_local || item.started_at_utc)?.slice(0, 10);
    return validRange && date && date >= fromDate && date <= toDate;
  });
  const recentActivities = periodActivities.slice(0, 5);
  const periodLength = Math.round((Date.parse(`${toDate || latestDate}T00:00:00Z`) - Date.parse(`${fromDate || latestDate}T00:00:00Z`)) / 86400000) + 1;
  const comparisonFrom = shiftDay(fromDate || latestDate, -periodLength);
  const previousActivities = data.activities.filter((item) => {
    const date = (item.started_at_local || item.started_at_utc)?.slice(0, 10);
    return validRange && date && date >= comparisonFrom && date < fromDate;
  });
  const previousMetrics = data.daily_metrics.filter((item) =>
    validRange && item.calendar_date >= comparisonFrom && item.calendar_date < fromDate,
  );
  const periodMean = (source: GarminDay[], select: (item: GarminDay) => number | null) =>
    meanAvailable(source.map(select));
  const change = (select: (item: GarminDay) => number | null, unit: string, digits = 1) =>
    periodDelta(periodMean(periodMetrics, select), periodMean(previousMetrics, select), unit, digits);
  const periodRuns = periodActivities.filter(isRunning);
  const periodRides = periodActivities.filter(isCycling);
  const previousRuns = previousActivities.filter(isRunning);
  const previousRides = previousActivities.filter(isCycling);
  const periodStrength = periodActivities.filter(isStrength);
  const previousStrength = previousActivities.filter(isStrength);
  const measuredDistance = (items: GarminActivity[]) => {
    if (!items.length || items.some((item) => item.distance_m == null)) return null;
    return items.reduce((sum, item) => sum + item.distance_m!, 0) / distanceDivisor(unitSystem);
  };
  const runDistance = measuredDistance(periodRuns);
  const previousRunDistance = measuredDistance(previousRuns);
  const measuredDuration = (items: GarminActivity[]) => {
    const values = items.flatMap((item) => item.duration_s == null ? [] : [item.duration_s]);
    return values.length ? values.reduce((sum, value) => sum + value, 0) / 3600 : null;
  };
  const dailyActivity = periodMetrics.slice(-90).reverse().map((item) => ({ ...item, distance: item.distance_m == null ? null : item.distance_m / distanceDivisor(unitSystem) }));
  const title = recovery?.state === "good_recovery" ? "Signaux proches de votre référence" : recovery?.state === "moderate_fatigue" ? "Quelques signaux s’écartent de vos repères" : recovery?.state === "high_fatigue" ? "Plusieurs signaux s’écartent de vos repères" : analysisError ? "Analyse momentanément indisponible" : "Référence personnelle en cours";
  return <div className="enter">
    <PageTitle title="Votre période, en un regard" description={`Mesures Garmin locales${validRange ? ` · du ${dateLabel(fromDate)} au ${dateLabel(toDate)}` : " · période invalide"}.`} />
    <div className="range overview-range" aria-label="Période du tableau de bord">{[[7, "7 j"], [30, "30 j"], [90, "90 j"], [183, "6 mois"], [365, "1 an"]].map(([days, label]) => <button key={days} aria-pressed={!customRange && rangeDays === days} onClick={() => { setCustomRange(false); setRangeDays(Number(days)); }}>{label}</button>)}<button aria-pressed={customRange} onClick={() => { setCustomRange(true); setCustomFrom(fromDate || shiftDay(latestDate, -6)); setCustomTo(toDate || latestDate); }}>Personnalisée</button></div>
    {customRange && <div className="date-range-fields"><label>Du <input type="date" value={customFrom} max={customTo || latestDate} onChange={(event) => setCustomFrom(event.target.value)} /></label><label>Au <input type="date" value={customTo} min={customFrom} max={latestDate} onChange={(event) => setCustomTo(event.target.value)} /></label></div>}
    {!validRange && <div className="advice mt-3" role="alert"><Activity size={16} /><p>Choisissez une période valide, avec une date de début antérieure à la date de fin.</p></div>}
    <section className="surface condition mt-4"><div><div className="condition-status"><i />{title}<b className="numeric">{recovery?.score == null ? "—" : recovery.score}</b></div><p>{recovery?.explanation ?? (analysisError ? "Le backend local n’a pas pu calculer l’analyse." : "L’analyse apparaîtra lorsque suffisamment de mesures personnelles seront disponibles.")}</p>{analysisError ? <Button size="sm" variant="outline" onClick={onRetry}>Réessayer l’analyse</Button> : <a className="text-link" href="/recuperation">Voir l’analyse détaillée</a>}</div><div className="ruler"><div><span>ÉVALUATION PERSONNELLE</span><b className="numeric">{recovery?.score == null ? "—" : `${recovery.score} / 100`}</b></div><i><b style={{ width: `${recovery?.score ?? 0}%` }} /></i><div className="ruler-labels"><span>FATIGUE ÉLEVÉE</span><span>MODÉRÉE</span><span>REPÈRES STABLES</span></div><div className="ruler-foot"><span>Référence glissante</span><span>{recovery?.confidence ?? "Données limitées"}</span></div></div></section>
    <section className="surface metric-strip mt-3">
      <Metric title="Sommeil · dernier jour" value={number(latest?.sleep_score)} unit="/100" detail={`${hours(latest?.sleep_duration_s) == null ? "Durée indisponible" : `${number(hours(latest?.sleep_duration_s), 1)} h`}; score moyen ${change((item) => item.sleep_score, "pts")}`} Icon={Moon} />
      <Metric title="VFC nocturne" value={number(latest?.hrv_last_night_avg_ms)} unit=" ms" detail={change((item) => item.hrv_last_night_avg_ms, "ms")} Icon={Waves} />
      <Metric title="FC au repos" value={number(latest?.resting_hr_bpm)} unit=" bpm" detail={change((item) => item.resting_hr_bpm, "bpm")} Icon={Heart} />
      <Metric title="Course · période" value={number(runDistance, 1)} unit={` ${distanceUnit(unitSystem)}`} detail={`${periodDelta(runDistance, previousRunDistance ?? (previousRuns.length ? null : 0), distanceUnit(unitSystem))} · ${periodRuns.length} séance(s)`} Icon={TrendingUp} />
      <Metric title="Vélo · distance période" value={number(measuredDistance(periodRides), 1)} unit={` ${distanceUnit(unitSystem)}`} detail={`${periodDelta(measuredDistance(periodRides), measuredDistance(previousRides) ?? (previousRides.length ? null : 0), distanceUnit(unitSystem))} · ${periodRides.length} sortie(s)`} Icon={Bike} />
      <Metric title="Renforcement · séances" value={String(periodStrength.length)} detail={periodDelta(periodStrength.length, previousStrength.length, "séance(s)", 0)} Icon={Activity} />
      <Metric title="Renforcement · durée" value={number(measuredDuration(periodStrength), 1)} unit=" h" detail={periodDelta(measuredDuration(periodStrength), measuredDuration(previousStrength), "h")} Icon={TrendingUp} />
      <Metric title="Body Battery" value={number(latest?.body_battery_latest)} unit="/100" detail={change((item) => item.body_battery_latest, "pts")} Icon={Activity} />
      <Metric title="Stress moyen" value={number(latest?.stress_average)} unit="/100" detail={change((item) => item.stress_average, "pts")} Icon={Waves} />
      <Metric title="Pas · dernier jour" value={number(latest?.steps)} detail={change((item) => item.steps, "pas", 0)} Icon={Activity} />
      <Metric title="Séances · période" value={String(periodActivities.length)} detail={periodDelta(periodActivities.length, previousActivities.length, "séance(s)", 0)} Icon={Bike} />
      <Metric title="Charge d’entraînement" value="—" detail="Non fournie par les champs importés" Icon={TrendingUp} />
    </section>
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Activité quotidienne · {distanceUnit(unitSystem)}</h2><p>Distance Garmin enregistrée · {dailyActivity.length} journées affichées (jusqu’aux 90 plus récentes de la période)</p></div></div>{dailyActivity.some((item) => item.distance != null) ? <div className="trend-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={dailyActivity} margin={{ top: 8, right: 12, bottom: 0, left: -18 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="calendar_date" tickFormatter={(value) => value.slice(5)} tick={{ fill: "#aeb8a7", fontSize: 10 }} /><YAxis tick={{ fill: "#aeb8a7", fontSize: 10 }} /><Tooltip formatter={(value) => [`${Number(value).toFixed(2)} ${distanceUnit(unitSystem)}`, "Distance"]} /><Bar dataKey="distance" fill="#c6f15a" maxBarSize={24} /></BarChart></ResponsiveContainer></div> : <div className="empty-inline">La distance quotidienne n’est pas disponible pour les journées enregistrées.</div>}</section>
    <section className="surface activity-panel mt-3"><div className="panel-heading"><div><h2>Activités récentes</h2><p>{periodActivities.length} séances sur la période · {formatDistance(periodActivities.reduce((sum, item) => sum + (item.distance_m ?? 0), 0), unitSystem)} {distanceUnit(unitSystem)} toutes activités mesurées</p></div></div><ActivityTable activities={recentActivities} compact unitSystem={unitSystem} /><GarminNote>Les données affichées sont lues dans la base SQLite locale; une valeur absente reste indisponible.</GarminNote></section>
    {validRange && !periodMetrics.length && !periodActivities.length && <Empty>Aucune donnée Garmin n’est enregistrée sur cette période. Modifiez la plage ou synchronisez les données.</Empty>}
  </div>;
}

function SleepPage({ days, analysis, analysisError, onRetry }: { days: GarminDay[]; analysis: SleepAnalysis | undefined; analysisError: boolean; onRetry: () => void }) {
  const day = days.find((item) => item.sleep_duration_s != null);
  const trend = days.filter((item) => item.sleep_duration_s != null).slice(0, 30).reverse();
  const weekly = trend.slice(-7);
  const average = (items: GarminDay[]) => items.length ? items.reduce((sum, item) => sum + (item.sleep_duration_s ?? 0), 0) / items.length / 3600 : null;
  const monthAverage = average(trend);
  const weekAverage = average(weekly);
  const stages = [
    ["Profond", day?.sleep_deep_s, "deep"], ["Léger", day?.sleep_light_s, "light"],
    ["REM", day?.sleep_rem_s, "rem"], ["Éveillé", day?.sleep_awake_s, "awake"],
  ] as const;
  return <div className="enter"><PageTitle title="Sommeil" description="Durée et phases telles que rapportées par Garmin. Les nuits manquantes ne sont pas interpolées." />
    {!day && <Empty>Aucune durée de sommeil synchronisée n’est disponible.</Empty>}
    {analysisError && <div className="advice mt-3" role="alert"><Activity size={16} /><p>Analyse détaillée du sommeil indisponible.</p><Button size="sm" variant="outline" onClick={onRetry}>Réessayer</Button></div>}
    {day?.sleep_duration_s != null && <section className="surface sleep-summary mt-4"><div><span className="eyebrow">DERNIÈRE NUIT · {dateLabel(day.calendar_date)}</span><b className="sleep-total numeric">{number(day.sleep_duration_s / 3600, 1)} <small>h</small></b><span className="sleep-score"><Moon size={14} /> Indice de sommeil Garmin <b className="numeric">{number(day.sleep_score)}/100</b></span></div><div className="sleep-stages">{stages.map(([label, amount, css]) => <div key={label}><i className={css} /><b className="numeric">{amount == null ? "—" : `${number(amount / 3600, 1)} h`}</b><span>{label}{amount == null ? " · indisponible" : ""}</span></div>)}</div></section>}
    <section className="surface metric-strip mt-3"><Metric title="Moyenne · 7 nuits enregistrées" value={number(weekAverage, 1)} unit=" h" detail={`${weekly.length} mesures disponibles`} Icon={Moon} /><Metric title="Moyenne · historique 30 nuits" value={number(monthAverage, 1)} unit=" h" detail={`${trend.length} mesures disponibles`} Icon={Moon} /><Metric title="Nuits inhabituelles" value={analysis?.reference_available ? String(analysis.unusual_nights.length) : "—"} detail={analysis?.reference_available ? "Écarts à votre référence" : "Référence insuffisante"} Icon={Activity} /><Metric title="Mesures disponibles" value={String(analysis?.indicators.length ?? 0)} detail="Indicateurs de sommeil" Icon={Waves} /></section>
    {analysis?.indicators.length ? <section className="surface indicator-list mt-3">{analysis.indicators.map((item) => <div key={item.key}><span><b>{item.label}</b><small>{item.recent_observations} mesure(s) récente(s) · {item.reference_observations} pour le repère personnel</small></span><strong className="numeric">{number(item.recent_mean, 1)} {item.unit}<small> · réf. {number(item.reference_mean, 1)} {item.unit}</small></strong><i>moyenne</i></div>)}</section> : null}
    {analysis?.unusual_nights.length ? <section className="surface indicator-list mt-3"><div className="panel-heading"><div><h2>Nuits à observer</h2><p>Écarts statistiques par rapport aux mesures personnelles disponibles</p></div></div>{analysis.unusual_nights.map((night) => <div key={night}><span><b>{dateLabel(night)}</b><small>Nuit inhabituelle selon au moins un indicateur disponible</small></span><i>À observer</i></div>)}</section> : null}
    {analysis?.recommendations.map((recommendation) => <div className="advice mt-3" key={recommendation}><Activity size={16} /><p>{recommendation}</p></div>)}
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Historique du sommeil</h2><p>{trend.length} nuits avec durée mesurée · moyenne {monthAverage == null ? "—" : `${monthAverage.toFixed(1)} h`}</p></div></div><div className="trend-chart" role="img" aria-label="Durée du sommeil quotidienne"><ResponsiveContainer width="100%" height="100%"><BarChart data={trend} margin={{ top: 8, right: 12, bottom: 0, left: -18 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="calendar_date" tickFormatter={(value) => value.slice(5)} tick={{ fill: "#aeb8a7", fontSize: 10 }} /><YAxis tick={{ fill: "#aeb8a7", fontSize: 10 }} /><Tooltip formatter={(value) => [`${(Number(value) / 3600).toFixed(1)} h`, "Sommeil"]} /><Bar dataKey="sleep_duration_s" name="Sommeil" fill="#c6f15a" maxBarSize={24} /></BarChart></ResponsiveContainer></div><GarminNote>La régularité des horaires n’est pas calculée faute d’heures de coucher et de réveil normalisées dans les données importées.</GarminNote></section>
  </div>;
}

const recoveryLabels: Record<RecoveryAnalysis["state"], string> = {
  good_recovery: "Signaux proches de la référence", moderate_fatigue: "Écart modéré à la référence",
  high_fatigue: "Écart marqué à la référence", insufficient_data: "Données insuffisantes",
};

function RecoveryPage({ recovery, analysisError, onRetry }: { recovery: RecoveryAnalysis | undefined; analysisError: boolean; onRetry: () => void }) {
  return <div className="enter"><PageTitle title="Récupération" description="Évaluation déterministe, comparée à vos propres semaines précédentes." />
    {analysisError && <div className="advice mt-3" role="alert"><Activity size={16} /><p>Analyse de récupération indisponible. Les données Garmin restent sur cet appareil.</p><Button size="sm" variant="outline" onClick={onRetry}>Réessayer</Button></div>}
    <section className="surface recovery-summary mt-4"><div><span className="eyebrow">ÉVALUATION · 7 JOURS VS 28 JOURS PRÉCÉDENTS</span><h2>{recovery ? recoveryLabels[recovery.state] : "Analyse indisponible"}</h2><p>{recovery?.explanation ?? "Le backend local n’a pas encore retourné l’analyse."}</p><p>Confiance : {recovery?.confidence ?? "—"} · score synthétique calculé par l’application.</p>{recovery?.observation_period && <p>Période de référence : {dateLabel(recovery.observation_period.baseline_from)} → {dateLabel(new Date(new Date(`${recovery.observation_period.recent_from}T12:00:00`).getTime() - 86400000).toISOString())} · période récente : {dateLabel(recovery.observation_period.recent_from)} → {dateLabel(recovery.observation_period.through)}</p>}</div><b className="numeric">{recovery?.score ?? "—"}<small>indice<br />application</small></b></section>
    {recovery?.indicators.length ? <section className="surface indicator-list mt-3">{recovery.indicators.map((item) => <div key={item.key}><span><b>{item.label}</b><small>Référence {number(item.baseline_mean, 1)} {item.unit} · {item.baseline_observations} j ; récent {number(item.recent_mean, 1)} {item.unit} · {item.recent_observations} j</small></span><strong className="numeric">{item.change_percent == null ? "—" : `${item.change_percent > 0 ? "+" : ""}${number(item.change_percent, 1)} %`}</strong><i>{item.direction}</i></div>)}</section> : <Empty>Ajoutez assez de nuits et de journées de mesures pour établir vos repères personnels.</Empty>}
    {recovery?.training_context && <section className="surface metric-strip mt-3"><Metric title="Séances · 7 jours" value={String(recovery.training_context.recent_sessions)} detail={`${number(recovery.training_context.baseline_weekly_sessions, 1)} / semaine sur la référence`} Icon={Activity} /><Metric title="Durée · 7 jours" value={number(recovery.training_context.recent_duration_hours, 1)} unit=" h" detail={`${number(recovery.training_context.baseline_weekly_duration_hours, 1)} h / semaine en référence`} Icon={TrendingUp} /><div className="note"><span aria-hidden="true">ⓘ</span><span>{recovery.training_context.note}</span></div></section>}
    <GarminNote>Ce score est un repère descriptif, pas une mesure Garmin, une consigne d’entraînement ou une évaluation médicale. Les indicateurs et leur fenêtre sont détaillés pour rendre le résultat vérifiable.</GarminNote>
  </div>;
}

function ActivitiesPage({ activities, unitSystem }: { activities: GarminActivity[]; unitSystem: UnitSystem }) {
  const [filter, setFilter] = useState("Toutes");
  const [selectedRunId, setSelectedRunId] = useState("");
  const filtered = activities.filter((item) => filter === "Toutes" || (filter === "Course" && isRunning(item)) || (filter === "Vélo" && isCycling(item)) || (filter === "Renforcement" && isStrength(item)));
  const runs = activities.filter((item) => isRunning(item) && item.distance_m != null && item.average_speed_mps != null);
  const selectedRun = runs.find((item) => item.id === selectedRunId) ?? runs[0];
  const similarRuns = selectedRun ? findSimilarActivities(runs, selectedRun) : [];
  return <div className="enter"><PageTitle title="Activités" description="Séances importées depuis Garmin; seuls les champs effectivement renvoyés sont affichés." /><div className="filter-tabs">{["Toutes", "Course", "Renforcement", "Vélo"].map((item) => <button key={item} onClick={() => setFilter(item)} aria-pressed={item === filter}>{item}</button>)}</div><section className="surface activity-panel mt-3">{filtered.length ? <ActivityTable activities={filtered} unitSystem={unitSystem} /> : <div className="empty-inline">{filter === "Toutes" ? "Aucune activité n’est enregistrée localement." : `Aucune activité reconnue comme « ${filter.toLowerCase()} » dans les données importées.`}</div>}</section>{filter !== "Vélo" && filter !== "Renforcement" && selectedRun && <section className="surface activity-panel mt-3"><div className="panel-heading"><div><h2>Comparer des courses proches</h2><p>Distance à ±10 % de la séance choisie · {similarRuns.length} autre(s) course(s) comparable(s)</p></div><label className="compare-select">Séance de référence<select value={selectedRun.id} onChange={(event) => setSelectedRunId(event.target.value)}>{runs.map((item) => <option key={item.id} value={item.id}>{dateLabel(item.started_at_local || item.started_at_utc)} · {formatDistance(item.distance_m, unitSystem)} {distanceUnit(unitSystem)} · {item.name || item.sport_type}</option>)}</select></label></div>{similarRuns.length ? <div className="table-wrap"><table className="activity-table"><thead><tr><th>Séance</th><th>Distance</th><th>Écart de distance</th><th>Allure moyenne</th><th>FC moyenne</th></tr></thead><tbody>{similarRuns.map(({ activity, distanceDifferencePercent }) => <tr key={activity.id}><td>{dateLabel(activity.started_at_local || activity.started_at_utc)}<small>{activity.name || activity.sport_type}</small></td><td>{formatDistance(activity.distance_m, unitSystem)} {distanceUnit(unitSystem)}</td><td>{distanceDifferencePercent.toFixed(1)} %</td><td>{pace(activity, unitSystem)}</td><td>{activity.average_hr_bpm == null ? "—" : `${number(activity.average_hr_bpm)} bpm`}</td></tr>)}</tbody></table></div> : <div className="empty-inline">Aucune autre séance à distance proche avec une allure disponible. Les activités sans distance ou vitesse mesurée ne sont pas comparées.</div>}<GarminNote>Comparaison descriptive des distances et allures moyennes; parcours, dénivelé, météo et intensité peuvent différer.</GarminNote></section>}</div>;
}

function ActivityTable({ activities, compact = false, unitSystem }: { activities: GarminActivity[]; compact?: boolean; unitSystem: UnitSystem }) {
  if (!activities.length) return <div className="empty-inline">Aucune activité enregistrée.</div>;
  return <div className="table-wrap"><table className="activity-table"><thead><tr><th>Activité</th><th>Date</th><th>Distance</th><th>Durée</th><th>Allure / vitesse</th><th>FC moy.</th>{!compact && <><th>Dénivelé</th><th>Cadence</th><th>Puissance</th><th>Effets Garmin · aérobie / anaérobie</th><th>Calories</th><th>VO₂ max</th></>}</tr></thead><tbody>{activities.map((item) => <tr key={item.id}><td><span className="sport-icon">{isCycling(item) ? <Bike size={14} /> : <Activity size={14} />}</span><span>{item.name || item.sport_type || "Activité Garmin"}<small>{item.sport_sub_type || item.sport_type || "Sport non précisé"}</small></span></td><td>{dateLabel(item.started_at_local || item.started_at_utc)}</td><td>{item.distance_m == null ? "—" : `${formatDistance(item.distance_m, unitSystem)} ${distanceUnit(unitSystem)}`}</td><td>{item.duration_s == null ? "—" : `${Math.floor(item.duration_s / 60)} min`}</td><td>{isRunning(item) ? pace(item, unitSystem) : item.average_speed_mps == null ? "—" : `${(item.average_speed_mps * (unitSystem === "metric" ? 3.6 : 2.23694)).toFixed(1)} ${unitSystem === "metric" ? "km/h" : "mi/h"}`}</td><td>{item.average_hr_bpm == null ? "—" : `${number(item.average_hr_bpm)} bpm`}</td>{!compact && <><td>{item.elevation_gain_m == null ? "—" : `${number(unitSystem === "metric" ? item.elevation_gain_m : item.elevation_gain_m * 3.28084)} ${unitSystem === "metric" ? "m" : "ft"}`}</td><td>{item.average_cadence == null ? "—" : number(item.average_cadence)}</td><td>{item.average_power_w == null ? "—" : `${number(item.average_power_w)} W`}</td><td>{item.aerobic_training_effect == null && item.anaerobic_training_effect == null ? "—" : `${number(item.aerobic_training_effect, 1)} / ${number(item.anaerobic_training_effect, 1)}`}</td><td>{item.calories_kcal == null ? "—" : `${number(item.calories_kcal)} kcal`}</td><td>{item.vo2_max == null ? "—" : number(item.vo2_max, 1)}</td></>}</tr>)}</tbody></table></div>;
}

function CoachPage({ csrf, summary, period, setPeriod, unitSystem, error, retry }: { csrf: string | null; summary: CoachSummary | undefined; period: "daily" | "weekly"; setPeriod: (period: "daily" | "weekly") => void; unitSystem: UnitSystem; error: boolean; retry: () => void }) {
  return <div className="enter">
    <PageTitle title="Coach déterministe" description="Conseils reproductibles à partir de vos mesures Garmin locales; aucun fournisseur IA n’est appelé." />
    <div className="range overview-range" aria-label="Période de l’analyse"><button aria-pressed={period === "daily"} onClick={() => setPeriod("daily")}>Jour</button><button aria-pressed={period === "weekly"} onClick={() => setPeriod("weekly")}>7 jours</button></div>
    {error && <div className="advice mt-3" role="alert"><Activity size={16} /><p>L’analyse locale est indisponible.</p><Button size="sm" variant="outline" onClick={retry}>Réessayer</Button></div>}
    <section className="surface metric-strip mt-3"><Metric title="Période" value={summary?.observation_period ? `${dateLabel(summary.observation_period.from)} → ${dateLabel(summary.observation_period.through)}` : "—"} detail={summary?.period === "weekly" ? "7 derniers jours avec données" : "Dernier jour enregistré"} Icon={Moon} /><Metric title="État de récupération" value={summary?.recovery_state === "high_fatigue" ? "Signaux de fatigue" : summary?.recovery_state === "moderate_fatigue" ? "Écarts modérés" : summary?.recovery_state === "good_recovery" ? "Proche des repères" : "Données insuffisantes"} detail="Calcul séparé du score Garmin" Icon={Heart} /><Metric title="Sports actifs" value={String(summary?.activities.length ?? 0)} detail="Catégories avec séance" Icon={Activity} /><Metric title="Détail powerlifting" value={summary?.powerlifting_detail_available ? "Disponible" : "Non importé"} detail="Exercices et charges" Icon={TrendingUp} /></section>
    {summary?.activities.length ? <section className="surface indicator-list mt-3"><div className="panel-heading"><div><h2>Entraînement observé</h2><p>Séances et durées mesurées pendant cette période.</p></div></div>{summary.activities.map((item) => <div key={item.sport}><span><b>{item.sport === "renforcement" ? "Musculation / powerlifting" : item.sport}</b><small>{item.sessions} séance(s) · durée mesurée sur {item.measured_durations}</small></span><strong className="numeric">{number(item.duration_hours, 1)} h</strong><i>{item.distance_m == null ? "Distance —" : `${formatDistance(item.distance_m, unitSystem)} ${distanceUnit(unitSystem)}`}</i></div>)}</section> : <Empty>Aucune séance n’est enregistrée dans cette période.</Empty>}
    {summary?.metrics.length ? <section className="surface indicator-list mt-3"><div className="panel-heading"><div><h2>Mesures personnelles</h2><p>Valeurs de la période comparées à la référence disponible.</p></div></div>{summary.metrics.map((item) => <div key={item.key}><span><b>{item.label}</b><small>{item.observations} mesure(s) récente(s) · {item.baseline_observations} en référence</small></span><strong className="numeric">{number(item.current_mean, 1)} {item.unit}</strong><i>{item.personal_baseline == null ? "Référence insuffisante" : `réf. ${number(item.personal_baseline, 1)} ${item.unit}`}</i></div>)}</section> : <Empty>Les métriques de récupération ne sont pas disponibles sur cette période.</Empty>}
    {summary?.recommendations.map((item) => <section className="surface activity-panel mt-3" key={item.code}><div className="panel-heading"><div><h2>{item.title}</h2><p>{item.explanation}</p></div></div>{item.evidence.length > 0 && <GarminNote>{`Éléments pris en compte : ${item.evidence.join(" · ")}`}</GarminNote>}</section>)}
    {summary?.limitations.map((item) => <GarminNote key={item}>{item}</GarminNote>)}
    <AIAnalysisPanel csrf={csrf} period={period} />
  </div>;
}

function AIAnalysisPanel({ csrf, period }: { csrf: string | null; period: "daily" | "weekly" }) {
  const config = useQuery({ queryKey: ["ai-config"], queryFn: getAIConfiguration, retry: false });
  const [consent, setConsent] = useState(false);
  const [result, setResult] = useState<AISummary | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { setConsent(false); setResult(null); }, [period]);
  const provider = config.data?.provider ?? "none";
  const run = async () => {
    if (!csrf || busy) return;
    setBusy(true); setError(""); setResult(null);
    try { setResult(await generateAISummary({ period, confirm_external: provider !== "openai" || consent }, csrf)); }
    catch (exception) { setError(exception instanceof Error ? exception.message : "L’analyse IA a échoué."); }
    finally { setBusy(false); setConsent(false); }
  };
  return <section className="surface activity-panel mt-4">
    <div className="panel-heading"><div><h2><Sparkles size={15} /> Coach IA</h2><p>Facultatif · la synthèse déterministe reste disponible sans fournisseur génératif.</p></div><span className="eyebrow">{provider === "none" ? "DÉSACTIVÉ" : provider.toUpperCase()}</span></div>
    {provider === "none" || !config.data?.model ? <div className="empty-inline">Choisissez un fournisseur et un modèle dans les <Link to="/reglages">réglages</Link>.</div> : <>
      {provider === "openai" ? <label className="ai-consent"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} /><span><b>Autoriser cet envoi à OpenAI</b><small>La période {period === "daily" ? "du jour" : "de 7 jours"}, les mesures résumées (sommeil, récupération) et les résumés de séances seront transmis pour cette demande. Aucun identifiant d’activité ni historique brut n’est envoyé. Cette confirmation n’est pas mémorisée.</small></span></label> : <p className="ai-local-note"><ShieldCheck size={14} /> Ollama est configuré sur la machine locale. Les données restent sur cet appareil.</p>}
      <Button className="mt-3" onClick={run} disabled={!csrf || busy || (provider === "openai" && !consent)}>{busy ? "Analyse en cours…" : "Générer la synthèse"}</Button>
    </>}
    {error && <div className="advice mt-3" role="alert"><Activity size={15} /><p>{error}</p></div>}
    {result && <div className="ai-result mt-3"><h3>{result.period_summary}</h3>{result.key_observations.length > 0 && <div><b>Observations calculées depuis les mesures</b><ul>{result.key_observations.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}{result.possible_relationships.length > 0 && <div><b>Relations possibles</b><ul>{result.possible_relationships.map((item, index) => <li key={index}>{item}</li>)}</ul></div>}<div><b>Entraînement · règle locale</b><p>{result.training_suggestion}</p></div><div><b>Nutrition et hydratation · conseils généraux</b><p>{result.general_nutrition_hydration}</p></div><GarminNote>Le résumé et les conseils généraux sont générés; les observations et la suggestion d’entraînement sont calculées localement. Vérifiez le résumé avec les indicateurs. Ce contenu n’est pas un avis médical et une corrélation ne prouve pas une cause.</GarminNote></div>}
  </section>;
}

function CorrelationsPage({ analysis, error, retry }: { analysis: CorrelationAnalysis | undefined; error: boolean; retry: () => void }) {
  return <div className="enter">
    <PageTitle title="Corrélations" description="Associations Pearson et Spearman calculées sur les paires de mesures réellement disponibles." />
    {error && <div className="advice mt-3" role="alert"><Activity size={16} /><p>Le calcul des corrélations est indisponible.</p><Button size="sm" variant="outline" onClick={retry}>Réessayer</Button></div>}
    <section className="surface indicator-list mt-4"><div className="panel-heading"><div><h2>Associations exploratoires</h2><p>Minimum {analysis?.minimum_observations ?? 8} paires exactes · aucune valeur manquante interpolée.</p></div></div>{analysis?.results.map((item) => <div key={item.code}><div className="correlation-result"><span><b>{item.label}</b><small>{item.observations} observations · {item.period.from} → {item.period.through}</small></span><div className="correlation-scale"><span>−1</span><i><b style={{ left: `${item.pearson == null ? 50 : ((item.pearson + 1) / 2) * 100}%` }} /></i><span>+1</span></div></div><strong className="numeric">{item.pearson == null ? "—" : item.pearson.toFixed(2)}<small> r</small><br />{item.spearman == null ? "—" : item.spearman.toFixed(2)}<small> ρ</small></strong><i>{item.state === "available" ? item.confidence : "Échantillon insuffisant"}</i></div>)}</section>
    {analysis?.limitations.map((item) => <GarminNote key={item}>{item}</GarminNote>)}
    <GarminNote>Une association statistique ne montre pas de causalité. Le sommeil et les signaux de récupération sont influencés par des facteurs non mesurés; les résultats restent exploratoires.</GarminNote>
  </div>;
}

function PerformancePage({ data, unitSystem, predictions, predictionsLoading, predictionsError }: { data: GarminData; unitSystem: UnitSystem; predictions?: RunningPredictions; predictionsLoading: boolean; predictionsError: boolean }) {
  const running = data.activities.filter(isRunning);
  const cycling = data.activities.filter(isCycling);
  const strength = data.activities.filter(isStrength);
  const strengthWeeks = useMemo(() => weeklyStrength(strength).slice(-12), [strength]);
  const cyclingWeeks = useMemo(() => weeklyCycling(cycling).slice(-12).map((week) => ({
    week: week.week.slice(5), sessions: week.sessions,
    distance: week.distanceM == null ? null : Number((week.distanceM / distanceDivisor(unitSystem)).toFixed(1)),
  })), [cycling, unitSystem]);
  const runWeeks = useMemo(() => {
    const grouped = new Map<string, number>();
    for (const item of running) {
      const date = item.started_at_local || item.started_at_utc;
      if (!date || item.distance_m == null) continue;
      const day = new Date(`${date.slice(0, 10)}T00:00:00Z`);
      day.setUTCDate(day.getUTCDate() - ((day.getUTCDay() + 6) % 7));
      const week = day.toISOString().slice(0, 10);
      grouped.set(week, (grouped.get(week) ?? 0) + item.distance_m / distanceDivisor(unitSystem));
    }
    return [...grouped.entries()].sort(([a], [b]) => a.localeCompare(b)).slice(-12)
      .map(([week, distance]) => ({ week: week.slice(5), distance: Number(distance.toFixed(1)) }));
  }, [running, unitSystem]);
  const average = (items: GarminActivity[], select: (item: GarminActivity) => number | null) => {
    const values = items.flatMap((item) => { const value = select(item); return value != null && Number.isFinite(value) ? [value] : []; });
    return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
  };
  const total = (items: GarminActivity[], select: (item: GarminActivity) => number | null) => {
    const values = items.flatMap((item) => { const value = select(item); return value != null && Number.isFinite(value) ? [value] : []; });
    return values.length ? values.reduce((sum, value) => sum + value, 0) : null;
  };
  const strengthSeconds = total(strength, (item) => item.duration_s);
  const durationCount = strength.filter((item) => item.duration_s != null).length;
  const strengthRecovery = compareRecoveryAfterStrength(strength, data.daily_metrics);
  const rideDistanceM = total(cycling, (item) => item.distance_m);
  const rideDistanceComplete = cycling.length > 0 && cycling.every((item) => item.distance_m != null);
  const speedEligibleRides = cycling.filter((item) => item.distance_m != null && item.duration_s != null && item.duration_s > 0);
  const eligibleDistance = total(speedEligibleRides, (item) => item.distance_m);
  const eligibleDuration = total(speedEligibleRides, (item) => item.duration_s);
  const rideSpeed = eligibleDistance != null && eligibleDuration ? eligibleDistance / eligibleDuration : null;
  const rideElevation = total(cycling, (item) => item.elevation_gain_m);
  const strengthLatest = [...strength].sort((a, b) => (b.started_at_local || b.started_at_utc || "").localeCompare(a.started_at_local || a.started_at_utc || "")).slice(0, 6);
  const cyclingLatest = [...cycling].sort((a, b) => (b.started_at_local || b.started_at_utc || "").localeCompare(a.started_at_local || a.started_at_utc || "")).slice(0, 6);
  const totalRun = (total(running, (item) => item.distance_m) ?? 0) / distanceDivisor(unitSystem);
  const longestRun = running.reduce<number | null>((best, item) => item.distance_m == null ? best : Math.max(best ?? 0, item.distance_m), null);
  const fastestLongRun = running.filter((item) => (item.distance_m ?? 0) >= 5000 && item.average_speed_mps != null).reduce<number | null>((best, item) => Math.max(best ?? 0, item.average_speed_mps ?? 0), null);
  const vo2Max = running.reduce<number | null>((best, item) => item.vo2_max == null ? best : Math.max(best ?? 0, item.vo2_max), null);
  return <div className="enter">
    <PageTitle title="Performance" description="Votre suivi met le renforcement au premier plan, complété par le vélo et la course lorsque des séances sont disponibles." />
    <section className="surface metric-strip mt-4">
      <Metric title="Séances de renforcement" value={String(strength.length)} detail="Historique Garmin local" Icon={Activity} />
      <Metric title="Temps de renforcement" value={number(strengthSeconds == null ? null : strengthSeconds / 3600, 1)} unit=" h" detail="Somme des durées renseignées" Icon={TrendingUp} />
      <Metric title="Durée moyenne" value={number(strengthSeconds == null || !durationCount ? null : strengthSeconds / durationCount / 60)} unit=" min" detail={`${durationCount} séances avec durée`} Icon={Activity} />
      <Metric title="FC moyenne · renforcement" value={number(average(strength, (item) => item.average_hr_bpm))} unit=" bpm" detail="Moyenne des séances renseignées" Icon={Heart} />
      <Metric title="FC max. moy. par séance" value={number(average(strength, (item) => item.max_hr_bpm))} unit=" bpm" detail="Moyenne des maxima mesurés" Icon={Heart} />
      <Metric title="Calories · renforcement" value={number(total(strength, (item) => item.calories_kcal))} unit=" kcal" detail="Somme des valeurs renseignées" Icon={Activity} />
    </section>
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Musculation · séances par semaine</h2><p>{strengthWeeks.reduce((sum, week) => sum + week.sessions, 0)} séances sur les {strengthWeeks.length} dernières semaines avec activité datée · semaines du lundi au dimanche</p></div></div>{strengthWeeks.length ? <div className="distance-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={strengthWeeks.map((week) => ({ ...week, label: week.week.slice(5) }))} margin={{ top: 12, right: 16, left: -12, bottom: 0 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="label" tick={{ fill: "#aeb8a7", fontSize: 10 }} /><YAxis allowDecimals={false} tick={{ fill: "#aeb8a7", fontSize: 10 }} /><Tooltip formatter={(value) => [`${value} séance(s)`, "Renforcement"]} /><Bar dataKey="sessions" fill="#c6f15a" maxBarSize={40} /></BarChart></ResponsiveContainer></div> : <Empty>Aucune séance de renforcement datée n’a été importée.</Empty>}{strengthWeeks.length > 0 && <div className="table-wrap"><table className="activity-table"><thead><tr><th>Semaine</th><th>Séances</th><th>Durée totale mesurée</th></tr></thead><tbody>{strengthWeeks.slice().reverse().map((week) => <tr key={week.week}><td>{dateLabel(week.week)}</td><td>{week.sessions}</td><td>{number(week.durationHours, 1)} h</td></tr>)}</tbody></table></div>}<GarminNote>Cette vue compte les activités reconnues par Garmin comme renforcement. Elle ne déduit pas de séries, répétitions, charges levées ni groupes musculaires quand ces détails ne sont pas fournis.</GarminNote></section>
    <section className="surface activity-panel mt-3"><div className="panel-heading"><div><h2>Dernières séances de renforcement</h2><p>Durée, cardio et calories indiqués uniquement s’ils sont dans les données importées.</p></div></div>{strengthLatest.length ? <div className="table-wrap"><table className="activity-table"><thead><tr><th>Séance</th><th>Date</th><th>Durée</th><th>FC moyenne</th><th>FC maximale</th><th>Calories</th></tr></thead><tbody>{strengthLatest.map((item) => <tr key={item.id}><td>{item.name || item.sport_type}</td><td>{dateLabel(item.started_at_local || item.started_at_utc)}</td><td>{item.duration_s == null ? "—" : `${number(item.duration_s / 60)} min`}</td><td>{item.average_hr_bpm == null ? "—" : `${number(item.average_hr_bpm)} bpm`}</td><td>{item.max_hr_bpm == null ? "—" : `${number(item.max_hr_bpm)} bpm`}</td><td>{item.calories_kcal == null ? "—" : `${number(item.calories_kcal)} kcal`}</td></tr>)}</tbody></table></div> : <div className="empty-inline">Aucune séance de renforcement importée.</div>}</section>
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Récupération après renforcement</h2><p>Comparaison des journées suivant une séance et les autres journées mesurées.</p></div></div>{strengthRecovery.available ? <div className="indicator-list">{strengthRecovery.indicators.map((item) => <div key={item.key}><span><b>{item.label}</b><small>{item.strengthDays} journées après renforcement · {item.otherDays} autres journées</small></span><strong className="numeric">{number(item.afterStrength, 1)} {item.unit}</strong><i>contre {number(item.afterOtherDays, 1)} · écart {item.difference > 0 ? "+" : ""}{number(item.difference, 1)} {item.unit}</i></div>)}</div> : <div className="empty-inline">Comparaison indisponible : il faut au moins 3 journées avec la mesure après renforcement et 3 autres journées comparables.</div>}<GarminNote>{`${strengthRecovery.note} La comparaison est descriptive; elle n’établit pas de causalité ni d’effet médical.`}</GarminNote></section>
    <section className="surface metric-strip mt-3">
      <Metric title="Sorties vélo" value={String(cycling.length)} detail="Historique Garmin local" Icon={Bike} />
      <Metric title="Distance vélo" value={formatDistance(rideDistanceComplete ? rideDistanceM : null, unitSystem)} unit={` ${distanceUnit(unitSystem)}`} detail={`${cycling.filter((item) => item.distance_m != null).length} sorties avec distance`} Icon={Bike} />
      <Metric title="Vitesse moyenne pondérée" value={rideSpeed == null ? "—" : (rideSpeed * (unitSystem === "metric" ? 3.6 : 2.23694)).toFixed(1)} unit={unitSystem === "metric" ? " km/h" : " mi/h"} detail="Distance totale / durée totale mesurées" Icon={TrendingUp} />
      <Metric title="Dénivelé vélo" value={number(rideElevation == null ? null : unitSystem === "metric" ? rideElevation : rideElevation * 3.28084)} unit={unitSystem === "metric" ? " m" : " ft"} detail="Somme des valeurs renseignées" Icon={TrendingUp} />
      <Metric title="FC moyenne · vélo" value={number(average(cycling, (item) => item.average_hr_bpm))} unit=" bpm" detail="Moyenne des sorties renseignées" Icon={Heart} />
      <Metric title="Puissance moyenne" value={number(average(cycling, (item) => item.average_power_w))} unit=" W" detail="Disponible uniquement si mesurée" Icon={Bike} />
      <Metric title="Cadence moyenne" value={number(average(cycling, (item) => item.average_cadence))} detail="Valeur Garmin si renseignée" Icon={Bike} />
    </section>
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Vélo · distance hebdomadaire</h2><p>{cyclingWeeks.length} semaines avec sorties datées · distance cumulée</p></div></div>{cyclingWeeks.some((week) => week.distance != null) ? <div className="distance-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={cyclingWeeks} margin={{ top: 12, right: 16, left: -12, bottom: 0 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="week" tick={{ fill: "#aeb8a7", fontSize: 10 }} /><YAxis tick={{ fill: "#aeb8a7", fontSize: 10 }} /><Tooltip formatter={(value) => [`${value} ${distanceUnit(unitSystem)}`, "Vélo"]} /><Bar dataKey="distance" fill="#8ac8ff" maxBarSize={40} /></BarChart></ResponsiveContainer></div> : <Empty>Aucune distance vélo n’est disponible pour construire la tendance hebdomadaire.</Empty>}<GarminNote>Les semaines sans distance connue restent sans valeur. La puissance et la cadence ne sont pas estimées à partir de la vitesse ou de la fréquence cardiaque.</GarminNote></section>
    <section className="surface activity-panel mt-3"><div className="panel-heading"><div><h2>Dernières sorties vélo</h2><p>Distance, vitesse, dénivelé et cardio selon les champs Garmin disponibles.</p></div></div><ActivityTable activities={cyclingLatest} compact unitSystem={unitSystem} /></section>
    <section className="surface metric-strip mt-3"><Metric title="Course" value={totalRun.toFixed(1)} unit={` ${distanceUnit(unitSystem)}`} detail={`${running.length} séances enregistrées`} Icon={TrendingUp} /><Metric title="Plus longue course" value={number(longestRun == null ? null : longestRun / distanceDivisor(unitSystem), 1)} unit={` ${distanceUnit(unitSystem)}`} detail="Séance enregistrée" Icon={Activity} /><Metric title="Allure la plus rapide ≥ 5 km" value={paceFromSpeed(fastestLongRun, unitSystem)} detail="Course enregistrée" Icon={TrendingUp} /><Metric title="VO₂ max observée" value={number(vo2Max, 1)} unit=" ml/kg/min" detail="Valeur maximale synchronisée" Icon={Heart} /></section>
    <section className="surface chart-panel mt-3"><div className="panel-heading"><div><h2>Course · distance hebdomadaire</h2><p>{runWeeks.length} semaines avec distance connue · somme des activités</p></div></div>{runWeeks.length ? <div className="distance-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={runWeeks} margin={{ top: 12, right: 16, left: -12, bottom: 0 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="week" tick={{ fill: "#aeb8a7", fontSize: 10 }} /><YAxis tick={{ fill: "#aeb8a7", fontSize: 10 }} /><Tooltip formatter={(value) => [`${value} ${distanceUnit(unitSystem)}`, "Course"]} /><Bar dataKey="distance" fill="#c6f15a" maxBarSize={40} /></BarChart></ResponsiveContainer></div> : <div className="empty-inline">Aucune course importée pour le moment. Cette analyse s’activera dès qu’une course sera synchronisée.</div>}<GarminNote>Le découpage utilise la date de départ locale lorsqu’elle existe, sinon UTC; semaines du lundi. Aucune charge d’entraînement normalisée n’est extrapolée.</GarminNote></section>
    <PredictionsPanel predictions={predictions} loading={predictionsLoading} error={predictionsError} />
  </div>;
}
