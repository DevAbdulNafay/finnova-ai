"""Pure aggregation over ``Financials``.

No formatting and no rounding live here. A category that is absent from the
upload counts as zero, matching ingest's rule that a blank cell is zero.
"""

from __future__ import annotations

import statistics
from collections.abc import Callable, Sequence

from client_translator.schema import Financials

from .result import Result, Unavailable
from .windows import window_days

OPEX_CATEGORIES = ("payroll", "rent", "marketing", "utilities", "other_opex")
CASH_COST_CATEGORIES = ("cogs", *OPEX_CATEGORIES, "interest", "tax")
CURRENT_ASSET_CATEGORIES = (
    "cash",
    "accounts_receivable",
    "inventory",
    "other_current_assets",
)
CURRENT_LIABILITY_CATEGORIES = (
    "accounts_payable",
    "short_term_debt",
    "other_current_liabilities",
)
GROSS_PROFIT_CATEGORIES = ("revenue", "cogs")


def value_at(table: dict[str, dict[str, float]], category: str, month: str) -> float:
    return float(table.get(category, {}).get(month, 0.0))


def total(
    table: dict[str, dict[str, float]],
    categories: Sequence[str],
    months: Sequence[str],
) -> float:
    return sum(value_at(table, category, month) for category in categories for month in months)


def revenue_total(financials: Financials, months: Sequence[str]) -> float:
    return total(financials.pnl, ("revenue",), months)


def gross_profit_total(financials: Financials, months: Sequence[str]) -> float:
    revenue = total(financials.pnl, ("revenue",), months)
    return revenue - total(financials.pnl, ("cogs",), months)


def opex_total(financials: Financials, months: Sequence[str]) -> float:
    return total(financials.pnl, OPEX_CATEGORIES, months)


def net_profit_month(financials: Financials, month: str) -> float:
    pnl = financials.pnl
    return (
        value_at(pnl, "revenue", month)
        + value_at(pnl, "other_income", month)
        - value_at(pnl, "cogs", month)
        - total(pnl, OPEX_CATEGORIES, (month,))
        - value_at(pnl, "depreciation", month)
        - value_at(pnl, "interest", month)
        - value_at(pnl, "tax", month)
    )


def net_profit_total(financials: Financials, months: Sequence[str]) -> float:
    return sum(net_profit_month(financials, month) for month in months)


def cash_costs_total(financials: Financials, months: Sequence[str]) -> float:
    return total(financials.pnl, CASH_COST_CATEGORIES, months)


def current_assets(financials: Financials, month: str) -> float:
    return total(financials.bs, CURRENT_ASSET_CATEGORIES, (month,))


def current_liabilities(financials: Financials, month: str) -> float:
    return total(financials.bs, CURRENT_LIABILITY_CATEGORIES, (month,))


def avg_daily(
    table: dict[str, dict[str, float]],
    categories: Sequence[str],
    months: Sequence[str],
) -> float:
    """Average per calendar day over ``months``. The day count is never zero."""
    return total(table, categories, months) / window_days(months)


def avg_monthly(
    table: dict[str, dict[str, float]],
    categories: Sequence[str],
    months: Sequence[str],
) -> float:
    return total(table, categories, months) / 3


def stdev(values: Sequence[float]) -> float:
    """Sample standard deviation (ddof=1), the same convention as pandas."""
    if len(values) < 2:
        return 0.0
    return statistics.stdev(values)


def combine(
    first: Result,
    second: Result,
    operation: Callable[[float, float], float],
) -> Result:
    """Apply a two-argument formula unless either input is unavailable."""
    if isinstance(first, Unavailable):
        return first
    if isinstance(second, Unavailable):
        return second
    return operation(first, second)


__all__ = [
    "CASH_COST_CATEGORIES",
    "CURRENT_ASSET_CATEGORIES",
    "CURRENT_LIABILITY_CATEGORIES",
    "OPEX_CATEGORIES",
    "avg_daily",
    "avg_monthly",
    "cash_costs_total",
    "combine",
    "current_assets",
    "current_liabilities",
    "gross_profit_total",
    "net_profit_month",
    "net_profit_total",
    "opex_total",
    "revenue_total",
    "stdev",
    "total",
    "value_at",
]
