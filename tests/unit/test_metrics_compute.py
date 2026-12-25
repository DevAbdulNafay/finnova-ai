"""One hand-computed check per formula family (docs/METRICS.md section 3)."""

from __future__ import annotations

import statistics

import pytest
from metrics_helpers import context, financials, financials_for, metric, month_range

from client_translator.metrics import compute_metrics
from client_translator.metrics.windows import window_days

# A flat business: 10,000 sales, 6,000 COGS, 2,400 opex and 300 other costs a
# month, with the same balance sheet every month.
FLAT_PNL = {
    "revenue": [10_000] * 12,
    "cogs": [6_000] * 12,
    "payroll": [1_000] * 12,
    "rent": [500] * 12,
    "marketing": [400] * 12,
    "utilities": [300] * 12,
    "other_opex": [200] * 12,
    "depreciation": [100] * 12,
    "interest": [50] * 12,
    "tax": [150] * 12,
}
FLAT_BS = {
    "cash": [5_000] * 12,
    "accounts_receivable": [2_000] * 12,
    "inventory": [3_000] * 12,
    "other_current_assets": [1_000] * 12,
    "accounts_payable": [1_500] * 12,
    "short_term_debt": [2_000] * 12,
    "other_current_liabilities": [500] * 12,
}


@pytest.fixture(scope="module")
def flat():
    return compute_metrics(financials(pnl=FLAT_PNL, bs=FLAT_BS), context())


# A business whose last quarter is bigger than the previous one and the first.
STEPPED_REVENUE = [10_000] * 6 + [9_000] * 3 + [11_000] * 3


@pytest.fixture(scope="module")
def stepped():
    revenue = STEPPED_REVENUE
    cogs = [0.6 * value for value in revenue]
    return compute_metrics(
        financials(pnl={"revenue": revenue, "cogs": cogs, "payroll": [1_000] * 12}),
        context(),
    )


def test_revenue_and_profit_windows(flat) -> None:
    assert metric(flat, "revenue.l3m").value == pytest.approx(30_000)
    assert metric(flat, "revenue.p3m").value == pytest.approx(30_000)
    assert metric(flat, "revenue.f3m").value == pytest.approx(30_000)
    assert metric(flat, "gross_profit.l3m").value == pytest.approx(12_000)
    assert metric(flat, "net_profit.l3m").value == pytest.approx(3_900)
    assert metric(flat, "revenue.l3m").display == "$30,000"


def test_margins(flat) -> None:
    assert metric(flat, "gross_margin_pct.l3m").value == pytest.approx(40.0)
    assert metric(flat, "net_margin_pct.l3m").value == pytest.approx(13.0)
    assert metric(flat, "net_margin_pct.l3m").display == "13.0%"


def test_growth_and_changes(flat) -> None:
    assert metric(flat, "revenue_growth_pct.l3m_vs_p3m").value == pytest.approx(0.0)
    assert metric(flat, "revenue_growth_pct.l3m_vs_f3m").value == pytest.approx(0.0)
    assert metric(flat, "revenue_growth_pct.l3m_vs_p3m").direction == "flat"
    assert metric(flat, "gross_margin_change_pp.l3m_vs_p3m").value == pytest.approx(0.0)
    assert metric(flat, "net_margin_change_pp.l3m_vs_f3m").value == pytest.approx(0.0)
    assert metric(flat, "revenue_mom_pct.last").value == pytest.approx(0.0)
    assert metric(flat, "revenue_volatility_cv").value == pytest.approx(0.0)


def test_growth_on_a_stepped_business(stepped) -> None:
    assert metric(stepped, "revenue_growth_pct.l3m_vs_p3m").value == pytest.approx(
        33_000 / 27_000 * 100 - 100
    )
    assert metric(stepped, "revenue_growth_pct.l3m_vs_f3m").value == pytest.approx(10.0)
    assert metric(stepped, "revenue_growth_pct.l3m_vs_f3m").display == "10.0%"
    assert metric(stepped, "revenue_growth_pct.l3m_vs_f3m").direction == "up"
    expected_cv = statistics.stdev(STEPPED_REVENUE) / statistics.mean(STEPPED_REVENUE) * 100
    assert metric(stepped, "revenue_volatility_cv").value == pytest.approx(expected_cv)


