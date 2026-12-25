"""Generation orchestration (docs/SPEC.md section 5A).

Sequences the core pipeline (metrics -> findings -> plan -> narrate) and yields the
SSE step events. Computed results are persisted right after the computing step, so
a later failure leaves a retryable workspace. This is API-layer orchestration, not
business logic: every decision is made by the core package.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from sqlalchemy.orm import Session

from api.config import Settings
from api.db import models
from api.db import repository as repo
from client_translator.findings import detect, load_thresholds
from client_translator.findings import plan as build_plan
from client_translator.llm import (
    FakeClient,
    LLMClient,
    NarrationOutcome,
    NarrationSettings,
    build_live_client,
    narrate,
    template_memo_draft,
)
from client_translator.metrics import chart_series, compute_metrics
from client_translator.schema import (
    BusinessContext,
    Financials,
    Finding,
    MemoPlan,
    MetricSet,
    ValidationReport,
)


def _narration_settings(settings: Settings) -> NarrationSettings:
    mode = "placeholder" if settings.number_mode == "placeholder" else "literal"
    if settings.llm_provider == "adaption":
        model = settings.adaption_model
    elif settings.llm_provider == "groq":
        model = settings.groq_model
    else:
        model = settings.narration_model
    # A one-page memo needs little output; Groq's free tier counts reserved
    # max_tokens against a low per-minute cap, so keep it modest there.
    max_tokens = 2048 if settings.llm_provider == "groq" else 4096
    return NarrationSettings(
        model=model,
        number_mode=mode,
        max_tokens=max_tokens,
        timeout_s=settings.llm_timeout_s,
        max_retries=settings.max_retries,
        provider=settings.llm_provider,
    )


def _build_client(
    settings: Settings,
    plan: MemoPlan,
    findings_by_id: dict[str, Finding],
    metric_set: MetricSet,
    client: LLMClient | None,
) -> LLMClient:
    if client is not None:
        return client
    if settings.fixture_mode:
        draft = template_memo_draft(plan, findings_by_id, metric_set)
        return FakeClient([draft])
    return build_live_client(settings.llm_provider)


def _compute(
    financials: Financials, context: BusinessContext
) -> tuple[MetricSet, list[Finding], MemoPlan, list[dict[str, Any]]]:
    metric_set = compute_metrics(financials, context)
    thresholds = load_thresholds(context.segment)
    findings = detect(metric_set, thresholds)
    plan = build_plan(findings, metric_set, thresholds)
    series = chart_series(financials, context)
    return metric_set, findings, plan, series


def _narrate(
    metric_set: MetricSet,
    findings: list[Finding],
    plan: MemoPlan,
    context: BusinessContext,
    months: list[str],
    settings: Settings,
    client: LLMClient | None,
) -> NarrationOutcome:
    by_id = {finding.id: finding for finding in findings}
    used = _build_client(settings, plan, by_id, metric_set, client)
    return narrate(
        used,
        plan,
        by_id,
        metric_set,
        context,
        months,
        settings=_narration_settings(settings),
    )


def generate_workspace(
    session: Session,
    *,
    financials: Financials,
    validation: ValidationReport,
    context: BusinessContext,
    is_demo: bool,
    upload_hash: str | None,
    settings: Settings,
    client: LLMClient | None = None,
) -> Iterator[dict[str, Any]]:
    """Create a workspace, run the pipeline, persist, and yield SSE events."""
    workspace, token = repo.create_workspace(
        session,
        context,
        is_demo=is_demo,
        retention_days=settings.retention_days,
        upload_hash=upload_hash,
    )
    session.commit()

    yield {"type": "heartbeat"}
    yield {"type": "step", "step": "reading"}

    metric_set, findings, plan, series = _compute(financials, context)
    yield {"type": "step", "step": "computing"}

    repo.save_report(
        session,
        workspace.id,
        validation=validation,
        metric_set=metric_set,
        findings=findings,
        plan=plan,
        chart_series=series,
    )
    repo.set_status(workspace, "generated")
    session.commit()
    yield {"type": "step", "step": "finding", "count": len(findings)}

    yield {"type": "step", "step": "writing"}
    outcome = _narrate(metric_set, findings, plan, context, financials.months, settings, client)
    repo.save_memo(session, workspace.id, outcome.memo, outcome.report)
    session.commit()
    yield {"type": "step", "step": "verifying", "attempts": len(outcome.report.attempts)}

    yield {
        "type": "done",
        "workspace_id": workspace.id,
        "accountant_token": token,
        "final_pass": outcome.report.final_pass,
        "dropped_claim_ids": outcome.report.dropped_claim_ids,
    }


def regenerate_memo(
    session: Session,
    workspace: models.Workspace,
    report: models.Report,
    *,
    settings: Settings,
    client: LLMClient | None = None,
) -> Iterator[dict[str, Any]]:
    """Narrate again from the stored metrics/findings/plan; no re-upload needed."""
    metric_set = repo.load_metric_set(report)
    findings = repo.load_findings(report)
    plan = repo.load_plan(report)
    context = BusinessContext.model_validate(workspace.context)
    months = [row["month"] for row in report.chart_series]

    yield {"type": "heartbeat"}
    yield {"type": "step", "step": "reading"}
    yield {"type": "step", "step": "computing"}
    yield {"type": "step", "step": "finding", "count": len(findings)}

    yield {"type": "step", "step": "writing"}
    outcome = _narrate(metric_set, findings, plan, context, months, settings, client)
    # Revoke access only when the replacement is saved, in the same transaction.
    if workspace.client_token_hash is not None or workspace.status == "approved":
        repo.clear_approval(session, workspace)
    repo.save_memo(session, workspace.id, outcome.memo, outcome.report)
    repo.set_status(workspace, "generated")
    session.commit()
    yield {"type": "step", "step": "verifying", "attempts": len(outcome.report.attempts)}

    yield {
        "type": "done",
        "workspace_id": workspace.id,
        "final_pass": outcome.report.final_pass,
        "dropped_claim_ids": outcome.report.dropped_claim_ids,
    }


__all__ = ["generate_workspace", "regenerate_memo"]
