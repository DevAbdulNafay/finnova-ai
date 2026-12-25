"""Run the rules, dedupe, sort and assign finding ids (docs/FINDINGS.md section 5).

``detect`` implements steps 1-4 of the selection algorithm: run every rule, drop
findings whose metrics are unavailable, dedupe, sort, and assign stable ``F01..``
ids in sorted order. ``plan`` (in ``plan.py``) does the selection steps 5-9. The
split matches the two functions in docs/SPEC.md section 5; ids are assigned once,
here, so the stored findings and the plan agree.
"""

from __future__ import annotations

from client_translator.schema import Finding, MetricSet

from . import rules
from .thresholds import Thresholds

SEVERITY_RANK = {"high": 0, "medium": 1, "low": 2, "info": 3}

# Sort tie-breaker after severity (docs/FINDINGS.md section 5.3). Good-news and
# the baseline are appended so ordering among them is deterministic; they are
# all severity "info" and so always sort after the bad-news findings.
PRIORITY = (
    "cash_falling_projection",
    "cash_cover_low",
    "growth_eating_cash",
    "liquidity_tight",
    "margin_slide",
    "expense_outgrowing_revenue",
    "receivables_stretching",
    "inventory_piling",
    "revenue_decline",
    "net_margin_slide",
    "rent_heavy",
    "margin_steady",
    "cash_cushion_healthy",
    "sales_growing_healthily",
    "cash_outlook_baseline",
)


def _priority(rule_key: str) -> int:
    try:
        return PRIORITY.index(rule_key)
    except ValueError:
        return len(PRIORITY)


def _impact_value(metrics: MetricSet, finding: Finding) -> float:
    if finding.impact_metric_id is None:
        return 0.0
    metric = metrics.metrics.get(finding.impact_metric_id)
    if metric is None or metric.value is None:
        return 0.0
    return metric.value


def _dedupe(findings: list[Finding]) -> list[Finding]:
    """At most one finding per (polarity, group, subject); keep higher severity.

    Polarity is part of the key so a bad finding never erases a good one in the
    same group (docs/DECISIONS.md, pre-M4).
    """
    best: dict[tuple[str, str, str | None], Finding] = {}
    order: list[tuple[str, str, str | None]] = []
    for finding in findings:
        key = (finding.polarity, finding.group, finding.subject)
        current = best.get(key)
        if current is None:
            best[key] = finding
            order.append(key)
        elif SEVERITY_RANK[finding.severity] < SEVERITY_RANK[current.severity]:
            best[key] = finding
    return [best[key] for key in order]


def _sort(metrics: MetricSet, findings: list[Finding]) -> list[Finding]:
    return sorted(
        findings,
        key=lambda finding: (
            SEVERITY_RANK[finding.severity],
            _priority(finding.rule_key),
            -_impact_value(metrics, finding),
        ),
    )


def _assign_ids(findings: list[Finding]) -> list[Finding]:
    return [
        finding.model_copy(update={"id": f"F{index:02d}"})
        for index, finding in enumerate(findings, start=1)
    ]


def detect(metric_set: MetricSet, thresholds: Thresholds) -> list[Finding]:
    """Every finding for one business, deduped, sorted and ``F01..`` numbered."""
    found: list[Finding] = []

    margin = rules.margin_slide(metric_set)
    if margin is not None:
        found.append(margin)
    net_margin = rules.net_margin_slide(metric_set, margin_slide_fired=margin is not None)
    if net_margin is not None:
        found.append(net_margin)

    rent_outgrowing = False
    for category in rules.EXPENSE_CATEGORIES:
        expense = rules.expense_outgrowing_revenue(metric_set, thresholds, category)
        if expense is not None:
            found.append(expense)
            rent_outgrowing = rent_outgrowing or category == "rent"
    rent = rules.rent_heavy(metric_set, thresholds, suppressed=rent_outgrowing)
    if rent is not None:
        found.append(rent)

    for working_capital in (
        rules.receivables_stretching(metric_set, thresholds),
        rules.inventory_piling(metric_set, thresholds),
        rules.growth_eating_cash(metric_set, thresholds),
    ):
        if working_capital is not None:
            found.append(working_capital)

    decline = rules.revenue_decline(metric_set)
    if decline is not None:
        found.append(decline)

    for cash in (
        rules.cash_cover_low(metric_set, thresholds),
        rules.cash_falling_projection(metric_set),
    ):
        if cash is not None:
            found.append(cash)

    liquidity = rules.liquidity_tight(metric_set)
    if liquidity is not None:
        found.append(liquidity)

    for good in (
        rules.margin_steady(metric_set),
        rules.cash_cushion_healthy(metric_set),
        rules.sales_growing_healthily(metric_set),
    ):
        if good is not None:
            found.append(good)

    found.append(rules.cash_outlook_baseline(metric_set))

    found = _dedupe(found)
    found = _sort(metric_set, found)
    return _assign_ids(found)


__all__ = ["detect"]
