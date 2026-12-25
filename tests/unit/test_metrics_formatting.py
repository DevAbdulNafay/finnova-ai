"""Formatting tests for every unit and the rounding boundaries (METRICS doc, section 4)."""

from __future__ import annotations

import pytest

from client_translator.metrics.formatting import format_metric


def currency(value: float) -> str:
    return format_metric("currency", value, currency_symbol="$").display


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (12_345, "$12,345"),
        (0, "$0"),
        (999, "$999"),
        (1_240_000, "$1.24M"),
        (999.5, "$1,000"),
        (999_499.4, "$999,499"),
        (999_999.5, "$1.00M"),
        (1_000_000, "$1.00M"),
        (-1_234, "-$1,234"),
        (-1_240_000, "-$1.24M"),
        (-0.4, "$0"),
    ],
)
def test_currency(value: float, expected: str) -> None:
    assert currency(value) == expected


@pytest.mark.parametrize(
    ("unit", "value", "expected"),
    [
        ("pct", 31.24, "31.2%"),
        ("pct", 0.05, "0.1%"),
        ("pct", 0.04, "0.0%"),
        ("pct", -3.44, "-3.4%"),
        ("pp", 3.44, "3.4 percentage points"),
        ("pp", -0.05, "-0.1 percentage points"),
        ("days", 41.4, "41 days"),
        ("days", 42.857, "43 days"),
        ("days", 999.5, "1000 days"),
        ("weeks", 5.5, "5.5 weeks"),
        ("weeks", 3.714, "3.7 weeks"),
        ("months", 2.84, "2.8 months"),
        ("ratio", 0.951, "0.95"),
        ("ratio", 2.75, "2.75"),
        ("count", 2.0, "2"),
        ("count", 2.5, "3"),
    ],
)
def test_other_units(unit: str, value: float, expected: str) -> None:
    assert format_metric(unit, value, currency_symbol="$").display == expected


def test_negative_levels_keep_their_sign() -> None:
    assert currency(-4_200) == "-$4,200"


@pytest.mark.parametrize(
    ("unit", "value", "direction"),
    [
        ("pct", 0.04, "flat"),
        ("pct", 0.05, "up"),
        ("pct", -0.05, "down"),
        ("pp", -0.049, "flat"),
        ("days", 0.4, "flat"),
        ("days", -0.5, "down"),
        ("currency", 0.4, "flat"),
        ("currency", -0.5, "down"),
        ("currency", 1_000, "up"),
        ("ratio", 0.004, "flat"),
    ],
)
def test_change_direction(unit: str, value: float, direction: str) -> None:
    formatted = format_metric(unit, value, currency_symbol="$", change=True)
    assert formatted.direction == direction


def test_change_display_is_absolute() -> None:
    formatted = format_metric("currency", -1_999.5, currency_symbol="$", change=True)
    assert formatted.display == "$2,000"
    assert formatted.direction == "down"


def test_level_has_no_direction() -> None:
    assert format_metric("pct", 12.0, currency_symbol="$").direction is None


def test_huge_finite_value_does_not_crash() -> None:
    assert currency(1e308).startswith("$")


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_values_are_refused(value: float) -> None:
    with pytest.raises(ValueError):
        format_metric("currency", value, currency_symbol="$")
