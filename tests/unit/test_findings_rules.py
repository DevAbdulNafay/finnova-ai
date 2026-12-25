"""Boundary and severity tests for every rule (docs/FINDINGS.md section 2)."""

from __future__ import annotations

from findings_helpers import metric_set

from client_translator.findings import load_thresholds, rules

TH = load_thresholds("generic")
TH_RETAIL = load_thresholds("retail")


# ------------------------------------------------------------------- margin_slide


def test_margin_slide_below_threshold_does_not_fire() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": -1.9,
            "gross_margin_change_pp.l3m_vs_p3m": -0.5,
        }
    )
    assert rules.margin_slide(ms) is None


def test_margin_slide_at_threshold_is_medium() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": -2.0,
            "gross_margin_change_pp.l3m_vs_p3m": -0.5,
        }
    )
    finding = rules.margin_slide(ms)
    assert finding is not None and finding.severity == "medium"
    assert finding.action_key == "review_pricing_and_supplier_costs"


def test_margin_slide_high_at_minus_four() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": -4.0,
            "gross_margin_change_pp.l3m_vs_p3m": -0.5,
        }
    )
    finding = rules.margin_slide(ms)
    assert finding is not None and finding.severity == "high"


def test_margin_slide_needs_recent_drop_too() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": -5.0,
            "gross_margin_change_pp.l3m_vs_p3m": 0.0,  # not < 0
        }
    )
    assert rules.margin_slide(ms) is None


def test_margin_slide_skipped_when_metric_unavailable() -> None:
    ms = metric_set(
        {"gross_margin_change_pp.l3m_vs_p3m": -1.0},
        unavailable=["gross_margin_change_pp.l3m_vs_f3m"],
    )
    assert rules.margin_slide(ms) is None


# --------------------------------------------------------------- net_margin_slide


def test_net_margin_slide_suppressed_when_margin_slide_fired() -> None:
    ms = metric_set({"net_margin_change_pp.l3m_vs_f3m": -5.0})
    assert rules.net_margin_slide(ms, margin_slide_fired=True) is None


def test_net_margin_slide_fires_medium_then_high() -> None:
    ms = metric_set({"net_margin_change_pp.l3m_vs_f3m": -2.0})
    finding = rules.net_margin_slide(ms, margin_slide_fired=False)
    assert finding is not None and finding.severity == "medium"

    ms = metric_set({"net_margin_change_pp.l3m_vs_f3m": -4.0})
    finding = rules.net_margin_slide(ms, margin_slide_fired=False)
    assert finding is not None and finding.severity == "high"


# -------------------------------------------------- expense_outgrowing_revenue


def _expense(share_l3m: float, change: float, gap: float) -> dict[str, float]:
    return {
        "expense_share_pct.marketing.l3m": share_l3m,
        "expense_share_change_pp.marketing.l3m_vs_f3m": change,
        "expense_growth_gap_pp.marketing.l3m_vs_f3m": gap,
    }


def test_expense_outgrowing_all_conditions_at_threshold() -> None:
    ms = metric_set(_expense(TH.min_share, 1.5, 10))
    finding = rules.expense_outgrowing_revenue(ms, TH, "marketing")
    assert finding is not None and finding.severity == "medium"
    assert finding.subject == "marketing"
    assert finding.action_key == "review_marketing_return"


def test_expense_outgrowing_high_when_share_change_big() -> None:
    ms = metric_set(_expense(5.0, 3.0, 20))
    finding = rules.expense_outgrowing_revenue(ms, TH, "marketing")
    assert finding is not None and finding.severity == "high"


def test_expense_outgrowing_needs_every_condition() -> None:
    assert (
        rules.expense_outgrowing_revenue(metric_set(_expense(2.9, 2.0, 20)), TH, "marketing")
        is None
    )
    assert (
        rules.expense_outgrowing_revenue(metric_set(_expense(5.0, 1.4, 20)), TH, "marketing")
        is None
    )
    assert (
        rules.expense_outgrowing_revenue(metric_set(_expense(5.0, 2.0, 9)), TH, "marketing") is None
    )


def test_expense_action_routing_by_category() -> None:
    for category, action in rules.EXPENSE_ACTIONS.items():
        keys = {
            f"expense_share_pct.{category}.l3m": 5.0,
            f"expense_share_change_pp.{category}.l3m_vs_f3m": 2.0,
            f"expense_growth_gap_pp.{category}.l3m_vs_f3m": 20.0,
        }
        finding = rules.expense_outgrowing_revenue(metric_set(keys), TH, category)
        assert finding is not None and finding.action_key == action


