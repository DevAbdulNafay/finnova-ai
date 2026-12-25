"""Creation past GENERATE_LIMIT_PER_HOUR returns 429."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from api.routers.workspaces import _creation_limiter


def test_rate_limit_blocks_excess_creations(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GENERATE_LIMIT_PER_HOUR", "2")
    _creation_limiter.reset()

    first = client.post("/api/workspaces", data={"demo": "greenleaf_grocer"})
    second = client.post("/api/workspaces", data={"demo": "greenleaf_grocer"})
    third = client.post("/api/workspaces", data={"demo": "greenleaf_grocer"})

    assert first.status_code == 200
    assert second.status_code == 200
    assert third.status_code == 429
