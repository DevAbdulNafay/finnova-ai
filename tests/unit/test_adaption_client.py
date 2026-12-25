"""Offline tests for AdaptionClient: Responses API shape, agentic_memory, and parsing."""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

import pytest

from client_translator.llm import build_live_client
from client_translator.llm.adaption_client import AdaptionClient
from client_translator.llm.client import ProviderError
from client_translator.llm.schemas import (
    ANSWER_TOOL_NAME,
    WRITE_MEMO_TOOL_NAME,
    answer_tool_schema,
    write_memo_tool_schema,
)

MEMO = {
    "headline": {"text": "Head", "finding_ids": ["F01"], "metric_ids": ["M90"]},
    "leaks": [],
    "cash_outlook": {"text": "Cash", "finding_ids": ["F01"], "metric_ids": []},
    "actions": [
        {"text": "Do a", "finding_ids": ["F01"], "metric_ids": []},
        {"text": "Do b", "finding_ids": ["F03"], "metric_ids": []},
    ],
}

CHAT_REPLY = {
    "status": "answered",
    "text": "Cash ended at $12,000.",
    "metric_ids": ["M90"],
    "finding_ids": [],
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


def _install(
    monkeypatch: pytest.MonkeyPatch,
    captured: dict[str, Any],
    payload: dict[str, Any],
) -> None:
    body = json.dumps(payload)

    def fake_urlopen(request: Any, timeout: float | None = None) -> _Resp:
        captured["request"] = request
        captured["timeout"] = timeout
        return _Resp(body)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)


def _message_response(text: str, *, include_reasoning: bool = False) -> dict[str, Any]:
    output: list[dict[str, Any]] = []
    if include_reasoning:
        output.append(
            {
                "id": "rs_1",
                "type": "reasoning",
                "content": [{"type": "reasoning_text", "text": "thinking..."}],
            }
        )
    output.append(
        {
            "id": "msg_1",
            "type": "message",
            "content": [{"type": "output_text", "text": text}],
        }
    )
    return {"id": "resp_1", "object": "response", "output": output}


def test_narration_request_shape_disables_agentic_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, _message_response(json.dumps(MEMO)))
    client = AdaptionClient(api_key="pt_test")

    result = client.generate_structured(
        system="SYSTEM PROMPT",
        messages=[{"role": "user", "content": "USER PROMPT"}],
        tool_name=WRITE_MEMO_TOOL_NAME,
        tool_schema=write_memo_tool_schema(),
        model="gemma-4-31b-it",
        max_tokens=2048,
        timeout_s=15.0,
    )
    assert result == MEMO

    request = captured["request"]
    assert request.full_url == "https://api.prod.adaptionlabs.ai/api/v1/responses"
    assert request.get_header("Authorization") == "Bearer pt_test"
    assert captured["timeout"] == 15.0

    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "gemma-4-31b-it"
    assert body["max_output_tokens"] == 2048
    assert body["text"] == {"format": {"type": "json_object"}}
    assert body["agentic_memory"] is False
    assert body["instructions"].startswith("SYSTEM PROMPT")
    assert '"headline"' in body["instructions"]
    assert body["input"] == [{"role": "user", "content": "USER PROMPT"}]


def test_chat_request_enables_agentic_memory_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, _message_response(json.dumps(CHAT_REPLY)))
    monkeypatch.delenv("ADAPTION_AGENTIC_MEMORY", raising=False)
    client = AdaptionClient(api_key="pt_test")

    result = client.generate_structured(
        system="CHAT SYSTEM",
        messages=[{"role": "user", "content": "How much cash?"}],
        tool_name=ANSWER_TOOL_NAME,
        tool_schema=answer_tool_schema(),
        model="gemma-4-31b-it",
        max_tokens=1024,
        timeout_s=12.0,
    )
    assert result == CHAT_REPLY
    body = json.loads(captured["request"].data.decode("utf-8"))
    assert body["agentic_memory"] is True


def test_chat_agentic_memory_can_be_disabled_via_env(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, _message_response(json.dumps(CHAT_REPLY)))
    monkeypatch.setenv("ADAPTION_AGENTIC_MEMORY", "0")
    client = AdaptionClient(api_key="pt_test")

    client.generate_structured(
        system="CHAT SYSTEM",
        messages=[{"role": "user", "content": "How much cash?"}],
        tool_name=ANSWER_TOOL_NAME,
        tool_schema=answer_tool_schema(),
        model="gemma-4-31b-it",
        max_tokens=1024,
        timeout_s=12.0,
    )
    body = json.loads(captured["request"].data.decode("utf-8"))
    assert body["agentic_memory"] is False


def test_skips_reasoning_blocks_and_parses_fenced_json(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    fenced = "```json\n" + json.dumps(MEMO) + "\n```"
    _install(monkeypatch, captured, _message_response(fenced, include_reasoning=True))
    client = AdaptionClient(api_key="pt_test")

    result = client.generate_structured(
        system="SYSTEM",
        messages=[{"role": "user", "content": "USER"}],
        tool_name=WRITE_MEMO_TOOL_NAME,
        tool_schema=write_memo_tool_schema(),
        model="qwen4-35b-a3b",
        max_tokens=2048,
        timeout_s=10.0,
    )
    assert result == MEMO


def test_non_json_or_empty_returns_empty_dict(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}
    _install(monkeypatch, captured, _message_response("not json"))
    client = AdaptionClient(api_key="pt_test")
    assert (
        client.generate_structured(
            system="S",
            messages=[{"role": "user", "content": "U"}],
            tool_name=WRITE_MEMO_TOOL_NAME,
            tool_schema=write_memo_tool_schema(),
            model="gemma-4-31b-it",
            max_tokens=512,
            timeout_s=5.0,
        )
        == {}
    )


def test_missing_key_raises(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ADAPTION_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="ADAPTION_API_KEY"):
        AdaptionClient().generate_structured(
            system="S",
            messages=[{"role": "user", "content": "U"}],
            tool_name=WRITE_MEMO_TOOL_NAME,
            tool_schema=write_memo_tool_schema(),
            model="gemma-4-31b-it",
            max_tokens=512,
            timeout_s=5.0,
        )


def test_provider_throttle_is_retryable(monkeypatch: pytest.MonkeyPatch) -> None:
    def limited(*args: Any, **kwargs: Any) -> Any:
        raise urllib.error.HTTPError("url", 429, "slow down", {"retry-after": "19.2"}, None)

    monkeypatch.setattr(urllib.request, "urlopen", limited)
    with pytest.raises(ProviderError) as error:
        AdaptionClient(api_key="pt_test").generate_structured(
            system="S",
            messages=[{"role": "user", "content": "U"}],
            tool_name=WRITE_MEMO_TOOL_NAME,
            tool_schema=write_memo_tool_schema(),
            model="gemma-4-31b-it",
            max_tokens=512,
            timeout_s=5.0,
        )
    assert error.value.retry_after == 20


def test_build_live_client_returns_adaption() -> None:
    assert isinstance(build_live_client("adaption", api_key="pt_test"), AdaptionClient)
