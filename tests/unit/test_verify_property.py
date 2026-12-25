"""Property test: templated memos always verify (docs/LLM_CONTRACT.md section 10.3).

For many seeded random metric sets, a memo built by copying the metrics' display
strings verbatim must pass verification with no violations. Uses a seeded stdlib
``random`` so the run is deterministic and adds no dependency.
"""

from __future__ import annotations

import random

from verify_helpers import random_clean_memo

from client_translator.verify import verify_memo

SEEDS = 200


def test_templated_memos_always_verify() -> None:
    for seed in range(SEEDS):
        rng = random.Random(seed)
        memo, plan, metric_set, findings_by_id = random_clean_memo(rng)
        report = verify_memo(memo, plan, metric_set, findings_by_id)
        assert report.final_pass, (
            f"seed {seed} failed: {[v.model_dump() for v in report.attempts[0].violations]}"
        )
        assert report.figures_verified_final == report.figures_total
