"""Extraction table tests for every row of docs/LLM_CONTRACT.md 6.1.

Each row of the spec's table (and the "ignore" list) is pinned here: the parsed
magnitude is always the absolute value, and the unit is carried alongside so a
later unit swap can be caught.
"""

from __future__ import annotations

import pytest

from client_translator.verify.numbers import (
    CURRENCY,
    DAYS,
    PCT,
    PLAIN,
    PP,
    extract_numbers,
)

# (text, [(value, unit, scaled), ...]) — the full token list the extractor returns.
TABLE = [
    ("12", [(12.0, PLAIN, False)]),
    ("3.4", [(3.4, PLAIN, False)]),
    ("12,345", [(12345.0, PLAIN, False)]),
    ("$12,345", [(12345.0, CURRENCY, False)]),
    ("Rs 12,345", [(12345.0, CURRENCY, False)]),
    ("PKR 12,345", [(12345.0, CURRENCY, False)]),
    ("EUR 9", [(9.0, CURRENCY, False)]),
    ("31.2%", [(31.2, PCT, False)]),
    ("$12.3k", [(12300.0, CURRENCY, True)]),
    ("$1.24M", [(1240000.0, CURRENCY, True)]),
    ("5-10", [(5.0, PLAIN, False), (10.0, PLAIN, False)]),
    ("5 to 10", [(5.0, PLAIN, False), (10.0, PLAIN, False)]),
    ("-3.4", [(3.4, PLAIN, False)]),
    ("minus 3.4", [(3.4, PLAIN, False)]),
    ("three", [(3.0, PLAIN, False)]),
    ("twelve", [(12.0, PLAIN, False)]),
    ("half", [(0.5, PLAIN, False)]),
    ("$1,234.56", [(1234.56, CURRENCY, False)]),
    ("3.4 percentage points", [(3.4, PP, False)]),
    ("47 days", [(47.0, DAYS, False)]),
]


@pytest.mark.parametrize(("text", "expected"), TABLE)
def test_extraction_table(text: str, expected: list[tuple[float, str, bool]]) -> None:
    tokens = extract_numbers(text)
    assert [(t.value, t.unit, t.scaled) for t in tokens] == expected


def test_decimal_comma_locale() -> None:
    (token,) = extract_numbers("3,4", decimal_comma=True)
    assert (token.value, token.unit) == (3.4, PLAIN)
    # Without the locale flag "3,4" is not a decimal and not a valid thousands
    # group (one trailing digit), so it reads as two separate numbers.
    assert [t.value for t in extract_numbers("3,4")] == [3.0, 4.0]


def test_ignores_ids_ordinals_years_and_placeholder() -> None:
    assert extract_numbers("see M31 and F01") == []
    assert extract_numbers("the 1st and 2nd item") == []
    # A bare 4-digit year with no figure context is skipped; the $5 is kept.
    kept = extract_numbers("It cost $5 in 2024 and 2025.")
    assert [(t.value, t.unit) for t in kept] == [(5.0, CURRENCY)]
    # The business placeholder never reads as a figure.
    kept = extract_numbers("{{BUSINESS}} earned 5")
    assert [t.value for t in kept] == [5.0]


def test_precision_tracks_last_digit() -> None:
    (whole,) = extract_numbers("31%")
    (tenth,) = extract_numbers("31.2%")
    assert whole.precision == 1.0
    assert tenth.precision == pytest.approx(0.1)
