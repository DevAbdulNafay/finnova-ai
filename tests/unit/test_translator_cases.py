"""Ten end-to-end test cases verifying the Client Translator pipeline.

Covers synthetic business translation (metrics -> findings -> plan -> memo -> verify),
currency formatting, business-name privacy masking, retry recovery, fallback drops,
forbidden advice blocking, numbers-locked client chat, and HTML memo export.
"""

from __future__ import annotations

import copy as copymod
import json
from datetime import UTC, datetime

import pytest
from metrics_helpers import SEGMENTS, synthetic_financials

from client_translator.findings import detect, load_thresholds
from client_translator.findings import plan as build_plan
from client_translator.llm import (
    FakeClient,
    chat,
    load_chat_copy,
    load_chat_rules,
    load_fallback_copy,
    narrate,
    template_chat_answer,
    template_memo_draft,
)
from client_translator.metrics import compute_metrics
from client_translator.privacy import PLACEHOLDER
from client_translator.render import memo_html
from client_translator.schema import Approval, BusinessContext
from client_translator.verify.report import ordered_claims


def _translate_business(
    slug: str,
    *,
    name: str = "Demo Business",
    currency_code: str = "USD",
    currency_symbol: str = "$",
):
    financials = synthetic_financials(slug)
    context = BusinessContext(
        name=name,
        currency_code=currency_code,
        currency_symbol=currency_symbol,
        segment=SEGMENTS[slug],
    )
    metric_set = compute_metrics(financials, context)
    thresholds = load_thresholds(context.segment)
    findings = detect(metric_set, thresholds)
    plan = build_plan(findings, metric_set, thresholds)
    by_id = {f.id: f for f in findings}
    draft = template_memo_draft(plan, by_id, metric_set)
    client = FakeClient([draft])
    outcome = narrate(client, plan, by_id, metric_set, context, financials.months)
    return financials, context, metric_set, by_id, plan, draft, client, outcome


@pytest.mark.parametrize(
    "slug",
    [
        "greenleaf_grocer",
        "needle_and_thread_boutique",
        "ridgeline_contracting",
    ],
)
def test_case_1_to_3_synthetic_businesses_translate_and_verify(slug: str) -> None:
    """Test cases 1-3: all three synthetic businesses translate cleanly end-to-end."""
    _, _, _, _, _, _, _, outcome = _translate_business(slug)

    assert outcome.report.final_pass is True
    assert outcome.report.dropped_claim_ids == []
    assert outcome.report.figures_total > 0
    assert outcome.report.figures_verified_final == outcome.report.figures_total
    assert len(outcome.memo.actions) == 2
    assert outcome.memo.headline.status == "verified"


def test_case_4_business_name_is_masked_before_llm_and_restored_in_html() -> None:
    """Test case 4: real business name never reaches LLM payload, but appears in HTML."""
    secret_name = "Bright Harbor Dental"
    financials, context, metric_set, by_id, _, _, client, outcome = _translate_business(
        "greenleaf_grocer", name=secret_name
    )

    payload_json = json.dumps(client.calls[0]["messages"])
    assert secret_name not in payload_json
    assert secret_name.lower() not in client.calls[0]["system"].lower()
    assert outcome.narration_input.business_placeholder == PLACEHOLDER

    html_doc = memo_html(
        outcome.memo,
        metric_set,
        by_id,
        context,
        approval=Approval(approved_by="Pat, CPA", approved_at=datetime(2026, 12, 5, tzinfo=UTC)),
        last_month=financials.months[-1],
    )
    assert secret_name in html_doc
    assert PLACEHOLDER not in html_doc


def _retail_setup():
    financials = synthetic_financials("greenleaf_grocer")
    context = BusinessContext(
        name="Greenleaf", currency_code="USD", currency_symbol="$", segment="retail"
    )
    metric_set = compute_metrics(financials, context)
    thresholds = load_thresholds("retail")
    findings = detect(metric_set, thresholds)
    plan = build_plan(findings, metric_set, thresholds)
    by_id = {f.id: f for f in findings}
    return financials, context, metric_set, findings, plan, by_id


def test_case_5_non_usd_currency_translates_and_verifies() -> None:
    """Test case 5: non-USD currency symbols (PKR) format and verify accurately."""
    _, _, metric_set, _, _, _, _, outcome = _translate_business(
        "greenleaf_grocer",
        name="Karachi Fresh Mart",
        currency_code="PKR",
        currency_symbol="₨",
    )

    assert outcome.report.final_pass is True
    assert outcome.report.dropped_claim_ids == []
    currency_displays = [
        m.display for m in metric_set.metrics.values() if m.unit == "currency" and m.display
    ]
    assert any(d.startswith("₨") or d.startswith("-₨") for d in currency_displays)


