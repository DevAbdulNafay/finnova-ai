"""Claim-scoped matching and checks (docs/LLM_CONTRACT.md 6.2, 6.3, 6.4).

Every numeric token in a claim must match a metric the claim is allowed to cite.
The allowed set is the claim's own cited metrics plus the evidence and impact
metrics of its cited findings, plus any numbers inside those metrics' assumption
strings. Tokens are matched by magnitude AND unit so a unit swap is caught even
when the digits are unchanged.
"""

from __future__ import annotations

from dataclasses import dataclass

from client_translator.schema import Claim, Finding, MemoPlan, Metric, MetricSet, Violation

from . import codes
from .config import VerifierConfig, load_verifier_config
from .numbers import (
    CURRENCY,
    DAYS,
    MONTHS,
    PCT,
    PLAIN,
    PP,
    WEEKS,
    Token,
    extract_numbers,
    mask_spans,
)

# How the display unit of a metric maps onto a token unit.
_METRIC_UNIT_TO_TOKEN = {
    "currency": CURRENCY,
    "pct": PCT,
    "pp": PP,
    "days": DAYS,
    "weeks": WEEKS,
    "months": MONTHS,
    "ratio": PLAIN,
    "count": PLAIN,
}

_WORD_LIMITS = {"headline": 20, "leak": 35, "strength": 35, "action": 35, "cash": 45}


def _metric_precision(metric: Metric) -> float:
    unit = metric.unit
    if unit in ("currency", "days", "count"):
        value = abs(metric.value or 0.0)
        return 10_000.0 if unit == "currency" and value >= 1_000_000 else 1.0
    if unit == "ratio":
        return 0.01
    return 0.1  # pct, pp, weeks, months


def _matches(token: Token, metric: Metric) -> bool:
    if metric.value is None:
        return False
    if _METRIC_UNIT_TO_TOKEN.get(metric.unit) != token.unit:
        return False
    target = abs(metric.value)
    diff = abs(token.value - target)
    if token.scaled:
        return diff <= 0.005 * max(target, 1e-9)
    tol = min(token.precision, _metric_precision(metric)) / 2.0
    return diff <= tol


def _excerpt(text: str, token: Token, width: int = 24) -> str:
    start = max(0, token.start - width)
    end = min(len(text), token.end + width)
    return text[start:end]


def _allowed_metrics(
    claim: Claim,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
) -> tuple[list[Metric], list[Violation]]:
    """Resolve the claim's allowed metrics; emit UNKNOWN_ID for bad citations."""
    allowed: dict[str, Metric] = {}
    violations: list[Violation] = []

    for metric_id in claim.metric_ids:
        metric = metric_set.metrics.get(metric_id)
        if metric is None:
            violations.append(
                codes.make_violation(codes.UNKNOWN_ID, claim.id, metric_id, metric_id)
            )
        else:
            allowed[metric.id] = metric

    for finding_id in claim.finding_ids:
        finding = findings_by_id.get(finding_id)
        if finding is None:
            violations.append(
                codes.make_violation(codes.UNKNOWN_ID, claim.id, finding_id, finding_id)
            )
            continue
        ids = list(finding.evidence)
        if finding.impact_metric_id:
            ids.append(finding.impact_metric_id)
        for metric_id in ids:
            metric = metric_set.metrics.get(metric_id)
            if metric is not None:
                allowed[metric.id] = metric

    # Numbers inside the allowed metrics' assumption strings are also allowed.
    for metric in list(allowed.values()):
        if metric.assumption:
            for extra in extract_numbers(metric.assumption):
                allowed.setdefault(f"_assume:{metric.id}:{extra.start}", _as_metric(metric, extra))

    return list(allowed.values()), violations


def _as_metric(base: Metric, token: Token) -> Metric:
    """Wrap an assumption-string number as a pseudo-metric with the token's unit."""
    unit = next((u for u, t in _METRIC_UNIT_TO_TOKEN.items() if t == token.unit), "count")
    return base.model_copy(update={"value": token.value, "unit": unit})


@dataclass(frozen=True, slots=True)
class Span:
    """A verified numeric token and the metric it matched (for UI source chips)."""

    start: int
    end: int
    metric_id: str


@dataclass(frozen=True, slots=True)
class ClaimResult:
    """One claim's verification: violations, per-figure counts (section 6.5) and
    the matched spans the UI turns into source chips (docs/SPEC.md section 5A)."""

    violations: list[Violation]
    figures_found: int
    figures_verified: int
    matches: list[Span]


@dataclass(frozen=True, slots=True)
class VerifyResult:
    """What an edited claim or chat answer check returns: violations and matches."""

    violations: list[Violation]
    matches: list[Span]


