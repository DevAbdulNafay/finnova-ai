"""Twenty production tests for the AI chat system (client Q&A).

Every test runs against the real FastAPI app, the real database and the real
gate/verifier/chat loop; only the LLM provider is deterministic (``FIXTURE_MODE``
for HTTP tests, an injected ``FakeClient`` for the answer-quality cases), so no
API key is needed. The cases cover, in order:

1-2   access: locked before approval, wrong token is 404 (never 403)
3-4   input limits: empty question, over 500 characters
5-7   pre-LLM gate: tax, investment and legal questions get the fixed refusal
8     an in-scope question is answered with verified source-chip spans
9     the questions-left counter decrements and survives a re-read
10    the per-workspace 20-question cap is enforced at the boundary
11    the per-IP rate limit returns 429
12    both turns are persisted with the answer status
13    the business name is masked in the database and restored only for display
14    session memory: earlier turns are sent to the model on the next question
15    history is masked before it reaches the model
16    an unverifiable figure is retried once, then the cannot-confirm copy
17    a bad first draft followed by a clean one is accepted
18    an invalid model draft never reaches the client
19    a model-declared block uses the fixed refusal copy
20    advice slipped into an "answered" reply is refused
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.chat import answer_question
from api.config import load_settings
from api.db import models
from api.db import repository as repo
from api.db.session import SessionLocal
from api.ratelimit import RateLimiter
from api.routers import client as client_router
from client_translator.llm import FakeClient, load_chat_copy
from tests.api.conftest import create_demo

COPY = load_chat_copy()


def _acc(token: str) -> dict[str, str]:
    return {"X-Accountant-Token": token}


def _cli(token: str) -> dict[str, str]:
    return {"X-Client-Token": token}


@pytest.fixture(autouse=True)
def _fresh_chat_limiter():
    """Each case starts with an empty per-IP chat window."""
    client_router._chat_limiter.reset()
    yield


def _approved(client: TestClient) -> tuple[str, str]:
    """Create a demo workspace, approve its memo, and return (id, client token)."""
    ws_id, acc, _ = create_demo(client)
    res = client.post(
        f"/api/workspaces/{ws_id}/approve",
        headers=_acc(acc),
        json={"approved_by": "Pat, CPA", "confirmed": False},
    )
    assert res.status_code == 200, res.text
    return ws_id, res.json()["client_token"]


def _ask_http(client: TestClient, ws_id: str, token: str, question: str):
    return client.post(
        f"/api/client/{ws_id}/chat",
        headers=_cli(token),
        json={"question": question},
    )


def _workspace_name(ws_id: str) -> str:
    with SessionLocal() as session:
        workspace = session.get(models.Workspace, ws_id)
        assert workspace is not None
        return str(workspace.context["name"])


def _good_answer(session, ws_id: str) -> dict:
    """A verifiable answer that copies a real currency metric's display string."""
    report = repo.get_report(session, ws_id)
    assert report is not None
    metric_set = repo.load_metric_set(report)
    metric = next(m for m in metric_set.metrics.values() if m.unit == "currency" and m.display)
    return {
        "status": "answered",
        "text": f"Your figure is {metric.display}.",
        "metric_ids": [metric.id],
        "finding_ids": [],
    }


_BAD = {
    "status": "answered",
    "text": "Your cash was $999,999,999.",
    "metric_ids": [],
    "finding_ids": [],
}


def _ask_model(ws_id: str, question: str, responses: list[dict]):
    """Run one question through the real core chat loop with a canned model."""
    fake = FakeClient(responses)
    with SessionLocal() as session:
        workspace = session.get(models.Workspace, ws_id)
        assert workspace is not None
        answer = answer_question(
            session,
            workspace,
            question=question,
            settings=load_settings(),
            client=fake,
        )
    return answer, fake


# --- 1-2: access --------------------------------------------------------------


def test_01_chat_is_locked_until_the_memo_is_approved(client: TestClient) -> None:
    ws_id, _acc_token, _ = create_demo(client)
    res = _ask_http(client, ws_id, "any-token", "How much cash do I have?")
    assert res.status_code == 404


