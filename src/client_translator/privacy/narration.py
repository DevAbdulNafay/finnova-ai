"""Build the narration input the model is given (docs/LLM_CONTRACT.md section 2).

The model gets only this JSON: aggregated, plan-referenced metrics and findings,
with every figure pre-formatted into its ``display`` string. It never receives
raw ledger rows, account labels, file names, or the business name. Only metrics
referenced by the plan's findings (their evidence and impact) are included.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import lru_cache
from pathlib import Path

import yaml

from client_translator.metrics.windows import parse_month
from client_translator.schema import (
    BusinessContext,
    Finding,
    MemoPlan,
    MetricSet,
    NarrationActionChoice,
    NarrationActionMeaning,
    NarrationFinding,
    NarrationInput,
    NarrationMetric,
    NarrationPeriods,
    NarrationPlan,
)

from .masking import PLACEHOLDER

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
ACTIONS_PATH = CONFIG_DIR / "actions.yaml"

_MONTH_ABBR = (
    "Jan",
    "Feb",
    "Mar",
    "Apr",
    "May",
    "Jun",
    "Jul",
    "Aug",
    "Sep",
    "Oct",
    "Nov",
    "Dec",
)


@lru_cache(maxsize=4)
def _load_actions(path: Path) -> dict[str, str]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    actions = data.get("actions", {}) or {}
    return {key: str(spec.get("meaning", "")) for key, spec in actions.items()}


def load_action_meanings(path: Path | str | None = None) -> dict[str, str]:
    """Map every action key to its canonical meaning from config/actions.yaml."""
    resolved = Path(path) if path is not None else ACTIONS_PATH
    return _load_actions(resolved.resolve())


def _format_period(months: Sequence[str]) -> str:
    """Render a window as ``"Aug to Oct 2026"`` (or ``"Oct 2026"`` for one month)."""
    first_year, first_month = parse_month(months[0])
    last_year, last_month = parse_month(months[-1])
    start = _MONTH_ABBR[first_month - 1]
    end = _MONTH_ABBR[last_month - 1]
    if months[0] == months[-1]:
        return f"{end} {last_year}"
    if first_year == last_year:
        return f"{start} to {end} {last_year}"
    return f"{start} {first_year} to {end} {last_year}"


def _periods(months: Sequence[str]) -> NarrationPeriods:
    names = list(months)
    last3 = _format_period(names[-3:])
    previous3 = _format_period(names[-6:-3]) if len(names) >= 6 else _format_period(names[:-3])
    first3 = _format_period(names[:3]) if len(names) >= 9 else None
    return NarrationPeriods(last3=last3, previous3=previous3, first3=first3)


def _referenced_finding_ids(plan: MemoPlan) -> list[str]:
    """Plan finding ids in reading order, deduped (headline, leaks, cash, actions, strength)."""
    ordered: list[str] = []
    for fid in (
        plan.headline_finding,
        *plan.leak_findings,
        plan.cash_finding,
        *(choice.finding_id for choice in plan.actions),
        plan.strength_finding,
    ):
        if fid is not None and fid not in ordered:
            ordered.append(fid)
    return ordered


def _narration_finding(finding: Finding) -> NarrationFinding:
    return NarrationFinding(
        id=finding.id,
        rule_key=finding.rule_key,
        subject=finding.subject,
        severity=finding.severity,
        polarity=finding.polarity,
        evidence=list(finding.evidence),
        impact=finding.impact_metric_id,
        assumptions=list(finding.assumptions),
    )


def build_narration_input(
    plan: MemoPlan,
    findings_by_id: dict[str, Finding],
    metric_set: MetricSet,
    context: BusinessContext,
    months: Sequence[str],
    *,
    action_meanings: dict[str, str] | None = None,
) -> NarrationInput:
    """Assemble the model's entire view of the business (section 2).

    Only the plan's findings and the metrics they cite (evidence + impact, with a
    display string) are included, in catalog order. The business name never
    enters this structure.
    """
    meanings = load_action_meanings() if action_meanings is None else action_meanings

    finding_ids = _referenced_finding_ids(plan)
    findings = [findings_by_id[fid] for fid in finding_ids if fid in findings_by_id]

    # Metric ids any included finding cites (evidence + impact), deduped.
    cited: set[str] = set()
    for finding in findings:
        cited.update(finding.evidence)
        if finding.impact_metric_id:
            cited.add(finding.impact_metric_id)

    # Emit in catalog order (the metric_set's own ordering); skip the unavailable.
    metrics = [
        NarrationMetric(
            id=metric.id,
            key=metric.key,
            label=metric.label,
            display=metric.display,
            direction=metric.direction,
        )
        for metric in metric_set.metrics.values()
        if metric.id in cited and metric.display is not None
    ]

    action_keys: list[str] = []
    for choice in plan.actions:
        if choice.action_key not in action_keys:
            action_keys.append(choice.action_key)

    narration_plan = NarrationPlan(
        headline_source_finding=plan.headline_finding,
        leaks=list(plan.leak_findings),
        cash=plan.cash_finding,
        actions=[
            NarrationActionChoice(action_key=choice.action_key, finding=choice.finding_id)
            for choice in plan.actions
        ],
        strength=plan.strength_finding,
    )

    return NarrationInput(
        language=context.language,
        currency_code=context.currency_code,
        business_placeholder=PLACEHOLDER,
        segment=context.segment,
        periods=_periods(months),
        plan=narration_plan,
        findings=[_narration_finding(finding) for finding in findings],
        metrics=metrics,
        actions=[
            NarrationActionMeaning(action_key=key, meaning=meanings.get(key, ""))
            for key in action_keys
        ],
    )


__all__ = ["build_narration_input", "load_action_meanings"]
