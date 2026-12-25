"""Accountant workspace endpoints (docs/SPEC.md section 5A).

Routers stay thin: they check tokens and rate limits, call the pipeline and the
repository, and shape responses. All generation and verification live in core.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterator

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, Response, UploadFile
from fastapi.responses import JSONResponse, StreamingResponse
from sqlalchemy.orm import Session

from api.config import load_settings
from api.db import models
from api.db import repository as repo
from api.db.session import SessionLocal, get_session
from api.deps import require_accountant
from api.pipeline import generate_workspace, regenerate_memo
from api.ratelimit import RateLimiter
from api.routers.validate import _build_files
from api.schemas import (
    ApproveRequest,
    ApproveResponse,
    ClaimEditRequest,
    ClaimVerifyRequest,
    ClaimVerifyResponse,
    SpanView,
    WorkspaceView,
)
from api.views import build_workspace_view
from client_translator.ingest import Files, check, load
from client_translator.llm.client import ProviderError
from client_translator.schema import BusinessContext, ValidationReport
from client_translator.verify import load_verifier_config, verify_text_detailed

router = APIRouter(tags=["workspaces"])

_creation_limiter = RateLimiter(limit=5, window_s=3600.0)


def _sse(event: dict) -> str:
    return f"data: {json.dumps(event)}\n\n"


def _span_dicts(matches: list) -> list[dict]:
    return [{"start": s.start, "end": s.end, "metric_id": s.metric_id} for s in matches]


def _upload_hash(files: Files) -> str:
    digest = hashlib.sha256()
    for source in (files.pnl, files.balance_sheet, files.workbook):
        if source is not None:
            digest.update(source.content)
    return digest.hexdigest()


# --- create / regenerate (SSE) -----------------------------------------------


@router.post("/workspaces")
async def create_workspace(
    request: Request,
    demo: str | None = Form(default=None),
    name: str | None = Form(default=None),
    currency_code: str = Form(default="USD"),
    currency_symbol: str = Form(default="$"),
    segment: str = Form(default="generic"),
    language: str = Form(default="en"),
    pnl: UploadFile | None = File(default=None),
    balance_sheet: UploadFile | None = File(default=None),
    workbook: UploadFile | None = File(default=None),
) -> Response:
    settings = load_settings()
    _creation_limiter.limit = settings.generate_limit_per_hour
    client_ip = request.client.host if request.client else "unknown"
    if not _creation_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail="Too many requests. Try again later.")

    if demo is not None:
        from api import demos as demo_registry

        info = demo_registry.get_demo(demo)
        if info is None:
            raise HTTPException(status_code=404, detail="Unknown demo.")
        financials = demo_registry.load_demo_financials(demo)
        validation = ValidationReport()
        context = info.context()
        is_demo = True
        upload_hash = None
    else:
        if segment not in ("retail", "generic"):
            raise HTTPException(status_code=422, detail="Unknown business segment.")
        if not name or not name.strip():
            raise HTTPException(status_code=422, detail="A business name is required.")
        files = await _build_files(pnl, balance_sheet, workbook)
        report = check(files)
        if not report.ok:
            return JSONResponse(status_code=400, content={"report": report.model_dump(mode="json")})
        financials = load(files)
        validation = report
        context = BusinessContext(
            name=name,
            currency_code=currency_code,
            currency_symbol=currency_symbol,
            segment=segment,  # type: ignore[arg-type]
            language=language,
        )
        is_demo = False
        upload_hash = _upload_hash(files)

    def stream() -> Iterator[str]:
        session = SessionLocal()
        try:
            for event in generate_workspace(
                session,
                financials=financials,
                validation=validation,
                context=context,
                is_demo=is_demo,
                upload_hash=upload_hash,
                settings=settings,
            ):
                yield _sse(event)
        except ProviderError:
            session.rollback()
            yield _sse(
                {"type": "error", "message": "Memo service unavailable. Please retry shortly."}
            )
        finally:
            session.close()

    return StreamingResponse(stream(), media_type="text/event-stream")


@router.post("/workspaces/{id}/memo/regenerate")
def regenerate(workspace: models.Workspace = Depends(require_accountant)) -> Response:
    settings = load_settings()
    workspace_id = workspace.id

    def stream() -> Iterator[str]:
        session = SessionLocal()
        try:
            ws = repo.get_workspace(session, workspace_id)
            report = repo.get_report(session, workspace_id) if ws else None
            if ws is None or report is None:
                yield _sse({"type": "error", "message": "Nothing to regenerate yet."})
                return
            for event in regenerate_memo(session, ws, report, settings=settings):
                yield _sse(event)
        except ProviderError:
            session.rollback()
            yield _sse(
                {"type": "error", "message": "Memo service unavailable. Please retry shortly."}
            )
        finally:
            session.close()

    return StreamingResponse(stream(), media_type="text/event-stream")


# --- read / edit / approve / delete ------------------------------------------


@router.get("/workspaces/{id}", response_model=WorkspaceView)
def get_workspace(
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> WorkspaceView:
    return build_workspace_view(session, workspace)


def _require_memo_and_report(
    session: Session, workspace: models.Workspace
) -> tuple[models.Memo, models.Report]:
    memo_row = repo.latest_memo(session, workspace.id)
    report = repo.get_report(session, workspace.id)
    if memo_row is None or report is None:
        raise HTTPException(status_code=409, detail="No memo to work with yet.")
    return memo_row, report


@router.post("/workspaces/{id}/claims/{claim_id}/verify", response_model=ClaimVerifyResponse)
def verify_claim_endpoint(
    claim_id: str,
    body: ClaimVerifyRequest,
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> ClaimVerifyResponse:
    memo_row, report = _require_memo_and_report(session, workspace)
    memo = repo.load_memo(memo_row)
    claim = repo.get_claim(memo, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Unknown claim.")
    metric_set = repo.load_metric_set(report)
    result = verify_text_detailed(
        body.text,
        finding_ids=claim.finding_ids,
        metric_ids=claim.metric_ids,
        metric_set=metric_set,
        findings_by_id=repo.findings_by_id(report),
        claim_id=claim_id,
        config=load_verifier_config(),
    )
    return ClaimVerifyResponse(
        ok=not result.violations,
        violations=[v.model_dump(mode="json") for v in result.violations],
        spans=[SpanView(start=s.start, end=s.end, metric_id=s.metric_id) for s in result.matches],
    )


@router.put("/workspaces/{id}/claims/{claim_id}")
def edit_claim(
    claim_id: str,
    body: ClaimEditRequest,
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> Response:
    memo_row, report = _require_memo_and_report(session, workspace)
    memo = repo.load_memo(memo_row)
    claim = repo.get_claim(memo, claim_id)
    if claim is None:
        raise HTTPException(status_code=404, detail="Unknown claim.")

    metric_set = repo.load_metric_set(report)
    result = verify_text_detailed(
        body.text,
        finding_ids=claim.finding_ids,
        metric_ids=claim.metric_ids,
        metric_set=metric_set,
        findings_by_id=repo.findings_by_id(report),
        claim_id=claim_id,
        config=load_verifier_config(),
    )
    if not body.text.strip():
        raise HTTPException(status_code=422, detail="Claim text is required.")
    if result.violations and not (body.override_note or "").strip():
        return JSONResponse(
            status_code=422,
            content={
                "violations": [v.model_dump(mode="json") for v in result.violations],
                "spans": _span_dicts(result.matches),
            },
        )

    status = "override" if result.violations else "edited_verified"
    updated = repo.set_claim_text(memo, claim_id, text=body.text, status=status)

    overrides = [o for o in memo_row.overrides if o.get("claim_id") != claim_id]
    if body.override_note and result.violations:
        overrides.append({"claim_id": claim_id, "note": body.override_note})
    repo.save_memo_body(memo_row, updated, overrides)

    # Editing a claim after approval clears the approval and client token.
    if workspace.client_token_hash is not None or workspace.status == "approved":
        repo.clear_approval(session, workspace)
    session.commit()

    return JSONResponse(
        status_code=200,
        content={
            "id": claim_id,
            "text": body.text,
            "status": status,
            "spans": _span_dicts(result.matches),
            "approval_cleared": True,
        },
    )


@router.post("/workspaces/{id}/approve", response_model=ApproveResponse)
def approve(
    body: ApproveRequest,
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> ApproveResponse:
    if not body.approved_by.strip():
        raise HTTPException(status_code=422, detail="An approver name is required.")
    memo_row, report = _require_memo_and_report(session, workspace)
    memo = repo.load_memo(memo_row)
    metric_set = repo.load_metric_set(report)
    findings_by_id = repo.findings_by_id(report)
    config = load_verifier_config()

    override_ids = {o.get("claim_id") for o in memo_row.overrides}
    unresolved: list[str] = []
    overridden: list[str] = []
    from client_translator.verify.report import ordered_claims

    for claim in ordered_claims(memo):
        result = verify_text_detailed(
            claim.text,
            finding_ids=claim.finding_ids,
            metric_ids=claim.metric_ids,
            metric_set=metric_set,
            findings_by_id=findings_by_id,
            claim_id=claim.id,
            config=config,
        )
        if result.violations:
            if claim.id in override_ids:
                overridden.append(claim.id)
            else:
                unresolved.append(claim.id)

    if unresolved:
        raise HTTPException(
            status_code=409,
            detail={"reason": "unresolved_violations", "claims": unresolved},
        )
    if overridden and not body.confirmed:
        raise HTTPException(
            status_code=409,
            detail={"reason": "confirmation_required", "claims": overridden},
        )

    token = repo.approve(
        session,
        workspace,
        approved_by=body.approved_by.strip(),
        memo_version=memo_row.version,
        overrides=list(memo_row.overrides),
    )
    session.commit()
    return ApproveResponse(status="approved", client_token=token)


@router.delete("/workspaces/{id}", status_code=204)
def delete_workspace(
    workspace: models.Workspace = Depends(require_accountant),
    session: Session = Depends(get_session),
) -> Response:
    repo.delete_workspace(session, workspace)
    session.commit()
    return Response(status_code=204)


__all__ = ["router"]
