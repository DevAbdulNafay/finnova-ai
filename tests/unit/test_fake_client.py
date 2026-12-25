"""The fake provider returns canned structured output and records calls."""

from __future__ import annotations

import pytest

from client_translator.llm.client import FakeClient


def _call(client: FakeClient, model: str = "test-model") -> dict[str, object]:
    return client.generate_structured(
        system="system prompt",
        messages=[{"role": "user", "content": "hi"}],
        tool_name="write_memo",
        tool_schema={"type": "object"},
        model=model,
        max_tokens=1024,
        timeout_s=10.0,
    )


def test_returns_queued_responses_in_order() -> None:
    client = FakeClient([{"first": True}, {"second": True}])
    assert _call(client) == {"first": True}
    assert _call(client) == {"second": True}


def test_records_every_call_argument() -> None:
    client = FakeClient([{}])
    _call(client, model="claude-test")
    recorded = client.calls[0]
    assert recorded["model"] == "claude-test"
    assert recorded["tool_name"] == "write_memo"
    assert recorded["messages"] == [{"role": "user", "content": "hi"}]
    assert recorded["timeout_s"] == 10.0


def test_raises_when_responses_run_out() -> None:
    client = FakeClient([])
    with pytest.raises(RuntimeError):
        _call(client)
