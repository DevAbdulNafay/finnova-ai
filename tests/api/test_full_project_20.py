"""Twenty end-to-end integration tests covering the whole Client Translator project.

Exercises health/meta endpoints, CSV/XLSX validation, workspace creation SSE,
PKR/USD formatting & verification, privacy masking, DB zero-raw-row guarantee,
claim editing & overrides, approval gating, client portal & charts, chat gate &
numbers-locked Q&A, HTML export, verifier lab, and workspace expiry/deletion.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal
from tests.api.conftest import create_demo, sse_events, upload_files

ROOT = Path(__file__).resolve().parents[2]
SYNTHETIC = ROOT / "data" / "synthetic"
INVALID = ROOT / "data" / "invalid"


def _acc_headers(token: str) -> dict[str, str]:
    return {"X-Accountant-Token": token}


def _cli_headers(token: str) -> dict[str, str]:
    return {"X-Client-Token": token}


def _approve(client: TestClient, workspace_id: str, acc_token: str) -> str:
    res = client.post(
        f"/api/workspaces/{workspace_id}/approve",
        headers=_acc_headers(acc_token),
        json={"approved_by": "Pat, CPA", "confirmed": False},
    )
    assert res.status_code == 200, res.text
    return res.json()["client_token"]


def test_01_health_reports_configured_models_and_prompts(client: TestClient, monkeypatch) -> None:
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_MODEL", "openai/gpt-oss-120b")
    res = client.get("/api/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["narration_model"] == "openai/gpt-oss-120b"
    assert body["chat_model"] == "openai/gpt-oss-120b"
    assert body["prompt_versions"] == {"narrate": "narrate-v1", "chat": "chat-v2"}


def test_02_copy_and_demos_endpoints(client: TestClient) -> None:
    copy_res = client.get("/api/copy")
    assert copy_res.status_code == 200
    assert "ui" in copy_res.json()

    demos_res = client.get("/api/demos")
    assert demos_res.status_code == 200
    slugs = {d["slug"] for d in demos_res.json()}
    assert slugs == {
        "greenleaf_grocer",
        "needle_and_thread_boutique",
        "ridgeline_contracting",
    }


def test_03_template_download_is_valid_xlsx(client: TestClient) -> None:
    res = client.get("/api/template")
    assert res.status_code == 200
    assert "spreadsheetml" in res.headers["content-type"]
    assert res.content[:2] == b"PK"  # ZIP/XLSX magic bytes


def test_04_validate_clean_csv_pair(client: TestClient) -> None:
    res = client.post("/api/validate", files=upload_files("greenleaf_grocer"))
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert len(body["preview"]) == 6


def test_05_validate_clean_xlsx_workbook(client: TestClient) -> None:
    xlsx_path = SYNTHETIC / "greenleaf_grocer" / "greenleaf_grocer.xlsx"
    res = client.post(
        "/api/validate",
        files={
            "workbook": (
                "greenleaf_grocer.xlsx",
                xlsx_path.read_bytes(),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is True
    assert len(body["preview"]) == 6


def test_06_validate_rejects_bad_upload(client: TestClient) -> None:
    res = client.post(
        "/api/validate",
        files={
            "pnl": (
                "pnl.csv",
                (INVALID / "e105_unknown_category_pnl.csv").read_bytes(),
                "text/csv",
            ),
            "balance_sheet": (
                "bs.csv",
                (INVALID / "e105_unknown_category_balance_sheet.csv").read_bytes(),
                "text/csv",
            ),
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["ok"] is False
    assert any(issue["level"] == "error" for issue in body["report"]["issues"])


def test_07_create_demo_workspace_streams_all_sse_steps(client: TestClient) -> None:
    workspace_id, acc_token, events = create_demo(client, "greenleaf_grocer")
    steps = [e["step"] for e in events if e.get("type") == "step"]
    assert steps == ["reading", "computing", "finding", "writing", "verifying"]
    done = next(e for e in events if e.get("type") == "done")
    assert done["workspace_id"] == workspace_id
    assert done["accountant_token"] == acc_token
    assert done["final_pass"] is True


def test_08_create_upload_workspace_with_pkr_currency(client: TestClient) -> None:
    res = client.post(
        "/api/workspaces",
        data={
            "name": "Lahore Looms",
            "currency_code": "PKR",
            "currency_symbol": "₨",
            "segment": "retail",
            "language": "en",
        },
        files=upload_files("needle_and_thread_boutique"),
    )
    assert res.status_code == 200
    done = next(e for e in sse_events(res.text) if e.get("type") == "done")
    assert done["final_pass"] is True
    assert done["dropped_claim_ids"] == []

    ws = client.get(
        f"/api/workspaces/{done['workspace_id']}",
        headers=_acc_headers(done["accountant_token"]),
    ).json()
    displays = [m["display"] for m in ws["metrics"].values() if m.get("display")]
    assert any(d.startswith("₨") or d.startswith("-₨") for d in displays)


def test_09_accountant_access_requires_valid_token_and_returns_404(client: TestClient) -> None:
    workspace_id, _ = create_demo(client)[:2]
    assert client.get(f"/api/workspaces/{workspace_id}").status_code == 404
    assert (
        client.get(
            f"/api/workspaces/{workspace_id}", headers=_acc_headers("wrong-token")
        ).status_code
        == 404
    )
    missing = client.get("/api/workspaces/does-not-exist", headers=_acc_headers("x"))
    assert missing.status_code == 404


def test_10_raw_uploads_never_persisted_in_database(client: TestClient) -> None:
    res = client.post(
        "/api/workspaces",
        data={
            "name": "Secret Grocer LLC",
            "currency_code": "USD",
            "currency_symbol": "$",
            "segment": "retail",
        },
        files=upload_files("greenleaf_grocer"),
    )
    assert res.status_code == 200
    done = next(e for e in sse_events(res.text) if e.get("type") == "done")
    assert done["final_pass"] is True

    db_path = SessionLocal.kw["bind"].url.database
    with sqlite3.connect(db_path) as conn:
        tables = [
            row[0]
            for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        ]
        dump = ""
        for table in tables:
            for row in conn.execute(f"SELECT * FROM {table}").fetchall():  # noqa: S608
                dump += " ".join(str(col) for col in row)

    for raw_label in ("Shop sales", "Wholesale stock", "Cash and bank", "Prepayments and deposits"):
        assert raw_label not in dump


def test_11_business_name_masked_in_llm_and_substituted_in_view(client: TestClient) -> None:
    res = client.post(
        "/api/workspaces",
        data={
            "name": "Apex Timber Co",
            "currency_code": "USD",
            "currency_symbol": "$",
            "segment": "generic",
        },
        files=upload_files("ridgeline_contracting"),
    )
    done = next(e for e in sse_events(res.text) if e.get("type") == "done")
    ws_id, acc = done["workspace_id"], done["accountant_token"]

    with SessionLocal() as session:
        memo_row = session.query(models.Memo).filter_by(workspace_id=ws_id).first()
        assert memo_row is not None
        assert "Apex Timber Co" not in str(memo_row.memo)

    ws = client.get(f"/api/workspaces/{ws_id}", headers=_acc_headers(acc)).json()
    assert ws["context"]["name"] == "Apex Timber Co"


def test_12_claim_verify_and_edit_rejects_hallucinated_number(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)
    verify_res = client.post(
        f"/api/workspaces/{ws_id}/claims/headline/verify",
        headers=_acc_headers(acc),
        json={"text": "Revenue reached $987,654,321 last week."},
    )
    assert verify_res.status_code == 200
    assert verify_res.json()["ok"] is False
    assert any(v["code"] == "UNKNOWN_NUMBER" for v in verify_res.json()["violations"])

    edit_res = client.put(
        f"/api/workspaces/{ws_id}/claims/headline",
        headers=_acc_headers(acc),
        json={"text": "Revenue reached $987,654,321 last week."},
    )
    assert edit_res.status_code == 422


def test_13_claim_edit_with_override_requires_confirmation_on_approve(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)
    edit_res = client.put(
        f"/api/workspaces/{ws_id}/claims/headline",
        headers=_acc_headers(acc),
        json={
            "text": "Cash buffer target is $50,000 per board note.",
            "override_note": "Confirmed by controller.",
        },
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["status"] == "override"

    first_approve = client.post(
        f"/api/workspaces/{ws_id}/approve",
        headers=_acc_headers(acc),
        json={"approved_by": "Pat, CPA", "confirmed": False},
    )
    assert first_approve.status_code == 409
    assert first_approve.json()["detail"]["reason"] == "confirmation_required"

    confirmed_approve = client.post(
        f"/api/workspaces/{ws_id}/approve",
        headers=_acc_headers(acc),
        json={"approved_by": "Pat, CPA", "confirmed": True},
    )
    assert confirmed_approve.status_code == 200
    assert confirmed_approve.json()["client_token"]


def test_14_client_portal_locked_before_approval_and_returns_404(client: TestClient) -> None:
    ws_id, _, _ = create_demo(client)
    status = client.get(f"/api/public/{ws_id}/status")
    assert status.status_code == 200
    assert status.json()["approved"] is False

    assert client.get(f"/api/client/{ws_id}", headers=_cli_headers("any")).status_code == 404
    assert (
        client.post(
            f"/api/client/{ws_id}/chat",
            headers=_cli_headers("any"),
            json={"question": "How much cash?"},
        ).status_code
        == 404
    )
    assert (
        client.get(f"/api/client/{ws_id}/export.html", headers=_cli_headers("any")).status_code
        == 404
    )


def test_15_approve_unlocks_client_portal_and_charts(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)
    cli_token = _approve(client, ws_id, acc)

    assert client.get(f"/api/public/{ws_id}/status").json()["approved"] is True
    view = client.get(f"/api/client/{ws_id}", headers=_cli_headers(cli_token))
    assert view.status_code == 200
    body = view.json()
    assert body["questions_left"] == 20
    assert len(body["memo"]["claims"]) >= 4
    assert len(body["charts"]) == 2


def test_16_editing_approved_claim_clears_approval_and_relocks_client(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)
    cli_token = _approve(client, ws_id, acc)
    assert client.get(f"/api/client/{ws_id}", headers=_cli_headers(cli_token)).status_code == 200

    edit_res = client.put(
        f"/api/workspaces/{ws_id}/claims/actions[0]",
        headers=_acc_headers(acc),
        json={"text": "Review cash reserves weekly with your accountant."},
    )
    assert edit_res.status_code == 200
    assert edit_res.json()["approval_cleared"] is True

    assert client.get(f"/api/public/{ws_id}/status").json()["approved"] is False
    assert client.get(f"/api/client/{ws_id}", headers=_cli_headers(cli_token)).status_code == 404


def test_17_client_chat_answers_verified_and_refuses_tax_advice(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)
    cli_token = _approve(client, ws_id, acc)

    ok_chat = client.post(
        f"/api/client/{ws_id}/chat",
        headers=_cli_headers(cli_token),
        json={"question": "How much cash do I have?"},
    )
    assert ok_chat.status_code == 200
    ans = ok_chat.json()
    assert ans["status"] == "answered"
    assert ans["spans"]
    assert ans["questions_left"] == 19

    blocked_chat = client.post(
        f"/api/client/{ws_id}/chat",
        headers=_cli_headers(cli_token),
        json={"question": "Can I deduct my van on taxes?"},
    )
    assert blocked_chat.status_code == 200
    assert blocked_chat.json()["status"] == "blocked"
    assert blocked_chat.json()["questions_left"] == 18


def test_18_client_html_export_renders_chips_and_approval_stamp(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client, "ridgeline_contracting")
    cli_token = _approve(client, ws_id, acc)

    export = client.get(f"/api/client/{ws_id}/export.html", headers=_cli_headers(cli_token))
    assert export.status_code == 200
    html = export.text
    assert '<span class="fig"' in html
    assert "Pat, CPA" in html
    assert "Ridgeline Contracting" in html
    assert "<script" not in html.lower()


def test_19_verifier_lab_inject_and_recover_leaves_stored_memo_clean(client: TestClient) -> None:
    ws_id, acc, _ = create_demo(client)

    inj = client.post(
        f"/api/workspaces/{ws_id}/lab/inject",
        headers=_acc_headers(acc),
        json={"fault": "digit_swap"},
    )
    assert inj.status_code == 200
    assert inj.json()["violations"]

    rec = client.post(
        f"/api/workspaces/{ws_id}/lab/recover",
        headers=_acc_headers(acc),
        json={"fault": "digit_swap"},
    )
    assert rec.status_code == 200
    assert rec.json()["recovery"] in ("retry_succeeded", "dropped", "already_clean")

    # Stored memo remains untouched and verified.
    ws = client.get(f"/api/workspaces/{ws_id}", headers=_acc_headers(acc)).json()
    assert ws["memo"]["verification_report"]["final_pass"] is True


def test_20_workspace_expiry_and_delete_return_404(client: TestClient) -> None:
    ws_id_del, acc_del, _ = create_demo(client)
    del_res = client.delete(f"/api/workspaces/{ws_id_del}", headers=_acc_headers(acc_del))
    assert del_res.status_code == 204
    after_del = client.get(f"/api/workspaces/{ws_id_del}", headers=_acc_headers(acc_del))
    assert after_del.status_code == 404

    ws_id_exp, acc_exp, _ = create_demo(client)
    with SessionLocal() as session:
        row = session.get(models.Workspace, ws_id_exp)
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(minutes=5)
        session.commit()

    # Lazy expiry removes the workspace and returns 404.
    after_exp = client.get(f"/api/workspaces/{ws_id_exp}", headers=_acc_headers(acc_exp))
    assert after_exp.status_code == 404
    with SessionLocal() as session:
        assert session.get(models.Workspace, ws_id_exp) is None
