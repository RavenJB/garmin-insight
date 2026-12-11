import pytest

from backend.garmin_insight.ai import (
    AIError,
    AIResult,
    AISecretStore,
    OllamaProvider,
    OpenAIProvider,
    validate_local_ollama_model,
    validate_ollama_url,
)


class MemoryKeyring:
    __module__ = "keyring.backends.Windows"

    def __init__(self):
        self.values = {}

    def get_password(self, service, account):
        return self.values.get((service, account))

    def set_password(self, service, account, value):
        self.values[(service, account)] = value

    def delete_password(self, service, account):
        self.values.pop((service, account), None)


def test_ai_secrets_use_independent_vault_entry_and_can_be_removed():
    vault = MemoryKeyring()
    store = AISecretStore(vault)

    store.save_openai_key("sk-private")

    assert store.get_openai_key() == "sk-private"
    assert list(vault.values) == [("garmin-insight-ai", "openai-api-key")]
    assert store.delete_openai_key() is True
    assert store.get_openai_key() is None


@pytest.mark.parametrize(
    "value",
    [
        "https://127.0.0.1:11434",
        "http://192.168.1.9:11434",
        "http://127.0.0.1:11434/private-path",
        "http://user:pass@127.0.0.1:11434",
        "http://example.com:11434",
    ],
)
def test_ollama_rejects_non_local_or_ambiguous_urls(value):
    with pytest.raises(AIError):
        validate_ollama_url(value)


def test_ollama_accepts_only_explicit_local_endpoints():
    assert validate_ollama_url("http://localhost:11435/") == "http://localhost:11435"
    assert validate_ollama_url("http://[::1]:11434") == "http://[::1]:11434"


@pytest.mark.parametrize("model", ["gemma4:cloud", "qwen3-coder:480b-cloud"])
def test_local_ollama_rejects_cloud_models(model):
    with pytest.raises(AIError, match="Cloud"):
        validate_local_ollama_model(model)


def test_openai_request_uses_structured_json_and_minimal_summary(monkeypatch):
    from backend.garmin_insight import ai

    captured = {}
    response_text = (
        '{"period_summary":"Résumé présent.","key_observations":[], '
        '"possible_relationships":[],"training_suggestion":"Restez à l’écoute.", '
        '"general_nutrition_hydration":"Conseil général."}'
    )

    def fake_request(method, url, *, headers=None, json_body=None):
        captured.update(method=method, url=url, headers=headers, body=json_body)
        return {"output": [{"content": [{"type": "output_text", "text": response_text}]}]}

    monkeypatch.setattr(ai, "_request_json", fake_request)
    payload = {"period": "daily", "metrics": [{"label": "Sommeil", "value": 7.0}]}

    result = OpenAIProvider().summarize(payload, model="gpt-test", api_key="sk-private")

    assert isinstance(result, AIResult)
    assert captured["url"] == "https://api.openai.com/v1/responses"
    assert captured["headers"] == {"Authorization": "Bearer sk-private"}
    assert captured["body"]["text"]["format"]["type"] == "json_schema"
    assert "Sommeil" in captured["body"]["input"][1]["content"]


def test_ollama_uses_local_chat_endpoint_and_validates_structured_output(monkeypatch):
    from backend.garmin_insight import ai

    captured = {}
    response_text = (
        '{"period_summary":"daily","key_observations":[], '
        '"possible_relationships":["Lien inventé avec un tiers"],'
        '"training_suggestion":"Consolidez les gains sans fatiguer le système nerveux central.", '
        '"general_nutrition_hydration":"Conseil général."}'
    )

    def fake_request(method, url, *, headers=None, json_body=None, timeout=None):
        captured.update(method=method, url=url, body=json_body)
        return {"message": {"content": response_text}}

    monkeypatch.setattr(ai, "_request_json", fake_request)
    result = OllamaProvider().summarize(
        {
            "period": "daily",
            "recovery_state": "good_recovery",
            "observation_period": {"from": "2026-12-11", "through": "2026-12-11"},
            "metrics": [
                {
                    "label": "Sommeil",
                    "value": 7.1,
                    "unit": "h",
                    "personal_baseline": 7.4,
                    "observations": 1,
                }
            ],
            "rule_based_recommendations": [
                {
                    "title": "Garder une marge de récupération",
                    "explanation": "Ajustez l’intensité selon votre ressenti.",
                }
            ],
        },
        model="local-model",
        base_url="http://127.0.0.1:11434",
    )

    assert result.period_summary == (
        "Pour la journée du 2026-12-11, le moteur local indique une récupération proche des "
        "repères personnels. 1 indicateur disponible."
    )
    assert result.possible_relationships == []
    assert result.key_observations == [
        "Sommeil : 7,1 h sur 1 mesure ; référence personnelle 7,4 h (écart −0,3 h)."
    ]
    assert result.training_suggestion == (
        "Garder une marge de récupération — Ajustez l’intensité selon votre ressenti."
    )
    assert captured["url"] == "http://127.0.0.1:11434/api/chat"
    assert captured["body"]["format"]["type"] == "object"


def test_ollama_summary_has_a_local_generation_budget(monkeypatch):
    from backend.garmin_insight import ai

    captured = {}
    response_text = (
        '{"period_summary":"Résumé local.","key_observations":[], '
        '"possible_relationships":[],"training_suggestion":"Adaptez la séance.", '
        '"general_nutrition_hydration":"Conseil général."}'
    )

    def fake_request(method, url, *, headers=None, json_body=None, timeout=None):
        captured.update(method=method, url=url, body=json_body, timeout=timeout)
        return {"message": {"content": response_text}}

    monkeypatch.setattr(ai, "_request_json", fake_request)
    OllamaProvider().summarize(
        {"period": "weekly"}, model="local-model", base_url="http://127.0.0.1:11434"
    )

    assert captured["timeout"] == 180
    assert captured["body"]["options"]["num_predict"] == 320
    assert captured["body"]["think"] is False


def test_ollama_retries_an_invalid_structured_response_once(monkeypatch):
    from backend.garmin_insight import ai

    calls = []
    valid_json = (
        '{"period_summary":"Résumé local.","key_observations":[], '
        '"possible_relationships":[],"training_suggestion":"Séance adaptée.", '
        '"general_nutrition_hydration":"Conseil général."}'
    )

    def fake_request(method, url, *, headers=None, json_body=None, timeout=None):
        calls.append(json_body)
        content = "réponse incomplète" if len(calls) == 1 else valid_json
        return {"message": {"content": content}}

    monkeypatch.setattr(ai, "_request_json", fake_request)
    result = OllamaProvider().summarize(
        {"period": "weekly"}, model="local-model", base_url="http://127.0.0.1:11434"
    )

    assert result.period_summary == (
        "Pour la semaine, le moteur local indique un état de récupération non précisé."
    )
    assert len(calls) == 2
    assert "très concise" in calls[1]["messages"][0]["content"]
    assert calls[1]["options"]["temperature"] == 0.0
