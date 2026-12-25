"""Contract tests: every schema model survives a JSON round-trip."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from pydantic import ValidationError

from client_translator.schema import (
    ActionChoice,
    Approval,
    Attempt,
    BusinessContext,
    ChatAnswer,
    Claim,
    Financials,
    Finding,
    Memo,
    MemoMeta,
    MemoPlan,
    Metric,
    MetricSet,
    Override,
    VerificationReport,
    Violation,
)

GENERATED_AT = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)


def make_metric(**overrides: object) -> Metric:
    fields: dict[str, object] = {
        "id": "M01",
        "key": "revenue.l3m",
        "label": "Revenue, last 3 months",
        "value": 12345.67,
        "unit": "currency",
        "period_label": "Aug to Oct 2026",
        "status": "ok",
        "reason": None,
        "kind": "observed",
        "assumption": None,
        "display": "$12,345.67",
        "direction": None,
    }
    fields.update(overrides)
    return Metric(**fields)  # type: ignore[arg-type]


def make_claim(claim_id: str = "C1", status: str = "verified") -> Claim:
    return Claim(
        id=claim_id,
        text="Revenue was $12,345.67 in the last three months.",
        finding_ids=["F01"],
        metric_ids=["M01"],
        status=status,  # type: ignore[arg-type]
    )


def make_memo() -> Memo:
    return Memo(
        headline=make_claim("C0"),
        leaks=[make_claim("C1")],
        cash_outlook=make_claim("C2"),
        actions=[make_claim("C3"), make_claim("C4")],
        going_well=None,
        meta=MemoMeta(
            model="claude-sonnet-5-5",
            number_mode="literal",
            prompt_version="narrate-v1",
            generated_at=GENERATED_AT,
            replay=False,
        ),
    )


def test_legacy_memo_without_source() -> None:
    saved = make_memo().model_dump()
    saved["meta"].pop("source", None)
    assert Memo.model_validate(saved).meta.source is None


def make_verification_report() -> VerificationReport:
    return VerificationReport(
        attempts=[
            Attempt(
                index=1,
                figures_found=4,
                figures_verified=3,
                violations=[
                    Violation(
                        code="UNKNOWN_NUMBER",
                        claim_id="C1",
                        token="9.5%",
                        excerpt="margin rose to 9.5%",
                    )
                ],
            )
        ],
        dropped_claim_ids=[],
        final_pass=True,
        figures_total=4,
        figures_verified_first_try=3,
        figures_verified_final=4,
    )


SAMPLES = [
    BusinessContext(name="Acme Ltd", currency_code="USD", currency_symbol="$"),
    Financials(
        pnl={"revenue": {"2026-01": 100.0}, "cogs": {"2026-01": 40.0}},
        bs={"cash": {"2026-01": 250.0}},
        months=["2026-01"],
    ),
    make_metric(),
    make_metric(
        id="M99",
        key="inventory_days.last",
        label="Inventory days, last month",
        value=None,
        unit="days",
        status="not_available",
        reason="Needs at least 6 months",
        kind="derived",
        assumption="Uses average inventory",
        display=None,
    ),
    MetricSet(metrics={"M01": make_metric()}),
    Finding(
        id="F01",
        rule_key="rent_heavy",
        severity="high",
        polarity="bad",
        group="expense",
        evidence=["M01"],
        impact_metric_id=None,
        action_key="review_rent",
        assumptions=["Alert threshold is 12% of sales"],
        subject="rent",
    ),
    MemoPlan(
        leak_findings=["F01"],
        cash_finding="F02",
        actions=[
            ActionChoice(action_key="review_rent", finding_id="F01"),
            ActionChoice(action_key="monthly_cash_check", finding_id="F02"),
        ],
        strength_finding=None,
    ),
    make_memo(),
    make_verification_report(),
    Approval(
        approved_by="A. Accountant",
        approved_at=GENERATED_AT,
        overrides=[Override(claim_id="C1", note="Confirmed with the client")],
    ),
    ChatAnswer(
        status="answered",
        text="Revenue was $12,345.67.",
        metric_ids=["M01"],
        finding_ids=[],
    ),
]


@pytest.mark.parametrize("model", SAMPLES, ids=lambda m: type(m).__name__)
def test_model_round_trips_through_json(model: object) -> None:
    dumped = model.model_dump_json()  # type: ignore[attr-defined]
    restored = type(model).model_validate_json(dumped)  # type: ignore[attr-defined]
    assert restored == model


def test_metric_set_by_key_finds_metric() -> None:
    metric_set = MetricSet(metrics={"M01": make_metric()})
    assert metric_set.by_key("revenue.l3m").id == "M01"


def test_metric_set_by_key_raises_for_unknown_key() -> None:
    with pytest.raises(KeyError):
        MetricSet(metrics={"M01": make_metric()}).by_key("nope")


def test_unknown_metric_unit_is_rejected() -> None:
    with pytest.raises(ValidationError):
        make_metric(unit="bananas")


def test_unknown_field_is_rejected() -> None:
    with pytest.raises(ValidationError):
        BusinessContext(
            name="Acme",
            currency_code="USD",
            currency_symbol="$",
            nickname="Ace",
        )


def test_memo_requires_exactly_two_actions() -> None:
    with pytest.raises(ValidationError):
        Memo(
            headline=make_claim("C0"),
            leaks=[],
            cash_outlook=make_claim("C2"),
            actions=[make_claim("C3")],
            meta=MemoMeta(
                model="m",
                number_mode="literal",
                prompt_version="narrate-v1",
                generated_at=GENERATED_AT,
                replay=False,
            ),
        )


def test_metric_set_preserves_nested_financials_after_json_round_trip() -> None:
    financials = Financials(
        pnl={"revenue": {"2026-01": 100.0, "2026-02": 110.0}},
        bs={"cash": {"2026-01": 250.0, "2026-02": 260.0}},
        months=["2026-01", "2026-02"],
    )
    restored = Financials.model_validate_json(financials.model_dump_json())
    assert restored.pnl["revenue"]["2026-02"] == 110.0