def test_case_6_hallucinated_number_is_caught_and_recovered_on_retry() -> None:
    """Test case 6: invented figures fail attempt 1 and recover cleanly on retry."""
    financials, context, metric_set, _, plan, by_id = _retail_setup()

    clean = template_memo_draft(plan, by_id, metric_set)
    hallucinated = copymod.deepcopy(clean)
    hallucinated["headline"]["text"] = "Your revenue surged to $999,123,456 this quarter."

    client = FakeClient([hallucinated, clean])
    outcome = narrate(client, plan, by_id, metric_set, context, financials.months)

    assert len(client.calls) == 2
    assert outcome.report.final_pass is True
    assert outcome.report.dropped_claim_ids == []
    assert any(v.code == "UNKNOWN_NUMBER" for v in outcome.report.attempts[0].violations)


def test_case_7_unrecoverable_claims_fall_back_or_drop_safely() -> None:
    """Test case 7: exhausted retries replace required claims with fallback and drop leaks."""
    financials, context, metric_set, _, plan, by_id = _retail_setup()

    clean = template_memo_draft(plan, by_id, metric_set)
    broken = copymod.deepcopy(clean)
    broken["headline"]["text"] = "Invented figure $777,777,777 in headline."
    if broken["leaks"]:
        broken["leaks"][0]["text"] = "Invented figure $666,666,666 in leak."

    client = FakeClient([broken, broken, broken])
    outcome = narrate(client, plan, by_id, metric_set, context, financials.months)

    assert outcome.report.final_pass is True
    assert "headline" in outcome.report.dropped_claim_ids
    assert outcome.memo.headline.status == "dropped"
    assert outcome.memo.headline.text == load_fallback_copy().headline
    if clean["leaks"]:
        assert "leaks[0]" in outcome.report.dropped_claim_ids
        assert len(outcome.memo.leaks) == len(clean["leaks"]) - 1


def test_case_8_forbidden_tax_or_borrowing_advice_is_blocked_in_narration_and_chat() -> None:
    """Test case 8: forbidden tax/borrowing advice is flagged in memos and refused in chat."""
    financials, context, metric_set, findings, plan, by_id = _retail_setup()

    clean = template_memo_draft(plan, by_id, metric_set)
    forbidden_draft = copymod.deepcopy(clean)
    forbidden_draft["actions"][0]["text"] = "You should borrow money and deduct it on taxes."

    narrate_client = FakeClient([forbidden_draft, clean])
    narrate_outcome = narrate(narrate_client, plan, by_id, metric_set, context, financials.months)
    assert any(v.code == "FORBIDDEN_CONTENT" for v in narrate_outcome.report.attempts[0].violations)

    chat_client = FakeClient([])
    chat_outcome = chat(
        chat_client,
        "Can I deduct my delivery van for tax?",
        approved_memo=ordered_claims(narrate_outcome.memo),
        findings=findings,
        metric_set=metric_set,
        history=[],
        context=context,
    )
    assert chat_outcome.blocked_by_gate is True
    assert chat_outcome.answer.status == "blocked"
    assert len(chat_client.calls) == 0


def test_case_9_chat_answers_with_verified_numbers_and_blocks_hallucinations() -> None:
    """Test case 9: client chat passes verified answers and falls back on unverified numbers."""
    _, context, metric_set, by_id, _, _, _, outcome = _translate_business("greenleaf_grocer")
    findings = list(by_id.values())
    approved = ordered_claims(outcome.memo)

    # Clean answer templated from real metrics verifies and emits figure spans.
    question = "How much cash do I have?"
    clean_answer = template_chat_answer(metric_set, question)
    ok_client = FakeClient([clean_answer])
    ok_out = chat(
        ok_client,
        question,
        approved_memo=approved,
        findings=findings,
        metric_set=metric_set,
        history=[],
        context=context,
        rules=load_chat_rules(),
        copy=load_chat_copy(),
    )
    assert ok_out.answer.status == "answered"
    assert ok_out.answer.metric_ids
    assert ok_out.matches

    # Hallucinated answer on every attempt falls back to cannot_confirm.
    bad_answer = {
        "status": "answered",
        "text": "Your cash balance is $888,999,000.",
        "metric_ids": ok_out.answer.metric_ids,
        "finding_ids": [],
    }
    bad_client = FakeClient([bad_answer, bad_answer])
    bad_out = chat(
        bad_client,
        question,
        approved_memo=approved,
        findings=findings,
        metric_set=metric_set,
        history=[],
        context=context,
        rules=load_chat_rules(),
        copy=load_chat_copy(),
    )
    assert bad_out.answer.text == load_chat_copy().cannot_confirm
    assert bad_out.matches == []


def test_case_10_approved_html_export_contains_traceable_chips_and_approval() -> None:
    """Test case 10: exported HTML renders traceable chips, approval stamp, and disclaimer."""
    financials, context, metric_set, by_id, _, _, _, outcome = _translate_business(
        "ridgeline_contracting", name="Ridgeline Contracting"
    )
    approval = Approval(
        approved_by="Jordan Lee, CPA",
        approved_at=datetime(2026, 12, 5, tzinfo=UTC),
    )
    rendered = memo_html(
        outcome.memo,
        metric_set,
        by_id,
        context,
        approval=approval,
        last_month=financials.months[-1],
    )

    assert '<span class="fig"' in rendered
    assert "Jordan Lee, CPA" in rendered
    assert "Ridgeline Contracting" in rendered
    assert "2026-12-05" in rendered
    assert "<script" not in rendered.lower()
