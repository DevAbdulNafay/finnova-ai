"""One reproducing case per violation code (docs/LLM_CONTRACT.md 6.2, 6.3).

Also pins two tuned behaviours recorded in docs/DECISIONS.md (Pre-M4): forbidden
terms match on word boundaries, so "new borrowing" passes while "borrow" is
blocked; and structural literals never false-reject.
"""

from __future__ import annotations

from client_translator.schema import ActionChoice, Claim, MemoPlan, Metric, MetricSet
from client_translator.verify import check_structure, verify_text
from client_translator.verify.codes import (
    BAD_STRUCTURE,
    FORBIDDEN_CONTENT,
    MISSING_CITATION,
    UNKNOWN_ID,
    UNKNOWN_NUMBER,
    WRONG_ATTRIBUTION,
)


def _metric(metric_id: str, value: float, unit: str, display: str) -> Metric:
    return Metric(
        id=metric_id,
        key=metric_id.lower(),
        label=metric_id,
        value=value,
        unit=unit,  # type: ignore[arg-type]
        period_label="",
        status="ok",
        kind="derived",
        display=display,
        direction=None,
    )


def _set(*metrics: Metric) -> MetricSet:
    return MetricSet(metrics={m.id: m for m in metrics})


def _codes(text: str, *, finding_ids=(), metric_ids=(), metric_set=None, findings_by_id=None):
    return {
        v.code
        for v in verify_text(
            text,
            finding_ids=list(finding_ids),
            metric_ids=list(metric_ids),
            metric_set=metric_set or MetricSet(metrics={}),
            findings_by_id=findings_by_id or {},
        )
    }


def test_missing_citation() -> None:
    ms = _set(_metric("M1", 12345, "currency", "$12,345"))
    assert MISSING_CITATION in _codes("Sales were $12,345.", metric_set=ms)


def test_unknown_id() -> None:
    assert UNKNOWN_ID in _codes("Nothing to see here.", metric_ids=["M99"])


def test_unknown_number() -> None:
    ms = _set(_metric("M1", 12345, "currency", "$12,345"))
    codes = _codes("The total was $99,999.", metric_ids=["M1"], metric_set=ms)
    assert UNKNOWN_NUMBER in codes


def test_wrong_attribution() -> None:
    # $678 is a real metric, but not the one the claim is allowed to cite.
    ms = _set(
        _metric("M1", 12345, "currency", "$12,345"),
        _metric("M2", 678, "currency", "$678"),
    )
    codes = _codes("The total was $678.", metric_ids=["M1"], metric_set=ms)
    assert WRONG_ATTRIBUTION in codes


def test_forbidden_content_blocks_borrow() -> None:
    assert FORBIDDEN_CONTENT in _codes("You should invest the surplus.")
    assert FORBIDDEN_CONTENT in _codes("Consider whether to borrow.")


def test_word_boundary_lets_borrowing_pass() -> None:
    # The projection caveat mentions "new borrowing" as a phrase; "borrow" alone
    # is the forbidden term, and \bborrow\b does not match inside "borrowing".
    assert FORBIDDEN_CONTENT not in _codes("This trend assumes no new borrowing.")


def test_structural_literals_do_not_false_reject() -> None:
    # Whitelisted structure numbers are masked, so an uncited claim with only
    # structural literals raises nothing.
    assert _codes("Over the last 3 months we noted two things.") == set()


def _plan() -> MemoPlan:
    return MemoPlan(
        headline_finding="F1",
        leak_findings=["F1"],
        cash_finding="F1",
        actions=[
            ActionChoice(action_key="a", finding_id="F1"),
            ActionChoice(action_key="b", finding_id="F1"),
        ],
        strength_finding=None,
    )


def _claim(claim_id: str, text: str) -> Claim:
    return Claim(id=claim_id, text=text, finding_ids=["F1"], metric_ids=[], status="verified")


def test_bad_structure_wrong_action_count() -> None:
    claims = {
        "headline": _claim("headline", "A short headline."),
        "leaks[0]": _claim("leaks[0]", "A leak."),
        "cash_outlook": _claim("cash_outlook", "Cash looks steady."),
        "actions[0]": _claim("actions[0]", "Only one action, not two."),
    }
    violations = check_structure(claims, _plan(), MetricSet(metrics={}), {})
    assert any(v.code == BAD_STRUCTURE and v.claim_id == "actions" for v in violations)


def test_bad_structure_headline_too_long() -> None:
    long_headline = " ".join(["word"] * 25)
    claims = {
        "headline": _claim("headline", long_headline),
        "leaks[0]": _claim("leaks[0]", "A leak."),
        "cash_outlook": _claim("cash_outlook", "Cash looks steady."),
        "actions[0]": _claim("actions[0]", "First action."),
        "actions[1]": _claim("actions[1]", "Second action."),
    }
    violations = check_structure(claims, _plan(), MetricSet(metrics={}), {})
    assert any(v.code == BAD_STRUCTURE and v.claim_id == "headline" for v in violations)
