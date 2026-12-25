"""Zero false rejects on clean templated memos (M5a acceptance).

A memo whose claims are templated from the exact display strings of the selected
findings must verify with no violations for each synthetic business.
"""

from __future__ import annotations

import pytest
from verify_helpers import synthetic_case

from client_translator.verify import verify_memo

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


@pytest.mark.parametrize("slug", SLUGS)
def test_clean_memo_has_no_violations(slug: str) -> None:
    memo, plan, metric_set, findings_by_id = synthetic_case(slug)
    report = verify_memo(memo, plan, metric_set, findings_by_id)
    assert report.final_pass, [v.model_dump() for v in report.attempts[0].violations]
    assert report.figures_total > 0
    assert report.figures_verified_final == report.figures_total
