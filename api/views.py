"""Assemble API response views from stored models (docs/SPEC.md section 5A).

Source-chip spans are computed here at read time via ``verify_text_detailed`` and
are never stored. The business name is substituted into the placeholder here too,
so the model never saw it but the reader sees it (AGENTS.md invariant 2). The web
app renders exactly what these views carry.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from api.db import models
from api.db import repository as repo
from api.schemas import (
    ChatAnswerView,
    ChatHistoryView,
    ChatTurnView,
    ClaimView,
    ClientView,
    MemoView,
    MetricView,
    SpanView,
    WorkspaceView,
)
from client_translator.llm import load_chat_rules
from client_translator.metrics import build_client_charts
from client_translator.privacy.masking import PLACEHOLDER
from client_translator.schema import BusinessContext, ChatAnswer, Finding, Memo, MetricSet
from client_translator.verify import load_verifier_config, verify_text_detailed
from client_translator.verify.check import Span
from client_translator.verify.report import ordered_claims


def _substitute(text: str, business_name: str) -> str:
    return text.replace(PLACEHOLDER, business_name) if business_name else text


def _metric_view(metric_set: MetricSet, metric_id: str, out: dict[str, MetricView]) -> None:
    if metric_id in out or metric_id not in metric_set.metrics:
        return
    metric = metric_set.metrics[metric_id]
    out[metric_id] = MetricView(
        key=metric.key,
        label=metric.label,
        period_label=metric.period_label,
        display=metric.display,
    )


def build_claim_views(
    memo: Memo,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    *,
    business_name: str = "",
) -> tuple[list[ClaimView], dict[str, MetricView]]:
    config = load_verifier_config()
    claims: list[ClaimView] = []
    metrics: dict[str, MetricView] = {}
    for claim in ordered_claims(memo):
        text = _substitute(claim.text, business_name)
        result = verify_text_detailed(
            text,
            finding_ids=claim.finding_ids,
            metric_ids=claim.metric_ids,
            metric_set=metric_set,
            findings_by_id=findings_by_id,
            claim_id=claim.id,
            config=config,
        )
        claims.append(
            ClaimView(
                id=claim.id,
                text=text,
                finding_ids=claim.finding_ids,
                metric_ids=claim.metric_ids,
                status=claim.status,
                spans=[
                    SpanView(start=span.start, end=span.end, metric_id=span.metric_id)
                    for span in result.matches
                ],
            )
        )
        for span in result.matches:
            _metric_view(metric_set, span.metric_id, metrics)
        for metric_id in claim.metric_ids:
            _metric_view(metric_set, metric_id, metrics)
    return claims, metrics


def build_workspace_view(session: Session, workspace: models.Workspace) -> WorkspaceView:
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)

    context = context_of(workspace)
    metrics_map: dict[str, MetricView] = {}
    memo_view: MemoView | None = None
    findings_json: list = []
    plan_json: dict = {}
    validation_json: dict = {}
    chart: list = []

    if report is not None:
        findings_json = list(report.findings)
        plan_json = dict(report.plan)
        validation_json = dict(report.validation)
        chart = list(report.chart_series)
        metric_set = repo.load_metric_set(report)
        findings_by_id = repo.findings_by_id(report)
        if memo_row is not None:
            memo = repo.load_memo(memo_row)
            claims, metrics_map = build_claim_views(
                memo, metric_set, findings_by_id, business_name=context.name
            )
            memo_view = MemoView(
                version=memo_row.version,
                claims=claims,
                going_well_present=memo.going_well is not None,
                meta=dict(memo_row.meta),
                verification_report=dict(memo_row.verification_report),
                dropped_claim_ids=list(memo_row.verification_report.get("dropped_claim_ids", [])),
                overrides=list(memo_row.overrides),
            )

    return WorkspaceView(
        id=workspace.id,
        status=workspace.status,
        is_demo=workspace.is_demo,
        context=dict(workspace.context),
        validation=validation_json,
        findings=findings_json,
        plan=plan_json,
        chart_series=chart,
        metrics=metrics_map,
        memo=memo_view,
    )


def _memo_assumptions(
    memo: Memo, findings_by_id: dict[str, Finding], metric_set: MetricSet
) -> list[str]:
    seen: list[str] = []

    def add(value: str | None) -> None:
        if value and value not in seen:
            seen.append(value)

    for claim in ordered_claims(memo):
        for finding_id in claim.finding_ids:
            finding = findings_by_id.get(finding_id)
            if finding is not None:
                for assumption in finding.assumptions:
                    add(assumption)
        for metric_id in claim.metric_ids:
            metric = metric_set.metrics.get(metric_id)
            if metric is not None:
                add(metric.assumption)
    return seen


def build_client_view(session: Session, workspace: models.Workspace) -> ClientView:
    """The approved, read-only memo plus charts, assumptions and questions left.

    Only reached through ``require_client``, so the workspace is approved and a
    memo exists. Figures are verified spans; charts are stored aggregates only.
    """
    context = context_of(workspace)
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)
    assert report is not None and memo_row is not None  # guaranteed by approval

    metric_set = repo.load_metric_set(report)
    findings_by_id = repo.findings_by_id(report)
    memo = repo.load_memo(memo_row)

    claims, metrics_map = build_claim_views(
        memo, metric_set, findings_by_id, business_name=context.name
    )
    charts = build_client_charts(
        list(report.chart_series),
        metric_set,
        segment=context.segment,
        currency_symbol=context.currency_symbol,
    )
    assumptions = _memo_assumptions(memo, findings_by_id, metric_set)

    rules = load_chat_rules()
    asked = repo.count_chat_questions(session, workspace.id)
    questions_left = max(0, rules.max_questions_per_workspace - asked)

    months = [row.get("month") for row in report.chart_series]
    last_month = months[-1] if months else None

    return ClientView(
        id=workspace.id,
        context=dict(workspace.context),
        last_month=last_month,
        memo=MemoView(
            version=memo_row.version,
            claims=claims,
            going_well_present=memo.going_well is not None,
            meta=dict(memo_row.meta),
            verification_report=dict(memo_row.verification_report),
            dropped_claim_ids=list(memo_row.verification_report.get("dropped_claim_ids", [])),
            overrides=list(memo_row.overrides),
        ),
        metrics=metrics_map,
        charts=charts,
        assumptions=assumptions,
        questions_left=questions_left,
    )


def build_chat_answer_view(
    answer: ChatAnswer,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    *,
    business_name: str,
    questions_left: int,
) -> ChatAnswerView:
    """Shape one chat answer for the client: name substituted, spans computed."""
    text = _substitute(answer.text, business_name)
    matches: list[Span] = []
    metrics: dict[str, MetricView] = {}
    if answer.status == "answered":
        result = verify_text_detailed(
            text,
            finding_ids=answer.finding_ids,
            metric_ids=answer.metric_ids,
            metric_set=metric_set,
            findings_by_id=findings_by_id,
            claim_id="chat",
            config=load_verifier_config(),
        )
        matches = result.matches
        for span in matches:
            _metric_view(metric_set, span.metric_id, metrics)
    return ChatAnswerView(
        status=answer.status,
        text=text,
        metric_ids=answer.metric_ids,
        finding_ids=answer.finding_ids,
        spans=[SpanView(start=s.start, end=s.end, metric_id=s.metric_id) for s in matches],
        metrics=metrics,
        questions_left=questions_left,
    )


def build_chat_history_view(session: Session, workspace: models.Workspace) -> ChatHistoryView:
    """Replay a workspace's stored chat for the UI, with spans recomputed at read time.

    Assistant text is stored with the business placeholder; it is substituted here
    exactly as in :func:`build_chat_answer_view`. Spans and metric views are never
    stored, so an answered turn is re-verified when the transcript is loaded.
    """
    context = context_of(workspace)
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)
    assert report is not None and memo_row is not None  # guaranteed by approval
    metric_set = repo.load_metric_set(report)
    findings_by_id = repo.findings_by_id(report)

    turns: list[ChatTurnView] = []
    for row in repo.list_chat_messages(session, workspace.id):
        if row.role != "assistant":
            turns.append(ChatTurnView(role="user", text=_substitute(row.content, context.name)))
            continue
        view = build_chat_answer_view(
            ChatAnswer(
                status=row.status or "answered",  # type: ignore[arg-type]
                text=row.content,
                metric_ids=list(row.metric_ids),
                finding_ids=list(row.finding_ids),
            ),
            metric_set,
            findings_by_id,
            business_name=context.name,
            questions_left=0,
        )
        turns.append(
            ChatTurnView(
                role="assistant",
                text=view.text,
                status=row.status,
                spans=view.spans,
                metrics=view.metrics,
            )
        )

    rules = load_chat_rules()
    asked = repo.count_chat_questions(session, workspace.id)
    return ChatHistoryView(
        turns=turns,
        questions_left=max(0, rules.max_questions_per_workspace - asked),
    )


def context_of(workspace: models.Workspace) -> BusinessContext:
    return BusinessContext.model_validate(workspace.context)


__all__ = [
    "build_chat_answer_view",
    "build_chat_history_view",
    "build_claim_views",
    "build_client_view",
    "build_workspace_view",
    "context_of",
]
