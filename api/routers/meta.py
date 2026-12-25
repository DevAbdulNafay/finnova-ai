"""Public, unauthenticated endpoints (docs/SPEC.md section 5A)."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from api import demos as demo_registry
from api.db import repository as repo
from api.db.session import get_session
from api.schemas import DemoInfo, PublicStatus
from client_translator.metrics import CATALOG

router = APIRouter(tags=["meta"])

ROOT = Path(__file__).resolve().parents[2]
COPY_PATH = ROOT / "config" / "copy_en.yaml"
TEMPLATE_PATH = ROOT / "data" / "templates" / "financials_template.xlsx"


@lru_cache(maxsize=1)
def _copy(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


@router.get("/copy")
def copy() -> dict[str, Any]:
    """Product text the web app renders; it holds no inline product strings."""
    return _copy(COPY_PATH)


@router.get("/demos", response_model=list[DemoInfo])
def demos() -> list[DemoInfo]:
    return [
        DemoInfo(
            slug=demo.slug,
            name=demo.name,
            segment=demo.segment,
            currency_code=demo.currency_code,
            currency_symbol=demo.currency_symbol,
            blurb=demo.blurb,
        )
        for demo in demo_registry.list_demos()
    ]


@router.get("/template")
def template() -> FileResponse:
    return FileResponse(
        TEMPLATE_PATH,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename="financials_template.xlsx",
    )


@router.get("/metrics/catalog")
def metrics_catalog() -> list[dict[str, Any]]:
    return [
        {
            "id": spec.id,
            "key": spec.key,
            "family": spec.family,
            "unit": spec.unit,
            "kind": spec.kind,
        }
        for spec in CATALOG
    ]


@router.get("/public/{id}/status", response_model=PublicStatus)
def public_status(id: str, session: Session = Depends(get_session)) -> PublicStatus:
    """Only whether the memo is approved. Unknown ids read as not approved."""
    workspace = repo.get_workspace(session, id)
    approved = workspace is not None and workspace.status == "approved"
    return PublicStatus(approved=approved)


__all__ = ["router"]
