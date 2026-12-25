"""The narration tool schema and the draft model it maps to (docs/LLM_CONTRACT.md section 4).

``write_memo_tool_schema`` is the tool ``input_schema`` the model fills. It is the
section-4 schema with the ``claim`` definition inlined (no ``$ref``/``$defs``) so it
is compatible with strict tool use. ``MemoDraft`` validates the returned tool input;
a validation failure counts as a failed attempt (docs/DECISIONS.md D3).
"""

from __future__ import annotations

from pathlib import Path

from pydantic import Field

from client_translator.schema import ChatStatus, SchemaModel

WRITE_MEMO_TOOL_NAME = "write_memo"
ANSWER_TOOL_NAME = "answer"

PROMPTS_DIR = Path(__file__).resolve().parent / "prompts"


def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def write_memo_tool_schema() -> dict:
    claim = {
        "type": "object",
        "additionalProperties": False,
        "required": ["text", "finding_ids", "metric_ids"],
        "properties": {
            "text": {"type": "string"},
            "finding_ids": {"type": "array", "items": {"type": "string"}},
            "metric_ids": {"type": "array", "items": {"type": "string"}},
        },
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["headline", "leaks", "cash_outlook", "actions"],
        "properties": {
            "headline": claim,
            "leaks": {"type": "array", "maxItems": 3, "items": claim},
            "cash_outlook": claim,
            "actions": {"type": "array", "minItems": 2, "maxItems": 2, "items": claim},
            "going_well": claim,
        },
    }


class ClaimDraft(SchemaModel):
    text: str
    finding_ids: list[str] = Field(default_factory=list)
    metric_ids: list[str] = Field(default_factory=list)


class MemoDraft(SchemaModel):
    headline: ClaimDraft
    leaks: list[ClaimDraft] = Field(default_factory=list, max_length=3)
    cash_outlook: ClaimDraft
    actions: list[ClaimDraft] = Field(min_length=2, max_length=2)
    going_well: ClaimDraft | None = None


def answer_tool_schema() -> dict:
    """The ``answer`` tool input schema for client chat (docs/LLM_CONTRACT.md 8.3)."""
    return {
        "type": "object",
        "additionalProperties": False,
        "required": ["status", "text", "metric_ids", "finding_ids"],
        "properties": {
            "status": {"type": "string", "enum": ["answered", "out_of_scope", "blocked"]},
            "text": {"type": "string"},
            "metric_ids": {"type": "array", "items": {"type": "string"}},
            "finding_ids": {"type": "array", "items": {"type": "string"}},
        },
    }


class ChatDraft(SchemaModel):
    """Validates the ``answer`` tool input; a failure counts as a failed attempt."""

    status: ChatStatus
    text: str
    metric_ids: list[str] = Field(default_factory=list)
    finding_ids: list[str] = Field(default_factory=list)


__all__ = [
    "ANSWER_TOOL_NAME",
    "WRITE_MEMO_TOOL_NAME",
    "ChatDraft",
    "ClaimDraft",
    "MemoDraft",
    "answer_tool_schema",
    "load_prompt",
    "write_memo_tool_schema",
]
