"""POST /api/validate returns a report and preview and stores nothing."""

from __future__ import annotations

from conftest import upload_files
from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal


def test_validate_ok_with_preview(client: TestClient) -> None:
    response = client.post("/api/validate", files=upload_files("greenleaf_grocer"))
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True
    assert len(body["preview"]) == 6
    assert {"month", "revenue", "cash"} <= set(body["preview"][0])


def test_validate_stores_nothing(client: TestClient) -> None:
    client.post("/api/validate", files=upload_files("ridgeline_contracting"))
    with SessionLocal() as session:
        assert session.query(models.Workspace).count() == 0
        assert session.query(models.Report).count() == 0


def test_validate_reports_errors(client: TestClient) -> None:
    bad = {"pnl": ("pnl.csv", b"not,a,valid\nsheet,at,all\n", "text/csv")}
    response = client.post("/api/validate", files=bad)
    assert response.status_code == 200
    assert response.json()["ok"] is False
