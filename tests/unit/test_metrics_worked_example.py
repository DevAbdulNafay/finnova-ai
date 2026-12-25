"""docs/METRICS.md section 5, the worked example, as the first metrics test.

The example is a Jan to Mar window (90 days). It is placed at the end of an
11-month upload so L3M is Jan-Mar and P3M ends in December, as the example's
cash balances require.
"""

from __future__ import annotations

import math

import pytest
from metrics_helpers import context, financials_for, metric, month_range

from client_translator.metrics import compute_metrics

MONTHS = month_range(11, (2025, 5))

PNL = {
    "revenue": {"2026-01": 30_000, "2026-02": 30_000, "2026-03": 30_000},
    "cogs": {"2026-01": 21_000, "2026-02": 21_000, "2026-03": 21_000},
}
BS = {
    "cash": {"2025-12": 24_000, "2026-03": 18_000},
    "accounts_receivable": {"2026-03": 40_000},
    "inventory": {"2026-03": 30_000},
    "accounts_payable": {"2026-03": 21_000},
}


@pytest.fixture(scope="module")
def worked_example():
    return compute_metrics(financials_for(MONTHS, pnl=PNL, bs=BS), context())


def test_gross_profit_and_margin(worked_example) -> None:
    gross_profit = metric(worked_example, "gross_profit.l3m")
    assert gross_profit.value == pytest.approx(27_000)
    margin = metric(worked_example, "gross_margin_pct.l3m")
    assert margin.value == pytest.approx(30.0)
    assert margin.display == "30.0%"
    assert margin.direction is None


def test_receivable_days(worked_example) -> None:
    days = metric(worked_example, "receivable_days.last")
    assert days.value == pytest.approx(40.0)
    assert days.display == "40 days"


def test_inventory_days_rounds_to_43(worked_example) -> None:
    days = metric(worked_example, "inventory_days.last")
    assert days.value == pytest.approx(30_000 / 700)
    assert days.display == "43 days"


def test_payable_days(worked_example) -> None:
    days = metric(worked_example, "payable_days.last")
    assert days.value == pytest.approx(30.0)
    assert days.display == "30 days"


def test_cash_conversion_days(worked_example) -> None:
    days = metric(worked_example, "cash_conversion_days.last")
    assert days.value == pytest.approx(40 + 30_000 / 700 - 30)
    assert days.display == "53 days"


def test_net_cash_change(worked_example) -> None:
    change = metric(worked_example, "net_cash_change_avg_monthly.l3m")
    assert change.value == pytest.approx(-2_000)
    assert change.display == "$2,000"
    assert change.direction == "down"


def test_cash_runway(worked_example) -> None:
    runway = metric(worked_example, "cash_runway_months.at_trend")
    assert runway.value == pytest.approx(9.0)
    assert runway.display == "9.0 months"
    assert runway.assumption is not None
    assert "Simple trend estimate, not a forecast." in runway.assumption


def test_projected_cash_third_month(worked_example) -> None:
    projected = metric(worked_example, "proj_cash.m3")
    assert projected.value == pytest.approx(12_000)
    assert projected.display == "$12,000"


def test_cash_balances(worked_example) -> None:
    assert metric(worked_example, "cash.last").value == pytest.approx(18_000)
    assert metric(worked_example, "cash.p3m_end").value == pytest.approx(24_000)


def test_avg_monthly_cash_costs(worked_example) -> None:
    costs = metric(worked_example, "avg_monthly_cash_costs.l3m")
    assert costs.value == pytest.approx(21_000)
    assert costs.display == "$21,000"


def test_cash_cover_weeks(worked_example) -> None:
    cover = metric(worked_example, "cash_cover_weeks.last")
    assert cover.value == pytest.approx(18_000 / 21_000 * 52 / 12)
    assert cover.display == "3.7 weeks"


def test_no_metric_is_nan_or_infinite(worked_example) -> None:
    for value in worked_example.metrics.values():
        if value.value is not None:
            assert math.isfinite(value.value)
        assert value.display is None or "nan" not in value.display.lower()
        assert value.display is None or "inf" not in value.display.lower()
