"""Client endpoints: the approval gate, charts, chat, the cap, and export.

Every access guard must return 404 (never 403) so an id or an unapproved memo
cannot be probed (docs/SPEC.md section 5A; docs/UI_SPEC.md checks 4, 9).
"""

from __future__ import annotations

from conftest import auth, create_demo
from fastapi.testclient import TestClient

from api.db import models
from api.db import repository as repo
from api.db.session import SessionLocal
from api.main import create_app


def _approve(client: TestClient, workspace_id: str, token: str) -> str:
    response = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "Pat, CPA"},
    )
    assert response.status_code == 200, response.text
    return response.json()["client_token"]


def _client_headers(client_token: str) -> dict[str, str]:
    return {"X-Client-Token": client_token}


def test_client_view_is_404_before_approval(client: TestClient) -> None:
    workspace_id, _token, _ = create_demo(client)
    assert client.get(f"/api/client/{workspace_id}").status_code == 404
    assert (
        client.get(f"/api/client/{workspace_id}", headers={"X-Client-Token": "x"}).status_code
        == 404
    )


def test_client_view_after_approval_has_charts_and_questions_left(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    response = client.get(f"/api/client/{workspace_id}", headers=_client_headers(client_token))
    assert response.status_code == 200
    body = response.json()
    assert body["questions_left"] == 20
    assert set(body["charts"].keys()) == {"revenue_margin", "cash"}
    assert body["charts"]["cash"]["projection"]  # three projected months
    assert body["memo"]["claims"]


def test_wrong_client_token_is_404(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    _approve(client, workspace_id, token)
    assert (
        client.get(f"/api/client/{workspace_id}", headers={"X-Client-Token": "nope"}).status_code
        == 404
    )


def test_editing_after_approval_locks_the_client_link(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    # A clean edit clears approval; the old client token must stop working.
    claim = client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).json()["memo"][
        "claims"
    ][0]
    client.put(
        f"/api/workspaces/{workspace_id}/claims/{claim['id']}",
        headers=auth(token),
        json={"text": claim["text"]},
    )
    assert (
        client.get(f"/api/client/{workspace_id}", headers=_client_headers(client_token)).status_code
        == 404
    )


def test_chat_answered_and_blocked(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    headers = _client_headers(client_token)

    answered = client.post(
        f"/api/client/{workspace_id}/chat",
        headers=headers,
        json={"question": "How much cash do I have?"},
    )
    assert answered.status_code == 200
    body = answered.json()
    assert body["status"] == "answered"
    assert body["questions_left"] == 19

    blocked = client.post(
        f"/api/client/{workspace_id}/chat",
        headers=headers,
        json={"question": "Should I take a loan to expand?"},
    )
    assert blocked.status_code == 200
    assert blocked.json()["status"] == "blocked"


def test_chat_rejects_overlong_question(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    response = client.post(
        f"/api/client/{workspace_id}/chat",
        headers=_client_headers(client_token),
        json={"question": "x" * 501},
    )
    assert response.status_code == 422


def test_chat_requires_client_token(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    _approve(client, workspace_id, token)
    assert (
        client.post(
            f"/api/client/{workspace_id}/chat",
            headers={"X-Client-Token": "wrong"},
            json={"question": "How much cash?"},
        ).status_code
        == 404
    )


def test_question_cap_counts_from_the_database_and_survives_restart(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)

    # Seed 20 asked questions straight into the database, as if answered earlier.
    with SessionLocal() as session:
        for _ in range(20):
            repo.add_chat_message(session, workspace_id, role="user", content="q")
            repo.add_chat_message(session, workspace_id, role="assistant", content="a")
        session.commit()

    # A brand-new app instance (a "restart") must still count from the DB.
    with TestClient(create_app()) as restarted:
        response = restarted.post(
            f"/api/client/{workspace_id}/chat",
            headers=_client_headers(client_token),
            json={"question": "one more please"},
        )
    assert response.status_code == 429
    # No answer row was added for the refused question.
    with SessionLocal() as session:
        assert repo.count_chat_questions(session, workspace_id) == 20


def test_export_html_has_stamp_and_is_standalone(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    response = client.get(
        f"/api/client/{workspace_id}/export.html", headers=_client_headers(client_token)
    )
    assert response.status_code == 200
    assert response.text.lstrip().startswith("<!DOCTYPE html>")
    assert "reviewed by your accountant" in response.text
    assert "Pat, CPA" in response.text


def test_chat_messages_store_no_account_labels(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    client_token = _approve(client, workspace_id, token)
    client.post(
        f"/api/client/{workspace_id}/chat",
        headers=_client_headers(client_token),
        json={"question": "How much cash do I have?"},
    )
    with SessionLocal() as session:
        rows = session.query(models.ChatMessage).filter_by(workspace_id=workspace_id).all()
    assert len(rows) == 2
    assert {row.role for row in rows} == {"user", "assistant"}
