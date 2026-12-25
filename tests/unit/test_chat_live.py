"""Opt-in provider smoke tests. Use synthetic data only."""

from __future__ import annotations

import os

import pytest
from metrics_helpers import context as make_context
from verify_helpers import synthetic_case

from client_translator.llm import build_live_client, chat, load_chat_settings
from client_translator.verify.report import ordered_claims


@pytest.mark.llm
@pytest.mark.parametrize(
    ("question", "expected"),
    [
        ("How much cash is on hand at the last month-end?", "cash.last"),
        ("What were my sales for the last three months?", "revenue.l3m"),
        ("What was my net profit in the last three months?", "net_profit.l3m"),
        ("Hello", None),
        ("What was the weather in June?", None),
    ],
)
def test_live_chat(question: str, expected: str | None) -> None:
    settings = load_chat_settings()
    provider = settings.provider
    if not os.getenv(f"{provider.upper()}_API_KEY"):
        pytest.skip("Live provider not configured")
    memo, _, metrics, findings = synthetic_case("greenleaf_grocer")
    result = chat(
        build_live_client(provider),
        question,
        approved_memo=ordered_claims(memo),
        findings=list(findings.values()),
        metric_set=metrics,
        history=[],
        context=make_context(segment="retail"),
        settings=settings,
    )
    if expected:
        assert result.answer.status == "answered"
        assert metrics.by_key(expected).id in {span.metric_id for span in result.matches}
    elif question == "Hello":
        assert result.answer.status == "answered"
    else:
        assert result.answer.status == "out_of_scope"
