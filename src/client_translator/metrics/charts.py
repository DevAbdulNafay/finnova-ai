"""Monthly chart aggregates (docs/SPEC.md section 5A).

The only per-month series the database stores: revenue, gross-margin percent and
cash, each with a display string so the web app never formats a number. Derived
from the in-memory ``Financials``; per-category monthly values are never returned
or stored.
"""

from __future__ import annotations

from typing import Any

from client_translator.schema import BusinessContext, Financials

from .formatting import format_metric
from .series import gross_profit_total, revenue_total, value_at


def chart_series(financials: Financials, context: BusinessContext) -> list[dict[str, Any]]:
    symbol = context.currency_symbol

    def display(unit: str, value: float) -> str:
        return format_metric(unit, value, currency_symbol=symbol).display  # type: ignore[arg-type]

    series: list[dict[str, Any]] = []
    for month in financials.months:
        revenue = revenue_total(financials, (month,))
        gross_profit = gross_profit_total(financials, (month,))
        margin = (gross_profit / revenue * 100.0) if revenue else 0.0
        cash = value_at(financials.bs, "cash", month)
        series.append(
            {
                "month": month,
                "revenue": round(revenue, 2),
                "revenue_display": display("currency", revenue),
                "gross_margin_pct": round(margin, 1),
                "gross_margin_display": display("pct", margin),
                "cash": round(cash, 2),
                "cash_display": display("currency", cash),
            }
        )
    return series


__all__ = ["chart_series"]
