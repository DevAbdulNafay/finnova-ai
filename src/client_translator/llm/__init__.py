"""LLM boundary: provider client, narration, chat and prompt files."""

from .chat import (
    ChatCopy,
    ChatOutcome,
    ChatRules,
    build_chat_input,
    chat,
    exceeds_length,
    load_chat_copy,
    load_chat_rules,
    pre_gate,
)
from .client import FakeClient, LLMClient
from .fixtures import memo_to_draft, template_chat_answer, template_memo_draft
from .narrate import FallbackCopy, NarrationOutcome, load_fallback_copy, narrate
from .settings import (
    ChatSettings,
    NarrationSettings,
    load_chat_settings,
    load_narration_settings,
)
from .versions import CHAT_PROMPT_VERSION, NARRATE_PROMPT_VERSION


def build_live_client(provider: str, *, api_key: str | None = None) -> LLMClient:
    """Return the configured real provider client (never the fixture client).

    Imports are local so that choosing Groq never needs the ``anthropic`` package
    and vice versa.
    """
    if provider == "adaption":
        from .adaption_client import AdaptionClient

        return AdaptionClient(api_key=api_key)
    if provider == "groq":
        from .groq_client import GroqClient

        return GroqClient(api_key=api_key)
    if provider == "anthropic":
        from .anthropic_client import AnthropicClient

        return AnthropicClient(api_key=api_key)
    raise ValueError(f"unknown LLM provider: {provider!r}")


__all__ = [
    "CHAT_PROMPT_VERSION",
    "NARRATE_PROMPT_VERSION",
    "ChatCopy",
    "ChatOutcome",
    "ChatRules",
    "ChatSettings",
    "FakeClient",
    "FallbackCopy",
    "LLMClient",
    "NarrationOutcome",
    "NarrationSettings",
    "build_chat_input",
    "build_live_client",
    "chat",
    "exceeds_length",
    "load_chat_copy",
    "load_chat_rules",
    "load_chat_settings",
    "load_fallback_copy",
    "load_narration_settings",
    "memo_to_draft",
    "narrate",
    "pre_gate",
    "template_chat_answer",
    "template_memo_draft",
]
