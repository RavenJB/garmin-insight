"""Optional, local-first generative AI providers."""

from __future__ import annotations

import ipaddress
import json
import os
import sys
from collections.abc import Mapping
from typing import Any, Protocol
from urllib.parse import urlsplit

import httpx
import keyring
from pydantic import BaseModel, ConfigDict, Field, ValidationError

AI_SECRET_SERVICE = "garmin-insight-ai"
OPENAI_SECRET_ACCOUNT = "openai-api-key"
OPENAI_API_BASE = "https://api.openai.com/v1"


class AIError(RuntimeError):
    """A provider request or response failed; messages must not include secrets."""


class AISecretStore:
    """Store the user's provider key in the operating system's credential vault."""

    def __init__(self, backend: Any | None = None):
        self._backend = backend
        self._injected = backend is not None

    def _get_backend(self):
        if self._backend is None:
            try:
                self._backend = keyring.get_keyring()
            except Exception:
                raise AIError("Le coffre-fort du système est indisponible.") from None
        module = type(self._backend).__module__
        secure_modules = (
            {"keyring.backends.Windows"}
            if os.name == "nt"
            else {"keyring.backends.macOS"}
            if sys.platform == "darwin"
            else {"keyring.backends.SecretService", "keyring.backends.kwallet"}
        )
        if not self._injected and module not in secure_modules:
            raise AIError("Aucun coffre-fort système sécurisé n’est disponible.")
        return self._backend

    def get_openai_key(self) -> str | None:
        try:
            return self._get_backend().get_password(AI_SECRET_SERVICE, OPENAI_SECRET_ACCOUNT)
        except AIError:
            raise
        except Exception:
            raise AIError("Impossible de lire la clé dans le coffre-fort système.") from None

    def save_openai_key(self, value: str) -> None:
        try:
            self._get_backend().set_password(AI_SECRET_SERVICE, OPENAI_SECRET_ACCOUNT, value)
        except AIError:
            raise
        except Exception:
            raise AIError("Impossible d’enregistrer la clé dans le coffre-fort système.") from None

    def delete_openai_key(self) -> bool:
        try:
            self._get_backend().delete_password(AI_SECRET_SERVICE, OPENAI_SECRET_ACCOUNT)
            return True
        except keyring.errors.PasswordDeleteError:
            return False
        except AIError:
            raise
        except Exception:
            raise AIError("Impossible de supprimer la clé du coffre-fort système.") from None


