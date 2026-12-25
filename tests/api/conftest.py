"""Test harness for the API: isolated SQLite file, FIXTURE_MODE, clean per test.

The env is set before any ``api`` import so the module-level engine and settings
bind to the temp database and the fixture LLM. No API key is needed.
"""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

_TMP = Path(tempfile.mkdtemp(prefix="ct-api-"))
os.environ["DATABASE_URL"] = f"sqlite:///{(_TMP / 'test.db').as_posix()}"
os.environ["FIXTURE_MODE"] = "1"
os.environ["RETENTION_DAYS"] = "14"
os.environ["GENERATE_LIMIT_PER_HOUR"] = "1000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from api.db import models  # noqa: E402
from api.db.models import Base  # noqa: E402
from api.db.session import SessionLocal, engine  # noqa: E402
from api.main import create_app  # noqa: E402
from api.routers.workspaces import _creation_limiter  # noqa: E402

SYNTHETIC = Path(__file__).resolve().parents[2] / "data" / "synthetic"


@pytest.fixture(scope="session", autouse=True)
def _tables() -> Iterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture(autouse=True)
def _clean() -> Iterator[None]:
    yield
    with SessionLocal() as session:
        for model in (
            models.ChatMessage,
            models.Approval,
            models.Memo,
            models.Report,
            models.Workspace,
        ):
            session.query(model).delete()
        session.commit()
    _creation_limiter.reset()


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(create_app()) as test_client:
        yield test_client


def sse_events(text: str) -> list[dict]:
    return [
        json.loads(line[len("data: ") :]) for line in text.splitlines() if line.startswith("data: ")
    ]


def create_demo(client: TestClient, slug: str = "greenleaf_grocer") -> tuple[str, str, list[dict]]:
    response = client.post("/api/workspaces", data={"demo": slug})
    assert response.status_code == 200, response.text
    events = sse_events(response.text)
    done = next(event for event in events if event["type"] == "done")
    return done["workspace_id"], done["accountant_token"], events


def upload_files(slug: str) -> dict:
    folder = SYNTHETIC / slug
    return {
        "pnl": ("pnl.csv", (folder / "pnl.csv").read_bytes(), "text/csv"),
        "balance_sheet": (
            "balance_sheet.csv",
            (folder / "balance_sheet.csv").read_bytes(),
            "text/csv",
        ),
    }


def auth(token: str) -> dict[str, str]:
    return {"X-Accountant-Token": token}
