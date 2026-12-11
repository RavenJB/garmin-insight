import { createContext, useContext, useEffect, useState } from "react";
import { Link, Navigate, Outlet, Route, Routes, useLocation, useNavigate } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowRight, ArrowUpRight, Bike, CalendarDays, Check, Clock3, Dumbbell, Heart, Info, LayoutDashboard, LineChart, Moon, Settings2, ShieldCheck, Sparkles, Target, TrendingUp, Waves, X } from "lucide-react";
import { Area, Bar, BarChart, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Badge } from "./components/ui/badge";
import { Button } from "./components/ui/button";
import { GarminConnectStep } from "./components/GarminConnectStep";
import { GarminSyncControl } from "./components/GarminSyncControl";
import { GarminPage } from "./GarminPages";
import { AISettings } from "./AISettings";
import { CalendarPage, GoalsPage, WeeklyReportsPage } from "./PlanningPages";
import { demoData } from "./data/demo";
import { deleteLocalData, disconnectGarmin, getCoachSummary, getCorrelations, getEnvironment, getGarminData, getGarminStatus, getGarminSync, getLocalDemo, getPreferences, getRecoveryAnalysis, getRunningPredictions, getSession, getSetup, getSleepAnalysis, pairSession, savePreferences, startGarminSync, type Activity as ActivityData, type DemoData, type Preferences } from "./lib/api";
import { cn } from "./lib/utils";
import { pearsonCorrelation } from "./lib/stats";

const Session = createContext<{ csrf: string | null; setCsrf: (value: string | null) => void }>({ csrf: null, setCsrf: () => undefined });
const pagesDemo = !["127.0.0.1", "localhost", "[::1]"].includes(location.hostname);
const sections = [
  { heading: "ESPACE", links: [{ path: "/", name: "Vue d’ensemble", icon: LayoutDashboard }] },
  { heading: "COMPRENDRE", links: [{ path: "/sommeil", name: "Sommeil", icon: Moon }, { path: "/recuperation", name: "Récupération", icon: Heart }, { path: "/activites", name: "Activités", icon: Activity }, { path: "/performance", name: "Performance", icon: TrendingUp }, { path: "/coach", name: "Coach", icon: Sparkles }, { path: "/correlations", name: "Corrélations", icon: LineChart }] },
  { heading: "PLANIFIER", links: [{ path: "/calendrier", name: "Calendrier", icon: CalendarDays }, { path: "/rapports", name: "Rapports hebdo", icon: Waves }, { path: "/objectifs", name: "Objectifs", icon: Target }] },
];
const titles: Record<string, string> = Object.fromEntries(sections.flatMap((group) => group.links.map((item) => [item.path, item.name])).concat([["/reglages", "Réglages"]]));

function frDate(value: string, options: Intl.DateTimeFormatOptions = { day: "numeric", month: "short" }) { return new Intl.DateTimeFormat("fr-FR", options).format(new Date(`${value}T12:00:00`)); }
function useDemo() { const query = useQuery({ queryKey: ["demo"], queryFn: getLocalDemo, enabled: !pagesDemo, staleTime: Infinity }); return { ...query, data: pagesDemo ? demoData : query.data }; }

export default function App() {
  const [csrf, setCsrf] = useState<string | null>(null);
  const { data: setup } = useQuery({ queryKey: ["setup"], queryFn: getSetup, enabled: !pagesDemo, retry: false });
  const page = useLocation(); const navigate = useNavigate();
  useEffect(() => { if (!pagesDemo) getSession().then((s) => setCsrf(s.csrf_token)).catch(() => setCsrf(null)); }, [page.pathname]);
  useEffect(() => { if (!pagesDemo && setup && !setup.complete && page.pathname !== "/wizard" && localStorage.getItem("gi_demo_skipped") !== "true") navigate("/wizard", { replace: true }); }, [setup, page.pathname, navigate]);
  return <Session.Provider value={{ csrf, setCsrf }}><Routes><Route path="/wizard" element={<Wizard />} /><Route element={<Shell />}><Route index element={<DataPage />} /><Route path="sommeil" element={<DataPage />} /><Route path="recuperation" element={<DataPage />} /><Route path="activites" element={<DataPage />} /><Route path="performance" element={<DataPage />} /><Route path="coach" element={<DataPage />} /><Route path="correlations" element={<DataPage />} /><Route path="calendrier" element={<DataPage />} /><Route path="rapports" element={<DataPage />} /><Route path="objectifs" element={<DataPage />} /><Route path="reglages" element={<Settings />} /><Route path="*" element={<Navigate to="/" replace />} /></Route></Routes></Session.Provider>;
}

function Shell() {
  const route = useLocation(); const navigate = useNavigate(); const name = titles[route.pathname] ?? "Vue d’ensemble";
  const today = new Date();
  const todayIso = new Date(Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())).toISOString().slice(0, 10);
  const todayLabel = new Intl.DateTimeFormat("fr-FR", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(today);
  const { csrf } = useContext(Session);
  const { data: setup } = useQuery({ queryKey: ["setup"], queryFn: getSetup, enabled: !pagesDemo, retry: false });
  const garmin = useQuery({ queryKey: ["garmin-status"], queryFn: getGarminStatus, enabled: !pagesDemo, retry: false });
  return <div className="app-shell"><aside className="sidebar">
    <Link to="/" className="brand"><i className="brand-mark"><b /><b /><b /></i><span><b>garmin insight</b><small>VOTRE LABORATOIRE</small></span></Link>
    <nav>{sections.map((group) => <div key={group.heading}><label>{group.heading}</label>{group.links.map(({ path, name, icon: Icon }) => <Link className={route.pathname === path ? "selected" : ""} key={path} to={path} aria-current={route.pathname === path ? "page" : undefined}><Icon size={16} /><span>{name}</span>{route.pathname === path && <i className="nav-tick" />}</Link>)}</div>)}</nav>
    <div className="sidebar-bottom"><span><ShieldCheck size={15} /> Traitement local</span><button onClick={() => navigate("/reglages")}><Settings2 size={16} /> Réglages</button><small>GARMIN INSIGHT <b className="numeric">v0.9 · développement</b></small></div>
  </aside>
  <div className="main-column"><header className="topbar"><div className="topbar-title"><i className="brand-mark mobile-mark"><b /><b /><b /></i><span>{name}</span><i /><time className="topbar-date" dateTime={todayIso}>{todayLabel}</time></div><div className="topbar-actions">{!pagesDemo && <GarminSyncControl csrf={csrf} />}<Badge className="demo-chip"><b />{!pagesDemo && garmin.data?.connected && ["/", "/sommeil", "/recuperation", "/activites", "/performance", "/coach", "/correlations"].includes(route.pathname) ? "Données Garmin · locales" : "Mode démo"}</Badge>{!pagesDemo && !setup?.complete && <Button size="sm" variant="outline" onClick={() => navigate("/wizard")}>Configurer</Button>}<button aria-label="Réglages" className="settings-icon" onClick={() => navigate("/reglages")}><Settings2 size={17} /></button></div></header>
    <main className="page"><Outlet /></main>
  </div>
  <nav className="mobile-nav">{[...sections.flatMap((group) => group.links), { path: "/reglages", name: "Réglages", icon: Settings2 }].map(({ path, name, icon: Icon }) => <Link key={path} to={path} className={route.pathname === path ? "on" : ""} aria-label={name}><Icon size={18} /><span>{name}</span></Link>)}</nav></div>;
}

