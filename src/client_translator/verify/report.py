"""Assemble a single-pass verification report over a whole memo (section 6.5).

This runs one verification pass across every claim and the structure checks, and
reports the figure counts the evaluation needs. The multi-attempt
retry/drop/fallback loop and the population of ``dropped_claim_ids`` live in
Milestone 5b (narration); see the package docstring.
"""

from __future__ import annotations

from client_translator.schema import (
    Attempt,
    Claim,
    Finding,
    Memo,
    MemoPlan,
    MetricSet,
    VerificationReport,
)

from . import codes
from .check import check_structure, verify_claim_detailed
from .config import VerifierConfig, load_verifier_config


def ordered_claims(memo: Memo) -> list[Claim]:
    """Every claim in memo order; ids carry their position (``leaks[0]`` ...)."""
    claims = [memo.headline, *memo.leaks, memo.cash_outlook, *memo.actions]
    if memo.going_well is not None:
        claims.append(memo.going_well)
    return claims


def verify_memo(
    memo: Memo,
    plan: MemoPlan,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    *,
    config: VerifierConfig | None = None,
) -> VerificationReport:
    """Verify every claim plus the memo's structure in one pass.

    The returned report has a single attempt; ``figures_verified_first_try`` and
    ``figures_verified_final`` are equal because only one pass has run.
    """
    config = config or load_verifier_config()

    violations = []
    figures_found = 0
    figures_verified = 0
    claims_by_id: dict[str, Claim] = {}
    for claim in ordered_claims(memo):
        claims_by_id[claim.id] = claim
        result = verify_claim_detailed(claim, metric_set, findings_by_id, config=config)
        violations.extend(result.violations)
        figures_found += result.figures_found
        figures_verified += result.figures_verified

    violations.extend(check_structure(claims_by_id, plan, metric_set, findings_by_id))
    violations = codes.sort_violations(violations)

    attempt = Attempt(
        index=0,
        figures_found=figures_found,
        figures_verified=figures_verified,
        violations=violations,
    )
    return VerificationReport(
        attempts=[attempt],
        dropped_claim_ids=[],
        final_pass=not violations,
        figures_total=figures_found,
        figures_verified_first_try=figures_verified,
        figures_verified_final=figures_verified,
    )


__all__ = ["ordered_claims", "verify_memo"]
