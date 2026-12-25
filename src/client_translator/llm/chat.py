"""Client chat: pre-LLM gate, the model, and the post-LLM verifier (section 8).

The flow mirrors narration's guarantee: the model only sees aggregated metrics,
findings and the approved memo (never raw rows or the business name), and every
number it writes is checked by the verifier before a human sees it.

1. **Pre-LLM gate** (`pre_gate`): tax/legal/investment intent matched from
   ``config/chat_rules.yaml`` returns the fixed refusal with no model call. The
   500-character and 20-question caps are enforced by the API (the latter counted
   from the database so it survives a restart).
2. **Model**: answers from the ``ChatInput`` only, returning ``{status, text,
   metric_ids, finding_ids}``.
3. **Post-LLM checks**: an ``answered`` reply runs the forbidden-terms check and
   ``verify_text``; on a violation the model is asked once more with the
   violation list, then the fixed "cannot confirm" copy is returned. An
   unverified answer is never shown.

All text comes from ``config/copy_en.yaml`` under ``chat:``; no refusal or
out-of-scope wording is hard-coded here.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml
from pydantic import ValidationError

from client_translator.privacy.masking import PLACEHOLDER, mask_text
from client_translator.schema import (
    BusinessContext,
    ChatAnswer,
    ChatHistoryTurn,
    ChatInput,
    ChatMemoClaim,
    ChatMetric,
    Claim,
    Finding,
    MetricSet,
    NarrationFinding,
)
from client_translator.verify.check import Span, verify_text_detailed
from client_translator.verify.config import VerifierConfig, load_verifier_config

from .client import LLMClient
from .schemas import ANSWER_TOOL_NAME, ChatDraft, answer_tool_schema, load_prompt
from .settings import ChatSettings, load_chat_settings

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
CHAT_RULES_PATH = CONFIG_DIR / "chat_rules.yaml"
COPY_PATH = CONFIG_DIR / "copy_en.yaml"

# Gate verdicts from the pre-LLM check. ``None`` means "send to the model".
BLOCKED = "blocked"


# --- rules --------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ChatRules:
    max_question_chars: int
    max_questions_per_workspace: int
    history_turns: int
    intent: re.Pattern[str] | None


def _compile_phrases(phrases: list[str]) -> re.Pattern[str] | None:
    """Word-boundary, case-insensitive match of any phrase (spaces tolerate runs)."""
    cleaned = [re.escape(p.strip()).replace(r"\ ", r"\s+") for p in phrases if p and p.strip()]
    if not cleaned:
        return None
    return re.compile(r"\b(?:" + "|".join(cleaned) + r")\b", re.IGNORECASE)


@lru_cache(maxsize=4)
def _load_rules(path: Path) -> ChatRules:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    intents = data.get("intents", {}) or {}
    phrases: list[str] = []
    for group in intents.values():
        phrases.extend(group or [])
    return ChatRules(
        max_question_chars=int(data.get("max_question_chars", 500)),
        max_questions_per_workspace=int(data.get("max_questions_per_workspace", 20)),
        history_turns=int(data.get("history_turns", 6)),
        intent=_compile_phrases(phrases),
    )


def load_chat_rules(path: Path | str | None = None) -> ChatRules:
    resolved = Path(path) if path is not None else CHAT_RULES_PATH
    return _load_rules(resolved.resolve())


# --- copy ---------------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ChatCopy:
    report_intro: str
    refusal: str
    out_of_scope: str
    cannot_confirm: str


@lru_cache(maxsize=4)
def _load_copy(path: Path) -> ChatCopy:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    chat = data.get("chat", {}) or {}
    return ChatCopy(
        report_intro=str(chat["report_intro"]),
        refusal=str(chat.get("refusal", "")),
        out_of_scope=str(chat.get("out_of_scope", "")),
        cannot_confirm=str(chat.get("unverified_fallback", "")),
    )


def load_chat_copy(path: Path | str | None = None) -> ChatCopy:
    resolved = Path(path) if path is not None else COPY_PATH
    return _load_copy(resolved.resolve())


# --- the gate -----------------------------------------------------------------


def exceeds_length(question: str, rules: ChatRules) -> bool:
    return len(question) > rules.max_question_chars


def pre_gate(question: str, rules: ChatRules) -> str | None:
    """Return ``BLOCKED`` for tax/legal/investment intent, else ``None``.

    The length and per-workspace caps are enforced by the API, not here.
    """
    if rules.intent is not None and rules.intent.search(question):
        return BLOCKED
    return None


# --- chat input ---------------------------------------------------------------


def _narration_finding(finding: Finding) -> NarrationFinding:
    return NarrationFinding(
        id=finding.id,
        rule_key=finding.rule_key,
        subject=finding.subject,
        severity=finding.severity,
        polarity=finding.polarity,
        evidence=list(finding.evidence),
        impact=finding.impact_metric_id,
        assumptions=list(finding.assumptions),
    )


def build_chat_input(
    *,
    approved_memo: list[Claim],
    findings: list[Finding],
    metric_set: MetricSet,
    history: list[ChatHistoryTurn],
    context: BusinessContext,
    rules: ChatRules,
) -> ChatInput:
    """Assemble the model's whole view of the business (section 8.2).

    Every free-text field is re-masked with the business name as a defensive belt:
    even if an accountant edit left the real name in a stored claim, the model
    only ever sees ``{{BUSINESS}}``. All available (``display``-carrying) metrics
    are included so an in-scope question can be answered.
    """
    name = context.name
    memo = [
        ChatMemoClaim(
            text=mask_text(claim.text, name),
            finding_ids=list(claim.finding_ids),
            metric_ids=list(claim.metric_ids),
        )
        for claim in approved_memo
    ]
    metrics = [
        ChatMetric(
            id=metric.id,
            key=metric.key,
            label=metric.label,
            display=metric.display,
            direction=metric.direction,
            assumption=metric.assumption,
        )
        for metric in metric_set.metrics.values()
        if metric.display is not None
    ]
    recent = history[-rules.history_turns :] if rules.history_turns > 0 else []
    return ChatInput(
        language=context.language,
        business_placeholder=PLACEHOLDER,
        approved_memo=memo,
        findings=[_narration_finding(finding) for finding in findings],
        metrics=metrics,
        history=[ChatHistoryTurn(role=t.role, content=mask_text(t.content, name)) for t in recent],
    )


# --- orchestration ------------------------------------------------------------


@dataclass(frozen=True, slots=True)
class ChatOutcome:
    """The final, verified answer plus the matched figure spans for source chips.

    ``blocked_by_gate`` is True when the pre-LLM gate refused with no model call,
    so the caller can record that no model was invoked.
    """

    answer: ChatAnswer
    matches: list[Span]
    blocked_by_gate: bool


def _retry_message(violations: list, copy_display: dict[str, str]) -> dict[str, str]:
    lines = [
        "Your previous answer failed verification. Fix ONLY these problems and "
        "return the answer again."
    ]
    for violation in violations:
        cited = copy_display.get(violation.code, "")
        lines.append(f'- number "{violation.token}" {cited or "does not match a cited metric."}')
    lines.append(
        'Reminder: copy figures exactly from the "display" fields; never compute or round. '
        'If you cannot, return status "out_of_scope".'
    )
    return {"role": "user", "content": "\n".join(lines)}


_RETRY_DETAIL = {
    "MISSING_CITATION": "has no citation; cite the metric it comes from, or remove it.",
    "UNKNOWN_NUMBER": "does not match any metric cited for this answer.",
    "WRONG_ATTRIBUTION": "does not match any metric cited for this answer.",
    "UNKNOWN_ID": "cites a metric id that does not exist.",
}


def _forbidden_hit(text: str, config: VerifierConfig) -> bool:
    return config.forbidden is not None and config.forbidden.search(text) is not None


_RAG_SYNONYMS: dict[str, tuple[str, ...]] = {
    "cash": ("cash", "runway", "burn", "cover", "liquidity", "balance", "cushion", "proj_cash"),
    "flow": ("cash", "runway", "conversion", "receivable", "inventory", "payable", "whatif"),
    "sales": ("revenue", "sales", "growth", "volatility"),
    "revenue": ("revenue", "sales", "growth", "volatility"),
    "profit": ("profit", "margin", "gross", "net", "whatif_margin"),
    "margin": ("margin", "gross", "net", "cogs", "whatif_margin"),
    "inventory": ("inventory", "stock", "whatif_inventory"),
    "stock": ("inventory", "stock", "whatif_inventory"),
    "receivables": ("receivable", "customer", "payment", "whatif_receivables"),
    "customers": ("receivable", "customer", "payment", "whatif_receivables"),
    "suppliers": ("payable", "supplier"),
    "cost": ("expense", "opex", "payroll", "rent", "marketing", "utilities", "whatif_expense"),
    "costs": ("expense", "opex", "payroll", "rent", "marketing", "utilities", "whatif_expense"),
    "expense": ("expense", "opex", "payroll", "rent", "marketing", "utilities", "whatif_expense"),
    "expenses": ("expense", "opex", "payroll", "rent", "marketing", "utilities", "whatif_expense"),
    "rent": ("rent", "whatif_expense"),
    "payroll": ("payroll", "wages", "whatif_expense"),
    "marketing": ("marketing", "whatif_expense"),
    "fix": ("whatif", "cash", "margin", "inventory", "receivable", "expense"),
    "improve": ("whatif", "cash", "margin", "inventory", "receivable", "expense"),
    "save": ("whatif", "expense", "margin", "cash"),
    "reduce": ("whatif", "expense", "inventory", "cash"),
    "health": ("cash", "revenue", "margin", "profit", "runway", "current_ratio"),
    "summary": ("cash", "revenue", "margin", "profit", "runway"),
    "overview": ("cash", "revenue", "margin", "profit", "runway"),
    "breakdown": ("cash", "revenue", "margin", "profit", "expense", "inventory", "receivable"),
    "risk": ("cash", "proj_cash", "runway", "cover", "margin"),
    "forecast": ("proj_cash", "runway", "cover", "cash"),
    "projection": ("proj_cash", "runway", "cover", "cash"),
    "future": ("proj_cash", "runway", "cover", "cash"),
}

_SEVERITY_WEIGHT = {"high": 3, "medium": 2, "info": 1}


def _query_terms(question: str, history: list[ChatHistoryTurn]) -> set[str]:
    """Expand question + recent user turn into domain search terms for RAG retrieval."""
    text = question.casefold()
    if len(text.split()) <= 6:
        prev_user = next(
            (turn.content for turn in reversed(history) if turn.role == "user"),
            "",
        )
        text = f"{text} {prev_user.casefold()}"
    raw_words = re.findall(r"[a-z]{3,}", text)
    terms = set(raw_words)
    for word in raw_words:
        terms.update(_RAG_SYNONYMS.get(word, ()))
    return terms


def _retrieve_relevant_context(
    data: ChatInput,
    question: str,
    *,
    chart_series: list[dict] | None = None,
) -> dict:
    """Rank findings, metrics, and what-if levers most relevant to the question."""
    terms = _query_terms(question, data.history)
    metrics_by_id = {m.id: m for m in data.metrics}

    scored_findings: list[tuple[int, str]] = []
    for finding in data.findings:
        haystack = f"{finding.rule_key} {finding.subject}".casefold()
        for mid in [*finding.evidence, *([finding.impact] if finding.impact else [])]:
            metric = metrics_by_id.get(mid)
            if metric:
                haystack += f" {metric.key} {metric.label}".casefold()
        hits = sum(1 for term in terms if term in haystack)
        score = hits * 3 + _SEVERITY_WEIGHT.get(finding.severity, 0)
        scored_findings.append((score, finding.id))
    scored_findings.sort(key=lambda item: (-item[0], item[1]))
    top_finding_ids = [fid for _, fid in scored_findings[:4]]
    top_finding_set = set(top_finding_ids)

    linked_metric_ids: set[str] = set()
    for finding in data.findings:
        if finding.id in top_finding_set:
            linked_metric_ids.update(finding.evidence)
            if finding.impact:
                linked_metric_ids.add(finding.impact)

    scored_metrics: list[tuple[int, str]] = []
    for metric in data.metrics:
        haystack = f"{metric.key} {metric.label} {metric.assumption or ''}".casefold()
        hits = sum(1 for term in terms if term in haystack)
        bonus = 4 if metric.id in linked_metric_ids else 0
        if metric.key.startswith("whatif_") and ("whatif" in terms or hits > 0):
            bonus += 3
        score = hits * 3 + bonus
        if score > 0:
            scored_metrics.append((score, metric.id))
    scored_metrics.sort(key=lambda item: (-item[0], item[1]))
    top_metric_ids = [mid for _, mid in scored_metrics[:12]]

    context: dict = {
        "top_finding_ids": top_finding_ids,
        "top_metrics": [
            {
                "id": metrics_by_id[mid].id,
                "label": metrics_by_id[mid].label,
                "display": metrics_by_id[mid].display,
                "direction": metrics_by_id[mid].direction,
            }
            for mid in top_metric_ids
            if mid in metrics_by_id
        ],
    }

    if chart_series and len(chart_series) >= 2:
        first, last = chart_series[0], chart_series[-1]

        def _trend(key: str) -> str:
            a, b = first.get(key), last.get(key)
            if isinstance(a, int | float) and isinstance(b, int | float):
                if b > a * 1.02:
                    return "rising"
                if b < a * 0.98:
                    return "falling"
                return "roughly flat"
            return "unknown"

        context["monthly_trajectory"] = {
            "revenue_trend": _trend("revenue"),
            "gross_margin_trend": _trend("gross_margin_pct"),
            "cash_trend": _trend("cash"),
        }
    return context


def _prompt_json(
    data: ChatInput,
    *,
    question: str = "",
    chart_series: list[dict] | None = None,
) -> str:
    """Keep every display value and period. Avoid repeating column names and assumptions."""
    payload = data.model_dump(exclude={"metrics"}, exclude_none=True)
    assumptions: dict[str, str] = {}
    rows = []
    for metric in data.metrics:
        row = [metric.id, metric.label, metric.display, metric.direction]
        if metric.assumption:
            ref = assumptions.setdefault(metric.assumption, f"A{len(assumptions) + 1}")
            row.append(ref)
        rows.append(row)
    payload["retrieved_context"] = _retrieve_relevant_context(
        data, question, chart_series=chart_series
    )
    payload["metric_columns"] = ["id", "label", "display", "direction", "assumption_id (optional)"]
    payload["metrics"] = rows
    payload["assumptions"] = {ref: text for text, ref in assumptions.items()}
    return json.dumps(payload, ensure_ascii=False, separators=(",", ":"))


def _asks_for_report_intro(question: str, history: list[ChatHistoryTurn]) -> bool:
    """Resolve a bare 'this' to the memo only when there is no substantive prior answer."""
    q = " ".join(question.casefold().replace("’", "'").split()).strip(" ?!.")
    if not re.fullmatch(
        r"(?:(?:please|can you|could you|tell me|let me know|exactly) )*"
        r"(?:(?:what is|what's) (?:this|that)|what (?:this|that) is|explain this)"
        r"(?: (?:report|memo))?(?: about)?",
        q,
    ):
        return False
    previous = next((turn.content for turn in reversed(history) if turn.role == "assistant"), "")
    if not previous or "report" in q or "memo" in q:
        return True
    return bool(re.match(r"^(?:hello|hi|hey)\b", previous, re.I) and not re.search(r"\d", previous))


def chat(
    client: LLMClient,
    question: str,
    *,
    approved_memo: list[Claim],
    findings: list[Finding],
    metric_set: MetricSet,
    history: list[ChatHistoryTurn],
    context: BusinessContext,
    chart_series: list[dict] | None = None,
    settings: ChatSettings | None = None,
    rules: ChatRules | None = None,
    config: VerifierConfig | None = None,
    copy: ChatCopy | None = None,
) -> ChatOutcome:
    """Answer one question under the full gate / verify guarantee (section 8).

    The question text never joins the structured input; it is placed only in the
    final user turn, wrapped as untrusted text. The returned answer's figures are
    always verified; an unverifiable figure yields the fixed cannot-confirm copy.
    """
    settings = settings or load_chat_settings()
    rules = rules or load_chat_rules()
    config = config or load_verifier_config()
    copy = copy or load_chat_copy()

    findings_by_id = {finding.id: finding for finding in findings}

    if pre_gate(question, rules) == BLOCKED:
        return ChatOutcome(
            answer=ChatAnswer(status="blocked", text=copy.refusal),
            matches=[],
            blocked_by_gate=True,
        )

    chat_input = build_chat_input(
        approved_memo=approved_memo,
        findings=findings,
        metric_set=metric_set,
        history=history,
        context=context,
        rules=rules,
    )

    system = load_prompt("chat_system.md")
    masked_question = mask_text(question, context.name)
    user = load_prompt("chat_user.md").format(
        chat_input_json=_prompt_json(
            chat_input,
            question=masked_question,
            chart_series=chart_series,
        ),
        question=masked_question,
    )
    messages: list[dict] = [{"role": "user", "content": user}]
    tool_schema = answer_tool_schema()

    def call() -> ChatDraft | None:
        raw = client.generate_structured(
            system=system,
            messages=messages,
            tool_name=ANSWER_TOOL_NAME,
            tool_schema=tool_schema,
            model=settings.model,
            max_tokens=settings.max_tokens,
            timeout_s=settings.timeout_s,
        )
        try:
            return ChatDraft.model_validate(raw)
        except ValidationError:
            return None

    def cannot_confirm() -> ChatOutcome:
        return ChatOutcome(
            answer=ChatAnswer(status="out_of_scope", text=copy.cannot_confirm),
            matches=[],
            blocked_by_gate=False,
        )

    def refuse() -> ChatOutcome:
        return ChatOutcome(
            answer=ChatAnswer(status="blocked", text=copy.refusal),
            matches=[],
            blocked_by_gate=False,
        )

    def out_of_scope() -> ChatOutcome:
        return ChatOutcome(
            answer=ChatAnswer(status="out_of_scope", text=copy.out_of_scope),
            matches=[],
            blocked_by_gate=False,
        )

    for attempt in range(settings.max_retries + 1):
        if attempt == 0 and approved_memo and _asks_for_report_intro(question, history):
            headline = approved_memo[0]
            draft = ChatDraft(
                status="answered",
                text=f"{copy.report_intro} {headline.text}",
                metric_ids=headline.metric_ids,
                finding_ids=headline.finding_ids,
            )
        else:
            draft = call()
        if draft is None or (draft.status == "answered" and not draft.text.strip()):
            return cannot_confirm()
        if draft.status == "blocked":
            return refuse()
        if draft.status == "out_of_scope":
            return out_of_scope()

        # status == "answered": the model wrote a substantive reply. Refuse if it
        # slipped forbidden advice past the pre-gate, then verify every figure.
        text = mask_text(draft.text, context.name)
        if _forbidden_hit(text, config):
            return refuse()

        result = verify_text_detailed(
            text,
            finding_ids=draft.finding_ids,
            metric_ids=draft.metric_ids,
            metric_set=metric_set,
            findings_by_id=findings_by_id,
            claim_id="chat",
            config=config,
        )
        if not result.violations:
            return ChatOutcome(
                answer=ChatAnswer(
                    status="answered",
                    text=text,
                    metric_ids=draft.metric_ids,
                    finding_ids=draft.finding_ids,
                ),
                matches=result.matches,
                blocked_by_gate=False,
            )
        if attempt < settings.max_retries:
            messages.append({"role": "assistant", "content": draft.text})
            messages.append(_retry_message(result.violations, _RETRY_DETAIL))

    return cannot_confirm()


__all__ = [
    "BLOCKED",
    "ChatCopy",
    "ChatOutcome",
    "ChatRules",
    "build_chat_input",
    "chat",
    "exceeds_length",
    "load_chat_copy",
    "load_chat_rules",
    "pre_gate",
]
