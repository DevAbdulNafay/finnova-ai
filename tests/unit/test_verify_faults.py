"""Every fault is detected on every synthetic business (docs/LLM_CONTRACT.md 6.6).

For each business the clean templated memo verifies with no violations; each of
the eight injected faults then fails verification, raising at least one of its
expected violation codes. The original memo is never mutated by an injector.
"""

from __future__ import annotations

import pytest
from verify_helpers import synthetic_case

from client_translator.verify import verify_memo
from client_translator.verify.faults import ALL_FAULTS

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


@pytest.mark.parametrize("slug", SLUGS)
@pytest.mark.parametrize("fault_fn", ALL_FAULTS, ids=lambda fn: fn.__name__)
def test_fault_is_detected(slug: str, fault_fn) -> None:
    memo, plan, metric_set, findings_by_id = synthetic_case(slug)

    clean = verify_memo(memo, plan, metric_set, findings_by_id)
    assert clean.final_pass, [v.model_dump() for v in clean.attempts[0].violations]

    fault = fault_fn(memo, metric_set, findings_by_id)

    # The injector must not touch the original memo.
    assert verify_memo(memo, plan, metric_set, findings_by_id).final_pass

    report = verify_memo(fault.memo, plan, metric_set, findings_by_id)
    assert not report.final_pass, f"{fault.name} was not detected"
    produced = {v.code for v in report.attempts[0].violations}
    assert produced & set(fault.expected_codes), (
        f"{fault.name}: expected one of {fault.expected_codes}, got {sorted(produced)}"
    )
