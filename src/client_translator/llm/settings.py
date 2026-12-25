"""LLM settings read from the environment (docs/LLM_CONTRACT.md section 1).

Core never imports ``api/`` (AGENTS.md invariant 8), so this reads ``os.environ``
directly, mirroring ``metrics/settings.py``. Model names live in env vars; the
defaults are the current Sonnet-class model for narration (docs/DECISIONS.md D2).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from client_translator.schema import NumberMode

# Checked against the Anthropic docs for Milestone 5b (claude-api skill, 2026-12):
# narration uses a Sonnet-class model. Override with NARRATION_MODEL.
DEFAULT_NARRATION_MODEL = "claude-sonnet-5-5"
# Chat uses a smaller, faster model (docs/SPEC.md section 10). Override with CHAT_MODEL.
DEFAULT_CHAT_MODEL = "claude-haiku-5-5"
# Groq's free tier hosts open-source models; Qwen3 returns clean JSON without the
# hidden "reasoning" token spend that makes the GPT-OSS models overrun a small
# budget (docs/DECISIONS.md). Override with GROQ_MODEL; ids and limits are at
# console.groq.com/settings/limits (the free list changes).
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_ADAPTION_MODEL = "gemma-4-31b-it"
DEFAULT_PROVIDER = "anthropic"
DEFAULT_MAX_TOKENS = 4096
DEFAULT_TIMEOUT_S = 60.0
DEFAULT_MAX_RETRIES = 2


@dataclass(frozen=True, slots=True)
class NarrationSettings:
    model: str
    number_mode: NumberMode
    max_tokens: int
    timeout_s: float
    max_retries: int
    provider: str = DEFAULT_PROVIDER


@dataclass(frozen=True, slots=True)
class ChatSettings:
    model: str
    max_tokens: int
    timeout_s: float
    max_retries: int
    provider: str = DEFAULT_PROVIDER


def _number_mode(raw: str | None) -> NumberMode:
    return "placeholder" if (raw or "").strip().lower() == "placeholder" else "literal"


def _provider(raw: str | None) -> str:
    value = (raw or "").strip().lower()
    return value or DEFAULT_PROVIDER


def _model_for(provider: str) -> str:
    if provider == "adaption":
        return (
            os.environ.get("ADAPTION_MODEL", DEFAULT_ADAPTION_MODEL).strip()
            or DEFAULT_ADAPTION_MODEL
        )
    if provider == "groq":
        return os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    model = os.environ.get("NARRATION_MODEL", DEFAULT_NARRATION_MODEL).strip()
    return model or DEFAULT_NARRATION_MODEL


def _chat_model_for(provider: str) -> str:
    if provider == "adaption":
        return (
            os.environ.get("ADAPTION_CHAT_MODEL", "").strip()
            or os.environ.get("ADAPTION_MODEL", DEFAULT_ADAPTION_MODEL).strip()
            or DEFAULT_ADAPTION_MODEL
        )
    # Groq hosts one model id for both roles; a separate CHAT_MODEL would need a
    # second free model, so reuse GROQ_MODEL there (docs/DECISIONS.md).
    if provider == "groq":
        return os.environ.get("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
    model = os.environ.get("CHAT_MODEL", DEFAULT_CHAT_MODEL).strip()
    return model or DEFAULT_CHAT_MODEL


def load_narration_settings() -> NarrationSettings:
    provider = _provider(os.environ.get("LLM_PROVIDER"))
    default_max = 2048 if provider == "groq" else DEFAULT_MAX_TOKENS
    return NarrationSettings(
        model=_model_for(provider),
        number_mode=_number_mode(os.environ.get("NUMBER_MODE")),
        max_tokens=int(os.environ.get("LLM_MAX_TOKENS", default_max)),
        timeout_s=float(os.environ.get("LLM_TIMEOUT_S", DEFAULT_TIMEOUT_S)),
        max_retries=int(os.environ.get("LLM_MAX_RETRIES", DEFAULT_MAX_RETRIES)),
        provider=provider,
    )


def load_chat_settings() -> ChatSettings:
    provider = _provider(os.environ.get("LLM_PROVIDER"))
    return ChatSettings(
        model=_chat_model_for(provider),
        max_tokens=int(os.environ.get("CHAT_MAX_TOKENS", DEFAULT_MAX_TOKENS)),
        timeout_s=float(os.environ.get("LLM_TIMEOUT_S", DEFAULT_TIMEOUT_S)),
        # Chat regenerates at most once on a verification failure (section 8.4).
        max_retries=int(os.environ.get("CHAT_MAX_RETRIES", "1")),
        provider=provider,
    )


__all__ = [
    "DEFAULT_ADAPTION_MODEL",
    "DEFAULT_CHAT_MODEL",
    "DEFAULT_GROQ_MODEL",
    "DEFAULT_MAX_RETRIES",
    "DEFAULT_MAX_TOKENS",
    "DEFAULT_NARRATION_MODEL",
    "DEFAULT_PROVIDER",
    "DEFAULT_TIMEOUT_S",
    "ChatSettings",
    "NarrationSettings",
    "load_chat_settings",
    "load_narration_settings",
]
