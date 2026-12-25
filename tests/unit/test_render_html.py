"""The standalone HTML export (docs/UI_SPEC.md sections 5, 6)."""

from __future__ import annotations

from datetime import UTC, datetime

from verify_helpers import synthetic_case

from client_translator.render import memo_html
from client_translator.schema import Approval, BusinessContext

SLUG = "greenleaf_grocer"


def _context() -> BusinessContext:
    return BusinessContext(
        name="Greenleaf Grocer", currency_code="USD", currency_symbol="$", segment="retail"
    )


def _approval() -> Approval:
    return Approval(approved_by="Pat, CPA", approved_at=datetime(2026, 10, 15, tzinfo=UTC))


def test_export_is_standalone_html_with_stamp_and_disclaimer() -> None:
    memo, _plan, metric_set, findings_by_id = synthetic_case(SLUG)
    html = memo_html(
        memo,
        metric_set,
        findings_by_id,
        _context(),
        approval=_approval(),
        last_month="2026-10",
    )
    assert html.lstrip().startswith("<!DOCTYPE html>")
    assert "Pat, CPA" in html  # the approval stamp names the accountant
    assert "2026-10-15" in html
    assert "not tax, legal, or investment advice" in html  # disclaimer
    assert "Oct 2026" in html  # the period line


def test_export_wraps_every_verified_figure_as_a_chip() -> None:
    memo, _plan, metric_set, findings_by_id = synthetic_case(SLUG)
    html = memo_html(
        memo,
        metric_set,
        findings_by_id,
        _context(),
        approval=_approval(),
        last_month="2026-10",
    )
    # The headline cites a currency figure; it must be a chip, not bare text.
    assert '<span class="fig"' in html


def test_export_substitutes_business_name() -> None:
    memo, plan, metric_set, findings_by_id = synthetic_case(SLUG)
    # Inject the placeholder into the headline, as a real memo would carry it.
    headline = memo.headline.model_copy(update={"text": "{{BUSINESS}} had a mixed quarter."})
    memo = memo.model_copy(update={"headline": headline})
    html = memo_html(
        memo,
        metric_set,
        findings_by_id,
        _context(),
        approval=None,
        last_month="2026-10",
    )
    assert "{{BUSINESS}}" not in html
    assert "Greenleaf Grocer had a mixed quarter." in html
