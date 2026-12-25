"""GET /client/{id}/chat: replaying the stored transcript in the chat UI.

The endpoint is the memory the web app was missing: it returns every stored turn
(oldest first), the answer status and recomputed source-chip spans, plus the
questions left. It is reached only through the client token and, like every
client endpoint, a wrong token is a 404.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.chat import answer_question
from api.config import load_settings
from api.db import models
from api.db import repository as repo
from api.db.session import SessionLocal
from api.routers import client as client_router
from client_translator.llm import FakeClient
from tests.api.conftest import create_demo


def _acc(token: str) -> dict[str, str]:
    return {"X-Accountant-Token": token}


def _cli(token: str) -> dict[str, str]:
    return {"X-Client-Token": token}


@pytest.fixture(autouse=True)
def _fresh_chat_limiter():
    client_router._chat_limiter.reset()
    yield


def _approved(client: TestClient) -> tuple[str, str]:
    ws_id, acc, _ = create_demo(client)
    res = client.post(
        f"/api/workspaces/{ws_id}/approve",
        headers=_acc(acc),
        json={"approved_by": "Pat, CPA", "confirmed": False},
    )
    assert res.status_code == 200, res.text
    return ws_id, res.json()["client_token"]


def _history(client: TestClient, ws_id: str, token: str):
    return client.get(f"/api/client/{ws_id}/chat", headers=_cli(token))


def test_history_is_locked_before_approval(client: TestClient) -> None:
    ws_id, _acc_token, _ = create_demo(client)
    assert _history(client, ws_id, "any-token").status_code == 404


def test_history_wrong_token_is_404(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    assert _history(client, ws_id, "definitely-wrong").status_code == 404


def test_empty_history_has_all_questions_left(client: TestClient) -> None:
    ws_id, token = _approved(client)
    body = _history(client, ws_id, token).json()
    assert body["turns"] == []
    assert body["questions_left"] == 20


def test_history_replays_turns_in_order_with_status(client: TestClient) -> None:
    ws_id, token = _approved(client)
    for question in ("How much cash do I have?", "What about my sales?"):
        res = client.post(
            f"/api/client/{ws_id}/chat",
            headers=_cli(token),
            json={"question": question},
        )
        assert res.status_code == 200

    body = _history(client, ws_id, token).json()
    assert [turn["role"] for turn in body["turns"]] == [
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert [turn["status"] for turn in body["turns"]] == [
        None,
        "answered",
        None,
        "answered",
    ]
    assert body["turns"][0]["text"] == "How much cash do I have?"
    assert body["questions_left"] == 18


def test_history_substitutes_name_and_recomputes_spans(client: TestClient) -> None:
    ws_id, token = _approved(client)
    with SessionLocal() as session:
        workspace = session.get(models.Workspace, ws_id)
        assert workspace is not None
        name = str(workspace.context["name"])
        report = repo.get_report(session, ws_id)
        assert report is not None
        metric_set = repo.load_metric_set(report)
        metric = next(m for m in metric_set.metrics.values() if m.unit == "currency" and m.display)
        draft = {
            "status": "answered",
            "text": f"{name} holds {metric.display}.",
            "metric_ids": [metric.id],
            "finding_ids": [],
        }
        answer_question(
            session,
            workspace,
            question="How much cash do I have?",
            settings=load_settings(),
            client=FakeClient([draft]),
        )

    body = _history(client, ws_id, token).json()
    answer = body["turns"][1]
    assert answer["text"] == f"{name} holds {metric.display}."
    assert answer["spans"], "an answered turn must carry its source-chip span"
    assert metric.id in answer["metrics"]

    with SessionLocal() as session:
        stored = (
            session.query(models.ChatMessage)
            .filter(
                models.ChatMessage.workspace_id == ws_id,
                models.ChatMessage.role == "assistant",
            )
            .one()
        )
    assert stored.content == "{{BUSINESS}} holds " + str(metric.display) + "."


def test_history_is_scoped_to_the_workspace(client: TestClient) -> None:
    first_id, first_token = _approved(client)
    second_id, second_token = _approved(client)
    client.post(
        f"/api/client/{first_id}/chat",
        headers=_cli(first_token),
        json={"question": "How much cash do I have?"},
    )

    assert len(_history(client, first_id, first_token).json()["turns"]) == 2
    other = _history(client, second_id, second_token).json()
    assert other["turns"] == []
    assert other["questions_left"] == 20
