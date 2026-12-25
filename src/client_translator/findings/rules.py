"""Hand-written finding rules (docs/FINDINGS.md section 2).

Each rule reads metric values by key from the ``MetricSet`` and returns a
``Finding`` or ``None``. A rule is skipped when any metric it needs is
``not_available``. The LLM never runs here: code decides every finding, its
severity, its evidence, its impact figure and its action key. Finding ids are
left empty; ``detect`` assigns ``F01..`` after sorting.
"""

from __future__ import annotations

from client_translator.schema import (
    Finding,
    FindingGroup,
    Metric,
    MetricSet,
    Polarity,
    Severity,
)

# Operating-expense categories, in taxonomy order (docs/METRICS.md section B).
EXPENSE_CATEGORIES = ("payroll", "rent", "marketing", "utilities", "other_opex")

# Which action an outgrowing expense routes to (routing, not product text; the
# action meanings live in config/actions.yaml). docs/FINDINGS.md section 3.
EXPENSE_ACTIONS = {
    "rent": "review_rent",
    "payroll": "review_payroll_hours",
    "marketing": "review_marketing_return",
    "utilities": "review_cost_line",
    "other_opex": "review_cost_line",
}


def _metric(metrics: MetricSet, key: str) -> Metric | None:
    try:
        return metrics.by_key(key)
    except KeyError:
        return None


def _value(metrics: MetricSet, key: str) -> float | None:
    metric = _metric(metrics, key)
    if metric is None or metric.status != "ok" or metric.value is None:
        return None
    return metric.value


def _build(
    metrics: MetricSet,
    *,
    rule_key: str,
    severity: Severity,
    polarity: Polarity,
    group: FindingGroup,
    evidence_keys: list[str],
    impact_key: str | None = None,
    action_key: str | None = None,
    subject: str | None = None,
) -> Finding:
    """Assemble a finding from metric keys, keeping only available metrics."""
    used: list[Metric] = []
    evidence: list[str] = []
    for key in evidence_keys:
        metric = _metric(metrics, key)
        if metric is not None and metric.status == "ok":
            evidence.append(metric.id)
            used.append(metric)
    impact_id: str | None = None
    if impact_key is not None:
        impact = _metric(metrics, impact_key)
        if impact is not None and impact.status == "ok":
            impact_id = impact.id
            used.append(impact)
    assumptions: list[str] = []
    for metric in used:
        if metric.assumption and metric.assumption not in assumptions:
            assumptions.append(metric.assumption)
    return Finding(
        id="",
        rule_key=rule_key,
        severity=severity,
        polarity=polarity,
        group=group,
        subject=subject,
        evidence=evidence,
        impact_metric_id=impact_id,
        action_key=action_key,
        assumptions=assumptions,
    )


# --------------------------------------------------------------------- profit


def margin_slide(metrics: MetricSet) -> Finding | None:
    change_f = _value(metrics, "gross_margin_change_pp.l3m_vs_f3m")
    change_p = _value(metrics, "gross_margin_change_pp.l3m_vs_p3m")
    if change_f is None or change_p is None:
        return None
    if not (change_f <= -2.0 and change_p < 0):
        return None
    severity: Severity = "high" if change_f <= -4.0 else "medium"
    return _build(
        metrics,
        rule_key="margin_slide",
        severity=severity,
        polarity="bad",
        group="profit",
        evidence_keys=[
            "gross_margin_pct.f3m",
            "gross_margin_pct.l3m",
            "gross_margin_change_pp.l3m_vs_f3m",
        ],
        impact_key="whatif.margin_back_to_start",
        action_key="review_pricing_and_supplier_costs",
    )