def test_expense_family(flat) -> None:
    assert metric(flat, "expense.payroll.l3m").value == pytest.approx(3_000)
    assert metric(flat, "expense_share_pct.payroll.l3m").value == pytest.approx(10.0)
    assert metric(flat, "expense_share_pct.payroll.p3m").value == pytest.approx(10.0)
    assert metric(flat, "expense_share_pct.payroll.f3m").value == pytest.approx(10.0)
    assert metric(flat, "expense_growth_pct.payroll.l3m_vs_p3m").value == pytest.approx(0.0)
    assert metric(flat, "expense_growth_pct.payroll.l3m_vs_f3m").value == pytest.approx(0.0)
    assert metric(flat, "expense_share_change_pp.payroll.l3m_vs_p3m").value == pytest.approx(0.0)
    assert metric(flat, "expense_share_change_pp.payroll.l3m_vs_f3m").value == pytest.approx(0.0)
    assert metric(flat, "expense_growth_gap_pp.payroll.l3m_vs_f3m").value == pytest.approx(0.0)
    assert metric(flat, "opex_share_pct.l3m").value == pytest.approx(24.0)


def test_expense_share_changes_on_a_stepped_business(stepped) -> None:
    share = metric(stepped, "expense_share_pct.payroll.l3m")
    assert share.value == pytest.approx(3_000 / 33_000 * 100)
    assert share.display == "9.1%"
    change = metric(stepped, "expense_share_change_pp.payroll.l3m_vs_p3m")
    assert change.value == pytest.approx(3_000 / 33_000 * 100 - 3_000 / 27_000 * 100)
    assert change.display == "2.0 percentage points"
    assert change.direction == "down"
    gap = metric(stepped, "expense_growth_gap_pp.payroll.l3m_vs_f3m")
    assert gap.value == pytest.approx(-10.0)
    assert gap.display == "10.0 percentage points"
    assert gap.direction == "down"


def test_liquidity_and_working_capital(flat) -> None:
    assert metric(flat, "current_assets.last").value == pytest.approx(11_000)
    assert metric(flat, "current_liabilities.last").value == pytest.approx(4_000)
    assert metric(flat, "current_ratio.last").value == pytest.approx(2.75)
    assert metric(flat, "current_ratio.last").display == "2.75"
    assert metric(flat, "quick_ratio.last").value == pytest.approx(1.75)
    assert metric(flat, "current_ratio.start").value == pytest.approx(2.75)

    l3m_days = window_days(month_range(12, (2025, 11))[-3:])
    daily_revenue = 30_000 / l3m_days
    daily_cogs = 18_000 / l3m_days
    assert metric(flat, "receivable_days.last").value == pytest.approx(2_000 / daily_revenue)
    assert metric(flat, "inventory_days.last").value == pytest.approx(3_000 / daily_cogs)
    assert metric(flat, "payable_days.last").value == pytest.approx(1_500 / daily_cogs)
    conversion = 2_000 / daily_revenue + 3_000 / daily_cogs - 1_500 / daily_cogs
    assert metric(flat, "cash_conversion_days.last").value == pytest.approx(conversion)
    assert metric(flat, "receivable_days_change.l3m_vs_start").value == pytest.approx(0.0)
    assert metric(flat, "inventory_days_change.l3m_vs_start").value == pytest.approx(0.0)
    assert metric(flat, "payable_days_change.l3m_vs_start").value == pytest.approx(0.0)


def test_cash_metrics(flat) -> None:
    assert metric(flat, "cash.last").value == pytest.approx(5_000)
    assert metric(flat, "cash.start").value == pytest.approx(5_000)
    assert metric(flat, "cash.p3m_end").value == pytest.approx(5_000)
    assert metric(flat, "net_cash_change_avg_monthly.l3m").value == pytest.approx(0.0)
    assert metric(flat, "avg_monthly_cash_costs.l3m").value == pytest.approx(8_600)
    assert metric(flat, "cash_cover_weeks.last").value == pytest.approx(5_000 / 8_600 * 52 / 12)
    assert metric(flat, "cash_cover_months.last").value == pytest.approx(5_000 / 8_600)
    runway = metric(flat, "cash_runway_months.at_trend")
    assert runway.status == "not_available"
    assert runway.reason == "cash is not falling"


