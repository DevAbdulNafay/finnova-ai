"""Violation codes for the verifier (docs/LLM_CONTRACT.md section 6).

House style mirrors ``ingest/codes.py``: an ordered tuple of string codes plus
small helper functions, not a Python ``Enum``. ``Violation.code`` is a plain str.
"""

from __future__ import annotations

from client_translator.schema import Violation

# Number-matching outcomes (section 6.2).
MISSING_CITATION = "MISSING_CITATION"
UNKNOWN_ID = "UNKNOWN_ID"
UNKNOWN_NUMBER = "UNKNOWN_NUMBER"
WRONG_ATTRIBUTION = "WRONG_ATTRIBUTION"
# Structural and content checks (section 6.3).
BAD_STRUCTURE = "BAD_STRUCTURE"
FORBIDDEN_CONTENT = "FORBIDDEN_CONTENT"
# P2 (not implemented in M5a): direction-word checks (section 6.3).
DIRECTION_MISMATCH = "DIRECTION_MISMATCH"

CODE_ORDER: tuple[str, ...] = (
    "MISSING_CITATION",
    "UNKNOWN_ID",
    "UNKNOWN_NUMBER",
    "WRONG_ATTRIBUTION",
    "BAD_STRUCTURE",
    "FORBIDDEN_CONTENT",
    "DIRECTION_MISMATCH",
)

_RANK = {code: index for index, code in enumerate(CODE_ORDER)}


def make_violation(code: str, claim_id: str, token: str, excerpt: str) -> Violation:
    """Build a ``Violation``; ``excerpt`` is trimmed to a short window of text."""
    return Violation(code=code, claim_id=claim_id, token=token, excerpt=excerpt.strip())


def sort_violations(violations: list[Violation]) -> list[Violation]:
    """Stable order: by code rank, then claim id, then token."""
    return sorted(
        violations,
        key=lambda v: (_RANK.get(v.code, len(CODE_ORDER)), v.claim_id, v.token),
    )


__all__ = [
    "BAD_STRUCTURE",
    "CODE_ORDER",
    "DIRECTION_MISMATCH",
    "FORBIDDEN_CONTENT",
    "MISSING_CITATION",
    "UNKNOWN_ID",
    "UNKNOWN_NUMBER",
    "WRONG_ATTRIBUTION",
    "make_violation",
    "sort_violations",
]
