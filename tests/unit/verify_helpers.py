"""Helpers for the verifier tests (Milestone 5a).

``build_clean_memo`` templates each selected finding's exact ``display`` strings
into short claim text and cites the matching ids, producing a ``Memo`` that the
verifier passes with zero violations. This stands in for the real narration
(Milestone 5b): it is the "memo built by templating display strings" that
LLM_CONTRACT.md section 10 requires to always verify, and the clean memo the
fault injectors corrupt.

``random_metric_set`` / ``random_clean_memo`` drive the property test with a
seeded stdlib ``random`` (no new dependency); values are generated already at
each unit's display precision so the templated display round-trips exactly.
"""

from __future__ import annotations

import random
from datetime import UTC, datetime

from metrics_helpers import SEGMENTS, synthetic_metrics

from client_translator.findings import detect, load_thresholds
from client_translator.findings import plan as build_plan
from client_translator.metrics.formatting import format_metric
from client_translator.schema import (
    ActionChoice,
    Claim,
    Finding,
    Memo,
    MemoMeta,
    MemoPlan,
    Metric,
    MetricSet,
)

_HEADLINE_LEAD = "Your cash position is around"
_LEAK_LEAD = "A problem shows up in the figures"
_CASH_LEAD = "Over the next 3 months your cash trend points to"
_STRENGTH_LEAD = "The good news is a steady figure of"
_ACTION_TEXT = (
    "Set a plan to act on this and review it with your accountant over the coming months.",
    "Check this regularly and follow up on it over the coming months.",
)
_NO_ISSUE = "No major issues were found in the last 3 months."


def _meta() -> MemoMeta:
    return MemoMeta(
        model="FakeClient",
        number_mode="literal",
        prompt_version="narrate-v1",
        generated_at=datetime(2026, 12, 2, tzinfo=UTC),
        replay=False,
    )


def _available(finding: Finding, metric_set: MetricSet, limit: int) -> list[Metric]:
    """Up to ``limit`` of the finding's evidence/impact metrics that have a display."""
    ids = list(finding.evidence)
    if finding.impact_metric_id:
        ids.append(finding.impact_metric_id)
    out: list[Metric] = []
    for metric_id in ids:
        metric = metric_set.metrics.get(metric_id)
        if metric is not None and metric.display:
            out.append(metric)
        if len(out) >= limit:
            break
    return out


def _templated_claim(
    claim_id: str, finding: Finding, metric_set: MetricSet, lead: str, *, limit: int = 2
) -> Claim:
    metrics = _available(finding, metric_set, limit)
    pieces = " and ".join(metric.display for metric in metrics)  # type: ignore[misc]
    text = f"{lead} {pieces}." if pieces else f"{lead}."
    return Claim(
        id=claim_id,
        text=text,
        finding_ids=[finding.id],
        metric_ids=[metric.id for metric in metrics],
        status="verified",
    )


def build_clean_memo(findings: list[Finding], metric_set: MetricSet, plan: MemoPlan) -> Memo:
    """A fully verifiable memo for the given plan, templated from display strings."""
    by_id = {finding.id: finding for finding in findings}

    if plan.headline_finding is not None:
        headline = _templated_claim(
            "headline", by_id[plan.headline_finding], metric_set, _HEADLINE_LEAD, limit=1
        )
    else:
        headline = Claim(
            id="headline", text=_NO_ISSUE, finding_ids=[], metric_ids=[], status="verified"
        )

    leaks = [
        _templated_claim(f"leaks[{i}]", by_id[fid], metric_set, _LEAK_LEAD)
        for i, fid in enumerate(plan.leak_findings)
    ]

    cash = _templated_claim("cash_outlook", by_id[plan.cash_finding], metric_set, _CASH_LEAD)

    actions = [
        Claim(
            id=f"actions[{i}]",
            text=_ACTION_TEXT[i],
            finding_ids=[choice.finding_id],
            metric_ids=[],
            status="verified",
        )
        for i, choice in enumerate(plan.actions)
    ]

    going_well: Claim | None = None
    if plan.strength_finding is not None:
        going_well = _templated_claim(
            "going_well", by_id[plan.strength_finding], metric_set, _STRENGTH_LEAD, limit=1
        )

    return Memo(
        headline=headline,
        leaks=leaks,
        cash_outlook=cash,
        actions=actions,
        going_well=going_well,
        meta=_meta(),
    )


def synthetic_case(slug: str) -> tuple[Memo, MemoPlan, MetricSet, dict[str, Finding]]:
    """The clean memo, plan, metrics and findings-by-id for one synthetic business."""
    metric_set = synthetic_metrics(slug)
    thresholds = load_thresholds(SEGMENTS[slug])
    findings = detect(metric_set, thresholds)
    plan = build_plan(findings, metric_set, thresholds)
    memo = build_clean_memo(findings, metric_set, plan)
    return memo, plan, metric_set, {finding.id: finding for finding in findings}


# --- property-test fixtures ---------------------------------------------------

_UNITS = ("currency", "pct", "pp", "days", "weeks", "months", "ratio", "count")


def _random_value(unit: str, rng: random.Random) -> float:
    """A value already at the unit's display precision, so the display round-trips."""
    if unit == "currency":
        return float(rng.randint(-50_000, 50_000))
    if unit in ("pct", "pp", "weeks", "months"):
        return round(rng.uniform(0.1, 95.0), 1)
    if unit in ("days", "count"):
        return float(rng.randint(1, 180))
    return round(rng.uniform(0.05, 5.0), 2)  # ratio


def random_metric_set(rng: random.Random) -> MetricSet:
    metrics: dict[str, Metric] = {}
    for i in range(rng.randint(3, 8)):
        unit = rng.choice(_UNITS)
        value = _random_value(unit, rng)
        formatted = format_metric(unit, value, currency_symbol="$")
        metric_id = f"M{i:02d}"
        metrics[metric_id] = Metric(
            id=metric_id,
            key=f"k{i}",
            label=f"metric {i}",
            value=value,
            unit=unit,  # type: ignore[arg-type]
            period_label="",
            status="ok",
            kind="derived",
            display=formatted.display,
            direction=formatted.direction,
        )
    return MetricSet(metrics=metrics)


def random_clean_memo(rng: random.Random) -> tuple[Memo, MemoPlan, MetricSet, dict[str, Finding]]:
    """A metric set plus a verifiable memo citing a single finding over all metrics."""
    metric_set = random_metric_set(rng)
    finding = Finding(
        id="F01",
        rule_key="synthetic",
        severity="medium",
        polarity="bad",
        group="cash",
        evidence=list(metric_set.metrics),
    )
    plan = MemoPlan(
        headline_finding="F01",
        leak_findings=["F01"],
        cash_finding="F01",
        actions=[
            ActionChoice(action_key="monthly_cash_check", finding_id="F01"),
            ActionChoice(action_key="book_review_call", finding_id="F01"),
        ],
        strength_finding=None,
    )
    memo = build_clean_memo([finding], metric_set, plan)
    return memo, plan, metric_set, {"F01": finding}
