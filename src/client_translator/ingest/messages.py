"""Plain-language validation messages.

All product copy lives in ``config/copy_en.yaml`` (AGENTS.md). Messages are
formatted at issue-creation time, so a stored ``ValidationReport`` already holds
the final text and the web app never builds a sentence.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "copy_en.yaml"


@lru_cache(maxsize=1)
def _load() -> dict[str, str]:
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    block = data.get("validation")
    if not isinstance(block, dict) or not block:
        raise RuntimeError("config/copy_en.yaml has no validation messages")
    return {str(key): str(value) for key, value in block.items()}


def templates() -> dict[str, str]:
    return dict(_load())


def render(key: str, **fields: object) -> str:
    try:
        template = _load()[key]
    except KeyError as exc:
        raise KeyError(f"no validation message named {key!r}") from exc
    return template.format(**fields)
