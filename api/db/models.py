"""SQLAlchemy declarative base and models for the five tables (docs/SPEC.md section 5A)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class Workspace(Base):
    __tablename__ = "workspaces"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accountant_token_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    client_token_hash: Mapped[str | None] = mapped_column(String(64))
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    context: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    upload_hash: Mapped[str | None] = mapped_column(String(64))
    config_hash: Mapped[str | None] = mapped_column(String(64))

    report: Mapped[Report | None] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
        uselist=False,
    )
    memos: Mapped[list[Memo]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
    )
    approval: Mapped[Approval | None] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
        uselist=False,
    )
    chat_messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="workspace",
        cascade="all, delete-orphan",
    )


class Report(Base):
    """Computed results for one workspace (1:1). Never raw uploads."""

    __tablename__ = "reports"

    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        primary_key=True,
    )
    validation: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    metric_set: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    findings: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)
    plan: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    # Monthly aggregates only: month, revenue, gross margin, cash.
    chart_series: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)

    workspace: Mapped[Workspace] = relationship(back_populates="report")


class Memo(Base):
    __tablename__ = "memos"
    __table_args__ = (
        UniqueConstraint("workspace_id", "version", name="uq_memos_workspace_version"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    memo: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    verification_report: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    meta: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    # Accountant edit-time overrides pending approval: [{claim_id, note}]. Copied
    # into the approval row on approve (docs/LLM_CONTRACT.md section 9).
    overrides: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False, default=list)
    is_replay: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    workspace: Mapped[Workspace] = relationship(back_populates="memos")


class Approval(Base):
    __tablename__ = "approvals"

    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        primary_key=True,
    )
    memo_version: Mapped[int] = mapped_column(Integer, nullable=False)
    approved_by: Mapped[str] = mapped_column(String(200), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    overrides: Mapped[list[dict[str, Any]]] = mapped_column(JSON, nullable=False)

    workspace: Mapped[Workspace] = relationship(back_populates="approval")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(
        ForeignKey("workspaces.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str | None] = mapped_column(String(32))
    metric_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)
    finding_ids: Mapped[list[str]] = mapped_column(JSON, nullable=False)

    workspace: Mapped[Workspace] = relationship(back_populates="chat_messages")