function DemoBanner() { return <div className="demo-banner"><span><Sparkles size={14} /></span><div><b>Exemple synthétique</b><small>Créé pour explorer l’interface. Aucun compte Garmin n’est connecté.</small></div><i>DÉMO</i></div>; }
function Heading({ title, description, right }: { title: string; description: string; right?: React.ReactNode }) { return <div className="page-heading"><div><h1>{title}</h1><p>{description}</p></div>{right}</div>; }
function Note({ children = "Valeurs illustratives, sans lien avec un compte Garmin." }: { children?: React.ReactNode }) { return <div className="note"><Info size={13} /><span>{children}</span></div>; }
function Surface({ children, className = "" }: { children: React.ReactNode; className?: string }) { return <section className={`surface ${className}`}>{children}</section>; }
function PanelHeading({ title, detail, right }: { title: string; detail: string; right?: React.ReactNode }) { return <div className="panel-heading"><div><h2>{title}</h2><p>{detail}</p></div>{right}</div>; }
function Loading() { return <div className="loading" role="status"><i /> Chargement de l’exemple synthétique…</div>; }

function DataPage() {
  const { csrf } = useContext(Session);
  const outlet = useDemo(); const { data, isLoading, error } = outlet; const route = useLocation(); const [range, setRange] = useState(30);
  const isPlanning = ["/calendrier", "/rapports", "/objectifs"].includes(route.pathname);
  const [coachPeriod, setCoachPeriod] = useState<"daily" | "weekly">("daily");
  const garmin = useQuery({ queryKey: ["garmin-status"], queryFn: getGarminStatus, enabled: !pagesDemo, retry: false });
  const usesGarmin = !pagesDemo && garmin.data?.connected === true && ["/", "/sommeil", "/recuperation", "/activites", "/performance", "/coach", "/correlations"].includes(route.pathname);
  const garminData = useQuery({ queryKey: ["garmin-data"], queryFn: getGarminData, enabled: usesGarmin, retry: false });
  const recovery = useQuery({ queryKey: ["recovery-analysis"], queryFn: getRecoveryAnalysis, enabled: usesGarmin, retry: false });
  const sleepAnalysis = useQuery({ queryKey: ["sleep-analysis"], queryFn: getSleepAnalysis, enabled: usesGarmin && route.pathname === "/sommeil", retry: false });
  const coach = useQuery({ queryKey: ["coach", coachPeriod], queryFn: () => getCoachSummary(coachPeriod), enabled: usesGarmin && route.pathname === "/coach", retry: false });
  const correlations = useQuery({ queryKey: ["correlations"], queryFn: getCorrelations, enabled: usesGarmin && route.pathname === "/correlations", retry: false });
  const predictions = useQuery({ queryKey: ["running-predictions"], queryFn: getRunningPredictions, enabled: usesGarmin && route.pathname === "/performance", retry: false });
  const preferences = useQuery({ queryKey: ["preferences"], queryFn: getPreferences, enabled: usesGarmin, retry: false });
  if (isPlanning && !pagesDemo && csrf) {
    if (route.pathname === "/rapports") return <WeeklyReportsPage />;
    if (route.pathname === "/objectifs") return <GoalsPage csrf={csrf} />;
    return <CalendarPage csrf={csrf} />;
  }
  if (!pagesDemo && garmin.isLoading) return <Loading />;
  if (usesGarmin) {
    if (garminData.isLoading) return <Loading />;
    if (garminData.error || !garminData.data) return <Surface className="error-state"><Activity size={20} /><h1>Les données Garmin ne sont pas accessibles</h1><p>Vérifiez le jumelage et le backend local. Les données de démonstration restent séparées de votre compte.</p><Button onClick={() => garminData.refetch()}>Réessayer <ArrowRight size={15} /></Button></Surface>;
    if ((route.pathname === "/coach" && coach.isLoading) || (route.pathname === "/correlations" && correlations.isLoading)) return <Loading />;
    return <GarminPage path={route.pathname} data={garminData.data} recovery={recovery.data} sleepAnalysis={sleepAnalysis.data} unitSystem={preferences.data?.unit_system ?? "metric"} csrf={csrf} recoveryError={recovery.isError} sleepError={sleepAnalysis.isError} retryRecovery={() => recovery.refetch()} retrySleep={() => sleepAnalysis.refetch()} coach={coach.data} coachPeriod={coachPeriod} setCoachPeriod={setCoachPeriod} coachError={coach.isError} retryCoach={() => coach.refetch()} correlations={correlations.data} correlationsError={correlations.isError} retryCorrelations={() => correlations.refetch()} predictions={predictions.data} predictionsLoading={predictions.isLoading} predictionsError={predictions.isError} />;
  }
  if (isLoading) return <Loading />;
  if (error || !data) return <Surface className="error-state"><Activity size={20} /><h1>La vue ne peut pas se charger</h1><p>Vérifiez que le backend local est lancé, ou ouvrez le site de démonstration.</p><Button onClick={() => { localStorage.setItem("gi_demo_skipped", "true"); location.reload(); }}>Réessayer la démo autonome <ArrowRight size={15} /></Button></Surface>;
  switch (route.pathname) {
    case "/sommeil": return <Sleep data={data} />;
    case "/recuperation": return <Recovery data={data} />;
    case "/activites": return <Activities data={data} />;
    case "/performance": return <Performance data={data} />;
    case "/coach": return <CoachDemo data={data} />;
    case "/correlations": return <Correlations data={data} />;
    case "/calendrier": return <Calendar data={data} />;
    case "/rapports": return <Report data={data} />;
    case "/objectifs": return <Goals data={data} />;
    default: return <Overview data={data} range={range} setRange={setRange} />;
  }
}