def verify_claim_detailed(
    claim: Claim,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    *,
    config: VerifierConfig | None = None,
) -> ClaimResult:
    """Verify one claim and report how many figures it carried and verified.

    ``figures_found`` is every numeric token in the claim (structural literals
    already masked out); ``figures_verified`` is those that matched an allowed
    metric. The difference equals the number of per-figure violations
    (``MISSING_CITATION`` / ``UNKNOWN_NUMBER`` / ``WRONG_ATTRIBUTION``).
    """
    config = config or load_verifier_config()
    violations: list[Violation] = []

    # Forbidden content runs on the raw text (section 6.3).
    if config.forbidden is not None:
        for hit in config.forbidden.finditer(claim.text):
            violations.append(
                codes.make_violation(
                    codes.FORBIDDEN_CONTENT,
                    claim.id,
                    hit.group(0),
                    _excerpt(claim.text, _span(hit)),
                )
            )

    masked = mask_spans(claim.text, config.structural) if config.structural else claim.text
    tokens = extract_numbers(masked)

    allowed, id_violations = _allowed_metrics(claim, metric_set, findings_by_id)
    violations.extend(id_violations)

    has_citation = bool(claim.metric_ids or claim.finding_ids)
    verified = 0
    matches: list[Span] = []
    for token in tokens:
        matched = next((metric for metric in allowed if _matches(token, metric)), None)
        if matched is not None:
            verified += 1
            if matched.id in metric_set.metrics:
                matches.append(Span(start=token.start, end=token.end, metric_id=matched.id))
            continue
        if not has_citation:
            violations.append(
                codes.make_violation(
                    codes.MISSING_CITATION, claim.id, token.text, _excerpt(claim.text, token)
                )
            )
            continue
        elsewhere = any(_matches(token, metric) for metric in metric_set.metrics.values())
        code = codes.WRONG_ATTRIBUTION if elsewhere else codes.UNKNOWN_NUMBER
        violations.append(
            codes.make_violation(code, claim.id, token.text, _excerpt(claim.text, token))
        )

    return ClaimResult(
        violations=codes.sort_violations(violations),
        figures_found=len(tokens),
        figures_verified=verified,
        matches=matches,
    )


def verify_claim(
    claim: Claim,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    *,
    config: VerifierConfig | None = None,
) -> list[Violation]:
    """Return just the violations for one claim (thin wrapper over the counts)."""
    return verify_claim_detailed(claim, metric_set, findings_by_id, config=config).violations


class _Span:
    __slots__ = ("start", "end")

    def __init__(self, start: int, end: int) -> None:
        self.start, self.end = start, end


def _span(match) -> _Span:
    return _Span(match.start(), match.end())


def verify_text(
    text: str,
    *,
    finding_ids: list[str],
    metric_ids: list[str],
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    claim_id: str = "text",
    config: VerifierConfig | None = None,
) -> list[Violation]:
    """Verify a bare string, returning only its violations (thin wrapper)."""
    return verify_text_detailed(
        text,
        finding_ids=finding_ids,
        metric_ids=metric_ids,
        metric_set=metric_set,
        findings_by_id=findings_by_id,
        claim_id=claim_id,
        config=config,
    ).violations


def verify_text_detailed(
    text: str,
    *,
    finding_ids: list[str],
    metric_ids: list[str],
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    claim_id: str = "text",
    config: VerifierConfig | None = None,
) -> VerifyResult:
    """Verify a bare string and return its violations and matched spans.

    Used by accountant edits and chat answers (docs/SPEC.md section 5A): the spans
    become the UI's source chips, computed at read time and never stored.
    """
    claim = Claim(
        id=claim_id,
        text=text,
        finding_ids=list(finding_ids),
        metric_ids=list(metric_ids),
        status="verified",
    )
    result = verify_claim_detailed(claim, metric_set, findings_by_id, config=config)
    return VerifyResult(violations=result.violations, matches=result.matches)


def _word_count(text: str) -> int:
    return len(text.split())


def check_structure(
    claims: dict[str, Claim],
    plan: MemoPlan,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
) -> list[Violation]:
    """Counts, order and length limits for the whole memo (section 6.3)."""
    violations: list[Violation] = []

    def flag(claim_id: str, detail: str) -> None:
        violations.append(codes.make_violation(codes.BAD_STRUCTURE, claim_id, detail, detail))

    limits = {
        "headline": ("headline", _WORD_LIMITS["headline"]),
        "cash_outlook": ("cash", _WORD_LIMITS["cash"]),
    }
    for claim_id, claim in claims.items():
        kind = claim_id.split("[")[0]
        label = limits.get(claim_id, (kind, _WORD_LIMITS.get(kind, 35)))
        if _word_count(claim.text) > label[1]:
            flag(claim_id, f"over {label[1]} words")

    if len(plan.leak_findings) != sum(1 for cid in claims if cid.startswith("leaks")):
        flag("leaks", "leak count does not match the plan")
    if sum(1 for cid in claims if cid.startswith("actions")) != 2:
        flag("actions", "memo must have exactly two actions")
    if (plan.strength_finding is not None) != ("going_well" in claims):
        flag("going_well", "strength presence does not match the plan")

    return codes.sort_violations(violations)


__all__ = [
    "ClaimResult",
    "Span",
    "VerifyResult",
    "check_structure",
    "verify_claim",
    "verify_claim_detailed",
    "verify_text",
    "verify_text_detailed",
]