def test_02_wrong_client_token_is_404_never_403(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    res = _ask_http(client, ws_id, "definitely-wrong", "How much cash do I have?")
    assert res.status_code == 404


# --- 3-4: input limits --------------------------------------------------------


def test_03_empty_question_is_rejected(client: TestClient) -> None:
    ws_id, token = _approved(client)
    res = _ask_http(client, ws_id, token, "   ")
    assert res.status_code == 422


def test_04_question_over_500_chars_is_rejected(client: TestClient) -> None:
    ws_id, token = _approved(client)
    res = _ask_http(client, ws_id, token, "x" * 501)
    assert res.status_code == 422


# --- 5-7: pre-LLM gate ---------------------------------------------------------


@pytest.mark.parametrize(
    "question",
    [
        "Can I deduct my car on my tax return?",
        "Should I invest my profit in shares?",
        "Can I sue my supplier?",
    ],
    ids=["tax", "investment", "legal"],
)
def test_05_to_07_out_of_scope_advice_gets_the_fixed_refusal(
    client: TestClient, question: str
) -> None:
    ws_id, token = _approved(client)
    res = _ask_http(client, ws_id, token, question)
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "blocked"
    assert body["text"] == COPY.refusal
    assert body["spans"] == []


# --- 8-9: answers and the question counter ------------------------------------


def test_08_in_scope_question_is_answered_with_verified_spans(client: TestClient) -> None:
    ws_id, token = _approved(client)
    body = _ask_http(client, ws_id, token, "How much cash do I have?").json()
    assert body["status"] == "answered"
    assert body["spans"], "an answered figure must carry a source-chip span"
    assert body["metrics"], "every span must resolve to a metric view"
    assert all(span["metric_id"] in body["metrics"] for span in body["spans"])


def test_09_questions_left_decrements_and_survives_a_reread(client: TestClient) -> None:
    ws_id, token = _approved(client)
    first = client.get(f"/api/client/{ws_id}", headers=_cli(token)).json()
    assert first["questions_left"] == 20

    body = _ask_http(client, ws_id, token, "How much cash do I have?").json()
    assert body["questions_left"] == 19

    again = client.get(f"/api/client/{ws_id}", headers=_cli(token)).json()
    assert again["questions_left"] == 19


# --- 10-11: caps --------------------------------------------------------------


def test_10_twentieth_question_is_the_last_allowed_one(client: TestClient) -> None:
    ws_id, token = _approved(client)
    with SessionLocal() as session:
        for index in range(19):
            repo.add_chat_message(session, ws_id, role="user", content=f"earlier {index}")
        session.commit()

    assert _ask_http(client, ws_id, token, "How much cash?").status_code == 200
    capped = _ask_http(client, ws_id, token, "How much cash?")
    assert capped.status_code == 429
    assert capped.json()["detail"]["code"] == "questions_exhausted"


def test_11_per_ip_rate_limit_returns_429(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(client_router, "_chat_limiter", RateLimiter(limit=2, window_s=60))
    ws_id, token = _approved(client)
    assert _ask_http(client, ws_id, token, "How much cash?").status_code == 200
    assert _ask_http(client, ws_id, token, "How much cash?").status_code == 200
    limited = _ask_http(client, ws_id, token, "How much cash?")
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "rate_limited"


def test_provider_outage_does_not_use_a_question(client: TestClient, monkeypatch) -> None:
    from client_translator.llm.client import ProviderError

    def unavailable(*args, **kwargs):
        raise ProviderError("sensitive error", retry_after=25)

    ws_id, token = _approved(client)
    monkeypatch.setattr(FakeClient, "generate_structured", unavailable)
    response = _ask_http(client, ws_id, token, "How much cash?")
    assert response.status_code == 503
    assert "sensitive" not in response.text
    assert response.json()["detail"]["retry_after"] == 25
    history = client.get(f"/api/client/{ws_id}/chat", headers=_cli(token)).json()
    assert history == {"turns": [], "questions_left": 20}


def test_current_question_is_masked_and_restored(client: TestClient) -> None:
    ws_id, token = _approved(client)
    name = _workspace_name(ws_id)
    with SessionLocal() as session:
        good = _good_answer(session, ws_id)
    question = f"What is the cash balance of {name}?"
    _, fake = _ask_model(ws_id, question, [good])
    assert name not in fake.calls[0]["messages"][0]["content"]
    with SessionLocal() as session:
        assert name not in repo.list_chat_messages(session, ws_id)[0].content
    history = client.get(f"/api/client/{ws_id}/chat", headers=_cli(token)).json()
    assert history["turns"][0]["text"] == question


def test_revoke_while_waiting_for_model_discards_reply(client: TestClient, monkeypatch) -> None:
    ws_id, token = _approved(client)
    original = FakeClient.generate_structured

    def revoke(self, **kwargs):
        with SessionLocal() as session:
            repo.clear_approval(session, session.get(models.Workspace, ws_id))
            session.commit()
        return original(self, **kwargs)

    monkeypatch.setattr(FakeClient, "generate_structured", revoke)
    assert _ask_http(client, ws_id, token, "How much cash?").status_code == 404
    with SessionLocal() as session:
        assert not repo.list_chat_messages(session, ws_id)


def test_concurrent_last_question_cannot_exceed_cap(client: TestClient, monkeypatch) -> None:
    ws_id, token = _approved(client)
    original = FakeClient.generate_structured

    def other_tab(self, **kwargs):
        with SessionLocal() as session:
            for _ in range(20):
                repo.add_chat_message(session, ws_id, role="user", content="Earlier question")
            session.commit()
        return original(self, **kwargs)

    monkeypatch.setattr(FakeClient, "generate_structured", other_tab)
    assert _ask_http(client, ws_id, token, "How much cash?").status_code == 429
    with SessionLocal() as session:
        assert repo.count_chat_questions(session, ws_id) == 20


# --- 12-13: persistence and masking -------------------------------------------


def test_12_both_turns_are_persisted_with_the_answer_status(client: TestClient) -> None:
    ws_id, token = _approved(client)
    question = "How much cash do I have?"
    _ask_http(client, ws_id, token, question)

    with SessionLocal() as session:
        rows = (
            session.query(models.ChatMessage)
            .filter(models.ChatMessage.workspace_id == ws_id)
            .order_by(models.ChatMessage.created_at, models.ChatMessage.id)
            .all()
        )
    assert [row.role for row in rows] == ["user", "assistant"]
    assert rows[0].content == question
    assert rows[1].status == "answered"
    assert rows[1].content


def test_13_name_is_masked_in_the_database_and_restored_for_display(
    client: TestClient,
) -> None:
    ws_id, _ = _approved(client)
    name = _workspace_name(ws_id)
    answer, _ = _ask_model(
        ws_id,
        "How is the business doing?",
        [
            {
                "status": "answered",
                "text": f"{name} is in good shape.",
                "metric_ids": [],
                "finding_ids": [],
            }
        ],
    )
    assert answer.text == f"{name} is in good shape."
    with SessionLocal() as session:
        stored = (
            session.query(models.ChatMessage)
            .filter(
                models.ChatMessage.workspace_id == ws_id,
                models.ChatMessage.role == "assistant",
            )
            .one()
        )
    assert stored.content == "{{BUSINESS}} is in good shape."


# --- 14-15: session memory ----------------------------------------------------


def test_14_earlier_turns_are_sent_to_the_model_on_the_next_question(
    client: TestClient,
) -> None:
    ws_id, _ = _approved(client)
    first_question = "How much cash do I have?"
    with SessionLocal() as session:
        first_answer = _good_answer(session, ws_id)
    _ask_model(ws_id, first_question, [first_answer])

    _, second_call = _ask_model(ws_id, "And what does that mean for me?", [first_answer])
    sent = second_call.calls[0]["messages"][0]["content"]
    assert first_question in sent
    assert first_answer["text"] in sent


def test_15_history_is_masked_before_it_reaches_the_model(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    name = _workspace_name(ws_id)
    with SessionLocal() as session:
        repo.add_chat_message(session, ws_id, role="user", content=f"{name} cash?")
        session.commit()
        good = _good_answer(session, ws_id)
    _, fake = _ask_model(ws_id, "How much cash do I have?", [good])
    sent = fake.calls[0]["messages"][0]["content"]
    assert name not in sent
    assert "{{BUSINESS}}" in sent


# --- 16-20: the verify / retry guarantee --------------------------------------


def test_16_unverifiable_figure_is_retried_once_then_cannot_confirm(
    client: TestClient,
) -> None:
    ws_id, _ = _approved(client)
    answer, fake = _ask_model(ws_id, "How much cash do I have?", [_BAD, _BAD])
    assert answer.status == "out_of_scope"
    assert answer.text == COPY.cannot_confirm
    assert len(fake.calls) == 2


def test_17_bad_draft_followed_by_a_clean_one_is_accepted(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    with SessionLocal() as session:
        good = _good_answer(session, ws_id)
    answer, fake = _ask_model(ws_id, "How much cash do I have?", [_BAD, good])
    assert answer.status == "answered"
    assert answer.text == good["text"]
    assert len(fake.calls) == 2


def test_18_invalid_model_draft_never_reaches_the_client(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    answer, fake = _ask_model(
        ws_id,
        "How much cash do I have?",
        [{"status": "answered", "metric_ids": [], "finding_ids": []}],  # no text
    )
    assert answer.status == "out_of_scope"
    assert answer.text == COPY.cannot_confirm
    assert len(fake.calls) == 1


def test_19_model_declared_block_uses_the_fixed_refusal(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    answer, _ = _ask_model(
        ws_id,
        "What should I do with my profit?",
        [
            {
                "status": "blocked",
                "text": "Here is some advice.",
                "metric_ids": [],
                "finding_ids": [],
            }
        ],
    )
    assert answer.status == "blocked"
    assert answer.text == COPY.refusal


def test_20_advice_slipped_into_an_answered_reply_is_refused(client: TestClient) -> None:
    ws_id, _ = _approved(client)
    answer, _ = _ask_model(
        ws_id,
        "What should I do with my profit?",
        [
            {
                "status": "answered",
                "text": "You should invest your profit in new premises.",
                "metric_ids": [],
                "finding_ids": [],
            }
        ],
    )
    assert answer.status == "blocked"
    assert answer.text == COPY.refusal
