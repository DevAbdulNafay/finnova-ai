"""API request/response models (docs/SPEC.md section 5A).

These shape the HTTP surface and the exported OpenAPI (and thence the web types).
Core pydantic models from ``schema.py`` are embedded as already-serialized JSON
where a typed mirror would add no safety.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class SpanView(BaseModel):
    start: int
    end: int
    metric_id: str


class MetricView(BaseModel):
    key: str
    label: str
    period_label: str
    display: str | None = None


class ClaimView(BaseModel):
    id: str
    text: str
    finding_ids: list[str]
    metric_ids: list[str]
    status: str
    spans: list[SpanView]


class MemoView(BaseModel):
    version: int
    claims: list[ClaimView]
    going_well_present: bool
    meta: dict[str, Any]
    verification_report: dict[str, Any]
    dropped_claim_ids: list[str]
    overrides: list[dict[str, Any]]


class WorkspaceView(BaseModel):
    id: str
    status: str
    is_demo: bool
    context: dict[str, Any]
    validation: dict[str, Any]
    findings: list[dict[str, Any]]
    plan: dict[str, Any]
    chart_series: list[dict[str, Any]]
    metrics: dict[str, MetricView]
    memo: MemoView | None


class PreviewRow(BaseModel):
    month: str
    revenue: float
    cash: float


class ValidateResponse(BaseModel):
    ok: bool
    report: dict[str, Any]
    preview: list[PreviewRow]


class ClaimVerifyRequest(BaseModel):
    text: str


class ClaimVerifyResponse(BaseModel):
    ok: bool
    violations: list[dict[str, Any]]
    spans: list[SpanView]


class ClaimEditRequest(BaseModel):
    text: str
    override_note: str | None = None


class ApproveRequest(BaseModel):
    approved_by: str
    confirmed: bool = False


class ApproveResponse(BaseModel):
    status: str
    client_token: str


class ClientView(BaseModel):
    """The approved memo as the client sees it (docs/UI_SPEC.md section 6)."""

    id: str
    context: dict[str, Any]
    last_month: str | None
    memo: MemoView
    metrics: dict[str, MetricView]
    charts: dict[str, Any]
    assumptions: list[str]
    questions_left: int


class ChatRequest(BaseModel):
    question: str


class ChatAnswerView(BaseModel):
    status: str
    text: str
    metric_ids: list[str]
    finding_ids: list[str]
    spans: list[SpanView]
    metrics: dict[str, MetricView]
    questions_left: int


class ChatTurnView(BaseModel):
    """One stored chat message as the UI replays it on reload."""

    role: str
    text: str
    status: str | None = None
    spans: list[SpanView] = []
    metrics: dict[str, MetricView] = {}


class ChatHistoryView(BaseModel):
    turns: list[ChatTurnView]
    questions_left: int


class LabInjectRequest(BaseModel):
    fault: str


class LabClaimView(BaseModel):
    """A single claim after fault injection or recovery, with its chip spans."""

    id: str
    text: str
    finding_ids: list[str]
    metric_ids: list[str]
    spans: list[SpanView]


class LabInjectResponse(BaseModel):
    """A corrupted claim and the verifier's rejection (docs/UI_SPEC.md section 7)."""

    fault: str
    description: str
    claim_id: str
    expected_codes: list[str]
    corrupted: LabClaimView
    violations: list[dict[str, Any]]


class LabRecoverResponse(BaseModel):
    """The real recovery of an injected fault: retry or drop-and-fall-back."""

    fault: str
    claim_id: str
    recovery: str
    final_pass: bool
    dropped_claim_ids: list[str]
    attempts: int
    figures_before: int
    figures_after: int
    final_claim: LabClaimView


class PublicStatus(BaseModel):
    approved: bool


class DemoInfo(BaseModel):
    slug: str
    name: str
    segment: str
    currency_code: str
    currency_symbol: str
    blurb: str


__all__ = [
    "ApproveRequest",
    "ApproveResponse",
    "ChatAnswerView",
    "ChatRequest",
    "ClaimEditRequest",
    "ClaimVerifyRequest",
    "ClaimVerifyResponse",
    "ClaimView",
    "ClientView",
    "DemoInfo",
    "LabClaimView",
    "LabInjectRequest",
    "LabInjectResponse",
    "LabRecoverResponse",
    "MemoView",
    "MetricView",
    "PreviewRow",
    "PublicStatus",
    "SpanView",
    "ValidateResponse",
    "WorkspaceView",
]
