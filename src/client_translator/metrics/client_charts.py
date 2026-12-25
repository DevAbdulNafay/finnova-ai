"""Chart data for the client view (docs/UI_SPEC.md section 6).

Two charts, built entirely from stored aggregates and computed metrics — never
from ledger rows: (1) monthly sales and gross margin, (2) cash at each month-end
with the three-month projection and the alert-threshold floor. Every point
carries a ``display`` string so the web app plots values and labels without
formatting a single number itself. Captions are product copy (``config``), filled
by the web app, never written by the model.

The projection points reuse the already-computed ``proj_cash.m1/m2/m3`` metrics;
this module adds no arithmetic beyond deriving the floor from stored values.
"""

from __future__ import annotations

from typing import Any

from client_translator.schema import MetricSet

from .formatting import format_metric
from .projection import WEEKS_PER_MONTH
from .settings import load_metric_settings
from .windows import shift_month

_PROJ_KEYS = ("proj_cash.m1", "proj_cash.m2", "proj_cash.m3")


def _metric_by_key(metric_set: MetricSet, key: str) -> Any | None:
    for metric in metric_set.metrics.values():
        if metric.key == key:
            return metric
    return None


def build_client_charts(
    chart_series: list[dict[str, Any]],
    metric_set: MetricSet,
    *,
    segment: str,
    currency_symbol: str,
) -> dict[str, Any]:
    """Assemble both client charts from stored monthly totals and metrics."""
    revenue_points = [
        {
            "month": row["month"],
            "revenue": row.get("revenue"),
            "revenue_display": row.get("revenue_display"),
            "gross_margin_pct": row.get("gross_margin_pct"),
            "gross_margin_display": row.get("gross_margin_display"),
        }
        for row in chart_series
    ]
    cash_history = [
        {
            "month": row["month"],
            "cash": row.get("cash"),
            "cash_display": row.get("cash_display"),
        }
        for row in chart_series
    ]

    last_month = chart_series[-1]["month"] if chart_series else None
    projection: list[dict[str, Any]] = []
    if last_month is not None:
        for offset, key in enumerate(_PROJ_KEYS, start=1):
            metric = _metric_by_key(metric_set, key)
            if metric is None or metric.value is None or metric.display is None:
                continue
            projection.append(
                {
                    "month": shift_month(last_month, offset),
                    "cash": round(metric.value, 2),
                    "cash_display": metric.display,
                }
            )

    floor: dict[str, Any] | None = None
    costs_metric = _metric_by_key(metric_set, "avg_monthly_cash_costs.l3m")
    if costs_metric is not None and costs_metric.value:
        weeks = load_metric_settings(segment).cash_floor_weeks
        value = weeks * costs_metric.value / WEEKS_PER_MONTH
        floor = {
            "value": round(value, 2),
            "display": format_metric("currency", value, currency_symbol=currency_symbol).display,
        }

    return {
        "revenue_margin": {"points": revenue_points},
        "cash": {"history": cash_history, "projection": projection, "floor": floor},
    }


__all__ = ["build_client_charts"]
