"""Request dependencies: token checks with lazy expiry (docs/SPEC.md section 5A).

A missing, wrong, or expired accountant token returns 404 (never 403), so ids
cannot be probed. An expired workspace is deleted on access, then reported 404.
"""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import Depends, Header, HTTPException, Path
from sqlalchemy.orm import Session

from api.db import models
from api.db import repository as repo
from api.db.session import get_session
from api.tokens import hash_token

NOT_FOUND = "This link is not valid or has expired."


def _expired(workspace: models.Workspace) -> bool:
    expires = workspace.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    return expires < datetime.now(UTC)


def require_accountant(
    id: str = Path(...),
    x_accountant_token: str | None = Header(default=None, alias="X-Accountant-Token"),
    session: Session = Depends(get_session),
) -> models.Workspace:
    workspace = repo.get_workspace(session, id)
    if workspace is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if _expired(workspace):
        repo.delete_workspace(session, workspace)
        session.commit()
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not x_accountant_token or hash_token(x_accountant_token) != workspace.accountant_token_hash:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return workspace


def require_client(
    id: str = Path(...),
    x_client_token: str | None = Header(default=None, alias="X-Client-Token"),
    session: Session = Depends(get_session),
) -> models.Workspace:
    """A client token exists only after approval. Before approval, on a wrong
    token, or when the workspace is expired, the answer is 404 (never 403), so an
    id cannot be probed and an unapproved memo is indistinguishable from absent
    (docs/SPEC.md section 5A)."""
    workspace = repo.get_workspace(session, id)
    if workspace is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if _expired(workspace):
        repo.delete_workspace(session, workspace)
        session.commit()
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if workspace.status != "approved" or workspace.client_token_hash is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    if not x_client_token or hash_token(x_client_token) != workspace.client_token_hash:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return workspace


__all__ = ["NOT_FOUND", "require_accountant", "require_client"]
