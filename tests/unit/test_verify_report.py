"""The single-pass report's figure counts and pass flag (docs/LLM_CONTRACT.md 6.5).

Milestone 5a produces a one-attempt report; the retry/drop/fallback assembly and
``dropped_claim_ids`` are Milestone 5b, so they stay empty here.
"""

from __future__ import annotations

from verify_helpers import synthetic_case

from client_translator.verify import verify_memo
from client_translator.verify.faults import digit_swap


def test_clean_report_counts() -> None:
    memo, plan, metric_set, findings_by_id = synthetic_case("greenleaf_grocer")
    report = verify_memo(memo, plan, metric_set, findings_by_id)

    assert report.final_pass is True
    assert len(report.attempts) == 1
    assert report.attempts[0].index == 0
    assert report.figures_total == report.attempts[0].figures_found
    assert report.figures_verified_first_try == report.figures_total
    assert report.figures_verified_final == report.figures_total
    assert report.dropped_claim_ids == []


def test_corrupted_report_drops_one_figure() -> None:
    memo, plan, metric_set, findings_by_id = synthetic_case("greenleaf_grocer")
    clean = verify_memo(memo, plan, metric_set, findings_by_id)

    fault = digit_swap(memo, metric_set, findings_by_id)
    report = verify_memo(fault.memo, plan, metric_set, findings_by_id)

    assert report.final_pass is False
    assert report.figures_total == clean.figures_total
    # Exactly the swapped figure fails to verify.
    assert report.figures_verified_final == clean.figures_verified_final - 1
    assert report.attempts[0].violations
