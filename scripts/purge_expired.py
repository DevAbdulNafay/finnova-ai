"""Delete workspaces past their retention window (docs/SPEC.md section 9).

Children cascade. Lazy expiry on access already hides an expired workspace; this
script is the sweep that reclaims storage. Run from cron or by hand.
"""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import select

from api.db import models
from api.db.session import SessionLocal


def _expired(workspace: models.Workspace, now: datetime) -> bool:
    expires = workspace.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    return expires < now


def purge_expired(now: datetime | None = None) -> int:
    moment = now or datetime.now(UTC)
    deleted = 0
    with SessionLocal() as session:
        for workspace in session.execute(select(models.Workspace)).scalars().all():
            if _expired(workspace, moment):
                session.delete(workspace)
                deleted += 1
        session.commit()
    return deleted


if __name__ == "__main__":
    count = purge_expired()
    print(f"Deleted {count} expired workspace(s).")
