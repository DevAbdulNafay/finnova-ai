"""A free, OpenAI-compatible ``LLMClient`` backed by Groq (docs/DECISIONS.md).

Groq hosts open-source models (Llama) behind an OpenAI-compatible endpoint, with a
free tier that needs no credit card. It is reached only through
``generate_structured``, like every provider (docs/LLM_CONTRACT.md section 1).

Forced tool use is unreliable on Groq (a 400 "model did not call a tool" on some
models), so the memo is obtained with JSON mode: ``response_format`` of type
``json_object`` plus the schema and a "respond with JSON" instruction in the
system prompt (json_object requires the word "JSON" in the messages). The caller
validates the returned object with ``MemoDraft``; an empty/invalid object is a
failed attempt (docs/DECISIONS.md D3), exactly as for ``AnthropicClient``.

The standard library is used for the HTTP call: ``httpx`` is a dev-only dependency
and no new runtime dependency may enter the core package (AGENTS.md invariant 8).
Only the already-masked narration input is sent; no raw rows or account labels
ever reach the provider.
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

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
# Groq is fronted by Cloudflare, which blocks the default "Python-urllib" agent
# with a 403 (error 1010). A plain, honest client name passes.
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


class GroqClient:
    """Calls Groq's chat completions API and returns the structured memo object."""

    def __init__(self, *, api_key: str | None = None, base_url: str | None = None) -> None:
        self._api_key = api_key
        self._base_url = (base_url or os.environ.get("GROQ_BASE_URL") or DEFAULT_BASE_URL).rstrip(
            "/"
        )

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
        key = self._api_key or os.environ.get("GROQ_API_KEY")
        if not key:
            raise ProviderError("GROQ_API_KEY is not set")

        full_system = system + _JSON_INSTRUCTION + json.dumps(tool_schema, separators=(",", ":"))
        payload: dict[str, Any] = {
            "model": model,
            "messages": [{"role": "system", "content": full_system}, *messages],
            "temperature": 0,
            "max_tokens": max_tokens,
            "response_format": {"type": "json_object"},
            "stream": False,
        }
        # Reasoning models (e.g. openai/gpt-oss-120b) spend completion tokens on
        # internal chain-of-thought before emitting JSON; cap reasoning effort so
        # they stay within the token budget and emit valid JSON (docs/DECISIONS.md).
        if "gpt-oss" in model.lower():
            payload["reasoning_effort"] = "low"

        def _post() -> dict[str, Any]:
            request = urllib.request.Request(  # noqa: S310 (fixed https endpoint)
                f"{self._base_url}/chat/completions",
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
                    # Allow for whole-second reset headers and clock skew.
                    if attempt == 0 and delay + 2 <= min(40, timeout_s):
                        time.sleep(delay + 2)
                        continue
                if error.code == 400 and b"json_validate_failed" in error.read():
                    return {}
                raise ProviderError(
                    f"Groq request failed with HTTP {error.code}", retry_after=delay
                ) from None
            except (OSError, ValueError) as error:
                raise ProviderError("Groq request failed") from error

        content = ""
        choices = body.get("choices") or []
        if choices:
            content = (choices[0].get("message") or {}).get("content") or ""
        if not content.strip():
            return {}
        try:
            parsed = json.loads(_strip_fences(content))
        except json.JSONDecodeError:
            # Model ignored JSON mode: a failed attempt, not a crash.
            return {}
        return parsed if isinstance(parsed, dict) else {}


__all__ = ["DEFAULT_BASE_URL", "GroqClient"]
