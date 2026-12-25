"""Deterministic memo draft for FIXTURE_MODE and demos (docs/DECISIONS.md M6a).

``template_memo_draft`` builds a ``write_memo`` tool-input draft by templating each
selected finding's exact ``display`` strings into short claim text and citing the
matching ids. Fed through the real ``narrate()`` loop with a ``FakeClient``, it
produces a memo that passes the verifier for any business, with no API key. This is
the shipped counterpart of the test-only ``verify_helpers.build_clean_memo``.
"""

from __future__ import annotations

from typing import Any

from client_translator.privacy import load_action_meanings
from client_translator.schema import Claim, Finding, Memo, MemoPlan, Metric, MetricSet

_HEADLINE_LEAD = "Your key figure to watch is"
_LEAK_LEAD = "An area worth watching in the figures is"
_CASH_LEAD = "Over the next 3 months your cash trend points to"
_STRENGTH_LEAD = "A steady, positive figure is"
_NO_ISSUE = "No major issues were found in your recent figures."


def _available(finding: Finding, metric_set: MetricSet, limit: int) -> list[Metric]:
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


def _claim(finding: Finding, metric_set: MetricSet, lead: str, *, limit: int = 2) -> dict[str, Any]:
    metrics = _available(finding, metric_set, limit)
    pieces = " and ".join(metric.display for metric in metrics)  # type: ignore[misc]
    if lead == _LEAK_LEAD and finding.subject and pieces:
        lead = lead.replace("the figures", f"the {finding.subject} figures")
    text = f"{lead} {pieces}." if pieces else f"{lead}."

    return {
        "text": text,
        "finding_ids": [finding.id],
        "metric_ids": [metric.id for metric in metrics],
    }


def template_memo_draft(
    plan: MemoPlan, findings_by_id: dict[str, Finding], metric_set: MetricSet
) -> dict[str, Any]:
    """A verifiable ``write_memo`` draft templated from the plan's display strings."""
    by_id = findings_by_id

    if plan.headline_finding is not None:
        headline = _claim(by_id[plan.headline_finding], metric_set, _HEADLINE_LEAD, limit=1)
    else:
        headline = {"text": _NO_ISSUE, "finding_ids": [], "metric_ids": []}

    meanings = load_action_meanings()

    draft: dict[str, Any] = {
        "headline": headline,
        "leaks": [_claim(by_id[fid], metric_set, _LEAK_LEAD) for fid in plan.leak_findings],
        "cash_outlook": _claim(by_id[plan.cash_finding], metric_set, _CASH_LEAD),
        "actions": [
            {
                "text": meanings.get(choice.action_key, "Review this regularly."),
                "finding_ids": [choice.finding_id],
                "metric_ids": [],
            }
            for choice in plan.actions
        ],
    }

    if plan.strength_finding is not None:
        draft["going_well"] = _claim(
            by_id[plan.strength_finding], metric_set, _STRENGTH_LEAD, limit=1
        )
    return draft


_CHAT_LEAD = "From your reports, the relevant figure is"


def _pick_chat_metric(metric_set: MetricSet, question: str) -> Metric | None:
    """Pick a display-carrying metric whose label word appears in the question,
    else the first currency metric, else the first available metric. Deterministic."""
    available = [m for m in metric_set.metrics.values() if m.display is not None]
    if not available:
        return None
    lowered = question.lower()
    for metric in available:
        words = [w for w in metric.label.lower().replace(",", " ").split() if len(w) > 3]
        if any(word in lowered for word in words):
            return metric
    for metric in available:
        if metric.unit == "currency":
            return metric
    return available[0]


def template_chat_answer(metric_set: MetricSet, question: str) -> dict[str, Any]:
    """A deterministic, verifiable ``answer`` tool draft for FIXTURE_MODE and demos.

    It copies one real metric's ``display`` string and cites that metric, so it
    always passes the verifier with no API key. The pre-LLM gate still runs first
    in :func:`chat`, so a tax/legal/investment question is refused before this is
    ever reached."""
    metric = _pick_chat_metric(metric_set, question)
    if metric is None:
        return {"status": "out_of_scope", "text": "", "metric_ids": [], "finding_ids": []}
    return {
        "status": "answered",
        "text": f"{_CHAT_LEAD} {metric.display}.",
        "metric_ids": [metric.id],
        "finding_ids": [],
    }


def _claim_to_draft(claim: Claim) -> dict[str, Any]:
    return {
        "text": claim.text,
        "finding_ids": list(claim.finding_ids),
        "metric_ids": list(claim.metric_ids),
    }


def memo_to_draft(memo: Memo) -> dict[str, Any]:
    """Serialize a ``Memo`` back into a ``write_memo`` tool-input draft.

    Used by the Verifier lab to replay a corrupted memo through the real
    ``narrate`` retry loop with a ``FakeClient``, so the recovery shown is the
    genuine machinery, not a mock-up."""
    draft: dict[str, Any] = {
        "headline": _claim_to_draft(memo.headline),
        "leaks": [_claim_to_draft(claim) for claim in memo.leaks],
        "cash_outlook": _claim_to_draft(memo.cash_outlook),
        "actions": [_claim_to_draft(claim) for claim in memo.actions],
    }
    if memo.going_well is not None:
        draft["going_well"] = _claim_to_draft(memo.going_well)
    return draft


__all__ = ["memo_to_draft", "template_chat_answer", "template_memo_draft"]
