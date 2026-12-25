"""Pydantic models shared by the core package, the API and the database.

Field lists follow docs/SPEC.md section 4. Two additions and the models that
SPEC.md names but does not define are recorded in docs/DECISIONS.md under
"Agent decisions".
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Segment = Literal["retail", "generic"]
MetricUnit = Literal["currency", "pct", "pp", "days", "weeks", "months", "ratio", "count"]
MetricStatus = Literal["ok", "not_available"]
MetricKind = Literal["observed", "derived", "whatif"]
MetricDirection = Literal["up", "down", "flat"]
Severity = Literal["high", "medium", "low", "info"]
Polarity = Literal["bad", "good", "neutral"]
FindingGroup = Literal[
    "profit",
    "expense",
    "working_capital",
    "cash",
    "revenue",
    "liquidity",
]
ClaimStatus = Literal["verified", "edited_verified", "override", "dropped"]
NumberMode = Literal["literal", "placeholder"]
ChatStatus = Literal["answered", "out_of_scope", "blocked"]
ValidationSheet = Literal["pnl", "balance_sheet"]
ValidationLevel = Literal["error", "warning"]


class SchemaModel(BaseModel):
    """Base model: strict about unknown fields so contract drift fails loudly."""

    model_config = ConfigDict(extra="forbid")


class BusinessContext(SchemaModel):
    name: str
    currency_code: str
    currency_symbol: str
    language: str = "en"
    segment: Segment = "generic"


class Financials(SchemaModel):
    """Parsed input held in memory only; never persisted."""

    pnl: dict[str, dict[str, float]]
    bs: dict[str, dict[str, float]]
    months: list[str]


class Metric(SchemaModel):
    id: str
    key: str
    label: str
    value: float | None
    unit: MetricUnit
    period_label: str
    status: MetricStatus
    reason: str | None = None
    kind: MetricKind
    assumption: str | None = None
    # Additions recorded in docs/DECISIONS.md: METRICS.md sections 4 and 5 store
    # the formatted display string and the signed direction on the metric.
    display: str | None = None
    direction: MetricDirection | None = None


class MetricSet(SchemaModel):
    metrics: dict[str, Metric]

    def by_key(self, key: str) -> Metric:
        for metric in self.metrics.values():
            if metric.key == key:
                return metric
        raise KeyError(key)


class Finding(SchemaModel):
    id: str
    rule_key: str
    severity: Severity
    polarity: Polarity
    group: FindingGroup
    evidence: list[str] = Field(default_factory=list)
    impact_metric_id: str | None = None
    action_key: str | None = None
    assumptions: list[str] = Field(default_factory=list)
    # Addition recorded in docs/DECISIONS.md: FINDINGS.md dedupes on (group, subject).
    subject: str | None = None


class ActionChoice(SchemaModel):
    action_key: str
    finding_id: str


class MemoPlan(SchemaModel):
    # Source finding for the headline; None when no bad findings fired and the
    # headline states that no major issues were detected (docs/FINDINGS.md 5.9).
    # M5 maps this to `headline_source_finding` in the narration input.
    headline_finding: str | None = None
    leak_findings: list[str] = Field(default_factory=list, max_length=3)
    cash_finding: str
    actions: list[ActionChoice] = Field(min_length=2, max_length=2)
    strength_finding: str | None = None


class Claim(SchemaModel):
    id: str
    text: str
    finding_ids: list[str] = Field(default_factory=list)
    metric_ids: list[str] = Field(default_factory=list)
    status: ClaimStatus


class MemoMeta(SchemaModel):
    model: str
    number_mode: NumberMode
    prompt_version: str
    generated_at: datetime
    replay: bool
    # Older stored memos did not distinguish live generation from fixtures.
    source: Literal["live", "fixture", "replay"] | None = None


class Memo(SchemaModel):
    headline: Claim
    leaks: list[Claim] = Field(default_factory=list, max_length=3)
    cash_outlook: Claim
    actions: list[Claim] = Field(min_length=2, max_length=2)
    going_well: Claim | None = None
    meta: MemoMeta


class Violation(SchemaModel):
    code: str
    claim_id: str
    token: str
    excerpt: str


class Attempt(SchemaModel):
    index: int
    figures_found: int
    figures_verified: int
    violations: list[Violation] = Field(default_factory=list)


class VerificationReport(SchemaModel):
    attempts: list[Attempt] = Field(default_factory=list)
    dropped_claim_ids: list[str] = Field(default_factory=list)
    final_pass: bool
    figures_total: int
    figures_verified_first_try: int
    figures_verified_final: int


class Override(SchemaModel):
    claim_id: str
    note: str


class Approval(SchemaModel):
    approved_by: str
    approved_at: datetime
    overrides: list[Override] = Field(default_factory=list)


class ChatAnswer(SchemaModel):
    status: ChatStatus
    text: str
    metric_ids: list[str] = Field(default_factory=list)
    finding_ids: list[str] = Field(default_factory=list)


# --- LLM narration boundary (docs/LLM_CONTRACT.md section 2) -------------------
# The JSON the narration model is given, and nothing else about the business.
# No raw rows, no account labels, no file names, no business name. Addition
# recorded in docs/DECISIONS.md under "Agent decisions" (M5b).


class NarrationMetric(SchemaModel):
    id: str
    key: str
    label: str
    display: str  # the exact string the model must copy, character for character
    direction: MetricDirection | None = None


class NarrationFinding(SchemaModel):
    id: str
    rule_key: str
    subject: str | None = None
    severity: Severity
    polarity: Polarity
    evidence: list[str] = Field(default_factory=list)
    impact: str | None = None
    assumptions: list[str] = Field(default_factory=list)


class NarrationActionChoice(SchemaModel):
    action_key: str
    finding: str


class NarrationPlan(SchemaModel):
    headline_source_finding: str | None = None
    leaks: list[str] = Field(default_factory=list)
    cash: str
    actions: list[NarrationActionChoice] = Field(default_factory=list)
    strength: str | None = None


class NarrationActionMeaning(SchemaModel):
    action_key: str
    meaning: str


class NarrationPeriods(SchemaModel):
    last3: str
    previous3: str
    first3: str | None = None


class NarrationInput(SchemaModel):
    language: str
    currency_code: str
    business_placeholder: str
    segment: Segment
    periods: NarrationPeriods
    plan: NarrationPlan
    findings: list[NarrationFinding] = Field(default_factory=list)
    metrics: list[NarrationMetric] = Field(default_factory=list)
    actions: list[NarrationActionMeaning] = Field(default_factory=list)


# --- LLM chat boundary (docs/LLM_CONTRACT.md section 8.2) ---------------------
# What the chat model is given about the business: the approved memo claims, all
# available findings and metrics, and the recent turns. No raw rows, no business
# name. The user's question is placed only in the final user turn, wrapped as
# untrusted text.


class ChatHistoryTurn(SchemaModel):
    role: Literal["user", "assistant"]
    content: str


class ChatMemoClaim(SchemaModel):
    text: str
    finding_ids: list[str] = Field(default_factory=list)
    metric_ids: list[str] = Field(default_factory=list)


class ChatMetric(SchemaModel):
    id: str
    key: str
    label: str
    display: str  # the exact string the model must copy, character for character
    direction: MetricDirection | None = None
    assumption: str | None = None


class ChatInput(SchemaModel):
    language: str
    business_placeholder: str
    approved_memo: list[ChatMemoClaim] = Field(default_factory=list)
    findings: list[NarrationFinding] = Field(default_factory=list)
    metrics: list[ChatMetric] = Field(default_factory=list)
    history: list[ChatHistoryTurn] = Field(default_factory=list)


class ValidationIssue(SchemaModel):
    """One plain-language finding from ingest validation.

    Rows are 1-based source rows (the header row is row 1) and columns are
    1-based source column numbers. Messages never repeat a header or a cell value.
    """

    code: str
    level: ValidationLevel
    message: str
    sheet: ValidationSheet | None = None
    row: int | None = None
    column: int | None = None


class ValidationReport(SchemaModel):
    issues: list[ValidationIssue] = Field(default_factory=list)

    @property
    def errors(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.level == "error"]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [issue for issue in self.issues if issue.level == "warning"]

    @property
    def codes(self) -> list[str]:
        return sorted({issue.code for issue in self.issues})

    @property
    def ok(self) -> bool:
        return not self.errors
