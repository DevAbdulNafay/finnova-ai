"""ASGI entrypoint for the Vercel Python service."""

import os
import sys
from pathlib import Path

from fastapi import Request
from starlette.responses import JSONResponse, Response

# Keep the package beside its YAML files, including when the builder also installs a wheel.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from api.main import app  # noqa: E402

managed_db = os.getenv("DATABASE_URL", "").startswith(
    ("postgres://", "postgresql://", "postgresql+psycopg://")
)
if os.getenv("VERCEL_ENV") in {"production", "preview"} and (
    not managed_db or (os.getenv("VERCEL_ENV") == "production" and os.getenv("FIXTURE_MODE") == "1")
):
    # During provisioning, allow inspection of static resources and health only.
    # Never create a local SQLite database or accept reports on a partial deployment.
    @app.middleware("http")
    async def provisioning(request: Request, call_next) -> Response:
        if request.method == "GET" and request.url.path in {
            "/api/health",
            "/api/copy",
            "/api/demos",
            "/api/template",
            "/api/metrics/catalog",
        }:
            return await call_next(request)
        return JSONResponse(
            {"detail": "Report storage is not ready."},
            status_code=503,
            headers={"Cache-Control": "no-store"},
        )


__all__ = ["app"]
