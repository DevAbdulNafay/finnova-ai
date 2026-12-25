"""Business-name masking (AGENTS.md invariant 2, docs/LLM_CONTRACT.md section 2).

The language model never sees the real business name. The narration input is
built from aggregated metrics and findings, which already carry no business
name; ``mask_text`` is the defensive belt-and-braces used wherever free text
might carry it (and reused by chat in Milestone 7).
"""

from __future__ import annotations

import re

PLACEHOLDER = "{{BUSINESS}}"


def mask_text(text: str, business_name: str | None) -> str:
    """Replace every case-insensitive, word-bounded occurrence of the name.

    A blank or whitespace-only name is a no-op, so a business with no name can
    never collapse the whole text into placeholders.
    """
    if not business_name or not business_name.strip():
        return text
    pattern = re.compile(rf"\b{re.escape(business_name.strip())}\b", re.IGNORECASE)
    return pattern.sub(PLACEHOLDER, text)


__all__ = ["PLACEHOLDER", "mask_text"]
