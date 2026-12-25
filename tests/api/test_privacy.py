"""Never-cut invariant: no raw account label is ever written to the database."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
from conftest import SYNTHETIC, create_demo, upload_files
from fastapi.testclient import TestClient

from api.db import models
from api.db.session import SessionLocal

SLUGS = ["greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting"]


def _multiword_account_labels(slug: str) -> set[str]:
    """Business-specific labels (multi-word) from the raw uploads.

    Single-word labels can collide with generic category copy, so (as in
    tests/unit/test_privacy_narration.py) only multi-word labels are checked.
    """
    labels: set[str] = set()
    for name in ("pnl.csv", "balance_sheet.csv"):
        path: Path = SYNTHETIC / slug / name
        with path.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                account = (row.get("account") or row.get("Account") or "").strip()
                if " " in account:
                    labels.add(account)
    return labels


def _dump_database() -> str:
    chunks: list[str] = []
    with SessionLocal() as session:
        for workspace in session.query(models.Workspace).all():
            chunks.append(json.dumps(workspace.context))
        for report in session.query(models.Report).all():
            chunks.append(json.dumps(report.validation))
            chunks.append(json.dumps(report.metric_set))
            chunks.append(json.dumps(report.findings))
            chunks.append(json.dumps(report.plan))
            chunks.append(json.dumps(report.chart_series))
        for memo in session.query(models.Memo).all():
            chunks.append(json.dumps(memo.memo))
            chunks.append(json.dumps(memo.verification_report))
            chunks.append(json.dumps(memo.meta))
    return "\n".join(chunks)


@pytest.mark.parametrize("slug", SLUGS)
def test_no_account_label_reaches_the_database(client: TestClient, slug: str) -> None:
    response = client.post(
        "/api/workspaces",
        data={"name": "Placeholder Co", "segment": "retail"},
        files=upload_files(slug),
    )
    assert response.status_code == 200, response.text

    blob = _dump_database()
    leaked = sorted(label for label in _multiword_account_labels(slug) if label in blob)
    assert not leaked, f"account labels leaked into the database: {leaked}"


def test_chart_series_holds_only_aggregates(client: TestClient) -> None:
    workspace_id, _, _ = create_demo(client)
    allowed = {
        "month",
        "revenue",
        "revenue_display",
        "gross_margin_pct",
        "gross_margin_display",
        "cash",
        "cash_display",
    }
    with SessionLocal() as session:
        report = session.get(models.Report, workspace_id)
        assert report is not None
        assert report.chart_series
        for row in report.chart_series:
            assert set(row) <= allowed
