"""Availability sets at N = 6, 9, 12 and 24 (docs/METRICS.md sections 3 and 6)."""

from __future__ import annotations

from metrics_helpers import context, financials, metric

from client_translator.metrics import CATALOG, compute_metrics

CATEGORIES = ("payroll", "rent", "marketing", "utilities", "other_opex")
YOY = "revenue_yoy_pct.l3m"


def f3m_keys() -> set[str]:
    """Every metric docs/METRICS.md gates on N >= 9, written out from the doc."""
    keys = {
        "revenue.f3m",
        "gross_profit.f3m",
        "net_profit.f3m",
        "gross_margin_pct.f3m",
        "net_margin_pct.f3m",
        "revenue_growth_pct.l3m_vs_f3m",
        "gross_margin_change_pp.l3m_vs_f3m",
        "net_margin_change_pp.l3m_vs_f3m",
        "opex_share_pct.f3m",
        "cash.start",
        "receivable_days_change.l3m_vs_start",
        "inventory_days_change.l3m_vs_start",
        "payable_days_change.l3m_vs_start",
        "whatif.margin_back_to_start",
    }
    for category in CATEGORIES:
        keys |= {
            f"expense_share_pct.{category}.f3m",
            f"expense_growth_pct.{category}.l3m_vs_f3m",
            f"expense_share_change_pp.{category}.l3m_vs_f3m",
            f"expense_growth_gap_pp.{category}.l3m_vs_f3m",
            f"whatif.expense_back_to_start.{category}",
        }
    for family in (
        "current_ratio",
        "quick_ratio",
        "receivable_days",
        "inventory_days",
        "payable_days",
        "cash_conversion_days",
    ):
        keys.add(f"{family}.start")
    return keys


def unavailable_keys(count: int) -> set[str]:
    result = compute_metrics(clean_financials(count), context())
    return {value.key for value in result.metrics.values() if value.status == "not_available"}


def clean_financials(count: int):
    """A business where every non-gated metric is available, so only gates show."""
    pnl = {
        "revenue": [10_000.0] * count,
        "cogs": [6_000.0] * count,
        "payroll": [1_000.0] * count,
        "rent": [500.0] * count,
        "marketing": [400.0] * count,
        "utilities": [300.0] * count,
        "other_opex": [200.0] * count,
        "interest": [50.0] * count,
        "tax": [150.0] * count,
    }
    bs = {
        "cash": [30_000.0] * (count - 3) + [3_000.0] * 3,
        "accounts_receivable": [2_000.0] * count,
        "inventory": [3_000.0] * count,
        "other_current_assets": [1_000.0] * count,
        "accounts_payable": [1_500.0] * count,
        "short_term_debt": [2_000.0] * count,
        "other_current_liabilities": [500.0] * count,
    }
    return financials(count, pnl=pnl, bs=bs)


def test_catalog_has_112_metrics() -> None:
    assert len(CATALOG) == 112


def test_f3m_rule_covers_45_metrics() -> None:
    assert len(f3m_keys()) == 45


def test_n_6() -> None:
    expected = f3m_keys() | {YOY}
    assert unavailable_keys(6) == expected
    assert len(unavailable_keys(6)) == 46


def test_n_9() -> None:
    assert unavailable_keys(9) == {YOY}


def test_n_12() -> None:
    assert unavailable_keys(12) == {YOY}


def test_n_24() -> None:
    assert unavailable_keys(24) == set()


def test_start_metrics_are_available_exactly_at_nine_months() -> None:
    eight = compute_metrics(clean_financials(8), context())
    assert metric(eight, "current_ratio.start").status == "not_available"
    assert metric(eight, "cash.start").status == "not_available"
    nine = compute_metrics(clean_financials(9), context())
    assert metric(nine, "current_ratio.start").status == "ok"
    assert metric(nine, "cash.start").status == "ok"


def test_not_available_has_a_reason_and_no_display() -> None:
    result = compute_metrics(financials(6), context())
    gated = metric(result, "revenue.f3m")
    assert gated.value is None
    assert gated.display is None
    assert gated.direction is None
    assert gated.reason == "needs at least 9 months of data"
    yoy = metric(result, YOY)
    assert yoy.value is None
    assert yoy.reason == "needs at least 24 months of data"


def test_available_metric_has_value_and_display() -> None:
    result = compute_metrics(financials(6), context())
    metric_value = metric(result, "revenue.l3m")
    assert metric_value.status == "ok"
    assert metric_value.value is not None
    assert metric_value.display is not None
    assert metric_value.reason is None
