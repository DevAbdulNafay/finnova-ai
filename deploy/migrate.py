"""Run from the repository root with the target project's environment injected."""

import os
from pathlib import Path

from alembic import command
from alembic.config import Config


def main() -> None:
    if Path.cwd() != Path(__file__).resolve().parents[1]:
        raise SystemExit("Run migrations from the repository root.")
    url = os.getenv("DATABASE_URL_UNPOOLED") or os.getenv("DATABASE_URL", "")
    if not url.startswith(("postgresql://", "postgres://", "postgresql+psycopg://")):
        raise SystemExit("A managed PostgreSQL connection is required.")
    os.environ["DATABASE_URL"] = url
    command.upgrade(Config("alembic.ini"), "head")


if __name__ == "__main__":
    main()