def net_margin_slide(metrics: MetricSet, *, margin_slide_fired: bool) -> Finding | None:
    change_f = _value(metrics, "net_margin_change_pp.l3m_vs_f3m")
    if change_f is None or margin_slide_fired:
        return None
    if not (change_f <= -2.0):
        return None
    severity: Severity = "high" if change_f <= -4.0 else "medium"
    return _build(
        metrics,
        rule_key="net_margin_slide",
        severity=severity,
        polarity="bad",
        group="profit",
        evidence_keys=[
            "net_margin_pct.f3m",
            "net_margin_pct.l3m",
            "net_margin_change_pp.l3m_vs_f3m",
        ],
        action_key="review_cost_line",
    )


# -------------------------------------------------------------------- expense


def expense_outgrowing_revenue(metrics: MetricSet, thresholds, category: str) -> Finding | None:
    share_l3m = _value(metrics, f"expense_share_pct.{category}.l3m")
    share_change = _value(metrics, f"expense_share_change_pp.{category}.l3m_vs_f3m")
    gap = _value(metrics, f"expense_growth_gap_pp.{category}.l3m_vs_f3m")
    if share_l3m is None or share_change is None or gap is None:
        return None
    if not (share_l3m >= thresholds.min_share and share_change >= 1.5 and gap >= 10):
        return None
    severity: Severity = "high" if share_change >= 3.0 else "medium"
    return _build(
        metrics,
        rule_key="expense_outgrowing_revenue",
        severity=severity,
        polarity="bad",
        group="expense",
        subject=category,
        evidence_keys=[
            f"expense_share_pct.{category}.f3m",
            f"expense_share_pct.{category}.l3m",
            f"expense_growth_pct.{category}.l3m_vs_f3m",
            "revenue_growth_pct.l3m_vs_f3m",
        ],
        impact_key=f"whatif.expense_back_to_start.{category}",
        action_key=EXPENSE_ACTIONS[category],
    )


def rent_heavy(metrics: MetricSet, thresholds, *, suppressed: bool) -> Finding | None:
    if suppressed:
        return None
    share = _value(metrics, "expense_share_pct.rent.l3m")
    if share is None:
        return None
    if not (share >= thresholds.rent_alert_share):
        return None
    severity: Severity = "high" if share >= thresholds.rent_alert_share + 4 else "medium"
    return _build(
        metrics,
        rule_key="rent_heavy",
        severity=severity,
        polarity="bad",
        group="expense",
        subject="rent",
        evidence_keys=["expense_share_pct.rent.l3m"],
        action_key="review_rent",
    )


# ------------------------------------------------------------ working_capital


def receivables_stretching(metrics: MetricSet, thresholds) -> Finding | None:
    change = _value(metrics, "receivable_days_change.l3m_vs_start")
    last = _value(metrics, "receivable_days.last")
    if change is None or last is None:
        return None
    if not (change >= thresholds.ar_rise_days and last >= thresholds.ar_min_days):
        return None
    severity: Severity = "high" if (change >= 15 or last >= thresholds.ar_high_days) else "medium"
    return _build(
        metrics,
        rule_key="receivables_stretching",
        severity=severity,
        polarity="bad",
        group="working_capital",
        subject="receivables",
        evidence_keys=["receivable_days.start", "receivable_days.last"],
        impact_key="whatif.receivables_faster",
        action_key="chase_receivables",
    )


def inventory_piling(metrics: MetricSet, thresholds) -> Finding | None:
    change = _value(metrics, "inventory_days_change.l3m_vs_start")
    last = _value(metrics, "inventory_days.last")
    if change is None or last is None:
        return None
    if not (change >= thresholds.inv_rise_days and last >= thresholds.inv_min_days):
        return None
    severity: Severity = "high" if (change >= 20 or last >= thresholds.inv_high_days) else "medium"
    return _build(
        metrics,
        rule_key="inventory_piling",
        severity=severity,
        polarity="bad",
        group="working_capital",
        subject="inventory",
        evidence_keys=["inventory_days.start", "inventory_days.last"],
        impact_key="whatif.inventory_lower",
        action_key="reduce_stock",
    )


