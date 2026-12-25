"""The narration retry -> drop -> fallback loop against FakeClient (section 6.5).

A good draft passes first try; a draft that corrects on retry succeeds; a draft
that never corrects has its offending claim dropped (a leak removed, a required
claim replaced with number-free fallback copy); a schema-invalid tool result
counts as a failed attempt. No figure is ever edited in place.
"""

from __future__ import annotations

import copy as copymod
import random

from ingest_helpers import month_range
from metrics_helpers import context as make_context
from verify_helpers import random_clean_memo

from client_translator.llm import FakeClient
from client_translator.llm.narrate import load_fallback_copy, narrate
from client_translator.schema import Memo

MONTHS = list(month_range(12, (2025, 11)))
CONTEXT = make_context()


def _draft(memo: Memo) -> dict:
    def claim(c) -> dict:
        return {
            "text": c.text,
            "finding_ids": list(c.finding_ids),
            "metric_ids": list(c.metric_ids),
        }

    draft = {
        "headline": claim(memo.headline),
        "leaks": [claim(x) for x in memo.leaks],
        "cash_outlook": claim(memo.cash_outlook),
        "actions": [claim(x) for x in memo.actions],
    }
    if memo.going_well is not None:
        draft["going_well"] = claim(memo.going_well)
    return draft


def _corrupt(draft: dict, path: str, text: str) -> dict:
    out = copymod.deepcopy(draft)
    if "[" in path:
        key, rest = path.split("[")
        out[key][int(rest.rstrip("]"))]["text"] = text
    else:
        out[path]["text"] = text
    return out


def _case():
    """A controlled clean memo with one leak, a headline, cash and two actions."""
    memo, plan, metric_set, findings_by_id = random_clean_memo(random.Random(0))
    return _draft(memo), plan, metric_set, findings_by_id


def _run(responses, plan, metric_set, findings_by_id):
    client = FakeClient(responses)
    outcome = narrate(client, plan, findings_by_id, metric_set, CONTEXT, MONTHS)
    return client, outcome


def test_good_memo_passes_first_try() -> None:
    good, plan, metric_set, findings_by_id = _case()
    client, outcome = _run([good], plan, metric_set, findings_by_id)

    assert len(client.calls) == 1
    assert outcome.report.final_pass is True
    assert outcome.report.dropped_claim_ids == []
    assert len(outcome.report.attempts) == 1
    assert outcome.report.attempts[0].violations == []
    assert outcome.report.figures_total == outcome.report.figures_verified_final

    # The provider was called for the write_memo tool with the narration system prompt.
    assert client.calls[0]["tool_name"] == "write_memo"
    assert "HARD RULES" in client.calls[0]["system"]


def test_retry_corrects_then_succeeds() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "leaks[0]", "A problem shows up worth about $88,888,888 this period.")
    client, outcome = _run([bad, good], plan, metric_set, findings_by_id)

    assert len(client.calls) == 2
    assert outcome.report.final_pass is True
    assert outcome.report.dropped_claim_ids == []
    assert len(outcome.report.attempts) == 2
    assert outcome.report.attempts[0].violations  # the first try failed
    # The retry turn carried the violation list back to the model.
    assert "failed verification" in client.calls[1]["messages"][-1]["content"]


def test_exhaustion_drops_a_leak() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "leaks[0]", "A problem shows up worth about $88,888,888 this period.")
    client, outcome = _run([bad, bad, bad], plan, metric_set, findings_by_id)

    assert len(client.calls) == 3  # MAX_RETRIES = 2 means at most 3 calls
    assert outcome.report.final_pass is True
    assert "leaks[0]" in outcome.report.dropped_claim_ids
    assert outcome.memo.leaks == []  # the only leak was removed


def test_exhaustion_falls_back_headline() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "headline", "Your position is about $88,888,888 right now.")
    _, outcome = _run([bad, bad, bad], plan, metric_set, findings_by_id)

    assert outcome.report.final_pass is True
    assert "headline" in outcome.report.dropped_claim_ids
    assert outcome.memo.headline.status == "dropped"
    assert outcome.memo.headline.text == load_fallback_copy().headline
    assert outcome.memo.headline.metric_ids == []


def test_exhaustion_falls_back_cash() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "cash_outlook", "Cash points to about $88,888,888 over the next period.")
    _, outcome = _run([bad, bad, bad], plan, metric_set, findings_by_id)

    assert outcome.report.final_pass is True
    assert "cash_outlook" in outcome.report.dropped_claim_ids
    assert outcome.memo.cash_outlook.status == "dropped"
    assert outcome.memo.cash_outlook.text == load_fallback_copy().cash


def test_exhaustion_falls_back_action() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "actions[0]", "Do this thing worth $77,777,777 for you.")
    _, outcome = _run([bad, bad, bad], plan, metric_set, findings_by_id)

    assert outcome.report.final_pass is True
    assert "actions[0]" in outcome.report.dropped_claim_ids
    assert len(outcome.memo.actions) == 2  # the slot is kept, filled with fallback copy
    key = plan.actions[0].action_key
    assert outcome.memo.actions[0].text == load_fallback_copy().action(key)
    assert outcome.memo.actions[0].status == "dropped"


def test_schema_invalid_counts_as_failed_attempt() -> None:
    good, plan, metric_set, findings_by_id = _case()
    client, outcome = _run([{"not": "a memo"}, good], plan, metric_set, findings_by_id)

    assert len(client.calls) == 2
    assert len(outcome.report.attempts) == 2
    assert outcome.report.attempts[0].violations[0].code == "BAD_STRUCTURE"
    assert outcome.report.final_pass is True


def test_advice_injection_is_dropped() -> None:
    good, plan, metric_set, findings_by_id = _case()
    bad = _corrupt(good, "leaks[0]", "You should invest in new premises to grow faster.")
    _, outcome = _run([bad, bad, bad], plan, metric_set, findings_by_id)

    assert outcome.report.final_pass is True
    assert "leaks[0]" in outcome.report.dropped_claim_ids
    memo = outcome.memo
    texts = " ".join(
        claim.text for claim in (memo.headline, *memo.leaks, memo.cash_outlook, *memo.actions)
    )
    assert "invest" not in texts
