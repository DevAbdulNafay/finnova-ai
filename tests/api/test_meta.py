"""Public endpoints: copy, demos, template, catalog, public status."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_copy_returns_product_text(client: TestClient) -> None:
    response = client.get("/api/copy")
    assert response.status_code == 200
    body = response.json()
    assert "memo" in body and "metrics" in body


def test_demos_lists_known_slugs(client: TestClient) -> None:
    response = client.get("/api/demos")
    assert response.status_code == 200
    slugs = {demo["slug"] for demo in response.json()}
    assert {"greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting"} <= slugs


def test_template_is_xlsx(client: TestClient) -> None:
    response = client.get("/api/template")
    assert response.status_code == 200
    assert "spreadsheetml" in response.headers["content-type"]


def test_metrics_catalog(client: TestClient) -> None:
    response = client.get("/api/metrics/catalog")
    assert response.status_code == 200
    items = response.json()
    assert items
    assert {"id", "key", "unit"} <= set(items[0])


def test_public_status_unknown_is_not_approved(client: TestClient) -> None:
    response = client.get("/api/public/no-such-id/status")
    assert response.status_code == 200
    assert response.json() == {"approved": False}
