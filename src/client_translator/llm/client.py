"""LLM provider boundary (docs/LLM_CONTRACT.md section 1)."""

from __future__ import annotations

from typing import Any, Protocol


class ProviderError(RuntimeError):
    """Operational failure, separate from an unverified model draft."""

    def __init__(self, message: str, *, retry_after: int | None = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class LLMClient(Protocol):
    """Provider interface; the only way the core reaches a language model."""

    def generate_structured(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tool_name: str,
        tool_schema: dict[str, Any],
        model: str,
        max_tokens: int,
        timeout_s: float,
    ) -> dict[str, Any]: ...


class FakeClient:
    """Deterministic client for tests and FIXTURE_MODE.

    Returns the queued canned responses in order and records every call. A call
    with no response left is a test bug, so it raises instead of guessing.
    """

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self._responses = list(responses)
        self.calls: list[dict[str, Any]] = []

    def generate_structured(
        self,
        *,
        system: str,
        messages: list[dict[str, Any]],
        tool_name: str,
        tool_schema: dict[str, Any],
        model: str,
        max_tokens: int,
        timeout_s: float,
    ) -> dict[str, Any]:
        self.calls.append(
            {
                "system": system,
                "messages": messages,
                "tool_name": tool_name,
                "tool_schema": tool_schema,
                "model": model,
                "max_tokens": max_tokens,
                "timeout_s": timeout_s,
            }
        )
        if not self._responses:
            raise RuntimeError("FakeClient has no canned response left")
        return self._responses.pop(0)
