"""Narrate a memo and close the retry -> drop -> fallback loop (docs/LLM_CONTRACT.md 6.5).

The model writes a memo from the narration input; the verifier checks every number
in it. On violations the model is asked again with the violation list (at most
``max_retries`` retries, so up to 3 calls total). If violations remain, each
offending claim is dropped: a required claim (headline, cash, action) becomes
fixed number-free fallback copy, and an optional claim (a leak, the strength) is
removed. A figure is never edited in place.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError

from client_translator.privacy import build_narration_input
from client_translator.schema import (
    Attempt,
    BusinessContext,
    Claim,
    Finding,
    Memo,
    MemoMeta,
    MemoPlan,
    MetricSet,
    NarrationInput,
    VerificationReport,
    Violation,
)
from client_translator.verify import codes
from client_translator.verify.check import check_structure, verify_claim_detailed
from client_translator.verify.config import VerifierConfig, load_verifier_config
from client_translator.verify.report import ordered_claims

from .client import FakeClient, LLMClient
from .schemas import WRITE_MEMO_TOOL_NAME, MemoDraft, load_prompt, write_memo_tool_schema
from .settings import NarrationSettings, load_narration_settings
from .versions import NARRATE_PROMPT_VERSION

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
COPY_PATH = CONFIG_DIR / "copy_en.yaml"
ACTIONS_PATH = CONFIG_DIR / "actions.yaml"

# Violations that cause a claim to be dropped on exhaustion (section 6.5). A
# BAD_STRUCTURE violation is about the memo shape, not a single claim's figure,
# so it never triggers a per-claim drop.
_DROP_CODES = frozenset(
    {
        codes.MISSING_CITATION,
        codes.UNKNOWN_ID,
        codes.UNKNOWN_NUMBER,
        codes.WRONG_ATTRIBUTION,
        codes.FORBIDDEN_CONTENT,
    }
)

_GENERIC_ACTION_FALLBACK = "Check this with your accountant and set a date to review it."


@dataclass(frozen=True, slots=True)
class FallbackCopy:
    headline: str
    cash: str
    actions: dict[str, str]

    def action(self, key: str) -> str:
        return self.actions.get(key, _GENERIC_ACTION_FALLBACK)


@lru_cache(maxsize=4)
def _load_fallback_copy(copy_path: Path, actions_path: Path) -> FallbackCopy:
    copy = yaml.safe_load(copy_path.read_text(encoding="utf-8")) or {}
    actions = yaml.safe_load(actions_path.read_text(encoding="utf-8")) or {}
    memo = copy.get("memo", {}) or {}
    action_fallbacks = {
        key: str(spec["fallback_text"])
        for key, spec in (actions.get("actions", {}) or {}).items()
        if spec.get("fallback_text")
    }
    return FallbackCopy(
        headline=str(memo.get("headline_fallback", "")),
        cash=str(memo.get("cash_fallback", "")),
        actions=action_fallbacks,
    )


def load_fallback_copy() -> FallbackCopy:
    return _load_fallback_copy(COPY_PATH.resolve(), ACTIONS_PATH.resolve())


@dataclass(frozen=True, slots=True)
class NarrationOutcome:
    """The assembled memo, its verification report, and the input the model saw.

    (The plan names a ``(Memo, VerificationReport)`` pair; a named record is used
    so the API and tests read a field instead of an index. Recorded in DECISIONS.)
    """

    memo: Memo
    report: VerificationReport
    narration_input: NarrationInput


def _meta(settings: NarrationSettings, client: LLMClient) -> MemoMeta:
    return MemoMeta(
        model=settings.model,
        number_mode=settings.number_mode,
        prompt_version=NARRATE_PROMPT_VERSION,
        generated_at=datetime.now(UTC),
        replay=False,
        source="fixture" if isinstance(client, FakeClient) else "live",
    )


def _claim(claim_id: str, draft, *, status: str = "verified") -> Claim:
    return Claim(
        id=claim_id,
        text=draft.text,
        finding_ids=list(draft.finding_ids),
        metric_ids=list(draft.metric_ids),
        status=status,  # type: ignore[arg-type]
    )


def _fallback_claim(claim_id: str, text: str) -> Claim:
    return Claim(id=claim_id, text=text, finding_ids=[], metric_ids=[], status="dropped")


def _assemble(draft: MemoDraft, meta: MemoMeta) -> Memo:
    return Memo(
        headline=_claim("headline", draft.headline),
        leaks=[_claim(f"leaks[{i}]", claim) for i, claim in enumerate(draft.leaks)],
        cash_outlook=_claim("cash_outlook", draft.cash_outlook),
        actions=[_claim(f"actions[{i}]", claim) for i, claim in enumerate(draft.actions)],
        going_well=_claim("going_well", draft.going_well) if draft.going_well else None,
        meta=meta,
    )


def _verify_all(
    memo: Memo,
    plan: MemoPlan,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    config: VerifierConfig,
) -> tuple[list[Violation], int, int]:
    claims = ordered_claims(memo)
    claims_by_id = {claim.id: claim for claim in claims}
    violations: list[Violation] = []
    figures_found = 0
    figures_verified = 0
    for claim in claims:
        result = verify_claim_detailed(claim, metric_set, findings_by_id, config=config)
        violations.extend(result.violations)
        figures_found += result.figures_found
        figures_verified += result.figures_verified
    violations.extend(check_structure(claims_by_id, plan, metric_set, findings_by_id))
    return codes.sort_violations(violations), figures_found, figures_verified


def _schema_violation() -> Violation:
    return codes.make_violation(
        codes.BAD_STRUCTURE, "(schema)", "schema", "tool input failed schema validation"
    )


def _retry_message(violations: list[Violation]) -> dict[str, str]:
    lines = [
        "Your previous memo failed verification. Fix ONLY these problems and "
        "return the full memo again."
    ]
    for violation in violations:
        if violation.code == codes.MISSING_CITATION:
            detail = f'number "{violation.token}" has no citation; cite the metric it comes from.'
        elif violation.code in (codes.UNKNOWN_NUMBER, codes.WRONG_ATTRIBUTION):
            detail = f'number "{violation.token}" does not match any metric cited for this claim.'
        elif violation.code == codes.UNKNOWN_ID:
            detail = f'cited id "{violation.token}" does not exist; cite only ids from the input.'
        elif violation.code == codes.FORBIDDEN_CONTENT:
            detail = f'remove "{violation.token}"; do not give tax, legal, or investment advice.'
        else:
            detail = f"structure problem: {violation.token}."
        lines.append(f'- claim "{violation.claim_id}": {detail}')
    lines.append(
        'Reminder: copy figures exactly from the "display" fields; never compute or round.'
    )
    return {"role": "user", "content": "\n".join(lines)}


def _apply_drops(
    memo: Memo,
    violations: list[Violation],
    plan: MemoPlan,
    copy: FallbackCopy,
) -> tuple[Memo, list[str], MemoPlan]:
    """Drop each violating claim; return the clean memo, dropped ids, and the plan
    adjusted to the surviving claims so the structure check stays meaningful."""
    violated = {v.claim_id for v in violations if v.code in _DROP_CODES}
    dropped: list[str] = []

    headline = memo.headline
    if "headline" in violated:
        headline = _fallback_claim("headline", copy.headline)
        dropped.append("headline")

    cash = memo.cash_outlook
    if "cash_outlook" in violated:
        cash = _fallback_claim("cash_outlook", copy.cash)
        dropped.append("cash_outlook")

    actions: list[Claim] = []
    for index, claim in enumerate(memo.actions):
        claim_id = f"actions[{index}]"
        if claim_id in violated:
            key = plan.actions[index].action_key if index < len(plan.actions) else ""
            actions.append(_fallback_claim(claim_id, copy.action(key)))
            dropped.append(claim_id)
        else:
            actions.append(claim)

    surviving_leaks: list[Claim] = []
    surviving_leak_findings: list[str] = []
    for index, claim in enumerate(memo.leaks):
        claim_id = f"leaks[{index}]"
        if claim_id in violated:
            dropped.append(claim_id)
            continue
        new_id = f"leaks[{len(surviving_leaks)}]"
        surviving_leaks.append(claim.model_copy(update={"id": new_id}))
        if index < len(plan.leak_findings):
            surviving_leak_findings.append(plan.leak_findings[index])

    going_well = memo.going_well
    strength = plan.strength_finding
    if memo.going_well is not None and "going_well" in violated:
        going_well = None
        strength = None
        dropped.append("going_well")

    final_memo = Memo(
        headline=headline,
        leaks=surviving_leaks,
        cash_outlook=cash,
        actions=actions,
        going_well=going_well,
        meta=memo.meta,
    )
    adjusted_plan = plan.model_copy(
        update={"leak_findings": surviving_leak_findings, "strength_finding": strength}
    )
    return final_memo, dropped, adjusted_plan


def _full_fallback(
    plan: MemoPlan, copy: FallbackCopy, meta: MemoMeta
) -> tuple[Memo, list[str], MemoPlan]:
    """Every claim dropped (no usable draft was ever produced)."""
    dropped = ["headline"]
    dropped += [f"leaks[{i}]" for i in range(len(plan.leak_findings))]
    dropped.append("cash_outlook")
    dropped += [f"actions[{i}]" for i in range(len(plan.actions))]
    if plan.strength_finding is not None:
        dropped.append("going_well")

    memo = Memo(
        headline=_fallback_claim("headline", copy.headline),
        leaks=[],
        cash_outlook=_fallback_claim("cash_outlook", copy.cash),
        actions=[
            _fallback_claim(f"actions[{i}]", copy.action(choice.action_key))
            for i, choice in enumerate(plan.actions)
        ],
        going_well=None,
        meta=meta,
    )
    adjusted_plan = plan.model_copy(update={"leak_findings": [], "strength_finding": None})
    return memo, dropped, adjusted_plan


def narrate(
    client: LLMClient,
    plan: MemoPlan,
    findings_by_id: dict[str, Finding],
    metric_set: MetricSet,
    context: BusinessContext,
    months: list[str],
    *,
    config: VerifierConfig | None = None,
    settings: NarrationSettings | None = None,
    copy: FallbackCopy | None = None,
) -> NarrationOutcome:
    config = config or load_verifier_config()
    settings = settings or load_narration_settings()
    copy = copy or load_fallback_copy()

    narration_input = build_narration_input(plan, findings_by_id, metric_set, context, months)

    system = load_prompt("narrate_system.md")
    user = load_prompt("narrate_user.md").format(
        narration_input_json=narration_input.model_dump_json(exclude_none=True)
    )
    messages: list[dict] = [{"role": "user", "content": user}]
    tool_schema = write_memo_tool_schema()

    attempts: list[Attempt] = []
    last_memo: Memo | None = None
    last_violations: list[Violation] = []

    for index in range(settings.max_retries + 1):
        raw = client.generate_structured(
            system=system,
            messages=messages,
            tool_name=WRITE_MEMO_TOOL_NAME,
            tool_schema=tool_schema,
            model=settings.model,
            max_tokens=settings.max_tokens,
            timeout_s=settings.timeout_s,
        )
        try:
            draft = MemoDraft.model_validate(raw)
        except ValidationError:
            attempts.append(
                Attempt(
                    index=index,
                    figures_found=0,
                    figures_verified=0,
                    violations=[_schema_violation()],
                )
            )
            if index < settings.max_retries:
                messages.append(
                    {
                        "role": "user",
                        "content": "Your previous response did not match the required schema. "
                        "Return the full memo by calling the write_memo tool.",
                    }
                )
            continue

        memo = _assemble(draft, _meta(settings, client))
        violations, figures_found, figures_verified = _verify_all(
            memo, plan, metric_set, findings_by_id, config
        )
        attempts.append(
            Attempt(
                index=index,
                figures_found=figures_found,
                figures_verified=figures_verified,
                violations=violations,
            )
        )
        last_memo, last_violations = memo, violations
        if not violations:
            return _finalize(
                memo, plan, [], attempts, metric_set, findings_by_id, config, narration_input
            )
        if index < settings.max_retries:
            messages.append(_retry_message(violations))

    if last_memo is None:
        final_memo, dropped, adjusted_plan = _full_fallback(plan, copy, _meta(settings, client))
    else:
        final_memo, dropped, adjusted_plan = _apply_drops(last_memo, last_violations, plan, copy)

    return _finalize(
        final_memo,
        adjusted_plan,
        dropped,
        attempts,
        metric_set,
        findings_by_id,
        config,
        narration_input,
    )


def _finalize(
    memo: Memo,
    plan: MemoPlan,
    dropped: list[str],
    attempts: list[Attempt],
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    config: VerifierConfig,
    narration_input: NarrationInput,
) -> NarrationOutcome:
    violations, figures_found, figures_verified = _verify_all(
        memo, plan, metric_set, findings_by_id, config
    )
    first_try = attempts[0].figures_verified if attempts else figures_verified
    report = VerificationReport(
        attempts=attempts,
        dropped_claim_ids=dropped,
        final_pass=not violations,
        figures_total=figures_found,
        figures_verified_first_try=first_try,
        figures_verified_final=figures_verified,
    )
    return NarrationOutcome(memo=memo, report=report, narration_input=narration_input)


__all__ = ["FallbackCopy", "NarrationOutcome", "load_fallback_copy", "narrate"]
