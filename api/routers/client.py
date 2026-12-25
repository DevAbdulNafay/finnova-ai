"""Client endpoints (docs/SPEC.md section 5A, docs/UI_SPEC.md section 6).

These exist only after approval and are reached with ``X-Client-Token``; every
guard returns 404 (never 403) so an id or an unapproved memo cannot be probed.
The web client page itself is driven by the public status endpoint (in meta);
these return data only once the memo is approved.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from api.chat import ChatExhausted, ChatRevoked, answer_question
from api.config import load_settings
from api.db import models
from api.db import repository as repo
from api.db.session import get_session
from api.deps import NOT_FOUND, require_client
from api.ratelimit import RateLimiter
from api.schemas import ChatAnswerView, ChatHistoryView, ChatRequest, ClientView
from api.views import build_chat_history_view, build_client_view, context_of
from client_translator.llm import load_chat_rules
from client_translator.llm.chat import exceeds_length
from client_translator.llm.client import ProviderError
from client_translator.render import memo_html

router = APIRouter(tags=["client"])

# Per-IP chat rate limit (docs/SPEC.md section 5A). In-process; resets on restart.
_chat_limiter = RateLimiter(limit=20, window_s=60.0)


@router.get("/client/{id}", response_model=ClientView)
def client_view(
    workspace: models.Workspace = Depends(require_client),
    session: Session = Depends(get_session),
) -> ClientView:
    return build_client_view(session, workspace)


@router.get("/client/{id}/chat", response_model=ChatHistoryView)
def client_chat_history(
    workspace: models.Workspace = Depends(require_client),
    session: Session = Depends(get_session),
) -> ChatHistoryView:
    """The stored transcript plus questions left, so the UI can restore the chat."""
    return build_chat_history_view(session, workspace)


@router.post("/client/{id}/chat", response_model=ChatAnswerView)
def client_chat(
    body: ChatRequest,
    request: Request,
    workspace: models.Workspace = Depends(require_client),
    session: Session = Depends(get_session),
) -> ChatAnswerView:
    rules = load_chat_rules()
    question = body.question.strip()
    if not question:
        raise HTTPException(status_code=422, detail="A question is required.")
    if exceeds_length(question, rules):
        raise HTTPException(
            status_code=422,
            detail=f"A question must be at most {rules.max_question_chars} characters.",
        )

    client_ip = request.client.host if request.client else "unknown"
    if not _chat_limiter.allow(client_ip):
        raise HTTPException(status_code=429, detail={"code": "rate_limited"})

    # The 20-question cap is counted from the database, so it survives a restart.
    if repo.count_chat_questions(session, workspace.id) >= rules.max_questions_per_workspace:
        raise HTTPException(status_code=429, detail={"code": "questions_exhausted"})

    settings = load_settings()
    try:
        return answer_question(session, workspace, question=question, settings=settings)
    except ChatRevoked:
        raise HTTPException(status_code=404, detail=NOT_FOUND) from None
    except ChatExhausted:
        raise HTTPException(status_code=429, detail={"code": "questions_exhausted"}) from None
    except ProviderError as exc:
        raise HTTPException(
            status_code=503,
            detail={"code": "provider_unavailable", "retry_after": exc.retry_after},
            headers={"Retry-After": str(exc.retry_after)} if exc.retry_after else None,
        ) from None


@router.get("/client/{id}/export.html", response_class=HTMLResponse)
def client_export(
    workspace: models.Workspace = Depends(require_client),
    session: Session = Depends(get_session),
) -> HTMLResponse:
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)
    if report is None or memo_row is None:
        raise HTTPException(status_code=404, detail="Not found.")
    context = context_of(workspace)
    metric_set = repo.load_metric_set(report)
    findings_by_id = repo.findings_by_id(report)
    memo = repo.load_memo(memo_row)
    approval = repo.load_approval(session, workspace.id)
    months = [row.get("month") for row in report.chart_series]
    last_month = months[-1] if months else None
    html = memo_html(
        memo,
        metric_set,
        findings_by_id,
        context,
        approval=approval,
        last_month=last_month,
    )
    return HTMLResponse(content=html)


__all__ = ["router"]
