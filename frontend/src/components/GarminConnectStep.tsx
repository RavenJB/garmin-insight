import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, ArrowRight, ArrowUpRight, Check, ShieldCheck } from "lucide-react";
import { Button } from "./ui/button";
import { getGarminStatus, connectGarmin } from "../lib/api";
import { GarminSyncControl } from "./GarminSyncControl";

type Props = {
  csrf: string | null;
  onBack: () => void;
  onContinue: () => void;
};

export function GarminConnectStep({ csrf, onBack, onContinue }: Props) {
  const queryClient = useQueryClient();
  const status = useQuery({ queryKey: ["garmin-status"], queryFn: getGarminStatus, retry: false });
  const [apiKey, setApiKey] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState("");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  const save = async () => {
    if (!csrf || !apiKey.trim() || !consent) return;
    setBusy(true);
    setError("");
    setMessage("");
    try {
      await connectGarmin(apiKey.trim(), csrf);
      setApiKey("");
      setMessage("Clé vérifiée et enregistrée dans le coffre-fort de votre système.");
      await queryClient.invalidateQueries({ queryKey: ["garmin-status"] });
      await queryClient.invalidateQueries({ queryKey: ["preferences"] });
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Connexion Garmin impossible.");
    } finally {
      setBusy(false);
    }
  };

  const connected = status.data?.connected === true;

  return <div className="wizard-content enter">
    <div className="wizard-icon"><Activity size={20}/></div>
    <h2>Connectez votre compte Garmin.</h2>
    <p>La Personal API est destinée à l’accès individuel à vos propres données. Créez une clé depuis Garmin Connect Web en suivant le parcours officiel, puis collez-la ici. Garmin ne l’affiche qu’une seule fois.</p>
    <a className="text-link" href="https://developer.garmin.com/gc-developer-program/personal/personal-faq" target="_blank" rel="noreferrer">Voir comment créer une clé Personal API <ArrowUpRight size={14}/></a>
    {connected ? <><div className="provider-option current"><Check size={16}/><div><b>Compte Garmin connecté</b><small>La clé enregistrée n’est jamais réaffichée.</small></div></div><GarminSyncControl csrf={csrf}/></> : <>
      <label className="pair-input">Clé personnelle Garmin<input type="password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} autoComplete="new-password" spellCheck={false} placeholder="Collez votre clé Personal API" /></label>
      <label className="provider-option"><input type="checkbox" checked={consent} onChange={(event) => setConsent(event.target.checked)} /><span><b>Je consens au test de la clé auprès de Garmin.</b><small>En cliquant sur « Tester et enregistrer », l’API officielle Garmin reçoit la clé pour authentifier l’accès. Elle est ensuite enregistrée dans le coffre-fort du système; elle n’est jamais envoyée à GitHub Pages.</small></span></label>
      {status.error && <p className="hint">Le coffre-fort du système ne répond pas. La clé ne sera ni transmise ni enregistrée.</p>}
      {error && <p role="alert" className="form-error">{error}</p>}
      {message && <p role="status" className="success-message">{message}</p>}
      <Button disabled={busy || status.isLoading || Boolean(status.error) || !apiKey.trim() || !consent || !csrf} onClick={save}>{busy ? "Vérification auprès de Garmin…" : "Tester et enregistrer"} <ArrowRight size={15}/></Button>
    </>}
    <div className="wizard-actions spread"><Button variant="ghost" onClick={onBack}>Retour</Button><Button onClick={onContinue}>{connected ? "Continuer" : "Continuer sans Garmin"} <ArrowRight size={15}/></Button></div>
    <small className="hint"><ShieldCheck size={13}/> Le jeton d’accès reste côté backend local et n’est jamais renvoyé au navigateur.</small>
  </div>;
}
