"""Health endpoint (docs/SPEC.md section 5A)."""

from __future__ import annotations

import os

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from api.config import load_settings
from api.db import models
from api.db.session import SessionLocal
from client_translator.llm.versions import CHAT_PROMPT_VERSION, NARRATE_PROMPT_VERSION

router = APIRouter(tags=["health"])


@router.get("/ready", include_in_schema=False)
def ready() -> dict[str, str]:
    """Check migrated storage and provider configuration without a billable call."""
    settings = load_settings()
    key = {
        "adaption": "ADAPTION_API_KEY",
        "groq": "GROQ_API_KEY",
        "anthropic": "ANTHROPIC_API_KEY",
    }.get(settings.llm_provider)
    if not settings.fixture_mode and (not key or not os.getenv(key, "").strip()):
        raise HTTPException(status_code=503, detail="Provider not configured.")
    try:
        with SessionLocal() as session:
            session.execute(select(models.Memo.overrides).limit(0))
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Database not ready.") from None
    return {"status": "ready"}


class PromptVersions(BaseModel):
    narrate: str
    chat: str


class HealthResponse(BaseModel):
    status: str
    narration_model: str
    chat_model: str
    number_mode: str
    prompt_versions: PromptVersions


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report API status and the model/prompt configuration shown on How it works."""
    settings = load_settings()
    if settings.llm_provider == "adaption":
        narration_model = settings.adaption_model
        chat_model = settings.adaption_chat_model
    elif settings.llm_provider == "groq":
        narration_model = settings.groq_model
        chat_model = settings.groq_model
    else:
        narration_model = settings.narration_model
        chat_model = settings.chat_model
    return HealthResponse(
        status="ok",
        narration_model=narration_model,
        chat_model=chat_model,
        number_mode=settings.number_mode,
        prompt_versions=PromptVersions(
            narrate=NARRATE_PROMPT_VERSION,
            chat=CHAT_PROMPT_VERSION,
        ),
    )
