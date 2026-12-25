"""Extract numeric tokens from generated text (docs/LLM_CONTRACT.md 6.1).

A single, tested regex pipeline turns prose into ``Token`` objects carrying the
absolute magnitude, a coarse unit, and the displayed precision (the unit of the
last digit) that the matcher uses for its tolerance. Signs are discarded: the
verifier matches magnitudes, and the formatter carries direction separately.

The caller masks structural literals (section 6.4) before calling; this module
additionally masks metric/finding IDs, the business placeholder, and ordinals so
they never register as data figures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# --- unit constants -------------------------------------------------------
CURRENCY = "currency"
PCT = "pct"
PP = "pp"
DAYS = "days"
WEEKS = "weeks"
MONTHS = "months"
PLAIN = "plain"


@dataclass(frozen=True, slots=True)
class Token:
    text: str
    value: float  # absolute magnitude, after any k/M scaling
    unit: str
    precision: float  # unit of the last displayed digit (e.g. 0.1); 1.0 for integers
    scaled: bool  # True when a k/M suffix was applied -> relative tolerance
    start: int
    end: int


# Spans that must never be read as figures.
_ID_RE = re.compile(r"\b[MF]\d{2,3}\b")
_BUSINESS_RE = re.compile(r"\{\{BUSINESS\}\}")
_ORDINAL_RE = re.compile(r"\b\d+(?:st|nd|rd|th)\b", re.IGNORECASE)

# Currency markers recognised regardless of the business's own symbol.
_CUR = r"(?:\$|£|€|₨|Rs\.?|PKR|USD|EUR|GBP)"
# A number body: thousands-grouped, plain decimal, or leading-dot decimal.
_NUM = r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+"

_NUMBER_RE = re.compile(
    rf"""
    (?P<sign>-|\bminus\s+)?\s*
    (?P<cur>{_CUR}\s?)?
    (?P<num>{_NUM})
    (?P<scale>[kKM])?
    (?:
        \s*(?P<pct>%)
      | \s*(?P<pp>percentage\s+points?)
      | \s*(?P<pctword>percent)
      | \s*(?P<days>days?)
      | \s*(?P<weeks>weeks?)
      | \s*(?P<months>months?)
    )?
    """,
    re.VERBOSE | re.IGNORECASE,
)

# Single-word spelled numbers, checked like digits (section 6.1 / 6.4).
_WORD_VALUES: dict[str, float] = {
    "zero": 0.0, "one": 1.0, "two": 2.0, "three": 3.0, "four": 4.0,
    "five": 5.0, "six": 6.0, "seven": 7.0, "eight": 8.0, "nine": 9.0,
    "ten": 10.0, "eleven": 11.0, "twelve": 12.0, "thirteen": 13.0,
    "fourteen": 14.0, "fifteen": 15.0, "sixteen": 16.0, "seventeen": 17.0,
    "eighteen": 18.0, "nineteen": 19.0, "twenty": 20.0, "thirty": 30.0,
    "forty": 40.0, "fifty": 50.0, "sixty": 60.0, "seventy": 70.0,
    "eighty": 80.0, "ninety": 90.0, "hundred": 100.0,
    "half": 0.5, "quarter": 0.25, "third": 1.0 / 3.0,
}  # fmt: skip
_WORD_RE = re.compile(
    r"\b(?:" + "|".join(sorted(_WORD_VALUES, key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


def mask_spans(text: str, pattern: re.Pattern[str]) -> str:
    """Replace every match of ``pattern`` with equal-length spaces (indices stay put)."""
    return pattern.sub(lambda m: " " * (m.end() - m.start()), text)


def _precision(num: str) -> float:
    if "." in num:
        decimals = len(num.split(".", 1)[1])
        return 10.0 ** (-decimals)
    return 1.0


def _is_year(num: str, unit: str, scaled: bool, has_currency: bool) -> bool:
    """A bare 4-digit integer in a plausible year range, with no figure context."""
    if unit != PLAIN or scaled or has_currency:
        return False
    if "." in num or "," in num:
        return False
    return len(num) == 4 and 1900 <= int(num) <= 2100


def extract_numbers(text: str, *, decimal_comma: bool = False) -> list[Token]:
    """Return every numeric token in ``text`` (structural literals already masked)."""
    working = mask_spans(text, _ID_RE)
    working = mask_spans(working, _BUSINESS_RE)
    working = mask_spans(working, _ORDINAL_RE)
    if decimal_comma:
        # Locale decimal comma: "3,4" between digits means 3.4 (section 6.1).
        working = re.sub(r"(?<=\d),(?=\d(?!\d\d))", ".", working)

    tokens: list[Token] = []
    for match in _NUMBER_RE.finditer(working):
        num = match.group("num")
        scale = match.group("scale")
        scaled = scale is not None
        has_currency = match.group("cur") is not None

        if match.group("pct") or match.group("pctword"):
            unit = PCT
        elif match.group("pp"):
            unit = PP
        elif match.group("days"):
            unit = DAYS
        elif match.group("weeks"):
            unit = WEEKS
        elif match.group("months"):
            unit = MONTHS
        elif has_currency:
            unit = CURRENCY
        else:
            unit = PLAIN

        if _is_year(num, unit, scaled, has_currency):
            continue

        value = float(num.replace(",", ""))
        if scale in ("k", "K"):
            value *= 1_000.0
        elif scale == "M":
            value *= 1_000_000.0

        # Trim leading sign/whitespace from the reported token text.
        start = match.start("num")
        if match.group("cur") is not None:
            start = match.start("cur")
        tokens.append(
            Token(
                text=working[start : match.end()].strip(),
                value=abs(value),
                unit=unit,
                precision=_precision(num),
                scaled=scaled,
                start=start,
                end=match.end(),
            )
        )

    for match in _WORD_RE.finditer(working):
        tokens.append(
            Token(
                text=match.group(0),
                value=_WORD_VALUES[match.group(0).lower()],
                unit=PLAIN,
                precision=0.01,
                scaled=False,
                start=match.start(),
                end=match.end(),
            )
        )

    tokens.sort(key=lambda t: t.start)
    return tokens


__all__ = [
    "CURRENCY",
    "DAYS",
    "MONTHS",
    "PCT",
    "PLAIN",
    "PP",
    "WEEKS",
    "Token",
    "extract_numbers",
    "mask_spans",
]
