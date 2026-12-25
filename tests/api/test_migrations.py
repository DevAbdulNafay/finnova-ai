"""The initial Alembic migration creates and drops the five tables on SQLite."""

from __future__ import annotations

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

ROOT = Path(__file__).resolve().parents[2]
TABLES = {"workspaces", "reports", "memos", "approvals", "chat_messages"}


def alembic_config(database_url: str) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "api" / "migrations"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


@pytest.fixture
def sqlite_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    return f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"


def table_names(url: str) -> set[str]:
    engine = create_engine(url)
    try:
        return set(inspect(engine).get_table_names())
    finally:
        engine.dispose()


def test_upgrade_creates_the_five_tables(sqlite_url: str) -> None:
    command.upgrade(alembic_config(sqlite_url), "head")
    assert TABLES <= table_names(sqlite_url)


def test_child_tables_cascade_from_workspaces(sqlite_url: str) -> None:
    command.upgrade(alembic_config(sqlite_url), "head")
    engine = create_engine(sqlite_url)
    try:
        with engine.connect() as connection:
            ddl = connection.execute(
                text("SELECT sql FROM sqlite_master WHERE type = 'table'")
            ).scalars()
            cascade_count = sum("ON DELETE CASCADE" in statement for statement in ddl if statement)
    finally:
        engine.dispose()
    assert cascade_count == 4


def test_downgrade_removes_every_table(sqlite_url: str) -> None:
    config = alembic_config(sqlite_url)
    command.upgrade(config, "head")
    command.downgrade(config, "base")
    # Alembic keeps its own empty version table; no application table may remain.
    assert table_names(sqlite_url) <= {"alembic_version"}
