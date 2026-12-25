"""Select what goes in the memo (docs/FINDINGS.md section 5, steps 5-9).

``plan`` is pure selection over the already-sorted, already-numbered findings from
``detect``. It never recomputes or re-ranks; it picks the headline, up to three
leaks, one cash item, exactly two actions and an optional strength.
"""

from __future__ import annotations

from client_translator.schema import ActionChoice, Finding, MemoPlan, MetricSet

from .thresholds import Thresholds

LEAK_GROUPS = {"profit", "expense", "working_capital", "revenue"}
CASH_GROUPS = {"cash", "liquidity"}
# Generic fillers when the selected findings supply fewer than two actions
# (docs/FINDINGS.md section 5.7), in order.
GENERIC_ACTIONS = ("monthly_cash_check", "book_review_call")


def plan(findings: list[Finding], metric_set: MetricSet, thresholds: Thresholds) -> MemoPlan:
    bad = [finding for finding in findings if finding.polarity == "bad"]

    headline_finding = bad[0].id if bad else None
    leak_findings = [finding.id for finding in bad if finding.group in LEAK_GROUPS][:3]

    baseline = next(
        (finding for finding in findings if finding.rule_key == "cash_outlook_baseline"),
        None,
    )
    cash_bad = next((finding for finding in bad if finding.group in CASH_GROUPS), None)
    if cash_bad is not None:
        cash_finding = cash_bad.id
    elif baseline is not None:
        cash_finding = baseline.id
    else:  # pragma: no cover - the baseline is always present
        cash_finding = findings[-1].id

    actions: list[ActionChoice] = []
    used_actions: set[str] = set()
    for finding in bad:
        if finding.action_key and finding.action_key not in used_actions:
            actions.append(ActionChoice(action_key=finding.action_key, finding_id=finding.id))
            used_actions.add(finding.action_key)
            if len(actions) == 2:
                break
    for generic in GENERIC_ACTIONS:
        if len(actions) >= 2:
            break
        if generic not in used_actions:
            # Generic fills reference the cash finding (always present) so the
            # narration has a finding to anchor to; they carry no figures.
            actions.append(ActionChoice(action_key=generic, finding_id=cash_finding))
            used_actions.add(generic)

    strength_finding = next(
        (finding.id for finding in findings if finding.polarity == "good"),
        None,
    )

    return MemoPlan(
        headline_finding=headline_finding,
        leak_findings=leak_findings,
        cash_finding=cash_finding,
        actions=actions,
        strength_finding=strength_finding,
    )


__all__ = ["plan"]
