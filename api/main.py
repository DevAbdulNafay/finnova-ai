"""FastAPI application factory (docs/SPEC.md section 5A)."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from api.config import settings
from api.routers import client, health, lab, meta, validate, workspaces


class PrivateResponses:
    """Do not let caches reuse token-protected data, including streamed responses."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_private(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = MutableHeaders(scope=message)
                headers["Cache-Control"] = "private, no-store"
                headers["X-Content-Type-Options"] = "nosniff"
            await send(message)

        await self.app(scope, receive, send_private)


def create_app() -> FastAPI:
    app = FastAPI(title="Client Translator API", version="0.1.0")
    app.add_middleware(PrivateResponses)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.web_origins),
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Accountant-Token", "X-Client-Token"],
    )
    app.include_router(health.router, prefix="/api")
    app.include_router(meta.router, prefix="/api")
    app.include_router(validate.router, prefix="/api")
    app.include_router(workspaces.router, prefix="/api")
    app.include_router(lab.router, prefix="/api")
    app.include_router(client.router, prefix="/api")
    return app


app = create_app()