class AIResult(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    period_summary: str = Field(min_length=1, max_length=700)
    key_observations: list[str] = Field(max_length=5)
    possible_relationships: list[str] = Field(max_length=5)
    training_suggestion: str = Field(min_length=1, max_length=500)
    general_nutrition_hydration: str = Field(min_length=1, max_length=500)


class AIProvider(Protocol):
    """Common interface for provider-specific structured summary generation."""

    def list_models(
        self, *, api_key: str | None = None, base_url: str | None = None
    ) -> list[str]: ...

    def summarize(
        self,
        payload: Mapping[str, Any],
        *,
        model: str,
        api_key: str | None = None,
        base_url: str | None = None,
    ) -> AIResult: ...


def validate_ollama_url(value: str) -> str:
    try:
        parsed = urlsplit(value.strip())
        host = (parsed.hostname or "").lower()
        is_loopback = host == "localhost" or ipaddress.ip_address(host.strip("[]")).is_loopback
        port = parsed.port or 11434
    except (ValueError, TypeError):
        is_loopback = False
        port = 0
        parsed = urlsplit("")
    if (
        parsed.scheme != "http"
        or not is_loopback
        or not 1 <= port <= 65535
        or parsed.username
        or parsed.password
        or parsed.path not in {"", "/"}
        or parsed.query
        or parsed.fragment
    ):
        raise AIError("Ollama doit écouter sur cette machine (localhost) avec une URL HTTP simple.")
    return f"http://{parsed.netloc}"


def validate_local_ollama_model(value: str) -> str:
    model = value.strip()
    lowered = model.lower()
    if not model or lowered.endswith((":cloud", "-cloud")):
        raise AIError("Les modèles Ollama Cloud ne sont pas pris en charge en mode local.")
    return model


_SUMMARY_SCHEMA = {
    "type": "object",
    "properties": {
        "period_summary": {"type": "string"},
        "key_observations": {"type": "array", "items": {"type": "string"}, "maxItems": 5},
        "possible_relationships": {
            "type": "array",
            "items": {"type": "string"},
            "maxItems": 5,
        },
        "training_suggestion": {"type": "string"},
        "general_nutrition_hydration": {"type": "string"},
    },
    "required": [
        "period_summary",
        "key_observations",
        "possible_relationships",
        "training_suggestion",
        "general_nutrition_hydration",
    ],
    "additionalProperties": False,
}

_SYSTEM_PROMPT = (
    "Tu es un assistant d’analyse sportive non médical. Réponds uniquement en français au format "
    "JSON demandé. Utilise seulement les faits du JSON fourni; n’invente aucune mesure. Distingue "
    "association et causalité. Les observations doivent reprendre seulement des métriques ou "
    "séances présentes dans les données. N’utilise aucun seuil général pour interpréter une "
    "valeur. "
    "Les relations possibles doivent rester vides sauf si des corrélations chiffrées figurent dans "
    "le champ correlations. Si les données sont insuffisantes, dis-le. N’infère jamais des gains, "
    "une progression, une fatigue du système nerveux central ou une amélioration à partir d’une "
    "simple variation de métrique. La suggestion doit respecter les recommandations déterministes "
    "fournies et la discipline principale de renforcement/powerlifting lorsqu’elle est "
    "présente. La nutrition et l’hydratation doivent rester des conseils généraux, sans quantité "
    "personnalisée ni prescription. Ne pose aucun diagnostic médical."
)


def _request_json(
    method: str, url: str, *, headers=None, json_body=None, timeout: float = 45.0
) -> dict[str, Any]:
    try:
        with httpx.Client(timeout=timeout, follow_redirects=False, trust_env=False) as client:
            response = client.request(method, url, headers=headers, json=json_body)
            response.raise_for_status()
            result = response.json()
    except httpx.TimeoutException:
        raise AIError(
            "Le fournisseur IA met trop de temps à répondre. Avec Ollama, libérez de la mémoire "
            "ou choisissez un modèle local plus léger."
        ) from None
    except httpx.HTTPStatusError as exc:
        raise AIError(
            f"Le fournisseur IA a refusé la demande (HTTP {exc.response.status_code})."
        ) from None
    except (httpx.HTTPError, ValueError):
        raise AIError("Le fournisseur IA est indisponible ou a refusé la demande.") from None
    if not isinstance(result, dict):
        raise AIError("Le fournisseur IA a renvoyé une réponse invalide.")
    return result


class OpenAIProvider:
    def list_models(self, *, api_key: str | None = None, base_url: str | None = None) -> list[str]:
        if not api_key:
            raise AIError("Enregistrez d’abord votre clé OpenAI dans les réglages.")
        result = _request_json(
            "GET", f"{OPENAI_API_BASE}/models", headers={"Authorization": f"Bearer {api_key}"}
        )
        models = result.get("data")
        if not isinstance(models, list):
            raise AIError("La liste des modèles OpenAI est invalide.")
        return sorted(
            item["id"]
            for item in models
            if isinstance(item, dict)
            and isinstance(item.get("id"), str)
            and item["id"].startswith(("gpt-", "o"))
        )

    def summarize(
        self, payload: Mapping[str, Any], *, model: str, api_key=None, base_url=None
    ) -> AIResult:
        if not api_key:
            raise AIError("Enregistrez d’abord votre clé OpenAI dans les réglages.")
        response = _request_json(
            "POST",
            f"{OPENAI_API_BASE}/responses",
            headers={"Authorization": f"Bearer {api_key}"},
            json_body={
                "model": model,
                "input": [
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
                ],
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "garmin_insight_coach",
                        "strict": True,
                        "schema": _SUMMARY_SCHEMA,
                    }
                },
            },
        )
        output = response.get("output")
        texts = [
            entry.get("text")
            for item in output or []
            if isinstance(item, dict)
            for entry in item.get("content", [])
            if isinstance(entry, dict) and entry.get("type") == "output_text"
        ]
        return _ground_result(_parse_result("".join(texts)), payload)


