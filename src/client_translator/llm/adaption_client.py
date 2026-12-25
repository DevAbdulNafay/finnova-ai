"""An ``LLMClient`` backed by Adaption Labs' Responses API.

Calls ``POST /api/v1/responses`` at ``https://api.prod.adaptionlabs.ai/api/v1``
using the standard library only (AGENTS.md invariant 8: no new core runtime
dependencies). Structured output is requested via ``text.format = json_object``
plus the injected JSON schema, matching ``GroqClient``.

Client follow-up chat (``answer_question``) enables Adaption's ``agentic_memory``
feature by default (toggleable with ``ADAPTION_AGENTIC_MEMORY=0``), while
one-shot memo narration (``write_memo``) keeps ``agentic_memory`` off so
different businesses never share memory state. Only already-masked inputs leave
the process.
"""

from __future__ import annotations

import json
import math
import os
import time
import urllib.error
import urllib.request
from typing import Any

from .client import ProviderError
from .schemas import ANSWER_TOOL_NAME

DEFAULT_BASE_URL = "https://api.prod.adaptionlabs.ai/api/v1"
_USER_AGENT = "client-translator/0.1"

_JSON_INSTRUCTION = (
    "\n\nRespond with a single JSON object that matches this JSON schema exactly. "
    "Output only the JSON object: no prose, no explanation, no markdown code fences.\n\n"
    "JSON schema:\n"
)


def _strip_fences(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        stripped = stripped.split("\n", 1)[-1] if "\n" in stripped else ""
        if stripped.endswith("```"):
            stripped = stripped[: -len("```")]
    return stripped.strip()


def _extract_text(body: dict[str, Any]) -> str:
    """Read assistant message text from a Responses API payload, skipping reasoning."""
    parts: list[str] = []
    for item in body.get("output") or []:
        if not isinstance(item, dict) or item.get("type") != "message":
            continue
        for block in item.get("content") or []:
            if isinstance(block, dict) and block.get("type") in (None, "output_text", "text"):
                text = block.get("text")
                if isinstance(text, str) and text:
                    parts.append(text)
    if parts:
        return "".join(parts)
    output_text = body.get("output_text")
    return output_text if isinstance(output_text, str) else ""


class AdaptionClient:
    """Calls Adaption Labs' Responses API and returns the structured JSON object."""

    def __init__(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        agentic_memory: bool | None = None,
    ) -> None:
        self._api_key = api_key
        self._base_url = (
            base_url or os.environ.get("ADAPTION_BASE_URL") or DEFAULT_BASE_URL
        ).rstrip("/")
        self._agentic_memory = agentic_memory

    def _use_agentic_memory(self, tool_name: str) -> bool:
        if self._agentic_memory is not None:
            return self._agentic_memory
        env_enabled = os.environ.get("ADAPTION_AGENTIC_MEMORY", "1").strip() != "0"
        return env_enabled and tool_name == ANSWER_TOOL_NAME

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
        key = self._api_key or os.environ.get("ADAPTION_API_KEY")
        if not key:
            raise ProviderError("ADAPTION_API_KEY is not set")

        full_system = system + _JSON_INSTRUCTION + json.dumps(tool_schema, separators=(",", ":"))
        payload: dict[str, Any] = {
            "model": model,
            "instructions": full_system,
            "input": messages,
            "temperature": 0,
            "max_output_tokens": max_tokens,
            "text": {"format": {"type": "json_object"}},
            "agentic_memory": self._use_agentic_memory(tool_name),
        }

        def _post() -> dict[str, Any]:
            request = urllib.request.Request(  # noqa: S310 (fixed https endpoint)
                f"{self._base_url}/responses",
                data=json.dumps(payload).encode("utf-8"),
                method="POST",
                headers={
                    "Authorization": f"Bearer {key}",
                    "Content-Type": "application/json",
                    "User-Agent": _USER_AGENT,
                },
            )
            with urllib.request.urlopen(request, timeout=timeout_s) as response:  # noqa: S310
                return json.loads(response.read().decode("utf-8"))

        for attempt in range(2):
            try:
                body = _post()
                break
            except urllib.error.HTTPError as error:
                delay = None
                if error.code == 429:
                    try:
                        delay = max(1, math.ceil(float(error.headers.get("retry-after", "60"))))
                    except (ValueError, OverflowError, TypeError, AttributeError):
                        delay = 60
                    if attempt == 0 and delay + 2 <= min(40, timeout_s):
                        time.sleep(delay + 2)
                        continue
                raise ProviderError(
                    f"Adaption request failed with HTTP {error.code}", retry_after=delay
                ) from None
            except (OSError, ValueError) as error:
                raise ProviderError("Adaption request failed") from error

        content = _extract_text(body)
        if not content.strip():
            return {}
        try:
            parsed = json.loads(_strip_fences(content))
        except json.JSONDecodeError:
            return {}
        return parsed if isinstance(parsed, dict) else {}


__all__ = ["DEFAULT_BASE_URL", "AdaptionClient"]
