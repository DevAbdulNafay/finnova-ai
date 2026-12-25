"""Offline tests for GroqClient: request shape and response parsing (no network)."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

import pytest

from client_translator.llm.client import ProviderError
from client_translator.llm.groq_client import GroqClient
from client_translator.llm.schemas import WRITE_MEMO_TOOL_NAME, write_memo_tool_schema

MEMO = {
    "headline": {"text": "Head", "finding_ids": ["F01"], "metric_ids": ["M90"]},
    "leaks": [],
    "cash_outlook": {"text": "Cash", "finding_ids": ["F01"], "metric_ids": []},
    "actions": [
        {"text": "Do a", "finding_ids": ["F01"], "metric_ids": []},
        {"text": "Do b", "finding_ids": ["F03"], "metric_ids": []},
    ],
}


class _Resp:
    def __init__(self, raw: str) -> None:
        self._raw = raw.encode("utf-8")

    def read(self) -> bytes:
        return self._raw

    def __enter__(self) -> _Resp:
        return self

    def __exit__(self, *_: object) -> bool:
        return False


def _install(monkeypatch: pytest.MonkeyPatch, captured: dict[str, Any], content: str) -> None:
    body = json.dumps({"choices": [{"message": {"content": content}}]})

    def fake_urlopen(request: Any, timeout: float | None = None) -> _Resp:
        captured["request"] = request
        captured["timeout"] = timeout
        return _Resp(body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def _call(client: GroqClient) -> dict[str, Any]:
    return client.generate_structured(
        system="SYSTEM PROMPT",
        messages=[{"role": "user", "content": "USER PROMPT"}],
        tool_name=WRITE_MEMO_TOOL_NAME,
        tool_schema=write_memo_tool_schema(),
        model="test-model",
        max_tokens=1234,
        timeout_s=9.0,
    )


def test_request_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, json.dumps(MEMO))
    client = GroqClient(api_key="testkey")

    result = _call(client)
    assert result == MEMO

    request = captured["request"]
    assert request.full_url.endswith("/chat/completions")
    assert request.get_header("Authorization") == "Bearer testkey"
    assert captured["timeout"] == 9.0

    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "test-model"
    assert body["max_tokens"] == 1234
    assert body["response_format"] == {"type": "json_object"}
    assert body["messages"][0]["role"] == "system"
    system_content = body["messages"][0]["content"]
    assert system_content.startswith("SYSTEM PROMPT")
    assert "JSON schema:" in system_content  # json_object needs "JSON" in the prompt
    assert '"headline"' in system_content  # the memo schema is injected
    assert body["messages"][1] == {"role": "user", "content": "USER PROMPT"}


def test_empty_content_returns_empty_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, "   ")
    assert _call(GroqClient(api_key="k")) == {}


def test_non_json_content_returns_empty_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, "Sorry, I cannot help with that.")
    assert _call(GroqClient(api_key="k")) == {}


def test_fenced_json_is_parsed(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    fenced = "```json\n" + json.dumps(MEMO) + "\n```"
    _install(monkeypatch, captured, fenced)
    assert _call(GroqClient(api_key="k")) == MEMO


def test_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="GROQ_API_KEY"):
        _call(GroqClient())


def test_provider_throttle_is_retryable(monkeypatch: pytest.MonkeyPatch) -> None:
    def limited(*args, **kwargs):
        raise urllib.error.HTTPError("url", 429, "slow down", {"retry-after": "23.5"}, None)

    monkeypatch.setattr(urllib.request, "urlopen", limited)
    with pytest.raises(ProviderError) as error:
        _call(GroqClient(api_key="k"))
    assert error.value.retry_after == 24


def test_gpt_oss_sets_low_reasoning_effort(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, json.dumps(MEMO))
    client = GroqClient(api_key="testkey")
    result = client.generate_structured(
        system="SYSTEM PROMPT",
        messages=[{"role": "user", "content": "USER PROMPT"}],
        tool_name=WRITE_MEMO_TOOL_NAME,
        tool_schema=write_memo_tool_schema(),
        model="openai/gpt-oss-120b",
        max_tokens=2048,
        timeout_s=9.0,
    )
    assert result == MEMO
    body = json.loads(captured["request"].data.decode("utf-8"))
    assert body["reasoning_effort"] == "low"
