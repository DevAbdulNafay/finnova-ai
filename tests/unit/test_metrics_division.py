"""Division-by-zero and missing-base tests (docs/METRICS.md sections 1, 3 and 6)."""

from __future__ import annotations

import math

import pytest
from metrics_helpers import context, financials, metric, synthetic_metrics

from client_translator.metrics import compute_metrics

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def test_zero_revenue_makes_ratios_unavailable() -> None:
    result = compute_metrics(
        financials(pnl={"cogs": [1_000] * 12}, bs={"cash": [1_000] * 12}), context()
    )
    for key in (
        "gross_margin_pct.l3m",
        "net_margin_pct.l3m",
        "expense_share_pct.payroll.l3m",
        "opex_share_pct.l3m",
        "revenue_volatility_cv",
    ):
        current = metric(result, key)
        assert current.status == "not_available", key
        assert current.reason is not None and "no sales" in current.reason, key
    assert metric(result, "gross_margin_pct.l3m").reason == "no sales in the last 3 months"


def test_zero_cogs_makes_day_metrics_unavailable() -> None:
    result = compute_metrics(
        financials(
            pnl={"revenue": [1_000] * 12},
            bs={
                "accounts_receivable": [100] * 12,
                "inventory": [100] * 12,
                "accounts_payable": [100] * 12,
            },
        ),
        context(),
    )
    for key in ("inventory_days.last", "payable_days.last", "cash_conversion_days.last"):
        current = metric(result, key)
        assert current.status == "not_available", key
        assert current.reason == "no cost of goods sold in the last 3 months", key
    assert metric(result, "receivable_days.last").status == "ok"


def test_zero_current_liabilities() -> None:
    result = compute_metrics(
        financials(pnl={"revenue": [1_000] * 12}, bs={"cash": [1_000] * 12}), context()
    )
    for key in (
        "current_ratio.last",
        "current_ratio.start",
        "quick_ratio.last",
        "quick_ratio.start",
    ):
        current = metric(result, key)
        assert current.status == "not_available", key
        assert current.reason == "no short-term liabilities", key


def test_zero_base_periods() -> None:
    result = compute_metrics(
        financials(pnl={"revenue": [0] * 9 + [1_000] * 3}, bs={"cash": [1_000] * 12}), context()
    )
    assert metric(result, "revenue_growth_pct.l3m_vs_p3m").reason == (
        "no sales in the previous 3 months to compare with"
    )
    assert metric(result, "revenue_growth_pct.l3m_vs_f3m").reason == (
        "no sales in the first 3 months to compare with"
    )
    expense = compute_metrics(
        financials(pnl={"revenue": [1_000] * 12, "rent": [0] * 9 + [100] * 3}), context()
    )
    assert metric(expense, "expense_growth_pct.rent.l3m_vs_p3m").reason == (
        "no rent spend in the previous 3 months to compare with"
    )
    assert metric(expense, "expense_growth_gap_pp.rent.l3m_vs_f3m").reason == (
        "no rent spend in the first 3 months to compare with"
    )


def test_zero_cash_costs() -> None:
    result = compute_metrics(
        financials(pnl={"revenue": [1_000] * 12}, bs={"cash": [1_000] * 12}), context()
    )
    for key in ("cash_cover_weeks.last", "cash_cover_months.last", "proj_cash_cover_weeks.m3"):
        current = metric(result, key)
        assert current.status == "not_available", key
        assert current.reason == "no cash costs in the last 3 months", key


def test_cash_not_falling() -> None:
    result = compute_metrics(
        financials(pnl={"revenue": [1_000] * 12}, bs={"cash": [5_000] * 12}), context()
    )
    runway = metric(result, "cash_runway_months.at_trend")
    assert runway.status == "not_available"
    assert runway.reason == "cash is not falling"


def test_no_projection_crossing() -> None:
    result = compute_metrics(
        financials(pnl={"revenue": [1_000] * 12}, bs={"cash": [5_000] * 12}), context()
    )
    for key in ("proj_zero_month", "proj_below_floor_month"):
        current = metric(result, key)
        assert current.status == "not_available"
        assert current.reason == "not within 3 months"


@pytest.mark.parametrize("slug", SLUGS)
def test_synthetic_businesses_have_no_nan_or_infinity(slug: str) -> None:
    result = synthetic_metrics(slug)
    for current in result.metrics.values():
        if current.value is not None:
            assert math.isfinite(current.value), current.key
        if current.display is not None:
            lowered = current.display.lower()
            assert "nan" not in lowered and "inf" not in lowered, current.key


def test_zero_everything_stays_finite() -> None:
    result = compute_metrics(financials(), context())
    for current in result.metrics.values():
        if current.value is not None:
            assert math.isfinite(current.value)
        assert current.status in ("ok", "not_available")
        if current.status == "not_available":
            assert current.reason
