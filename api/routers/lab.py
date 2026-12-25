"""Verifier lab endpoints (docs/UI_SPEC.md section 7, docs/SPEC.md section 5A).

The lab makes the guarantee visible: inject one of the eight faults into the
verified memo, see the verifier reject it, then run the *real* recovery — the
same ``narrate`` retry/drop/fallback loop the pipeline uses — and see the clean
memo. Nothing here is saved. Both endpoints need the accountant token; the banner
in the UI states the fault was injected by us, not produced by the model
(docs/DECISIONS.md D9).
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from api.db import models
from api.db import repository as repo
from api.db.session import get_session
from api.deps import require_accountant
from api.schemas import (
    LabClaimView,
    LabInjectRequest,
    LabInjectResponse,
    LabRecoverResponse,
    SpanView,
)
from api.views import context_of
from client_translator.llm import (
    FakeClient,
    NarrationSettings,
    memo_to_draft,
    narrate,
    template_memo_draft,
)
from client_translator.schema import Claim, Memo
from client_translator.verify import load_verifier_config, verify_text_detailed
from client_translator.verify.faults import ALL_FAULTS, Fault, FaultError

router = APIRouter(tags=["lab"])

_FAULTS = {fault.__name__: fault for fault in ALL_FAULTS}

_LAB_SETTINGS = NarrationSettings(
    model="lab-fixture",
    number_mode="literal",
    max_tokens=2048,
    timeout_s=10.0,
    max_retries=2,
)


def _claim_view(claim: Claim, metric_set, findings_by_id) -> LabClaimView:
    result = verify_text_detailed(
        claim.text,
        finding_ids=claim.finding_ids,
        metric_ids=claim.metric_ids,
        metric_set=metric_set,
        findings_by_id=findings_by_id,
        claim_id=claim.id,
        config=load_verifier_config(),
    )
    return LabClaimView(
        id=claim.id,
        text=claim.text,
        finding_ids=claim.finding_ids,
        metric_ids=claim.metric_ids,
        spans=[SpanView(start=s.start, end=s.end, metric_id=s.metric_id) for s in result.matches],
    )


def _find_claim(memo: Memo, claim_id: str) -> Claim:
    claim = repo.get_claim(memo, claim_id)
    return claim if claim is not None else memo.headline


def _load(session: Session, workspace: models.Workspace):
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)
    if report is None or memo_row is None:
        raise HTTPException(status_code=409, detail="No memo to work with yet.")
    return (
        repo.load_memo(memo_row),
        repo.load_metric_set(report),
        repo.findings_by_id(report),
        report,
    )


def _inject(memo: Memo, fault_name: str, metric_set, findings_by_id) -> Fault:
    injector = _FAULTS.get(fault_name)
    if injector is None:
        raise HTTPException(status_code=404, detail="Unknown fault.")
    try:
        return injector(memo, metric_set, findings_by_id)
    except FaultError as error:
        raise HTTPException(
            status_code=422, detail=f"This memo has no figure for that fault: {error}"
        ) from None


@router.post("/workspaces/{id}/lab/inject", response_model=LabInjectResponse)
def inject(
    body: LabInjectRequest,
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> LabInjectResponse:
    memo, metric_set, findings_by_id, _ = _load(session, workspace)
    fault = _inject(memo, body.fault, metric_set, findings_by_id)

    claim = _find_claim(fault.memo, fault.claim_id)
    result = verify_text_detailed(
        claim.text,
        finding_ids=claim.finding_ids,
        metric_ids=claim.metric_ids,
        metric_set=metric_set,
        findings_by_id=findings_by_id,
        claim_id=claim.id,
        config=load_verifier_config(),
    )
    return LabInjectResponse(
        fault=fault.name,
        description=fault.description,
        claim_id=fault.claim_id,
        expected_codes=list(fault.expected_codes),
        corrupted=LabClaimView(
            id=claim.id,
            text=claim.text,
            finding_ids=claim.finding_ids,
            metric_ids=claim.metric_ids,
            spans=[
                SpanView(start=s.start, end=s.end, metric_id=s.metric_id) for s in result.matches
            ],
        ),
        violations=[v.model_dump(mode="json") for v in result.violations],
    )


@router.post("/workspaces/{id}/lab/recover", response_model=LabRecoverResponse)
def recover(
    body: LabInjectRequest,
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> LabRecoverResponse:
    memo, metric_set, findings_by_id, report = _load(session, workspace)
    fault = _inject(memo, body.fault, metric_set, findings_by_id)

    plan = repo.load_plan(report)
    context = context_of(workspace)
    months = [row["month"] for row in report.chart_series]

    # Replay through the real narrate loop: the corrupted memo is attempt 1 (the
    # verifier rejects it), then a clean regeneration passes — the genuine
    # retry/drop/fallback machinery, driven by a FakeClient so no key is needed.
    corrupted_draft = memo_to_draft(fault.memo)
    clean_draft = template_memo_draft(plan, findings_by_id, metric_set)
    client = FakeClient([corrupted_draft, clean_draft])
    outcome = narrate(
        client,
        plan,
        findings_by_id,
        metric_set,
        context,
        months,
        settings=_LAB_SETTINGS,
    )

    vr = outcome.report
    figures_before = vr.attempts[0].figures_verified if vr.attempts else 0
    if vr.dropped_claim_ids:
        recovery = "dropped"
    elif vr.final_pass and len(vr.attempts) > 1:
        recovery = "retry_succeeded"
    else:
        recovery = "clean"

    final_claim = _find_claim(outcome.memo, fault.claim_id)
    return LabRecoverResponse(
        fault=fault.name,
        claim_id=fault.claim_id,
        recovery=recovery,
        final_pass=vr.final_pass,
        dropped_claim_ids=list(vr.dropped_claim_ids),
        attempts=len(vr.attempts),
        figures_before=figures_before,
        figures_after=vr.figures_verified_final,
        final_claim=_claim_view(final_claim, metric_set, findings_by_id),
    )


__all__ = ["router"]