function CoachDemo({ data }: { data: DemoData }) {
  const strength = data.activities.filter((item) => item.sport === "renforcement");
  const cycling = data.activities.filter((item) => item.sport === "vélo");
  const duration = (items: ActivityData[]) => items.reduce((sum, item) => sum + item.duration_min, 0);
  return <div className="enter">
    <Heading title="Coach d’entraînement" description="Une lecture rapide de la semaine, avec la musculation au premier plan." />
    <DemoBanner />
    <Surface className="metric-strip mt-4">
      <div className="metric"><span><Dumbbell size={14} /> Musculation</span><b className="numeric">{strength.length}<small> séances</small></b><i>{(duration(strength) / 60).toFixed(1)} h dans cet exemple</i></div>
      <div className="metric"><span><Bike size={14} /> Vélo</span><b className="numeric">{cycling.length}<small> séances</small></b><i>discipline complémentaire</i></div>
      <div className="metric"><span><Heart size={14} /> Récupération</span><b>Illustrative</b><i>aucun conseil basé sur un compte</i></div>
      <div className="metric"><span><TrendingUp size={14} /> Powerlifting</span><b className="not-ready">Détail indisponible</b><i>charges et mouvements absents</i></div>
    </Surface>
    <Surface className="activity-panel mt-3"><PanelHeading title="Séances à observer" detail="Les conseils seront calculés depuis vos données locales dans l’instance installée." />{strength.length ? <ActivityTable activities={strength.slice(0, 4)} compact /> : <div className="empty-inline">Aucune séance de musculation dans le scénario.</div>}</Surface>
    <Advice>La démo utilise des séances synthétiques. Le coach réel compare les signaux disponibles à vos références personnelles et ne déduit pas de séries, répétitions ou charges que Garmin n’a pas fournies.</Advice>
  </div>;
}

function Overview({ data, range, setRange }: { data: DemoData; range: number; setRange: (n: number) => void }) {
  const days = data.days.slice(-range); const last = days.at(-1)!;
  const metrics = [{ title: "Sommeil", value: last.sleep_score, unit: "/100", detail: `${last.sleep_hours.toFixed(1)} h`, icon: Moon }, { title: "VFC nocturne", value: last.hrv_ms, unit: "ms", detail: "moyenne de nuit", icon: Waves }, { title: "FC au repos", value: last.resting_hr_bpm, unit: "bpm", detail: "donnée synthétique", icon: Heart }, { title: "Body Battery", value: last.body_battery, unit: "/100", detail: "niveau matinal", icon: Sparkles }];
  return <div className="enter"><Heading title="Votre semaine, en un regard" description={`${frDate(data.as_of, { weekday: "long", day: "numeric", month: "long" })} · tendances d’entraînement et de récupération.`} right={<div className="range">{[7, 30].map((n) => <button key={n} aria-pressed={range === n} onClick={() => setRange(n)}>{n} j</button>)}<button disabled title="Disponible quand l’historique contiendra ces mesures">90 j</button></div>} /><DemoBanner />
    <Surface className="condition mt-4"><div><div className="condition-status"><i /> Bonne disponibilité <b className="numeric">82</b></div><p>Un signal favorable dans cet exemple. Le sommeil et la fréquence cardiaque se rapprochent de leur tendance récente.</p><Link to="/recuperation" className="text-link">Voir les indicateurs <ArrowRight size={14} /></Link></div><div className="ruler"><div><span>INDICE DÉMO</span><b className="numeric">82 / 100</b></div><i><b style={{ width: "82%" }} /></i><div className="ruler-labels"><span>FAIBLE</span><span>MODÉRÉ</span><span>FAVORABLE</span></div><div className="ruler-foot"><span>Sommeil régulier</span><span>VFC en hausse</span><span>Charge modérée</span></div></div></Surface>
    <Surface className="metric-strip mt-3">{metrics.map(({ title, value, unit, detail, icon: Icon }) => <div className="metric" key={title}><span><Icon size={14} />{title}</span><b className="numeric">{value}<small>{unit}</small></b><i>{detail}</i></div>)}</Surface>
    <div className="overview-grid mt-3"><Surface className="chart-panel"><PanelHeading title="Récupération et sommeil" detail={`${range} derniers jours`} right={<div className="legend"><span><i /> VFC · ms</span><span><i /> Sommeil · h</span></div>} /><Trend data={days} /><Note>Mesures présentées dans le scénario de démonstration; les séries sont synthétiques.</Note></Surface><Surface className="chart-panel weekly"><PanelHeading title="Charge sur 7 jours" detail="Volume relatif · exemple synthétique" right={<span className="ua">UA</span>} /><Exposure data={data.days.slice(-7)} /><div className="load-foot"><span><i className="hatch" /> Charge du jour</span><b className="numeric">{last.training_load} UA</b></div></Surface></div>
    <Surface className="activity-panel mt-3"><PanelHeading title="Activités récentes" detail="Dernières séances de cet exemple" right={<Link to="/activites" className="text-link">Toutes les séances <ArrowRight size={14} /></Link>} /><ActivityTable activities={data.activities.slice(0, 4)} compact /></Surface>
    <div className="insight"><Sparkles size={15} /><p>{data.insight}</p><Link to="/correlations" className="text-link">Explorer <ArrowRight size={14} /></Link></div>
  </div>;
}

