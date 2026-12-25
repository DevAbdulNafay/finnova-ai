"""Live narration against a real provider (docs/LLM_CONTRACT.md section 10.6).

Marked ``llm``: skipped by the default ``uv run pytest -q`` run and only exercised
with ``uv run pytest -q -m llm``. The provider is ``LLM_PROVIDER`` (default
``anthropic``): Anthropic needs ``ANTHROPIC_API_KEY``, Groq (the free option) needs
``GROQ_API_KEY``. One memo per synthetic business must assemble, validate, and
report its first-try figure traceability.
"""

from __future__ import annotations

import os

import pytest
from metrics_helpers import SEGMENTS, synthetic_financials
from metrics_helpers import context as make_context
from verify_helpers import synthetic_case

from client_translator.llm import build_live_client
from client_translator.llm.narrate import narrate

pytestmark = pytest.mark.llm

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")

_KEY_ENV = {"anthropic": "ANTHROPIC_API_KEY", "groq": "GROQ_API_KEY"}


@pytest.fixture(scope="module")
def client():
    provider = (os.environ.get("LLM_PROVIDER") or "anthropic").strip().lower()
    key_env = _KEY_ENV.get(provider)
    if key_env is None:
        pytest.skip(f"no live client for LLM_PROVIDER={provider!r}")
    if not os.environ.get(key_env):
        pytest.skip(f"{key_env} is not set")
    return build_live_client(provider)


@pytest.mark.parametrize("slug", SLUGS)
def test_live_memo_validates(client, slug: str) -> None:
    _, plan, metric_set, findings_by_id = synthetic_case(slug)
    context = make_context(segment=SEGMENTS[slug])
    months = synthetic_financials(slug).months

    outcome = narrate(client, plan, findings_by_id, metric_set, context, months)

    report = outcome.report
    total = report.attempts[0].figures_found
    first_try_rate = report.figures_verified_first_try / total if total else 0
    print(
        f"\n[{slug}] final_pass={report.final_pass} "
        f"attempts={len(report.attempts)} dropped={report.dropped_claim_ids} "
        f"first_try={report.figures_verified_first_try}/{total} "
        f"({first_try_rate:.0%})"
    )

    # After the loop, the memo the accountant sees always passes the verifier.
    assert report.final_pass is True
    assert outcome.memo.headline.text
