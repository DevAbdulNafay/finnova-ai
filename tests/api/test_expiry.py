"""Lazy expiry on access and the purge sweep both remove expired workspaces."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from conftest import auth, create_demo
from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal
from scripts.purge_expired import purge_expired


def _expire(workspace_id: str) -> None:
    with SessionLocal() as session:
        workspace = session.get(models.Workspace, workspace_id)
        assert workspace is not None
        workspace.expires_at = datetime.now(UTC) - timedelta(days=1)
        session.commit()


def test_lazy_expiry_returns_404_and_deletes(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    _expire(workspace_id)
    assert client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).status_code == 404
    with SessionLocal() as session:
        assert session.get(models.Workspace, workspace_id) is None


def test_purge_script_removes_expired(client: TestClient) -> None:
    workspace_id, _, _ = create_demo(client)
    _expire(workspace_id)
    assert purge_expired() >= 1
    with SessionLocal() as session:
        assert session.get(models.Workspace, workspace_id) is None