# ------------------------------------------------------------------- rent_heavy


def test_rent_heavy_uses_segment_threshold() -> None:
    ms = metric_set({"expense_share_pct.rent.l3m": 10.5})
    assert rules.rent_heavy(ms, TH, suppressed=False) is None  # generic needs >= 12
    retail = rules.rent_heavy(ms, TH_RETAIL, suppressed=False)
    assert retail is not None and retail.severity == "medium"  # retail needs >= 10


def test_rent_heavy_high_four_points_above() -> None:
    ms = metric_set({"expense_share_pct.rent.l3m": 16.0})
    finding = rules.rent_heavy(ms, TH, suppressed=False)
    assert finding is not None and finding.severity == "high"


def test_rent_heavy_suppressed() -> None:
    ms = metric_set({"expense_share_pct.rent.l3m": 20.0})
    assert rules.rent_heavy(ms, TH, suppressed=True) is None


# ------------------------------------------------------- receivables_stretching


def test_receivables_stretching_at_thresholds_medium() -> None:
    ms = metric_set(
        {
            "receivable_days_change.l3m_vs_start": TH.ar_rise_days,
            "receivable_days.last": TH.ar_min_days,
        }
    )
    finding = rules.receivables_stretching(ms, TH)
    assert finding is not None and finding.severity == "medium"
    assert finding.subject == "receivables"


def test_receivables_stretching_high_by_change_or_level() -> None:
    by_change = metric_set({"receivable_days_change.l3m_vs_start": 15, "receivable_days.last": 40})
    assert rules.receivables_stretching(by_change, TH).severity == "high"
    by_level = metric_set({"receivable_days_change.l3m_vs_start": 8, "receivable_days.last": 60})
    assert rules.receivables_stretching(by_level, TH).severity == "high"


def test_receivables_stretching_below_threshold() -> None:
    ms = metric_set({"receivable_days_change.l3m_vs_start": 6, "receivable_days.last": 80})
    assert rules.receivables_stretching(ms, TH) is None


# ---------------------------------------------------------------- inventory_piling


def test_inventory_piling_boundaries() -> None:
    at = metric_set(
        {
            "inventory_days_change.l3m_vs_start": TH.inv_rise_days,
            "inventory_days.last": TH.inv_min_days,
        }
    )
    assert rules.inventory_piling(at, TH).severity == "medium"
    high = metric_set({"inventory_days_change.l3m_vs_start": 20, "inventory_days.last": 40})
    assert rules.inventory_piling(high, TH).severity == "high"
    below = metric_set({"inventory_days_change.l3m_vs_start": 9, "inventory_days.last": 100})
    assert rules.inventory_piling(below, TH) is None


# --------------------------------------------------------------- growth_eating_cash


def _growth(cover: float, ar_change: float, inv_change: float) -> dict[str, float]:
    return {
        "revenue_growth_pct.l3m_vs_f3m": 10.0,
        "net_cash_change_avg_monthly.l3m": -500.0,
        "cash_cover_weeks.last": cover,
        "receivable_days_change.l3m_vs_start": ar_change,
        "inventory_days_change.l3m_vs_start": inv_change,
        "whatif.receivables_faster": 9000.0,
        "whatif.inventory_lower": 100.0,
    }


def test_growth_eating_cash_driver_is_the_rising_item() -> None:
    inv = rules.growth_eating_cash(metric_set(_growth(2.0, 1.0, 20.0)), TH)
    assert inv.action_key == "reduce_stock" and inv.severity == "high"

    ar = rules.growth_eating_cash(metric_set(_growth(10.0, 25.0, 1.0)), TH)
    assert ar.action_key == "chase_receivables" and ar.severity == "medium"


def test_growth_eating_cash_falls_back_to_larger_whatif_when_neither_rose() -> None:
    finding = rules.growth_eating_cash(metric_set(_growth(2.0, 0.0, 0.0)), TH)
    # Receivables what-if (9000) beats inventory (100) when no day-count rose.
    assert finding.action_key == "chase_receivables"


def test_growth_eating_cash_needs_growth_and_falling_cash() -> None:
    ms = metric_set(
        {
            "revenue_growth_pct.l3m_vs_f3m": 4.0,  # < 5
            "net_cash_change_avg_monthly.l3m": -500.0,
        }
    )
    assert rules.growth_eating_cash(ms, TH) is None


# ------------------------------------------------------------------ revenue_decline


