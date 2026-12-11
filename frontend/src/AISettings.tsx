import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, KeyRound, ShieldCheck } from "lucide-react";
import { Badge } from "./components/ui/badge";
import { Button } from "./components/ui/button";
import {
  deleteOpenAIKey,
  getAIConfiguration,
  getAIModels,
  saveAIConfiguration,
  type AIConfiguration,
} from "./lib/api";

type Provider = AIConfiguration["provider"];

export function AISettings({ csrf }: { csrf: string | null }) {
  const queryClient = useQueryClient();
  const query = useQuery({ queryKey: ["ai-config"], queryFn: getAIConfiguration, retry: false });
  const [provider, setProvider] = useState<Provider>("none");
  const [model, setModel] = useState("");
  const [ollamaUrl, setOllamaUrl] = useState("http://127.0.0.1:11434");
  const [apiKey, setApiKey] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!query.data) return;
    setProvider(query.data.provider);
    setModel(query.data.model ?? "");
    setOllamaUrl(query.data.ollama_url);
  }, [query.data]);

  const save = async () => {
    if (!csrf) return;
    setBusy(true); setMessage("");
    try {
      await saveAIConfiguration({
        provider,
        model: model.trim() || null,
        ollama_url: ollamaUrl.trim(),
        ...(apiKey.trim() ? { openai_api_key: apiKey.trim() } : {}),
      }, csrf);
      setApiKey("");
      await queryClient.invalidateQueries({ queryKey: ["ai-config"] });
      setMessage("Configuration enregistrée localement.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Enregistrement impossible.");
    } finally { setBusy(false); }
  };

  const refreshModels = async () => {
    if (!csrf) return;
    setBusy(true); setMessage("");
    try {
      await saveAIConfiguration({
        provider,
        model: model.trim() || null,
        ollama_url: ollamaUrl.trim(),
        ...(apiKey.trim() ? { openai_api_key: apiKey.trim() } : {}),
      }, csrf);
      setApiKey("");
      await queryClient.invalidateQueries({ queryKey: ["ai-config"] });
      const result = await getAIModels(csrf);
      setModels(result.models);
      if (!model && result.models.length) setModel(result.models[0]);
      setMessage(result.models.length ? `${result.models.length} modèle(s) disponibles.` : "Aucun modèle disponible.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Connexion au fournisseur impossible.");
    } finally { setBusy(false); }
  };

  const removeKey = async () => {
    if (!csrf || busy) return;
    setBusy(true); setMessage("");
    try {
      await deleteOpenAIKey(csrf);
      await queryClient.invalidateQueries({ queryKey: ["ai-config"] });
      setMessage("Clé OpenAI supprimée du coffre-fort local.");
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Suppression impossible.");
    } finally { setBusy(false); }
  };

  return <section className="surface settings-panel mt-3">
    <div className="panel-heading"><div><h2>Coach IA facultatif</h2><p>Le moteur déterministe continue sans fournisseur génératif.</p></div><ShieldCheck size={17} /></div>
    {query.isLoading ? <div className="empty-inline">Lecture de la configuration locale…</div> : query.error ? <div className="empty-inline" role="alert">Jumelez l’interface au backend local pour modifier le fournisseur IA.</div> : <>
      <div className="settings-grid">
        <label>Fournisseur<select value={provider} onChange={(event) => setProvider(event.target.value as Provider)}><option value="none">Sans IA</option><option value="openai">OpenAI</option><option value="ollama">Ollama local</option></select></label>
        {provider === "openai" && <label>Clé API personnelle<input type="password" autoComplete="new-password" value={apiKey} onChange={(event) => setApiKey(event.target.value)} placeholder={query.data?.openai_key_configured ? "Clé enregistrée · laisser vide pour la conserver" : "sk-…"} /><small>Transmise au backend local pour stockage dans le coffre-fort du système. Elle n’est jamais renvoyée après enregistrement.</small></label>}
        {provider === "ollama" && <label>Adresse locale Ollama<input value={ollamaUrl} onChange={(event) => setOllamaUrl(event.target.value)} placeholder="http://127.0.0.1:11434" /><small>Seules les adresses localhost sont acceptées; aucune clé n’est requise.</small></label>}
        {provider !== "none" && <label>Modèle<input list="ai-model-list" value={model} onChange={(event) => setModel(event.target.value)} placeholder="Enregistrer puis charger les modèles" /><datalist id="ai-model-list">{models.map((item) => <option value={item} key={item} />)}</datalist></label>}
      </div>
      {provider === "openai" && <div className="ai-disclosure"><ExternalLink size={14} /><span>Pour une synthèse OpenAI, les indicateurs résumés et la période choisie seront envoyés à OpenAI après confirmation explicite sur la page Coach. La clé sert uniquement à appeler l’API.</span></div>}
      {provider === "ollama" && <div className="ai-disclosure"><ShieldCheck size={14} /><span>Ollama traite le résumé sur cette machine. Cette version refuse les hôtes distants.</span></div>}
      {provider === "openai" && query.data?.openai_key_configured && <div className="settings-actions"><span><KeyRound size={14} /> Clé présente dans le coffre-fort système</span><Button variant="outline" size="sm" disabled={busy} onClick={removeKey}>Supprimer la clé</Button></div>}
      <div className="settings-actions"><span role="status">{message}</span><div className="button-row">{provider !== "none" && <Button variant="outline" disabled={busy || !csrf} onClick={refreshModels}>{busy ? "Connexion…" : "Tester et charger les modèles"}</Button>}<Button disabled={busy || !csrf} onClick={save}>{busy ? "Enregistrement…" : "Enregistrer"}</Button></div></div>
      {provider !== "none" && <p className="ai-storage-note"><Badge>Local</Badge> Le fournisseur ne reçoit aucune donnée tant que tu ne déclenches pas une synthèse.</p>}
    </>}
  </section>;
}