function ChartTip({ active, payload, label }: { active?: boolean; payload?: Array<{ name: string; value: number; color: string }>; label?: string }) { if (!active || !payload?.length) return null; return <div className="tooltip"><span>{label}</span>{payload.map((point) => <div key={point.name} style={{ color: point.color }}>{point.name} <b className="numeric">{point.value}</b></div>)}</div>; }
function Trend({ data }: { data: DemoData["days"] }) { const rows = data.map((day) => ({ ...day, label: frDate(day.date) })); return <div className="trend-chart" role="img" aria-label="Tendances du sommeil et de la VFC"><ResponsiveContainer width="100%" height="100%"><ComposedChart data={rows} margin={{ top: 8, right: 12, bottom: 0, left: -18 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="label" axisLine={false} tickLine={false} tick={{ fill: "#879084", fontSize: 10 }} interval="preserveStartEnd" /><YAxis yAxisId="hrv" axisLine={false} tickLine={false} tick={{ fill: "#879084", fontSize: 10 }} domain={[35, 75]} /><YAxis yAxisId="sleep" orientation="right" axisLine={false} tickLine={false} tick={{ fill: "#879084", fontSize: 10 }} domain={[4, 10]} /><Tooltip content={<ChartTip />} /><Area yAxisId="sleep" type="monotone" dataKey="sleep_hours" name="Sommeil · h" stroke="#b6c4a0" fill="#839077" fillOpacity={0.12} strokeWidth={1.5} dot={false} /><Line yAxisId="hrv" type="monotone" dataKey="hrv_ms" name="VFC · ms" stroke="#c6f15a" strokeWidth={2.2} dot={false} activeDot={{ r: 4, fill: "#c6f15a", stroke: "#101310", strokeWidth: 2 }} /></ComposedChart></ResponsiveContainer></div>; }
function Exposure({ data }: { data: DemoData["days"] }) { const max = Math.max(...data.map((d) => d.training_load)); return <div className="exposure">{data.map((day) => <div key={day.date} title={`${frDate(day.date, { weekday: "long", day: "numeric", month: "short" })} · ${day.training_load} unités`}><b className="numeric">{day.training_load}</b><i className={cn("exposure-bar", [0, 2, 4].includes(new Date(`${day.date}T12:00:00`).getDay()) ? "hatch-muted" : "hatch")} style={{ height: `${Math.round((day.training_load / max) * 64)}px` }} /><span>{new Intl.DateTimeFormat("fr-FR", { weekday: "narrow" }).format(new Date(`${day.date}T12:00:00`))}</span></div>)}</div>; }

function Sleep({ data }: { data: DemoData }) { const d = data.days.at(-1)!; return <div className="enter"><Heading title="Sommeil" description="Durée, structure et évolution au fil des nuits." /><DemoBanner /><Surface className="sleep-summary mt-4"><div><span className="eyebrow">DERNIÈRE NUIT · DÉMO</span><b className="sleep-total numeric">{d.sleep_hours.toFixed(1)} <small>h</small></b><span className="sleep-score"><Moon size={14} /> Indice de sommeil <b className="numeric">{d.sleep_score}/100</b></span></div><div className="sleep-stages">{[["Profond", d.sleep_deep_hours, "deep"], ["Léger", d.sleep_light_hours, "light"], ["REM", d.sleep_rem_hours, "rem"], ["Éveillé", d.sleep_awake_hours, "awake"]].map(([label, amount, css]) => <div key={String(label)}><i className={String(css)} /><b className="numeric">{Number(amount).toFixed(1)} h</b><span>{String(label)}</span></div>)}</div></Surface><Surface className="chart-panel mt-3"><PanelHeading title="Durée et VFC" detail="30 dernières nuits · mesures de démo" right={<div className="legend"><span><i /> Sommeil</span><span><i /> VFC</span></div>} /><Trend data={data.days} /><Note>Les phases sont synthétiques. Une métrique peut manquer selon l’appareil.</Note></Surface><Advice>Une nuit isolée décrit peu la récupération. Comparez surtout les horaires et les durées sur plusieurs semaines, en tenant compte des nuits manquantes.</Advice></div>; }

function Advice({ children }: { children: React.ReactNode }) { return <div className="advice mt-3"><Info size={16} /><p>{children}</p></div>; }
function Recovery({ data }: { data: DemoData }) { const d = data.days.at(-1)!; const rows = [["VFC", `${d.hrv_ms} ms`, "tendance en hausse", "+6 %"], ["FC au repos", `${d.resting_hr_bpm} bpm`, "proche du repère", "−2 bpm"], ["Sommeil", `${d.sleep_hours.toFixed(1)} h`, `${d.sleep_score}/100 · indice démo`, "+0,4 h"], ["Body Battery", `${d.body_battery}/100`, "niveau au réveil", "+8 pts"]]; return <div className="enter"><Heading title="Récupération" description="Les indices du scénario de démo, mis en perspective sur 30 jours." /><DemoBanner /><Surface className="recovery-summary mt-4"><div><Badge><i className="status-dot" />Lecture de démonstration</Badge><h2>Disponibilité favorable</h2><p>Les indicateurs d’exemple se sont améliorés par rapport aux 30 jours précédents. Une tendance n’est ni une mesure médicale ni une consigne d’entraînement.</p></div><b className="numeric">82<small>indice<br />synthétique</small></b></Surface><Surface className="indicator-list mt-3">{rows.map(([name, value, detail, delta]) => <div key={name}><span><b>{name}</b><small>{detail}</small></span><strong className="numeric">{value}</strong><i><ArrowUpRight size={14} />{delta}</i></div>)}</Surface><Surface className="chart-panel mt-3"><PanelHeading title="VFC et fréquence cardiaque" detail="Repères personnels simulés pour le scénario" /><Trend data={data.days} /><Note>Le moteur réel et les références personnelles s’affichent dans l’application locale; cette démo reste synthétique.</Note></Surface></div>; }

function Activities({ data }: { data: DemoData }) { const [filter, setFilter] = useState("Toutes"); const opts = ["Toutes", "Course", "Renforcement", "Vélo"]; const selected = data.activities.filter((a) => filter === "Toutes" || (filter === "Course" ? a.sport === "course" : filter === "Vélo" ? a.sport === "vélo" : a.sport === "renforcement")); return <div className="enter"><Heading title="Activités" description="Séances récentes, classées par type et par date." /><DemoBanner /><div className="filter-tabs">{opts.map((f) => <button key={f} onClick={() => setFilter(f)} aria-pressed={f === filter}>{f}</button>)}</div><Surface className="activity-panel mt-3"><ActivityTable activities={selected} /><Note>Le détail dépend des champs que Garmin renvoie pour chaque activité.</Note></Surface></div>; }
function ActivityTable({ activities, compact = false }: { activities: ActivityData[]; compact?: boolean }) { if (!activities.length) return <div className="empty-inline">Aucune séance dans cette sélection.</div>; return <div className="table-wrap"><table className={cn("activity-table", compact && "compact")}><thead><tr><th>Activité</th><th>Date</th><th>Distance</th><th>Durée</th><th>Allure</th><th>FC moy.</th><th>Charge démo</th></tr></thead><tbody>{activities.map((a) => {const Icon = a.sport === "vélo" ? Bike : a.sport === "renforcement" ? Dumbbell : Activity; return <tr key={`${a.date}-${a.name}`}><td><span className="sport-icon"><Icon size={16} /></span><span>{a.name}<small>{a.sport}</small></span></td><td>{frDate(a.date)}</td><td className="numeric">{a.distance_km === null ? "—" : `${a.distance_km.toFixed(1)} km`}</td><td className="numeric">{a.duration_min} min</td><td className="numeric">{a.pace_min_km === null ? "—" : `${Math.floor(a.pace_min_km)}:${Math.round((a.pace_min_km % 1) * 60).toString().padStart(2, "0")}/km`}</td><td className="numeric">{a.hr_bpm === null ? "—" : `${a.hr_bpm} bpm`}</td><td><span className="load-chip numeric">{a.load} UA</span></td></tr>;})}</tbody></table></div>; }

function Performance({ data }: { data: DemoData }) {
  const end = new Date(`${data.as_of}T12:00:00`);
  const start = new Date(end);
  start.setDate(start.getDate() - 6);
  const activities = data.activities.filter((item) => {
    const day = new Date(`${item.date}T12:00:00`);
    return day >= start && day <= end;
  });
  const strength = activities.filter((item) => item.sport === "renforcement");
  const strengthMinutes = strength.reduce((sum, item) => sum + item.duration_min, 0);
  const cyclingKm = activities.reduce((sum, item) => sum + (item.sport === "vélo" ? item.distance_km ?? 0 : 0), 0);
  const runningKm = activities.reduce((sum, item) => sum + (item.sport === "course" ? item.distance_km ?? 0 : 0), 0);
  const durationBySport = ["renforcement", "vélo", "course"].map((sport) => ({
    sport: sport === "renforcement" ? "Force" : sport === "vélo" ? "Vélo" : "Course",
    duration: activities.filter((item) => item.sport === sport).reduce((sum, item) => sum + item.duration_min, 0),
  }));
  return <div className="enter"><Heading title="Performance" description="La force et la régularité des séances en premier, le vélo et la course en complément." /><DemoBanner /><Surface className="performance-summary mt-4"><div><span className="eyebrow">RENFORCEMENT · 7 JOURS · DÉMO</span><strong className="numeric">{strength.length} <small>séances</small></strong><i><Dumbbell size={14} /> {Math.floor(strengthMinutes / 60)} h {strengthMinutes % 60} min enregistrées</i></div><div><ShieldCheck size={18} /><span><b>Powerlifting mis en avant</b><small>Les séries, répétitions et charges ne sont pas inventées.</small></span></div></Surface><Surface className="chart-panel mt-3"><PanelHeading title="Durée observée par discipline" detail="Sept derniers jours · données synthétiques" /><div className="distance-chart"><ResponsiveContainer width="100%" height="100%"><BarChart data={durationBySport} margin={{ top: 12, right: 16, left: -12, bottom: 0 }}><CartesianGrid stroke="#2a3029" vertical={false} /><XAxis dataKey="sport" axisLine={false} tickLine={false} tick={{ fill: "#879084", fontSize: 11 }} /><YAxis axisLine={false} tickLine={false} tick={{ fill: "#879084", fontSize: 11 }} /><Tooltip content={<ChartTip />} /><Bar dataKey="duration" name="Durée · min" fill="#c6f15a" maxBarSize={40} radius={[2, 2, 0, 0]} /></BarChart></ResponsiveContainer></div><Note>Les estimations de course sont indicatives et apparaissent seulement si les activités récentes fournissent assez de données.</Note></Surface><Surface className="metric-strip mt-3"><div className="metric"><span><Dumbbell size={14} /> Renforcement</span><b className="numeric">{strength.length}</b><i>séances · démo</i></div><div className="metric"><span><Bike size={14} /> Vélo</span><b className="numeric">{cyclingKm.toFixed(1)}<small> km</small></b><i>complément</i></div><div className="metric"><span><Activity size={14} /> Course</span><b className="numeric">{runningKm.toFixed(1)}<small> km</small></b><i>discipline secondaire</i></div></Surface></div>;
}

function Correlations({ data }: { data: DemoData }) { const vals = [{ title: "Sommeil et VFC", a: data.days.map((d) => d.sleep_hours), b: data.days.map((d) => d.hrv_ms), left: "Sommeil · h", right: "VFC · ms" }, { title: "Charge quotidienne et VFC", a: data.days.map((d) => d.training_load), b: data.days.map((d) => d.hrv_ms), left: "Charge · UA", right: "VFC · ms" }]; return <div className="enter"><Heading title="Corrélations" description="Associations calculées sur les mesures de ce scénario, sans inférence causale." /><DemoBanner /><div className="correlation-grid">{vals.map((v) => {const r = pearsonCorrelation(v.a, v.b); return <Surface className="correlation-card" key={v.title}><PanelHeading title={v.title} detail="Pearson · 30 jours · démo" right={<Info size={15} />} /><div className="correlation-value numeric">{r === null ? "—" : `${r >= 0 ? "+" : ""}${r.toFixed(2)}`}<small> r</small></div><div className="correlation-scale"><span>−1</span><i><b style={{ left: r === null ? "50%" : `${((r + 1) / 2) * 100}%` }} /></i><span>+1</span></div><div className="correlation-labels">{v.left}<ArrowRight size={13} />{v.right}</div><Note>n = {v.a.length} observations illustratives. Corrélation ≠ causalité.</Note></Surface>;})}</div><Advice>Ces coefficients illustrent Pearson sur un jeu synthétique. En mode réel, les petits échantillons peu fiables seront masqués.</Advice></div>; }

function Calendar({ data }: { data: DemoData }) { const start = new Date(`${data.as_of.slice(0, 7)}-01T12:00:00`); const offset = (start.getDay() + 6) % 7; const cells = Array.from({ length: 42 }, (_, i) => {const d = new Date(start); d.setDate(d.getDate() - offset + i); return d;}); const events = new Map(data.activities.map((a) => [a.date, a])); return <div className="enter"><Heading title="Calendrier" description="Séances terminées dans le scénario de démonstration." /><DemoBanner /><Surface className="calendar-panel mt-4"><PanelHeading title={new Intl.DateTimeFormat("fr-FR", { month: "long", year: "numeric" }).format(start)} detail="Historique synthétique · aucune séance planifiée" right={<Badge><i className="demo-dot" />Terminé</Badge>} /><div className="calendar-grid">{["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"].map((d) => <span className="weekday" key={d}>{d}</span>)}{cells.map((d) => {const iso = d.toISOString().slice(0, 10), event = events.get(iso); return <div key={iso} className={cn("calendar-day", d.getMonth() !== start.getMonth() && "outside", event && "has-activity")}><span className="numeric">{d.getDate()}</span>{event && <small><i className="demo-dot" />{event.name}</small>}</div>;})}</div><Note>La planification interactive est disponible dans l’application locale jumelée; cette démonstration reste synthétique.</Note></Surface></div>; }

function Report({ data }: { data: DemoData }) {
  const end = new Date(`${data.as_of}T12:00:00`);
  const start = new Date(end);
  start.setDate(start.getDate() - 6);
  const currentWeek = data.activities.filter((item) => {
    const day = new Date(`${item.date}T12:00:00`);
    return day >= start && day <= end;
  });
  const strength = currentWeek.filter((item) => item.sport === "renforcement");
  const strengthHours = strength.reduce((sum, item) => sum + item.duration_min, 0) / 60;
  return <div className="enter"><Heading title="Rapport de la semaine" description="Bilan illustratif des sept derniers jours, centré sur le renforcement." /><DemoBanner /><Surface className="report-sheet mt-4"><div className="report-head"><div><span className="eyebrow">RAPPORT SYNTHÉTIQUE · 7 JOURS</span><h2>Un aperçu de votre semaine</h2></div><span className="numeric">{start.toLocaleDateString("fr-FR", { day: "2-digit", month: "short" })} — {end.toLocaleDateString("fr-FR", { day: "2-digit", month: "short" })}</span></div><div className="report-stats">{[["Renforcement", String(strength.length), "séances"], ["Durée connue", strengthHours.toFixed(1).replace(".", ","), "h"], ["Sommeil moyen", "7,2", "h · démo"], ["VFC", "+6", "% · démo"]].map(([a,b,c]) => <div key={a}><span>{a}</span><b className="numeric">{b}<small>{c}</small></b></div>)}</div><div className="report-chart"><h3>Course · indicateur secondaire de démonstration</h3><div>{data.weekly_distance_km.map((d,i) => <span key={i}><b className="numeric">{d.toFixed(1)}</b><i className={i === 3 ? "hatch" : "hatch-muted"} style={{ height: `${Math.round((d/34)*86)}px` }} /><small>S−{3-i}</small></span>)}</div></div><div className="report-note"><Check size={15} /> Une semaine synthétique ne constitue pas un plan d’entraînement. Gardez des jours adaptés à votre récupération.</div><Note>Valeurs illustratives uniquement. Le rapport réel est calculé depuis les données locales synchronisées.</Note></Surface></div>;
}

function Goals({ data }: { data: DemoData }) {
  const goal = 3;
  const end = new Date(`${data.as_of}T12:00:00`);
  const start = new Date(end);
  start.setDate(start.getDate() - 6);
  const sessions = data.activities.filter((item) => {
    const day = new Date(`${item.date}T12:00:00`);
    return item.sport === "renforcement" && day >= start && day <= end;
  }).length;
  const progress = Math.min(100, Math.round((sessions / goal) * 100));
  const history = [2, 3, 2, sessions];
  return <div className="enter"><Heading title="Objectifs" description="Exemple synthétique d’un objectif hebdomadaire de renforcement." /><DemoBanner /><Surface className="goal-feature mt-4"><div className="goal-head"><div><span className="eyebrow">POWERLIFTING · OBJECTIF DÉMO</span><h2>Régularité des séances de force</h2></div><Badge>EXEMPLE</Badge></div><div className="goal-numbers"><b className="numeric">{sessions} <small>séances</small></b><span className="numeric">/ {goal} cette semaine</span><strong className="numeric">{progress}%</strong></div><i className="goal-track"><b style={{ width: `${progress}%` }} /></i><div className="goal-foot"><span>Activités de démonstration</span><span>{Math.max(0, goal - sessions)} séance(s) de l’objectif</span></div><p>Dans l’application locale, créez et modifiez vos objectifs persistants. Ajustez le volume à votre récupération.</p></Surface><Surface className="chart-panel mt-3"><PanelHeading title="Quatre dernières semaines" detail="Séances de renforcement · exemple" />{history.map((count, i) => <div className="goal-week" key={i}><span>Semaine −{3-i}</span><i><b style={{ width: `${count/goal*100}%` }} /></i><b className="numeric">{count} séances</b></div>)}</Surface></div>;
}

function Settings() {
  const { csrf } = useContext(Session);
  const navigate = useNavigate();
  const qc = useQueryClient();
  const [syncRequestedAfterId, setSyncRequestedAfterId] = useState<number | null>(null);
  const query = useQuery({ queryKey: ["preferences"], queryFn: getPreferences, retry: false, enabled: !pagesDemo });
  const garmin = useQuery({ queryKey: ["garmin-status"], queryFn: getGarminStatus, retry: false, enabled: !pagesDemo });
  const sync = useQuery({
    queryKey: ["garmin-sync"],
    queryFn: getGarminSync,
    retry: false,
    enabled: !pagesDemo && garmin.data?.connected === true,
    refetchInterval: (current) => current.state.data?.latest?.status === "running"
      || (syncRequestedAfterId !== null
        && (current.state.data?.latest?.id ?? 0) <= syncRequestedAfterId)
      ? 1500
      : false,
  });
  const [prefs, setPrefs] = useState<Preferences>({ setup_complete: true, sports: ["course", "renforcement", "vélo"], unit_system: "metric", timezone: "Europe/Paris", weekly_goal_km: 25, language: "fr" });
  const [message, setMessage] = useState("");
  const [confirm, setConfirm] = useState(false);
  useEffect(() => { if (query.data) setPrefs(query.data); }, [query.data]);
  useEffect(() => {
    if (syncRequestedAfterId === null || !sync.data?.latest || sync.data.latest.id <= syncRequestedAfterId || sync.data.latest.status === "running") return;
    setSyncRequestedAfterId(null);
  }, [sync.data?.latest, syncRequestedAfterId]);

  if (query.isLoading) return <Loading />;
  if (!pagesDemo && query.error) return <div className="enter"><Heading title="Réglages" description="Préférences et options de confidentialité." /><Advice>Jumelez cette interface au backend local pour accéder aux réglages.<Button size="sm" onClick={() => { localStorage.removeItem("gi_demo_skipped"); navigate("/wizard"); }}>Ouvrir l’assistant <ArrowRight size={14} /></Button></Advice></div>;
  const mutate = <K extends keyof Preferences>(key: K, value: Preferences[K]) => setPrefs((current) => ({ ...current, [key]: value }));
  const save = async () => {
    if (pagesDemo || !csrf) return;
    try { await savePreferences(prefs, csrf); setMessage("Préférences enregistrées sur cet appareil."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Enregistrement impossible."); }
  };
  const erase = async () => {
    if (!csrf) return;
    try { await deleteLocalData(csrf); qc.removeQueries({ queryKey: ["garmin-data"] }); qc.removeQueries({ queryKey: ["recovery-analysis"] }); qc.removeQueries({ queryKey: ["sleep-analysis"] }); await qc.invalidateQueries({ queryKey: ["garmin-status"] }); setMessage("Préférences et données Garmin locales supprimées."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "La suppression a échoué."); }
  };
  const disconnect = async () => {
    if (!csrf) return;
    try { await disconnectGarmin(csrf); await qc.invalidateQueries({ queryKey: ["garmin-status"] }); await qc.invalidateQueries({ queryKey: ["preferences"] }); setMessage("Clé Garmin supprimée du coffre-fort local."); }
    catch (error) { setMessage(error instanceof Error ? error.message : "La déconnexion a échoué."); }
  };
  const synchronize = async () => {
    if (!csrf) return;
    try {
      setSyncRequestedAfterId(sync.data?.latest?.id ?? 0);
      await startGarminSync(csrf);
      setMessage("Synchronisation démarrée. Elle continue dans le backend local.");
      await sync.refetch();
    } catch (error) {
      setSyncRequestedAfterId(null);
      setMessage(error instanceof Error ? error.message : "La synchronisation n’a pas démarré.");
    }
  };
  const lastSync = sync.data?.latest;
  const syncLabel = !garmin.data?.connected
    ? "Connectez Garmin pour synchroniser."
    : sync.isLoading
      ? "Lecture de l’historique…"
      : !lastSync
        ? "Aucune synchronisation enregistrée."
        : lastSync.status === "running"
          ? `Synchronisation en cours · ${lastSync.from_date} → ${lastSync.to_date}`
          : `${lastSync.activities_synced} activités · ${lastSync.metric_days_synced} journées de métriques · ${lastSync.finished_at ? new Date(lastSync.finished_at).toLocaleString("fr-FR") : "en cours"}`;
  return <div className="enter">
    <Heading title="Réglages" description="Préférences et options de confidentialité de cette instance." />
    {pagesDemo && <DemoBanner />}
    <Surface className="settings-panel mt-4"><PanelHeading title="Préférences" detail={pagesDemo ? "Exemple de configuration · démo statique" : "Enregistrées uniquement dans votre base locale"} right={<ShieldCheck size={17} />} /><div className="settings-grid">
      <label>Sports favoris<div className="check-row">{[["course", "Course"], ["renforcement", "Renforcement"], ["vélo", "Vélo"]].map(([key, label]) => <label key={key}><input type="checkbox" disabled={pagesDemo} checked={prefs.sports.includes(key)} onChange={(event) => mutate("sports", event.target.checked ? [...prefs.sports, key] : prefs.sports.filter((sport) => sport !== key))} />{label}</label>)}</div></label>
      <label>Unités<select disabled={pagesDemo} value={prefs.unit_system} onChange={(event) => mutate("unit_system", event.target.value as Preferences["unit_system"])}><option value="metric">Kilomètres et kilogrammes</option><option value="imperial">Miles et livres</option></select></label>
      <label>Fuseau horaire<input disabled={pagesDemo} value={prefs.timezone} onChange={(event) => mutate("timezone", event.target.value)} /></label>
      <label>Objectif course / semaine<input disabled={pagesDemo} type="number" min="0" max="500" value={prefs.weekly_goal_km} onChange={(event) => mutate("weekly_goal_km", Number(event.target.value))} /></label>
      <label>Langue<select disabled><option>Français</option><option>English (version future)</option></select></label>
    </div><div className="settings-actions"><span role="status">{pagesDemo ? "La démo statique n’enregistre aucune préférence." : message}</span><Button onClick={save} disabled={pagesDemo}>Enregistrer</Button></div></Surface>
    <Surface className="settings-panel mt-3"><PanelHeading title="Garmin Personal API" detail="Connexion personnelle à l’API officielle Garmin" /><div className="source-list"><span>État <b>{pagesDemo ? "Indisponible sur la démo statique" : garmin.isLoading ? "Vérification…" : garmin.error ? "Statut indisponible" : garmin.data?.connected ? "Clé enregistrée localement" : "Non configuré"}</b></span><span>Stockage du secret <b>{pagesDemo ? "Aucun" : "Coffre-fort du système d’exploitation"}</b></span></div><div className="settings-actions"><span role="status">{message}</span>{!pagesDemo && (garmin.data?.connected ? <Button variant="outline" onClick={disconnect} disabled={lastSync?.status === "running"}>Déconnecter</Button> : <Button variant="outline" onClick={() => { localStorage.removeItem("gi_demo_skipped"); navigate("/wizard"); }}>Configurer Garmin</Button>)}</div></Surface>
    {!pagesDemo && garmin.data?.connected && <Surface className="settings-panel mt-3"><PanelHeading title="Synchronisation locale" detail="Activités, résumés journaliers, sommeil et VFC" /><div className="source-list"><span>Dernière activité <b>{syncLabel}</b></span>{lastSync?.error_summary && <span>État partiel <b>{lastSync.error_summary}</b></span>}</div><div className="settings-actions"><span role="status">{message}</span><Button onClick={synchronize} disabled={!csrf || lastSync?.status === "running"}>{lastSync?.status === "running" ? "Synchronisation…" : "Synchroniser maintenant"}</Button></div></Surface>}
    {!pagesDemo && <AISettings csrf={csrf} />}
    <Surface className="settings-panel mt-3"><PanelHeading title="Sources et confidentialité" detail="Données locales par défaut · transfert OpenAI sur confirmation" /><div className="source-list"><span>Données des vues <b><i className="demo-dot" /> {pagesDemo ? "Démonstration synthétique" : garmin.data?.connected ? "Garmin local · écrans d’analyse disponibles" : "Démonstration synthétique"}</b></span><span>Base personnelle <b>{pagesDemo ? "Aucun stockage personnel" : "SQLite · cet appareil"}</b></span></div>{!pagesDemo && <Button variant="outline" size="sm" onClick={() => { localStorage.removeItem("gi_demo_skipped"); navigate("/wizard"); }}>Relancer l’assistant</Button>}</Surface>
    {!pagesDemo && <div className="danger-zone mt-3"><div><h2>Supprimer les données locales</h2><p>Efface les préférences, mesures Garmin, historique de synchronisation et la clé stockés sur cette machine. La démo n’est pas stockée.</p></div>{confirm ? <><span>Confirmer ?</span><Button variant="danger" size="sm" onClick={erase} disabled={lastSync?.status === "running"}>Supprimer</Button><Button variant="ghost" size="sm" onClick={() => setConfirm(false)}>Annuler</Button></> : <Button variant="danger" size="sm" onClick={() => setConfirm(true)} disabled={lastSync?.status === "running"}>Supprimer les données locales</Button>}</div>}
  </div>;
}

function Wizard() { const { csrf,setCsrf } = useContext(Session); const qc = useQueryClient(); const [step,setStep] = useState(0); const [code,setCode] = useState(""); const [error,setError] = useState(""); const [busy,setBusy] = useState(false); const [savedError,setSavedError] = useState(""); const env = useQuery({queryKey:["environment"],queryFn:getEnvironment,retry:false}); const nav=useNavigate(); const [prefs,setPrefs]=useState<Preferences>({setup_complete:true,sports:["course","renforcement","vélo"],unit_system:"metric",timezone:Intl.DateTimeFormat().resolvedOptions().timeZone || "Europe/Paris",weekly_goal_km:25,language:"fr"}); const steps=["Bienvenue","Vérification","Garmin","IA","Préférences","Terminé"];
  const pair=async()=>{setBusy(true);setError("");try{const result=await pairSession(code.trim());setCsrf(result.csrf_token);setStep(2);}catch(e){setError(e instanceof Error?e.message:"Jumelage impossible.");}finally{setBusy(false);}};
  const demo=()=>{localStorage.setItem("gi_demo_skipped","true");nav("/");};
  const finish=async()=>{if(!csrf){setSavedError("Jumelez l’interface avant d’enregistrer.");setStep(1);return;}setBusy(true);try{await savePreferences(prefs,csrf);localStorage.removeItem("gi_demo_skipped");await qc.invalidateQueries({queryKey:["setup"]});nav("/");}catch(e){setSavedError(e instanceof Error?e.message:"Enregistrement impossible.");}finally{setBusy(false);}};
  const toggleSport=(k:string,on:boolean)=>setPrefs((p)=>({...p,sports:on?[...p.sports,k]:p.sports.filter((x)=>x!==k)}));
  return <div className="wizard-screen"><div className="wizard-shell"><div className="wizard-top"><Link to="/" className="brand"><i className="brand-mark"><b/><b/><b/></i><span><b>garmin insight</b><small>CONFIGURATION LOCALE</small></span></Link><button onClick={demo}><X size={15}/> Explorer la démo</button></div><div className="wizard-frame"><aside className="wizard-side"><div><span className="eyebrow">PREMIER LANCEMENT</span><h1>Un espace à votre mesure.</h1><p>Vos préférences et prochaines connexions restent sur votre appareil.</p></div><ol>{steps.map((s,i)=><li className={i===step?"current":i<step?"done":""} key={s}><i>{i<step?<Check size={13}/>:String(i+1).padStart(2,"0")}</i>{s}</li>)}</ol><span><ShieldCheck size={14}/> Vos données restent locales</span></aside><main className="wizard-main"><div className="wizard-progress"><i style={{transform:`scaleX(${(step+1)/steps.length})`}}/></div>
    {step===0&&<div className="wizard-content enter"><div className="wizard-icon"><Activity size={20}/></div><h2>Bienvenue dans votre laboratoire.</h2><p>Garmin Insight vous aide à comprendre vos tendances sportives. Explorez la démo, enregistrez vos préférences locales et testez votre accès Garmin.</p><div className="promise-list"><span><ShieldCheck size={15}/> Stockage sur votre machine</span><span><Waves size={15}/> Mesures et analyses identifiées</span><span><Sparkles size={15}/> Démo synthétique séparée</span></div><div className="wizard-actions"><Button onClick={()=>setStep(1)}>Commencer <ArrowRight size={15}/></Button></div></div>}
    {step===1&&<div className="wizard-content enter"><div className="wizard-icon"><ShieldCheck size={20}/></div><h2>Vérifions votre environnement.</h2><p>Le backend affiche un code temporaire dans le terminal. Le jumelage est nécessaire pour enregistrer les préférences.</p><div className="env-list">{[["Backend local",Boolean(env.data?.backend),env.error?"Lancez scripts/dev.ps1.":"Réponse reçue sur la boucle locale."],["Base SQLite",Boolean(env.data?.database),"Initialisée par Alembic."],["Interface",Boolean(env.data?.frontend),env.data?.frontend_mode??"Vérification en cours."],["Python",Boolean(env.data&&Number(env.data.python_version.split(".")[1])>=12),env.data?.python_version??"Version non disponible."]].map(([name,ok,detail])=><div key={String(name)}><i className={ok?"ok":""}>{ok?<Check size={13}/>:<Clock3 size={13}/>}</i><span><b>{String(name)}</b><small>{String(detail)}</small></span><em>{ok?"OK":"À vérifier"}</em></div>)}</div><label className="pair-input">Code à usage unique du terminal<input value={code} onChange={(e)=>setCode(e.target.value)} autoComplete="off" spellCheck={false} placeholder="Collez le code local"/></label><small className="hint">Valable cinq minutes. Il devient un cookie de session, jamais envoyé à un site externe.</small>{error&&<p role="alert" className="form-error">{error}</p>}<div className="wizard-actions spread"><Button variant="ghost" onClick={()=>setStep(0)}>Retour</Button><Button disabled={busy||code.trim().length<20} onClick={pair}>{busy?"Jumelage…":"Jumeler cet appareil"} <ArrowRight size={15}/></Button></div></div>}
    {step===2&&<GarminConnectStep csrf={csrf} onBack={()=>setStep(1)} onContinue={()=>setStep(3)} />}
    {step===3&&<div className="wizard-content enter"><div className="wizard-icon"><Sparkles size={20}/></div><h2>Choisissez votre approche de l’IA.</h2><p>Les analyses déterministes fonctionnent localement. Un fournisseur génératif est facultatif et se configure dans Réglages.</p><div className="provider-option current"><span>●</span><div><b>Sans IA — analyse locale</b><small>Récupération et tendances comparées à vos propres données, sans transfert externe.</small></div><Badge>ACTUEL</Badge></div><div className="provider-option"><span>○</span><div><b>OpenAI</b><small>Envoi des indicateurs uniquement après confirmation explicite sur la page Coach.</small></div><i>Réglages</i></div><div className="provider-option"><span>○</span><div><b>Ollama</b><small>Traitement local avec un modèle installé sur cette machine.</small></div><i>Réglages</i></div><div className="wizard-actions spread"><Button variant="ghost" onClick={()=>setStep(2)}>Retour</Button><Button onClick={()=>setStep(4)}>Continuer <ArrowRight size={15}/></Button></div></div>}
    {step===4&&<div className="wizard-content enter"><div className="wizard-icon"><Settings2 size={20}/></div><h2>Quelques repères pour commencer.</h2><p>Enregistrés dans votre base locale et modifiables plus tard.</p><div className="wizard-form"><fieldset className="sports-field"><legend>Sports favoris</legend><div className="check-row">{[["course","Course"],["renforcement","Renforcement"],["vélo","Vélo"]].map(([k,l])=><label key={k}><input type="checkbox" checked={prefs.sports.includes(k)} onChange={(e)=>toggleSport(k,e.target.checked)}/>{l}</label>)}</div></fieldset><label>Unités<select value={prefs.unit_system} onChange={(e)=>setPrefs({...prefs,unit_system:e.target.value as Preferences["unit_system"]})}><option value="metric">Kilomètres et kilogrammes</option><option value="imperial">Miles et livres</option></select></label><label>Fuseau horaire<input value={prefs.timezone} onChange={(e)=>setPrefs({...prefs,timezone:e.target.value})}/></label><label>Objectif de course / semaine<input type="number" min="0" max="500" value={prefs.weekly_goal_km} onChange={(e)=>setPrefs({...prefs,weekly_goal_km:Number(e.target.value)})}/></label><span className="disabled-language">Langue <b>Français</b><small>Support anglais prévu dans une version future.</small></span></div>{savedError&&<p role="alert" className="form-error">{savedError}</p>}<div className="wizard-actions spread"><Button variant="ghost" onClick={()=>setStep(3)}>Retour</Button><Button onClick={()=>setStep(5)}>Récapitulatif <ArrowRight size={15}/></Button></div></div>}
    {step===5&&<div className="wizard-content enter"><div className="wizard-icon success"><Check size={20}/></div><h2>Votre espace est prêt.</h2><p>Voici les éléments configurés sur cette machine.</p><div className="summary-list"><span>Sports favoris <b>{prefs.sports.join(" · ")||"Aucun"}</b></span><span>Unités <b>{prefs.unit_system==="metric"?"Km · kg":"Mi · lb"}</b></span><span>Fuseau <b>{prefs.timezone}</b></span><span>Garmin et IA <b>Connexion Garmin facultative · IA configurable dans Réglages</b></span></div>{savedError&&<p role="alert" className="form-error">{savedError}</p>}<div className="wizard-actions spread"><Button variant="ghost" onClick={()=>setStep(4)}>Retour</Button><Button disabled={busy} onClick={finish}>{busy?"Enregistrement…":"Enregistrer et ouvrir le tableau"} <ArrowRight size={15}/></Button></div></div>}
    <footer className="wizard-foot"><span><ShieldCheck size={13}/> Traitement local par défaut</span><span>GARMIN INSIGHT · V0.9</span></footer></main></div></div></div>;
}