def growth_eating_cash(metrics: MetricSet, thresholds) -> Finding | None:
    growth = _value(metrics, "revenue_growth_pct.l3m_vs_f3m")
    net_change = _value(metrics, "net_cash_change_avg_monthly.l3m")
    if growth is None or net_change is None:
        return None
    if not (growth >= 5 and net_change < 0):
        return None
    cover = _value(metrics, "cash_cover_weeks.last")
    severity: Severity = (
        "high" if (cover is not None and cover < thresholds.cushion_weeks) else "medium"
    )

    # The driver is the working-capital item that is actually rising (the larger
    # positive day-change), not the larger what-if. The what-ifs are 10 days of
    # revenue vs 10 days of COGS, so the receivables what-if is always the larger
    # and would tell a stock-bound shop to chase receivables. Only when neither
    # day-count rose do we fall back to the larger what-if (docs/DECISIONS.md).
    ar_change = _value(metrics, "receivable_days_change.l3m_vs_start")
    inv_change = _value(metrics, "inventory_days_change.l3m_vs_start")
    ar_rose = ar_change is not None and ar_change > 0
    inv_rose = inv_change is not None and inv_change > 0
    if ar_rose and inv_rose:
        receivables_driver = ar_change >= inv_change  # type: ignore[operator]
    elif ar_rose or inv_rose:
        receivables_driver = ar_rose
    else:
        receivables = _value(metrics, "whatif.receivables_faster") or 0.0
        inventory = _value(metrics, "whatif.inventory_lower") or 0.0
        receivables_driver = receivables >= inventory

    if receivables_driver:
        impact_key = "whatif.receivables_faster"
        action_key = "chase_receivables"
    else:
        impact_key = "whatif.inventory_lower"
        action_key = "reduce_stock"

    evidence_keys = ["revenue_growth_pct.l3m_vs_f3m", "net_cash_change_avg_monthly.l3m"]
    if ar_rose:
        evidence_keys.append("receivable_days_change.l3m_vs_start")
    if inv_rose:
        evidence_keys.append("inventory_days_change.l3m_vs_start")

    return _build(
        metrics,
        rule_key="growth_eating_cash",
        severity=severity,
        polarity="bad",
        group="working_capital",
        subject="growth",
        evidence_keys=evidence_keys,
        impact_key=impact_key,
        action_key=action_key,
    )


# -------------------------------------------------------------------- revenue


def revenue_decline(metrics: MetricSet) -> Finding | None:
    growth = _value(metrics, "revenue_growth_pct.l3m_vs_p3m")
    if growth is None:
        return None
    if not (growth <= -5):
        return None
    severity: Severity = "high" if growth <= -10 else "medium"
    return _build(
        metrics,
        rule_key="revenue_decline",
        severity=severity,
        polarity="bad",
        group="revenue",
        evidence_keys=["revenue.p3m", "revenue.l3m", "revenue_growth_pct.l3m_vs_p3m"],
        action_key="review_sales_drivers",
    )


# ----------------------------------------------------------------------- cash


def cash_cover_low(metrics: MetricSet, thresholds) -> Finding | None:
    cover = _value(metrics, "cash_cover_weeks.last")
    if cover is None:
        return None
    if not (cover < thresholds.cushion_weeks):
        return None
    severity: Severity = "high" if cover < thresholds.cash_floor_weeks else "medium"
    return _build(
        metrics,
        rule_key="cash_cover_low",
        severity=severity,
        polarity="bad",
        group="cash",
        subject="cover",
        evidence_keys=["cash_cover_weeks.last", "cash.last"],
        impact_key="whatif.cash_cushion_gap",
        action_key="build_cash_cushion",
    )