class OllamaProvider:
    def list_models(self, *, api_key=None, base_url: str | None = None) -> list[str]:
        url = validate_ollama_url(base_url or "http://127.0.0.1:11434")
        result = _request_json("GET", f"{url}/api/tags")
        models = result.get("models")
        if not isinstance(models, list):
            raise AIError("La liste des modèles Ollama est invalide.")
        return sorted(
            item["name"]
            for item in models
            if isinstance(item, dict)
            and isinstance(item.get("name"), str)
            and not item["name"].lower().endswith((":cloud", "-cloud"))
        )

    def summarize(
        self, payload: Mapping[str, Any], *, model: str, api_key=None, base_url: str | None = None
    ) -> AIResult:
        url = validate_ollama_url(base_url or "http://127.0.0.1:11434")
        model = validate_local_ollama_model(model)
        messages = [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        for attempt in range(2):
            if attempt:
                messages[0] = {
                    "role": "system",
                    "content": (
                        f"{_SYSTEM_PROMPT} Produis une réponse très concise : au plus trois "
                        "observations courtes et une phrase par autre champ. Retourne uniquement "
                        "un objet JSON complet respectant le schéma."
                    ),
                }
            result = _request_json(
                "POST",
                f"{url}/api/chat",
                json_body={
                    "model": model,
                    "stream": False,
                    "format": _SUMMARY_SCHEMA,
                    "think": False,
                    "messages": messages,
                    "options": {"temperature": 0.2 if attempt == 0 else 0.0, "num_predict": 320},
                },
                timeout=180.0,
            )
            message = result.get("message")
            if not isinstance(message, dict) or not isinstance(message.get("content"), str):
                raise AIError("Ollama a renvoyé une réponse invalide.")
            try:
                parsed = _parse_result(message["content"])
            except AIError:
                if attempt == 0:
                    continue
                raise
            return _ground_result(parsed, payload)
        raise AIError("La réponse IA ne respecte pas le format attendu.")


def _ground_result(result: AIResult, payload: Mapping[str, Any]) -> AIResult:
    """Keep generated prose from changing factual observations or deterministic advice."""
    summary = result.period_summary
    if not _summary_is_relevant(summary, payload):
        summary = _fallback_summary(payload)

    observations = []
    for metric in payload.get("metrics", []):
        if not isinstance(metric, Mapping):
            continue
        label = metric.get("label")
        value = metric.get("value")
        unit = metric.get("unit")
        if (
            not isinstance(label, str)
            or isinstance(value, bool)
            or not isinstance(value, (int, float))
            or not isinstance(unit, str)
        ):
            continue
        current = _format_metric_number(value)
        count = metric.get("observations")
        observation = f"{label[:80]} : {current} {unit[:16]}"
        if isinstance(count, int) and not isinstance(count, bool) and count > 0:
            observation += f" sur {count} {'mesure' if count == 1 else 'mesures'}"
        baseline = metric.get("personal_baseline")
        if isinstance(baseline, (int, float)) and not isinstance(baseline, bool):
            difference = _format_metric_number(value - baseline)
            sign = "+" if value > baseline else "−" if value < baseline else "±"
            observation += (
                f" ; référence personnelle {_format_metric_number(baseline)} {unit[:16]} "
                f"(écart {sign}{difference.lstrip('+-−')} {unit[:16]})"
            )
        else:
            observation += " ; référence personnelle indisponible"
        observations.append(observation + ".")
        if len(observations) == 5:
            break

    recommendations = payload.get("rule_based_recommendations", [])
    advice_parts = []
    if isinstance(recommendations, list):
        for item in recommendations:
            if isinstance(item, Mapping):
                title = item.get("title")
                explanation = item.get("explanation")
                if isinstance(title, str) and isinstance(explanation, str):
                    advice_parts.append(f"{title.strip()} — {explanation.strip()}")
            elif isinstance(item, str):
                advice_parts.append(item.strip())
            if len(advice_parts) == 2:
                break
    training_suggestion = " ".join(part for part in advice_parts if part)
    if not training_suggestion:
        training_suggestion = (
            "Aucune suggestion spécifique n’est déclenchée par les règles disponibles. "
            "Tenez compte de votre ressenti et des mesures affichées."
        )

    result = result.model_copy(
        update={
            "period_summary": summary,
            "key_observations": observations,
            "training_suggestion": training_suggestion[:500],
        }
    )
    if not payload.get("correlations"):
        result = result.model_copy(update={"possible_relationships": []})
    return result


def _summary_is_relevant(summary: str, payload: Mapping[str, Any]) -> bool:
    text = summary.casefold()
    if len(text) < 30 or any(
        phrase in text
        for phrase in ("système nerveux", "gains", "progression", "progrès", "consolider")
    ):
        return False
    for metric in payload.get("metrics", []):
        if not isinstance(metric, Mapping):
            continue
        label = metric.get("label")
        value = metric.get("value")
        if isinstance(label, str) and label.casefold() in text:
            return True
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            for number in (_format_metric_number(value), f"{value:g}"):
                if number.casefold() in text:
                    return True
    state = payload.get("recovery_state")
    state_anchors = {
        "good_recovery": ("récupération", ("repères", "bonne", "bon état", "proche")),
        "moderate_fatigue": ("fatigue", ("écart", "modérée", "modéré")),
        "high_fatigue": ("fatigue", ("signaux", "élevée", "élevé")),
        "insufficient_data": ("données", ("insuffisantes", "insuffisant", "manque")),
    }.get(state)
    return bool(
        state_anchors
        and state_anchors[0] in text
        and any(anchor in text for anchor in state_anchors[1])
    )


def _fallback_summary(payload: Mapping[str, Any]) -> str:
    period = "semaine" if payload.get("period") == "weekly" else "journée"
    observation_period = payload.get("observation_period")
    if isinstance(observation_period, Mapping):
        start = observation_period.get("from")
        end = observation_period.get("through")
    else:
        start = end = None
    if isinstance(start, str) and isinstance(end, str):
        date_text = f"du {start} au {end}" if start != end else f"du {end}"
        date_text = f" {date_text}"
    else:
        date_text = ""
    recovery = {
        "good_recovery": "une récupération proche des repères personnels",
        "moderate_fatigue": "des écarts modérés par rapport aux références disponibles",
        "high_fatigue": "plusieurs signaux éloignés des références personnelles",
        "insufficient_data": "un état indéterminé faute de données suffisantes",
    }.get(payload.get("recovery_state"), "un état de récupération non précisé")
    metrics = payload.get("metrics", [])
    metric_count = sum(
        isinstance(item, Mapping)
        and isinstance(item.get("value"), (int, float))
        and not isinstance(item.get("value"), bool)
        for item in metrics
    ) if isinstance(metrics, list) else 0
    activities = payload.get("activities", [])
    sessions = sum(
        item.get("sessions", 0)
        for item in activities
        if isinstance(item, Mapping)
        and isinstance(item.get("sessions"), int)
        and not isinstance(item.get("sessions"), bool)
    ) if isinstance(activities, list) else 0
    counts = []
    if metric_count:
        noun = "indicateur disponible" if metric_count == 1 else "indicateurs disponibles"
        counts.append(f"{metric_count} {noun}")
    if sessions:
        noun = "séance enregistrée" if sessions == 1 else "séances enregistrées"
        counts.append(f"{sessions} {noun}")
    evidence = f" {' et '.join(counts).capitalize()}." if counts else ""
    return f"Pour la {period}{date_text}, le moteur local indique {recovery}.{evidence}"


def _format_metric_number(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def _parse_result(value: str) -> AIResult:
    try:
        return AIResult.model_validate_json(value)
    except (ValidationError, ValueError):
        raise AIError("La réponse IA ne respecte pas le format attendu.") from None
