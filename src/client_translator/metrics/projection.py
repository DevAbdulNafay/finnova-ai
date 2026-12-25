"""The three-month projection and the what-if impacts (docs/METRICS.md 3E-3F).

All arithmetic lives here, never in the LLM. Every function is pure so the
assumption text and the numbers stay testable in isolation.
"""

from __future__ import annotations

from collections.abc import Sequence

WEEKS_PER_MONTH = 52 / 12


def projected_cash(cash_last: float, monthly_change: float) -> tuple[float, float, float]:
    """Cash at the end of each of the next three months at the current trend."""
    return (
        cash_last + 1 * monthly_change,
        cash_last + 2 * monthly_change,
        cash_last + 3 * monthly_change,
    )


def first_month_below(values: Sequence[float], threshold: float) -> int | None:
    """The first 1-based month whose value is below ``threshold``, else ``None``."""
    for index, value in enumerate(values, start=1):
        if value < threshold:
            return index
    return None


def receivables_faster(whatif_days: float, avg_daily_revenue: float) -> float:
    return whatif_days * avg_daily_revenue


def inventory_lower(whatif_days: float, avg_daily_cogs: float) -> float:
    return whatif_days * avg_daily_cogs


def expense_back_to_start(share_change_pp: float, avg_monthly_revenue: float) -> float:
    return max(0.0, share_change_pp / 100 * avg_monthly_revenue)


def margin_back_to_start(margin_change_pp: float, avg_monthly_revenue: float) -> float:
    return max(0.0, -margin_change_pp / 100 * avg_monthly_revenue)


def cash_cushion_gap(cushion_weeks: float, monthly_costs: float, cash_last: float) -> float:
    return max(0.0, cushion_weeks * monthly_costs / WEEKS_PER_MONTH - cash_last)


__all__ = [
    "WEEKS_PER_MONTH",
    "cash_cushion_gap",
    "expense_back_to_start",
    "first_month_below",
    "inventory_lower",
    "margin_back_to_start",
    "projected_cash",
    "receivables_faster",
]