def cash_falling_projection(metrics: MetricSet) -> Finding | None:
    net_change = _value(metrics, "net_cash_change_avg_monthly.l3m")
    if net_change is None:
        return None
    zero_month = _value(metrics, "proj_zero_month")
    floor_month = _value(metrics, "proj_below_floor_month")
    if not (net_change < 0 and (zero_month is not None or floor_month is not None)):
        return None
    severity: Severity = "high" if zero_month is not None else "medium"
    evidence_keys = ["cash.last", "net_cash_change_avg_monthly.l3m", "proj_cash.m3"]
    if zero_month is not None:
        evidence_keys.append("proj_zero_month")
    else:
        evidence_keys.append("proj_below_floor_month")
    return _build(
        metrics,
        rule_key="cash_falling_projection",
        severity=severity,
        polarity="bad",
        group="cash",
        subject="projection",
        evidence_keys=evidence_keys,
        impact_key="whatif.cash_cushion_gap",
        action_key="build_cash_cushion",
    )


# ------------------------------------------------------------------- liquidity


def liquidity_tight(metrics: MetricSet) -> Finding | None:
    ratio = _value(metrics, "current_ratio.last")
    if ratio is None:
        return None
    if not (ratio < 1.2):
        return None
    severity: Severity = "high" if ratio < 1.0 else "medium"
    evidence_keys = ["current_ratio.last"]
    if _value(metrics, "current_ratio.start") is not None:
        evidence_keys.append("current_ratio.start")
    return _build(
        metrics,
        rule_key="liquidity_tight",
        severity=severity,
        polarity="bad",
        group="liquidity",
        evidence_keys=evidence_keys,
        action_key="build_cash_cushion",
    )


# -------------------------------------------------------------------- good news


def margin_steady(metrics: MetricSet) -> Finding | None:
    change = _value(metrics, "gross_margin_change_pp.l3m_vs_f3m")
    if change is None:
        return None
    if not (abs(change) < 1.0):
        return None
    return _build(
        metrics,
        rule_key="margin_steady",
        severity="info",
        polarity="good",
        group="profit",
        evidence_keys=["gross_margin_pct.f3m", "gross_margin_pct.l3m"],
    )


def cash_cushion_healthy(metrics: MetricSet) -> Finding | None:
    cover = _value(metrics, "cash_cover_weeks.last")
    net_change = _value(metrics, "net_cash_change_avg_monthly.l3m")
    if cover is None or net_change is None:
        return None
    if not (cover >= 12 and net_change >= 0):
        return None
    return _build(
        metrics,
        rule_key="cash_cushion_healthy",
        severity="info",
        polarity="good",
        group="cash",
        evidence_keys=["cash_cover_weeks.last", "net_cash_change_avg_monthly.l3m"],
    )


def sales_growing_healthily(metrics: MetricSet) -> Finding | None:
    growth = _value(metrics, "revenue_growth_pct.l3m_vs_f3m")
    margin_change = _value(metrics, "gross_margin_change_pp.l3m_vs_f3m")
    if growth is None or margin_change is None:
        return None
    if not (growth >= 5 and margin_change >= -1.0):
        return None
    return _build(
        metrics,
        rule_key="sales_growing_healthily",
        severity="info",
        polarity="good",
        group="revenue",
        evidence_keys=["revenue_growth_pct.l3m_vs_f3m", "gross_margin_change_pp.l3m_vs_f3m"],
    )


# -------------------------------------------------------------------- baseline


def cash_outlook_baseline(metrics: MetricSet) -> Finding:
    """Always-present neutral finding so the memo's cash section is never empty."""
    return _build(
        metrics,
        rule_key="cash_outlook_baseline",
        severity="info",
        polarity="neutral",
        group="cash",
        evidence_keys=[
            "cash.last",
            "net_cash_change_avg_monthly.l3m",
            "proj_cash.m3",
            "cash_cover_weeks.last",
        ],
    )


__all__ = [
    "EXPENSE_ACTIONS",
    "EXPENSE_CATEGORIES",
    "cash_cover_low",
    "cash_cushion_healthy",
    "cash_falling_projection",
    "cash_outlook_baseline",
    "expense_outgrowing_revenue",
    "growth_eating_cash",
    "inventory_piling",
    "liquidity_tight",
    "margin_slide",
    "margin_steady",
    "net_margin_slide",
    "receivables_stretching",
    "rent_heavy",
    "revenue_decline",
    "sales_growing_healthily",
]