def test_revenue_decline_boundaries() -> None:
    assert rules.revenue_decline(metric_set({"revenue_growth_pct.l3m_vs_p3m": -4.9})) is None
    at = rules.revenue_decline(metric_set({"revenue_growth_pct.l3m_vs_p3m": -5.0}))
    assert at is not None and at.severity == "medium"
    deep = rules.revenue_decline(metric_set({"revenue_growth_pct.l3m_vs_p3m": -10.0}))
    assert deep.severity == "high"


# -------------------------------------------------------------------- cash_cover_low


def test_cash_cover_low_boundaries() -> None:
    assert rules.cash_cover_low(metric_set({"cash_cover_weeks.last": TH.cushion_weeks}), TH) is None
    medium = rules.cash_cover_low(metric_set({"cash_cover_weeks.last": 6.0}), TH)
    assert medium is not None and medium.severity == "medium"
    high = rules.cash_cover_low(metric_set({"cash_cover_weeks.last": 3.0}), TH)
    assert high.severity == "high"


# ---------------------------------------------------------- cash_falling_projection


def test_cash_falling_projection_high_when_zero_month_known() -> None:
    ms = metric_set(
        {
            "net_cash_change_avg_monthly.l3m": -500.0,
            "proj_zero_month": 3.0,
            "cash.last": 1000.0,
            "proj_cash.m3": -200.0,
        }
    )
    finding = rules.cash_falling_projection(ms)
    assert finding is not None and finding.severity == "high"


def test_cash_falling_projection_medium_on_floor_only() -> None:
    ms = metric_set(
        {
            "net_cash_change_avg_monthly.l3m": -500.0,
            "proj_below_floor_month": 2.0,
            "cash.last": 1000.0,
            "proj_cash.m3": 200.0,
        },
        unavailable=["proj_zero_month"],
    )
    finding = rules.cash_falling_projection(ms)
    assert finding is not None and finding.severity == "medium"


def test_cash_falling_projection_needs_a_crossing() -> None:
    ms = metric_set(
        {"net_cash_change_avg_monthly.l3m": -500.0},
        unavailable=["proj_zero_month", "proj_below_floor_month"],
    )
    assert rules.cash_falling_projection(ms) is None


# ------------------------------------------------------------------- liquidity_tight


def test_liquidity_tight_boundaries() -> None:
    assert rules.liquidity_tight(metric_set({"current_ratio.last": 1.2})) is None
    medium = rules.liquidity_tight(metric_set({"current_ratio.last": 1.1}))
    assert medium is not None and medium.severity == "medium"
    high = rules.liquidity_tight(metric_set({"current_ratio.last": 0.9}))
    assert high.severity == "high"


# --------------------------------------------------------------------- good news


def test_margin_steady_within_one_point() -> None:
    assert rules.margin_steady(metric_set({"gross_margin_change_pp.l3m_vs_f3m": 0.9})) is not None
    assert rules.margin_steady(metric_set({"gross_margin_change_pp.l3m_vs_f3m": -0.9})) is not None
    assert rules.margin_steady(metric_set({"gross_margin_change_pp.l3m_vs_f3m": 1.0})) is None


def test_cash_cushion_healthy() -> None:
    ms = metric_set({"cash_cover_weeks.last": 12.0, "net_cash_change_avg_monthly.l3m": 0.0})
    finding = rules.cash_cushion_healthy(ms)
    assert finding is not None and finding.polarity == "good"
    low = metric_set({"cash_cover_weeks.last": 11.0, "net_cash_change_avg_monthly.l3m": 10.0})
    assert rules.cash_cushion_healthy(low) is None


def test_sales_growing_healthily() -> None:
    ms = metric_set(
        {"revenue_growth_pct.l3m_vs_f3m": 5.0, "gross_margin_change_pp.l3m_vs_f3m": -1.0}
    )
    assert rules.sales_growing_healthily(ms) is not None
    falling_margin = metric_set(
        {"revenue_growth_pct.l3m_vs_f3m": 8.0, "gross_margin_change_pp.l3m_vs_f3m": -1.1}
    )
    assert rules.sales_growing_healthily(falling_margin) is None


# --------------------------------------------------------------------- baseline


def test_cash_outlook_baseline_always_builds() -> None:
    finding = rules.cash_outlook_baseline(metric_set({"cash.last": 1000.0}))
    assert finding.rule_key == "cash_outlook_baseline"
    assert finding.polarity == "neutral" and finding.severity == "info"
