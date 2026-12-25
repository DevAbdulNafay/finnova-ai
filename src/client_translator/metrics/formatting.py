"""The one place a number becomes display text (docs/METRICS.md section 4).

``format_metric`` renders every unit and also decides the ``direction`` of a
change metric, so the display string and the direction can never disagree.
Rounding is half-up at the unit's display precision.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, localcontext

from client_translator.schema import MetricDirection, MetricUnit

ONE = Decimal(1)
TENTH = Decimal("0.1")
HUNDREDTH = Decimal("0.01")
MILLION = Decimal(1_000_000)

DISPLAY_PRECISION = 400


@dataclass(frozen=True, slots=True)
class Formatted:
    display: str
    direction: MetricDirection | None


def format_metric(
    unit: MetricUnit,
    value: float,
    *,
    currency_symbol: str,
    change: bool = False,
) -> Formatted:
    """Format ``value`` for display.

    ``change`` marks a change-type metric: its display is the absolute value and
    the caller's direction (``up``/``down``/``flat``) carries the sign.
    """
    if not math.isfinite(value):
        raise ValueError("cannot format a non-finite value")
    with localcontext() as context:
        context.prec = DISPLAY_PRECISION
        if change:
            display, zero = _render(unit, abs(value), currency_symbol)
            direction: MetricDirection = "flat" if zero else ("down" if value < 0 else "up")
            return Formatted(display=display, direction=direction)
        display, _ = _render(unit, value, currency_symbol)
        return Formatted(display=display, direction=None)


def _render(unit: MetricUnit, value: float, currency_symbol: str) -> tuple[str, bool]:
    """Return ``(display, is_zero_at_display_precision)``."""
    amount = Decimal(str(value))
    negative = amount < 0
    magnitude = -amount if negative else amount

    if unit == "currency":
        whole = magnitude.quantize(ONE, rounding=ROUND_HALF_UP)
        if whole >= MILLION:
            millions = (magnitude / MILLION).quantize(HUNDREDTH, rounding=ROUND_HALF_UP)
            body = f"{millions:,.2f}M"
            zero = millions == 0
        else:
            body = f"{whole:,.0f}"
            zero = whole == 0
        sign = "-" if negative and not zero else ""
        return f"{sign}{currency_symbol}{body}", zero

    if unit == "count":
        rounded = magnitude.quantize(ONE, rounding=ROUND_HALF_UP)
        body = f"{rounded:.0f}"
    elif unit == "days":
        rounded = magnitude.quantize(ONE, rounding=ROUND_HALF_UP)
        body = f"{rounded:.0f} days"
    elif unit == "pct":
        rounded = magnitude.quantize(TENTH, rounding=ROUND_HALF_UP)
        body = f"{rounded:.1f}%"
    elif unit == "pp":
        rounded = magnitude.quantize(TENTH, rounding=ROUND_HALF_UP)
        body = f"{rounded:.1f} percentage points"
    elif unit == "weeks":
        rounded = magnitude.quantize(TENTH, rounding=ROUND_HALF_UP)
        body = f"{rounded:.1f} weeks"
    elif unit == "months":
        rounded = magnitude.quantize(TENTH, rounding=ROUND_HALF_UP)
        body = f"{rounded:.1f} months"
    elif unit == "ratio":
        rounded = magnitude.quantize(HUNDREDTH, rounding=ROUND_HALF_UP)
        body = f"{rounded:.2f}"
    else:  # pragma: no cover - the literal type makes this unreachable
        raise ValueError(f"unknown unit: {unit!r}")

    zero = rounded == 0
    sign = "-" if negative and not zero else ""
    return f"{sign}{body}", zero


__all__ = ["Formatted", "format_metric"]
