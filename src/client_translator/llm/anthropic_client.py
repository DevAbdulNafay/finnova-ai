"""The Anthropic implementation of ``LLMClient`` (docs/LLM_CONTRACT.md section 1).

The provider is reached only through ``generate_structured``. The contract asks
for forced tool use, but on the current Sonnet/Opus models ``tool_choice`` of
type ``tool``/``any`` returns a 400 (verified against the Anthropic docs for
Milestone 5b, 2026-12). The documented replacement gives the same guarantee: one
schema-valid tool call, obtained with ``tool_choice=auto`` + ``strict=True`` on
the single tool and the prompt's explicit instruction to call it. The caller
validates the returned input with pydantic; a validation failure is a failed
attempt (docs/DECISIONS.md D3). ``temperature`` is not sent (current API versions
reject sampling parameters). ``anthropic`` is imported lazily so hermetic unit
tests never need the package.
"""

from __future__ import annotations

import os
from typing import Any

from .client import ProviderError


class AnthropicClient:
    """Calls the Anthropic Messages API and returns the structured tool input."""

    def __init__(self, *, api_key: str | None = None) -> None:
        import anthropic  # lazy: only live (``-m llm``) paths need the SDK

        self._anthropic = anthropic
        key = api_key or os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise ProviderError("ANTHROPIC_API_KEY is not set")
        self._client = anthropic.Anthropic(api_key=key)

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
        tool = {
            "name": tool_name,
            "description": "Return the memo as structured data.",
            "input_schema": tool_schema,
            "strict": True,
        }
        try:
            response = self._client.with_options(timeout=timeout_s).messages.create(
                model=model,
                max_tokens=max_tokens,
                system=system,
                messages=messages,
                tools=[tool],
                tool_choice={"type": "auto"},
            )
        except self._anthropic.APIError:
            raise ProviderError("Anthropic request failed") from None
        for block in response.content:
            if getattr(block, "type", None) == "tool_use" and block.name == tool_name:
                return dict(block.input)
        # No tool call (e.g. a refusal): return an empty dict so the caller's
        # MemoDraft validation raises ValidationError and the loop counts it as a
        # failed attempt, rather than crashing the whole narration.
        return {}


__all__ = ["AnthropicClient"]
