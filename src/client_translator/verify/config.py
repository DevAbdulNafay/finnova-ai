"""Load and compile the verifier's config (docs/LLM_CONTRACT.md 6.3, 6.4).

``forbidden_terms.yaml`` is a word-boundary term list; ``structural_literals.yaml``
is a list of phrase patterns whose spans are masked out before number extraction
so that "last 3 months" or "two things" never count as a data figure.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
FORBIDDEN_PATH = CONFIG_DIR / "forbidden_terms.yaml"
STRUCTURAL_PATH = CONFIG_DIR / "structural_literals.yaml"


@dataclass(frozen=True, slots=True)
class VerifierConfig:
    forbidden: re.Pattern[str] | None
    structural: re.Pattern[str] | None


def _compile_terms(terms: list[str]) -> re.Pattern[str] | None:
    cleaned = [re.escape(term.strip()) for term in terms if term and term.strip()]
    if not cleaned:
        return None
    # Collapse the escaped single space so "fire staff" tolerates runs of spaces.
    parts = [part.replace(r"\ ", r"\s+") for part in cleaned]
    return re.compile(r"\b(?:" + "|".join(parts) + r")\b", re.IGNORECASE)


def _compile_patterns(patterns: list[str]) -> re.Pattern[str] | None:
    cleaned = []
    for pattern in patterns:
        text = (pattern or "").strip()
        if text:
            cleaned.append(re.escape(text).replace(r"\ ", r"\s+"))
    if not cleaned:
        return None
    return re.compile(r"\b(?:" + "|".join(cleaned) + r")\b", re.IGNORECASE)


@lru_cache(maxsize=8)
def _load(forbidden: Path, structural: Path) -> VerifierConfig:
    forbidden_data = yaml.safe_load(forbidden.read_text(encoding="utf-8")) or {}
    structural_data = yaml.safe_load(structural.read_text(encoding="utf-8")) or {}
    return VerifierConfig(
        forbidden=_compile_terms(list(forbidden_data.get("terms", []))),
        structural=_compile_patterns(list(structural_data.get("patterns", []))),
    )


def load_verifier_config(
    *,
    forbidden_path: Path | str | None = None,
    structural_path: Path | str | None = None,
) -> VerifierConfig:
    forbidden = Path(forbidden_path) if forbidden_path is not None else FORBIDDEN_PATH
    structural = Path(structural_path) if structural_path is not None else STRUCTURAL_PATH
    return _load(forbidden.resolve(), structural.resolve())


__all__ = ["VerifierConfig", "load_verifier_config"]
