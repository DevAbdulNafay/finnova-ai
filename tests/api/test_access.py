"""Access rules: a missing, wrong, or unknown token reads as 404 (never 403)."""

from __future__ import annotations

from conftest import auth, create_demo
from fastapi.testclient import TestClient


def test_get_requires_the_right_token(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    assert client.get(f"/api/workspaces/{workspace_id}").status_code == 404
    assert client.get(f"/api/workspaces/{workspace_id}", headers=auth("wrong")).status_code == 404
    assert client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).status_code == 200


def test_unknown_id_is_404(client: TestClient) -> None:
    assert client.get("/api/workspaces/missing", headers=auth("whatever")).status_code == 404


def test_mutations_require_token(client: TestClient) -> None:
    workspace_id, _, _ = create_demo(client)
    assert client.delete(f"/api/workspaces/{workspace_id}").status_code == 404
    assert (
        client.post(
            f"/api/workspaces/{workspace_id}/approve", json={"approved_by": "x"}
        ).status_code
        == 404
    )
    assert (
        client.post(
            f"/api/workspaces/{workspace_id}/memo/regenerate", headers=auth("wrong")
        ).status_code
        == 404
    )
