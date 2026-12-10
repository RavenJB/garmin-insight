import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { useNavigate } from "react-router-dom";
import { getGarminStatus, getGarminSync, startGarminSync } from "../lib/api";
import { Button } from "./ui/button";

export function GarminSyncControl({ csrf }: { csrf: string | null }) {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [message, setMessage] = useState("");
  const [requestedAfterId, setRequestedAfterId] = useState<number | null>(null);
  const garmin = useQuery({ queryKey: ["garmin-status"], queryFn: getGarminStatus, retry: false });
  const sync = useQuery({
    queryKey: ["garmin-sync"],
    queryFn: getGarminSync,
    retry: false,
    enabled: garmin.data?.connected === true,
    refetchInterval: (query) => query.state.data?.latest?.status === "running"
      || (requestedAfterId !== null && (query.state.data?.latest?.id ?? 0) <= requestedAfterId)
      ? 1500
      : false,
  });
  const latest = sync.data?.latest;

  useEffect(() => {
    if (requestedAfterId === null || !latest || latest.id <= requestedAfterId || latest.status === "running") return;
    const counts = `${latest.activities_synced} activités · ${latest.metric_days_synced} jours de métriques`;
    setMessage(latest.status === "failed"
      ? latest.error_summary ?? "La synchronisation a échoué."
      : `${latest.status === "partial" ? `Import partiel · ${latest.error_summary ?? "Données incomplètes"}` : "Import terminé"} · ${counts}`);
    void queryClient.invalidateQueries({ queryKey: ["garmin-data"] });
    void queryClient.invalidateQueries({ queryKey: ["recovery-analysis"] });
    void queryClient.invalidateQueries({ queryKey: ["sleep-analysis"] });
    setRequestedAfterId(null);
  }, [latest, requestedAfterId, queryClient]);

  const synchronize = async () => {
    if (!csrf) {
      setMessage("Jumelez cette interface au backend local pour synchroniser.");
      return;
    }
    setMessage("Démarrage de la synchronisation…");
    setRequestedAfterId(latest?.id ?? 0);
    try {
      await startGarminSync(csrf);
      await sync.refetch();
    } catch (error) {
      setRequestedAfterId(null);
      setMessage(error instanceof Error ? error.message : "La synchronisation n’a pas démarré.");
    }
  };

  const needsPairing = !garmin.isLoading && (Boolean(garmin.error) || garmin.data?.connected !== true);
  const running = latest?.status === "running";
  return <div className="garmin-sync-control">
    {needsPairing ? <Button size="sm" variant="outline" onClick={() => navigate("/wizard")}>Jumeler Garmin</Button> : <Button size="sm" onClick={synchronize} disabled={garmin.isLoading || sync.isLoading || Boolean(sync.error) || !csrf || running} title="Importer vos données dans la base locale">
      <RefreshCw size={14} className={running ? "spin" : ""}/>{running ? "Synchronisation…" : "Synchroniser"}
    </Button>}
    {message && <span role="status" title={message}>{message}</span>}
    {latest?.status === "running" && !message && <span role="status">Import Garmin en cours…</span>}
  </div>;
}
