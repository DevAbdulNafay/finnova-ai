"""Verifier lab endpoints: every fault is rejected, and recovery is real.

Acceptance (docs/BUILD_PLAN.md M7, docs/UI_SPEC.md check 5): all eight faults are
rejected through the lab endpoints, and recovery runs the genuine narrate loop.
"""

from __future__ import annotations

import pytest
from conftest import auth, create_demo
from fastapi.testclient import TestClient

from client_translator.verify.faults import ALL_FAULTS

FAULT_NAMES = [fault.__name__ for fault in ALL_FAULTS]


@pytest.mark.parametrize("fault", FAULT_NAMES)
def test_every_fault_is_rejected(client: TestClient, fault: str) -> None:
    workspace_id, token, _ = create_demo(client)
    response = client.post(
        f"/api/workspaces/{workspace_id}/lab/inject",
        headers=auth(token),
        json={"fault": fault},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["fault"] == fault
    assert body["violations"], f"{fault} produced no violation"
    assert body["expected_codes"]
    raised = {v["code"] for v in body["violations"]}
    assert raised & set(body["expected_codes"]), f"{fault}: {raised} vs {body['expected_codes']}"


@pytest.mark.parametrize("fault", FAULT_NAMES)
def test_every_fault_recovers_to_a_clean_memo(client: TestClient, fault: str) -> None:
    workspace_id, token, _ = create_demo(client)
    response = client.post(
        f"/api/workspaces/{workspace_id}/lab/recover",
        headers=auth(token),
        json={"fault": fault},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["final_pass"] is True
    assert body["recovery"] in {"retry_succeeded", "dropped", "clean"}
    assert body["attempts"] >= 1


def test_unknown_fault_is_404(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    response = client.post(
        f"/api/workspaces/{workspace_id}/lab/inject",
        headers=auth(token),
        json={"fault": "not_a_fault"},
    )
    assert response.status_code == 404


def test_lab_requires_the_accountant_token(client: TestClient) -> None:
    workspace_id, _token, _ = create_demo(client)
    assert (
        client.post(
            f"/api/workspaces/{workspace_id}/lab/inject",
            headers={"X-Accountant-Token": "wrong"},
            json={"fault": "digit_swap"},
        ).status_code
        == 404
    )


def test_lab_saves_nothing(client: TestClient) -> None:
    workspace_id, token, _ = create_demo(client)
    before = client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).json()
    client.post(
        f"/api/workspaces/{workspace_id}/lab/inject",
        headers=auth(token),
        json={"fault": "digit_swap"},
    )
    client.post(
        f"/api/workspaces/{workspace_id}/lab/recover",
        headers=auth(token),
        json={"fault": "digit_swap"},
    )
    after = client.get(f"/api/workspaces/{workspace_id}", headers=auth(token)).json()
    # The stored memo and its claims are untouched by the lab.
    assert before["memo"]["claims"] == after["memo"]["claims"]
    assert before["memo"]["version"] == after["memo"]["version"]
