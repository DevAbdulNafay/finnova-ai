"""Repository: store and load the schema models as JSON columns (docs/SPEC.md 5A).

Routers call these; they never build SQL themselves. Only computed results are
stored — never uploaded bytes, parsed rows, or per-category monthly values.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import case, func, select, update
from sqlalchemy.orm import Session

from api.db import models
from api.tokens import hash_token, new_token
from client_translator.schema import (
    Approval,
    BusinessContext,
    ChatHistoryTurn,
    Claim,
    Finding,
    Memo,
    MemoPlan,
    MetricSet,
    Override,
    ValidationReport,
    VerificationReport,
)


def _uuid() -> str:
    return uuid.uuid4().hex


def now_utc() -> datetime:
    return datetime.now(UTC)


# --- workspaces ---------------------------------------------------------------


def create_workspace(
    session: Session,
    context: BusinessContext,
    *,
    is_demo: bool,
    retention_days: int,
    upload_hash: str | None = None,
) -> tuple[models.Workspace, str]:
    """Create a draft workspace; return the row and the plaintext accountant token."""
    token = new_token()
    created = now_utc()
    workspace = models.Workspace(
        id=_uuid(),
        created_at=created,
        expires_at=created + timedelta(days=retention_days),
        accountant_token_hash=hash_token(token),
        client_token_hash=None,
        is_demo=is_demo,
        status="draft",
        context=context.model_dump(mode="json"),
        upload_hash=upload_hash,
        config_hash=None,
    )
    session.add(workspace)
    session.flush()
    return workspace, token


def get_workspace(session: Session, workspace_id: str) -> models.Workspace | None:
    return session.get(models.Workspace, workspace_id)


def delete_workspace(session: Session, workspace: models.Workspace) -> None:
    session.delete(workspace)
    session.flush()


def set_status(workspace: models.Workspace, status: str) -> None:
    workspace.status = status


# --- reports (1:1) ------------------------------------------------------------


def save_report(
    session: Session,
    workspace_id: str,
    *,
    validation: ValidationReport,
    metric_set: MetricSet,
    findings: list[Finding],
    plan: MemoPlan,
    chart_series: list[dict[str, Any]],
) -> models.Report:
    payload = {
        "validation": validation.model_dump(mode="json"),
        "metric_set": metric_set.model_dump(mode="json"),
        "findings": [finding.model_dump(mode="json") for finding in findings],
        "plan": plan.model_dump(mode="json"),
        "chart_series": chart_series,
    }
    existing = session.get(models.Report, workspace_id)
    if existing is not None:
        for key, value in payload.items():
            setattr(existing, key, value)
        report = existing
    else:
        report = models.Report(workspace_id=workspace_id, **payload)
        session.add(report)
    session.flush()
    return report


def get_report(session: Session, workspace_id: str) -> models.Report | None:
    return session.get(models.Report, workspace_id)


def load_metric_set(report: models.Report) -> MetricSet:
    return MetricSet.model_validate(report.metric_set)


def load_findings(report: models.Report) -> list[Finding]:
    return [Finding.model_validate(item) for item in report.findings]


def findings_by_id(report: models.Report) -> dict[str, Finding]:
    return {finding.id: finding for finding in load_findings(report)}


def load_plan(report: models.Report) -> MemoPlan:
    return MemoPlan.model_validate(report.plan)


# --- memos --------------------------------------------------------------------


def next_version(session: Session, workspace_id: str) -> int:
    versions = (
        session.execute(select(models.Memo.version).where(models.Memo.workspace_id == workspace_id))
        .scalars()
        .all()
    )
    return (max(versions) + 1) if versions else 1


def save_memo(
    session: Session,
    workspace_id: str,
    memo: Memo,
    report: VerificationReport,
) -> models.Memo:
    row = models.Memo(
        id=_uuid(),
        workspace_id=workspace_id,
        version=next_version(session, workspace_id),
        memo=memo.model_dump(mode="json"),
        verification_report=report.model_dump(mode="json"),
        meta=memo.meta.model_dump(mode="json"),
        overrides=[],
        is_replay=memo.meta.replay,
        created_at=now_utc(),
    )
    session.add(row)
    session.flush()
    return row


def latest_memo(session: Session, workspace_id: str) -> models.Memo | None:
    return (
        session.execute(
            select(models.Memo)
            .where(models.Memo.workspace_id == workspace_id)
            .order_by(models.Memo.version.desc())
        )
        .scalars()
        .first()
    )


def load_memo(row: models.Memo) -> Memo:
    return Memo.model_validate(row.memo)


def save_memo_body(row: models.Memo, memo: Memo, overrides: list[dict[str, Any]]) -> None:
    row.memo = memo.model_dump(mode="json")
    row.overrides = list(overrides)


# --- approvals ----------------------------------------------------------------


def approve(
    session: Session,
    workspace: models.Workspace,
    *,
    approved_by: str,
    memo_version: int,
    overrides: list[dict[str, Any]],
) -> str:
    """Mint a client token, store the approval, flip status; return the plaintext token."""
    token = new_token()
    workspace.client_token_hash = hash_token(token)
    workspace.status = "approved"
    existing = session.get(models.Approval, workspace.id)
    if existing is not None:
        session.delete(existing)
        session.flush()
    session.add(
        models.Approval(
            workspace_id=workspace.id,
            memo_version=memo_version,
            approved_by=approved_by,
            approved_at=now_utc(),
            overrides=list(overrides),
        )
    )
    session.flush()
    return token


def clear_approval(session: Session, workspace: models.Workspace) -> None:
    """Invalidate the client token and drop the approval (edit after approval)."""
    existing = session.get(models.Approval, workspace.id)
    if existing is not None:
        session.delete(existing)
    workspace.client_token_hash = None
    if workspace.status == "approved":
        workspace.status = "generated"
    session.flush()


def get_approval(session: Session, workspace_id: str) -> models.Approval | None:
    return session.get(models.Approval, workspace_id)


def load_approval(session: Session, workspace_id: str) -> Approval | None:
    """The approval as a schema model (for the memo footer / HTML export)."""
    row = session.get(models.Approval, workspace_id)
    if row is None:
        return None
    return Approval(
        approved_by=row.approved_by,
        approved_at=row.approved_at,
        overrides=[Override.model_validate(o) for o in row.overrides],
    )


# --- chat messages ------------------------------------------------------------


def lock_approved_chat(session: Session, workspace_id: str, token_hash: str | None) -> bool:
    """Serialize the quota check and insert only after the slow provider call.

    A conditional no-op update takes a write lock on both SQLite and PostgreSQL.
    An edit, reapproval, expiry or deletion while waiting invalidates this reply.
    """
    if not token_hash:
        return False
    workspace = models.Workspace
    locked = session.execute(
        update(workspace)
        .where(
            workspace.id == workspace_id,
            workspace.status == "approved",
            workspace.client_token_hash == token_hash,
            workspace.expires_at > now_utc(),
        )
        .values(status=workspace.status)
        .execution_options(synchronize_session=False)
    )
    return locked.rowcount == 1


def count_chat_questions(session: Session, workspace_id: str) -> int:
    """Number of client questions asked, counted from the database.

    This is the per-workspace cap's source of truth, so it survives a restart
    (docs/SPEC.md section 5A). Only ``user`` rows are questions."""
    return int(
        session.execute(
            select(func.count())
            .select_from(models.ChatMessage)
            .where(
                models.ChatMessage.workspace_id == workspace_id,
                models.ChatMessage.role == "user",
            )
        ).scalar_one()
    )


def chat_history(session: Session, workspace_id: str, *, limit: int) -> list[ChatHistoryTurn]:
    """The most recent ``limit`` turns, oldest first (for the chat context)."""
    rows = (
        session.execute(
            select(models.ChatMessage)
            .where(models.ChatMessage.workspace_id == workspace_id)
            .order_by(
                models.ChatMessage.created_at.desc(),
                case((models.ChatMessage.role == "user", 0), else_=1).desc(),
                models.ChatMessage.id.desc(),
            )
            .limit(limit)
        )
        .scalars()
        .all()
    )
    turns = [ChatHistoryTurn(role=row.role, content=row.content) for row in reversed(rows)]  # type: ignore[arg-type]
    return turns


def list_chat_messages(session: Session, workspace_id: str) -> list[models.ChatMessage]:
    """The whole stored transcript for a workspace, oldest first (for the UI).

    The 20-question cap bounds this to at most 40 rows, so no limit is needed.

    The ``id`` is a random UUID, so it cannot break ties on ``created_at``: a
    user and its assistant reply written in the same request can share a
    timestamp (coarse clock), and a random tiebreak would sometimes show the
    answer before its question. Within one exchange the user turn always comes
    first, so rank ``user`` before ``assistant`` on a tie; ``created_at`` still
    orders across exchanges.
    """
    role_rank = case((models.ChatMessage.role == "user", 0), else_=1)
    return list(
        session.execute(
            select(models.ChatMessage)
            .where(models.ChatMessage.workspace_id == workspace_id)
            .order_by(
                models.ChatMessage.created_at.asc(),
                role_rank.asc(),
                models.ChatMessage.id.asc(),
            )
        )
        .scalars()
        .all()
    )


def add_chat_message(
    session: Session,
    workspace_id: str,
    *,
    role: str,
    content: str,
    status: str | None = None,
    metric_ids: list[str] | None = None,
    finding_ids: list[str] | None = None,
) -> models.ChatMessage:
    row = models.ChatMessage(
        id=_uuid(),
        workspace_id=workspace_id,
        created_at=now_utc(),
        role=role,
        content=content,
        status=status,
        metric_ids=list(metric_ids or []),
        finding_ids=list(finding_ids or []),
    )
    session.add(row)
    session.flush()
    return row


# --- claim helpers over a Memo model -----------------------------------------


def get_claim(memo: Memo, claim_id: str) -> Claim | None:
    if claim_id == "headline":
        return memo.headline
    if claim_id == "cash_outlook":
        return memo.cash_outlook
    if claim_id == "going_well":
        return memo.going_well
    if claim_id.startswith("leaks[") and claim_id.endswith("]"):
        index = int(claim_id[len("leaks[") : -1])
        return memo.leaks[index] if index < len(memo.leaks) else None
    if claim_id.startswith("actions[") and claim_id.endswith("]"):
        index = int(claim_id[len("actions[") : -1])
        return memo.actions[index] if index < len(memo.actions) else None
    return None


def set_claim_text(memo: Memo, claim_id: str, *, text: str, status: str) -> Memo:
    """Return a copy of the memo with one claim's text and status replaced."""
    current = get_claim(memo, claim_id)
    if current is None:
        raise KeyError(claim_id)
    updated = current.model_copy(update={"text": text, "status": status})
    if claim_id == "headline":
        return memo.model_copy(update={"headline": updated})
    if claim_id == "cash_outlook":
        return memo.model_copy(update={"cash_outlook": updated})
    if claim_id == "going_well":
        return memo.model_copy(update={"going_well": updated})
    if claim_id.startswith("leaks["):
        index = int(claim_id[len("leaks[") : -1])
        leaks = list(memo.leaks)
        leaks[index] = updated
        return memo.model_copy(update={"leaks": leaks})
    index = int(claim_id[len("actions[") : -1])
    actions = list(memo.actions)
    actions[index] = updated
    return memo.model_copy(update={"actions": actions})


__all__ = [
    "add_chat_message",
    "approve",
    "chat_history",
    "clear_approval",
    "count_chat_questions",
    "create_workspace",
    "delete_workspace",
    "findings_by_id",
    "get_approval",
    "get_claim",
    "get_report",
    "get_workspace",
    "latest_memo",
    "list_chat_messages",
    "load_approval",
    "load_findings",
    "load_memo",
    "load_metric_set",
    "load_plan",
    "next_version",
    "now_utc",
    "save_memo",
    "save_memo_body",
    "save_report",
    "set_claim_text",
    "set_status",
]