def test_projection(flat) -> None:
    for month in ("m1", "m2", "m3"):
        projected = metric(flat, f"proj_cash.{month}")
        assert projected.value == pytest.approx(5_000)
        assert projected.display == "$5,000"
        assert projected.assumption is not None
        assert "Assumes cash keeps changing" in projected.assumption
    expected_cover = 5_000 / 8_600 * 52 / 12
    assert metric(flat, "proj_cash_cover_weeks.m3").value == pytest.approx(expected_cover)
    zero = metric(flat, "proj_zero_month")
    assert zero.status == "not_available"
    assert zero.reason == "not within 3 months"
    floor = metric(flat, "proj_below_floor_month")
    assert floor.value == pytest.approx(1.0)
    assert floor.display == "1"


def test_falling_cash_projection() -> None:
    bs = {"cash": [30_000] * 9 + [24_000] * 3}
    result = compute_metrics(financials(pnl=FLAT_PNL, bs=bs), context())
    assert metric(result, "net_cash_change_avg_monthly.l3m").value == pytest.approx(-2_000)
    assert metric(result, "net_cash_change_avg_monthly.l3m").display == "$2,000"
    assert metric(result, "net_cash_change_avg_monthly.l3m").direction == "down"
    assert metric(result, "cash_runway_months.at_trend").value == pytest.approx(12.0)
    assert metric(result, "proj_cash.m3").value == pytest.approx(18_000)
    zero = metric(result, "proj_zero_month")
    assert zero.status == "not_available"
    assert zero.reason == "not within 3 months"


def test_cash_runs_out_within_three_months() -> None:
    bs = {"cash": [30_000] * 9 + [3_000] * 3}
    result = compute_metrics(financials(pnl=FLAT_PNL, bs=bs), context())
    assert metric(result, "net_cash_change_avg_monthly.l3m").value == pytest.approx(-9_000)
    assert metric(result, "cash_runway_months.at_trend").value == pytest.approx(3_000 / 9_000)
    assert metric(result, "proj_cash.m1").value == pytest.approx(-6_000)
    assert metric(result, "proj_zero_month").value == pytest.approx(1.0)
    assert metric(result, "proj_zero_month").display == "1"
    assert metric(result, "proj_below_floor_month").value == pytest.approx(1.0)


def test_whatif_impacts(flat) -> None:
    l3m_days = window_days(month_range(12, (2025, 11))[-3:])
    assert metric(flat, "whatif.receivables_faster").value == pytest.approx(10 * 30_000 / l3m_days)
    assert metric(flat, "whatif.inventory_lower").value == pytest.approx(10 * 18_000 / l3m_days)
    assert metric(flat, "whatif.expense_back_to_start.payroll").value == pytest.approx(0.0)
    assert metric(flat, "whatif.margin_back_to_start").value == pytest.approx(0.0)
    expected_gap = 8 * 8_600 / (52 / 12) - 5_000
    assert metric(flat, "whatif.cash_cushion_gap").value == pytest.approx(expected_gap)


def test_whatif_assumptions_are_attached(flat) -> None:
    assert metric(flat, "whatif.receivables_faster").assumption == (
        "If customers paid 10 days sooner, about this much cash would be freed once."
    )
    assert metric(flat, "whatif.inventory_lower").assumption == (
        "If stock were 10 days lower, about this much cash would be freed once."
    )
    assert metric(flat, "whatif.expense_back_to_start.rent").assumption == (
        "If rent returned to its share of sales at the start of the period."
    )
    assert metric(flat, "whatif.margin_back_to_start").assumption == (
        "If gross margin returned to its level at the start of the period."
    )
    assert metric(flat, "whatif.cash_cushion_gap").assumption == (
        "Extra cash needed to cover 8 weeks of costs (an alert threshold, not a rule)."
    )


def test_yoy_needs_24_months() -> None:
    months = month_range(24, (2024, 11))
    revenue = [5_000] * 12 + [8_000] * 12
    long_business = compute_metrics(
        financials_for(months, pnl={"revenue": revenue}),
        context(),
    )
    assert metric(long_business, "revenue_yoy_pct.l3m").value == pytest.approx(60.0)
    assert metric(long_business, "revenue_yoy_pct.l3m").display == "60.0%"

    short_business = compute_metrics(
        financials_for(month_range(12, (2025, 11)), pnl={"revenue": [5_000] * 12}), context()
    )
    yoy = metric(short_business, "revenue_yoy_pct.l3m")
    assert yoy.status == "not_available"
    assert yoy.reason == "needs at least 24 months of data"
