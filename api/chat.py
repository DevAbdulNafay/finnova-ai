"""Client-chat orchestration (docs/SPEC.md section 5A, docs/LLM_CONTRACT.md 8).

Thin API-layer glue: it loads the workspace's stored metrics, findings and
approved memo, runs the core ``chat`` guarantee (gate -> model -> verify), stores
both messages, and shapes the answer for the client. Every decision — the gate,
the verifier, the refusal copy — lives in the core package; this only persists
and counts. The question text and the stored answer keep the business placeholder;
the name is substituted only when the answer is shaped for display.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from api.config import Settings
from api.db import models
from api.db import repository as repo
from api.schemas import ChatAnswerView
from api.views import build_chat_answer_view, context_of
from client_translator.llm import (
    ChatSettings,
    FakeClient,
    LLMClient,
    build_live_client,
    load_chat_rules,
    template_chat_answer,
)
from client_translator.llm import (
    chat as core_chat,
)
from client_translator.privacy import mask_text
from client_translator.schema import MetricSet
from client_translator.verify.report import ordered_claims


def _chat_settings(settings: Settings) -> ChatSettings:
    if settings.llm_provider == "adaption":
        model = settings.adaption_chat_model
    elif settings.llm_provider == "groq":
        model = settings.groq_model
    else:
        model = settings.chat_model
    # Chat answers are short; keep Groq's reserved budget within the 8,000 TPM cap.
    max_tokens = 1024 if settings.llm_provider == "groq" else 2048
    return ChatSettings(
        model=model,
        max_tokens=max_tokens,
        timeout_s=settings.llm_timeout_s,
        max_retries=1,
        provider=settings.llm_provider,
    )


def _build_client(
    settings: Settings, metric_set: MetricSet, question: str, client: LLMClient | None
) -> LLMClient:
    if client is not None:
        return client
    if settings.fixture_mode:
        draft = template_chat_answer(metric_set, question)
        # Chat may regenerate once on a verify failure; the fixture always
        # verifies, but queue two so a retry never starves.
        return FakeClient([draft, draft])
    return build_live_client(settings.llm_provider)


class ChatRevoked(Exception):
    """The original approval no longer grants access."""


class ChatExhausted(Exception):
    """Another request consumed the remaining quota."""


def answer_question(
    session: Session,
    workspace: models.Workspace,
    *,
    question: str,
    settings: Settings,
    client: LLMClient | None = None,
) -> ChatAnswerView:
    """Run the gate/model/verify flow, persist both messages, and shape the answer."""
    report = repo.get_report(session, workspace.id)
    memo_row = repo.latest_memo(session, workspace.id)
    assert report is not None and memo_row is not None  # guaranteed by approval

    context = context_of(workspace)
    metric_set = repo.load_metric_set(report)
    findings = repo.load_findings(report)
    findings_by_id = {finding.id: finding for finding in findings}
    memo = repo.load_memo(memo_row)
    rules = load_chat_rules()
    history = repo.chat_history(session, workspace.id, limit=rules.history_turns)
    workspace_id, token_hash = workspace.id, workspace.client_token_hash
    # Release the read transaction and connection while the provider responds.
    session.rollback()

    used = _build_client(settings, metric_set, question, client)
    outcome = core_chat(
        used,
        question,
        approved_memo=ordered_claims(memo),
        findings=findings,
        metric_set=metric_set,
        history=history,
        context=context,
        chart_series=list(report.chart_series or []),
        settings=_chat_settings(settings),
        rules=rules,
    )

    if not repo.lock_approved_chat(session, workspace_id, token_hash):
        raise ChatRevoked
    asked = repo.count_chat_questions(session, workspace_id)
    if asked >= rules.max_questions_per_workspace:
        raise ChatExhausted
    repo.add_chat_message(
        session, workspace_id, role="user", content=mask_text(question, context.name)
    )
    repo.add_chat_message(
        session,
        workspace_id,
        role="assistant",
        content=outcome.answer.text,
        status=outcome.answer.status,
        metric_ids=outcome.answer.metric_ids,
        finding_ids=outcome.answer.finding_ids,
    )
    session.commit()

    questions_left = rules.max_questions_per_workspace - asked - 1
    return build_chat_answer_view(
        outcome.answer,
        metric_set,
        findings_by_id,
        business_name=context.name,
        questions_left=questions_left,
    )


__all__ = ["answer_question"]
