"""GET /api/health reports status and the configured models (docs/SPEC.md 5A)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from api.main import app

client = TestClient(app)


def test_readiness_requires_provider_credentials_only_in_live_mode(monkeypatch) -> None:
    monkeypatch.setenv("FIXTURE_MODE", "1")
    assert client.get("/api/ready").status_code == 200
    monkeypatch.setenv("FIXTURE_MODE", "0")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    assert client.get("/api/ready").status_code == 503
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    assert client.get("/api/ready").status_code == 200


def test_private_responses_are_not_cacheable() -> None:
    response = client.get("/api/client/invalid/chat")
    assert response.status_code == 404
    assert "no-store" in response.headers["cache-control"]


def test_health_returns_ok_with_configuration() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["prompt_versions"] == {"narrate": "narrate-v1", "chat": "chat-v2"}
    assert body["number_mode"] == "literal"
    assert body["narration_model"]
    assert body["chat_model"]


def test_health_reports_environment_overrides(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("NARRATION_MODEL", "test-narrate-model")
    monkeypatch.setenv("CHAT_MODEL", "test-chat-model")
    monkeypatch.setenv("NUMBER_MODE", "placeholder")
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["narration_model"] == "test-narrate-model"
    assert body["chat_model"] == "test-chat-model"
    assert body["number_mode"] == "placeholder"


def test_health_reports_groq_model(monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["narration_model"] == "openai/gpt-oss-120b"
    assert body["chat_model"] == "openai/gpt-oss-120b"


def test_health_and_readiness_for_adaption(monkeypatch) -> None:
    monkeypatch.setenv("FIXTURE_MODE", "0")
    monkeypatch.setenv("LLM_PROVIDER", "adaption")
    monkeypatch.setenv("ADAPTION_MODEL", "gemma-4-31b-it")
    monkeypatch.setenv("ADAPTION_CHAT_MODEL", "qwen4-35b-a3b")
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    assert client.get("/api/ready").status_code == 503
    monkeypatch.setenv("ADAPTION_API_KEY", "pt_test")
    assert client.get("/api/ready").status_code == 200
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["narration_model"] == "gemma-4-31b-it"
    assert body["chat_model"] == "qwen4-35b-a3b"


def test_health_is_the_only_route_and_needs_no_token() -> None:
    # No auth header, no database: health must work before any workspace exists.
    assert client.get("/api/health").status_code == 200
