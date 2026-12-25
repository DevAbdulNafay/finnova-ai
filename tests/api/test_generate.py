"""Create and regenerate: SSE steps, persistence, and read-time source spans."""

from __future__ import annotations

from conftest import auth, create_demo
from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal


def test_sse_emits_the_five_steps_and_done(client: TestClient) -> None:
    _, _, events = create_demo(client)
    steps = [event["step"] for event in events if event["type"] == "step"]
    assert steps == ["reading", "computing", "finding", "writing", "verifying"]
    assert any(event["type"] == "heartbeat" for event in events)
    done = next(event for event in events if event["type"] == "done")
    assert done["workspace_id"]
    assert done["accountant_token"]


def test_persists_report_and_one_memo(client: TestClient) -> None:
    workspace_id, _, _ = create_demo(client)
    with SessionLocal() as session:
        assert session.get(models.Report, workspace_id) is not None
        assert session.query(models.Memo).filter_by(workspace_id=workspace_id).count() == 1
        row = session.query(models.Memo).filter_by(workspace_id=workspace_id).one()
        assert row.meta["source"] == "fixture"


def test_get_workspace_claims_carry_spans(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    body = client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).json()
    assert body["memo"] is not None
    claims = body["memo"]["claims"]
    assert claims
    spans = [span for claim in claims for span in claim["spans"]]
    assert spans, "fixture memo should cite at least one metric"
    for span in spans:
        assert span["metric_id"] in body["metrics"]


def test_regenerate_adds_a_version(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    response = client.post(f"/api/workspaces/{workspace_id}/memo/regenerate", headers=auth(token))
    assert response.status_code == 200
    with SessionLocal() as session:
        assert session.query(models.Memo).filter_by(workspace_id=workspace_id).count() == 2


def test_failed_regeneration_preserves_existing_approval(client: TestClient, monkeypatch) -> None:
    from client_translator.llm.client import FakeClient, ProviderError

    workspace_id, token, _ = create_demo(client)
    url = f"/api/workspaces/{workspace_id}"
    approved = client.post(
        f"{url}/approve", headers=auth(token), json={"approved_by": "Pat", "confirmed": False}
    )

    def unavailable(*args, **kwargs):
        raise ProviderError("private details")

    monkeypatch.setattr(FakeClient, "generate_structured", unavailable)
    response = client.post(f"{url}/memo/regenerate", headers=auth(token))
    assert '"error"' in response.text
    assert "private details" not in response.text
    headers = {"X-Client-Token": approved.json()["client_token"]}
    assert client.get(f"/api/client/{workspace_id}", headers=headers).status_code == 200


def test_approval_needs_a_name(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    result = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=auth(token),
        json={"approved_by": "   "},
    )
    assert result.status_code == 422
