"""docs/DATA_AND_EVAL.md section 1 assertions, through the real metrics engine.

These replace the temporary hand-written formulas from M1: the numbers now come
from ``compute_metrics`` exactly as the API will compute them.
"""

from __future__ import annotations

import pytest
from metrics_helpers import by_key, synthetic_financials, synthetic_metrics

from client_translator.schema import Metric

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def value(metrics: dict[str, Metric], key: str) -> float:
    current = metrics[key]
    assert current.status == "ok", f"{key}: {current.reason}"
    assert current.value is not None
    return current.value


def test_greenleaf_grocer_assertions() -> None:
    metrics = by_key(synthetic_metrics("greenleaf_grocer"))

    assert value(metrics, "inventory_days_change.l3m_vs_start") >= 15
    assert value(metrics, "expense_growth_gap_pp.rent.l3m_vs_f3m") >= 10
    assert value(metrics, "expense_share_change_pp.rent.l3m_vs_f3m") >= 1.5
    assert value(metrics, "revenue_growth_pct.l3m_vs_f3m") >= 5
    assert value(metrics, "net_cash_change_avg_monthly.l3m") < 0
    assert abs(value(metrics, "gross_margin_change_pp.l3m_vs_f3m")) <= 1.0


def test_needle_and_thread_boutique_assertions() -> None:
    metrics = by_key(synthetic_metrics("needle_and_thread_boutique"))

    assert value(metrics, "gross_margin_change_pp.l3m_vs_f3m") <= -6
    assert value(metrics, "expense_share_change_pp.marketing.l3m_vs_f3m") >= 3
    assert value(metrics, "expense_growth_gap_pp.marketing.l3m_vs_f3m") >= 10
    assert value(metrics, "cash_cover_weeks.last") >= 12
    assert value(metrics, "net_cash_change_avg_monthly.l3m") >= 0
    assert abs(value(metrics, "inventory_days_change.l3m_vs_start")) <= 5


def test_ridgeline_contracting_assertions() -> None:
    metrics = by_key(synthetic_metrics("ridgeline_contracting"))

    assert value(metrics, "receivable_days_change.l3m_vs_start") >= 15
    assert value(metrics, "receivable_days.last") >= 55
    assert value(metrics, "cash_cover_weeks.last") < 4
    assert value(metrics, "proj_cash.m3") < 0
    assert value(metrics, "revenue_growth_pct.l3m_vs_f3m") >= 5
    assert value(metrics, "net_cash_change_avg_monthly.l3m") < 0


@pytest.mark.parametrize("slug", SLUGS)
def test_cash_never_negative(slug: str) -> None:
    financials = synthetic_financials(slug)
    assert min(financials.bs["cash"].values()) > 0
