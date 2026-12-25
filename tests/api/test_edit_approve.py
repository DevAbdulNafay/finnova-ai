"""Claim verify/edit, the override path, approval gate, and delete cascade."""

from __future__ import annotations

import copy
from typing import Any

from conftest import auth, create_demo
from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal

# A currency figure that matches no metric, so it always fails verification.
BAD = "The total came to $123456789 for the period under review."


def _numeric_claim(body: dict[str, Any]) -> dict[str, Any]:
    for claim in body["memo"]["claims"]:
        if claim["spans"]:
            return claim
    return body["memo"]["claims"][0]


def _get(client: TestClient, workspace_id: str, token: str) -> dict[str, Any]:
    return client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).json()


def _inject(memo: dict[str, Any], claim_id: str, text: str) -> None:
    if claim_id == "headline":
        memo["headline"]["text"] = text
    elif claim_id == "cash_outlook":
        memo["cash_outlook"]["text"] = text
    elif claim_id == "going_well":
        memo["going_well"]["text"] = text
    elif claim_id.startswith("leaks["):
        memo["leaks"][int(claim_id[len("leaks[") : -1])]["text"] = text
    elif claim_id.startswith("actions["):
        memo["actions"][int(claim_id[len("actions[") : -1])]["text"] = text


def test_verify_endpoint_flags_a_bad_number(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _numeric_claim(_get(client, workspace_id, token))
    response = client.post(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}/verify",
        headers=auth(token),
        json={"text": BAD},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert body["violations"]


def test_edit_to_bad_value_returns_422(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _numeric_claim(_get(client, workspace_id, token))
    response = client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": BAD},
    )
    assert response.status_code == 422
    assert response.json()["violations"]


def test_override_needs_a_note_and_saves(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _numeric_claim(_get(client, workspace_id, token))
    response = client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": BAD, "override_note": "Confirmed correct with the client."},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "override"


def test_clean_edit_is_verified(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _get(client, workspace_id, token)["memo"]["claims"][0]
    response = client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": claim["text"]},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "edited_verified"


def test_approve_mints_client_token_and_public_turns_true(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    assert client.get(f"/api/public/{workspace_id}/status").json()["approved"] is False
    response = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat, CPA"},
    )
    assert response.status_code == 200
    assert response.json()["client_token"]
    assert client.get(f"/api/public/{workspace_id}/status").json()["approved"] is True


def test_edit_after_approval_clears_approval(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat"},
    )
    claim = _get(client, workspace_id, token)["memo"]["claims"][0]
    client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": claim["text"]},
    )
    assert client.get(f"/api/public/{workspace_id}/status").json()["approved"] is False
    with SessionLocal() as session:
        workspace = session.get(models.Workspace, workspace_id)
        assert workspace is not None
        assert workspace.client_token_hash is None
        assert session.get(models.Approval, workspace_id) is None

    # Re-approval mints a fresh client token.
    again = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat"},
    )
    assert again.status_code == 200
    assert again.json()["client_token"]


def test_override_requires_confirmation_at_approve(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _numeric_claim(_get(client, workspace_id, token))
    client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": BAD, "override_note": "Confirmed."},
    )
    refused = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat"},
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["reason"] == "confirmation_required"

    confirmed = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat", "confirmed": True},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["client_token"]


def test_approve_refuses_unresolved_violations(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    claim = _numeric_claim(_get(client, workspace_id, token))
    with SessionLocal() as session:
        row = session.query(models.Memo).filter_by(workspace_id=workspace_id).one()
        memo = copy.deepcopy(row.memo)
        _inject(memo, claim["id"], BAD)
        row.memo = memo
        session.commit()
    refused = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat"},
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["reason"] == "unresolved_violations"
    assert client.get(f"/api/public/{workspace_id}/status").json()["approved"] is False


def test_delete_cascades(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat"},
    )
    assert client.delete(f"/api/workspaces/{workspace_id}", headers=auth(token)).status_code == 204
    with SessionLocal() as session:
        assert session.get(models.Workspace, workspace_id) is None
        assert session.get(models.Report, workspace_id) is None
        assert session.get(models.Approval, workspace_id) is None
        assert session.query(models.Memo).filter_by(workspace_id=workspace_id).count() == 0
