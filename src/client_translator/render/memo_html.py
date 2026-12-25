"""Standalone HTML export of an approved memo (docs/UI_SPEC.md sections 5, 6).

The export is the same content the client sees, rendered server-side into one
self-contained, print-friendly HTML page: the title and period line, the memo
sections with every figure as a traceable chip, the approval stamp, the
assumptions, and the disclaimer. It carries no scripts and no external assets.

Numbers are never formatted here: each figure is the verifier's own matched span
over the stored claim text, and the chip's tooltip names the metric it came from.
The business name is substituted back into the placeholder at render time; the
model never saw it (AGENTS.md invariant 2).
"""

from __future__ import annotations

import html
from datetime import date
from functools import lru_cache
from pathlib import Path

import yaml

from client_translator.privacy.masking import PLACEHOLDER
from client_translator.schema import (
    Approval,
    BusinessContext,
    Finding,
    Memo,
    MetricSet,
)
from client_translator.verify.check import Span, verify_text_detailed
from client_translator.verify.config import load_verifier_config
from client_translator.verify.report import ordered_claims

CONFIG_DIR = Path(__file__).resolve().parents[3] / "config"
COPY_PATH = CONFIG_DIR / "copy_en.yaml"
TEMPLATE_PATH = Path(__file__).resolve().parent / "templates" / "memo.html"

_MONTHS = (
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
)  # fmt: skip

_SECTIONS = ("headline", "leaks", "cash", "actions", "going_well")


@lru_cache(maxsize=2)
def _copy(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8")) or {}


@lru_cache(maxsize=2)
def _template(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _month_label(month: str | None) -> str:
    if not month or len(month) != 7 or month[4] != "-":
        return month or ""
    year, mm = month.split("-")
    index = int(mm) - 1
    return f"{_MONTHS[index]} {year}" if 0 <= index <= 11 else month


def _section_of(claim_id: str) -> str:
    if claim_id.startswith("leaks"):
        return "leaks"
    if claim_id.startswith("actions"):
        return "actions"
    if claim_id == "cash_outlook":
        return "cash"
    if claim_id == "going_well":
        return "going_well"
    return "headline"


def _substitute(text: str, name: str) -> str:
    return text.replace(PLACEHOLDER, name) if name else text


def _render_claim(text: str, spans: list[Span], metric_set: MetricSet) -> str:
    """Escape the claim and wrap each verified figure in a chip (figures intact)."""
    ordered = sorted((s for s in spans if 0 <= s.start < s.end <= len(text)), key=lambda s: s.start)
    out: list[str] = []
    cursor = 0
    for span in ordered:
        if span.start < cursor:
            continue
        out.append(html.escape(text[cursor : span.start]))
        figure = html.escape(text[span.start : span.end])
        metric = metric_set.metrics.get(span.metric_id)
        tip = ""
        if metric is not None:
            tip = html.escape(
                ", ".join(p for p in (metric.label, metric.period_label, metric.key) if p)
            )
        out.append(f'<span class="fig" title="{tip}">{figure}</span>')
        cursor = span.end
    out.append(html.escape(text[cursor:]))
    return "".join(out)


def _assumptions(
    memo: Memo, findings_by_id: dict[str, Finding], metric_set: MetricSet
) -> list[str]:
    """Unique assumption strings behind the memo's figures, in first-seen order."""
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


def memo_html(
    memo: Memo,
    metric_set: MetricSet,
    findings_by_id: dict[str, Finding],
    context: BusinessContext,
    *,
    approval: Approval | None,
    last_month: str | None,
    copy: dict | None = None,
) -> str:
    """Render the approved memo as one standalone HTML document."""
    copy = copy or _copy(COPY_PATH.resolve())
    config = load_verifier_config()
    name = context.name or ""
    section_titles = copy.get("section_titles", {}) or {}

    buckets: dict[str, list[str]] = {key: [] for key in _SECTIONS}
    for claim in ordered_claims(memo):
        display_text = _substitute(claim.text, name)
        spans = verify_text_detailed(
            display_text,
            finding_ids=claim.finding_ids,
            metric_ids=claim.metric_ids,
            metric_set=metric_set,
            findings_by_id=findings_by_id,
            claim_id=claim.id,
            config=config,
        ).matches
        buckets[_section_of(claim.id)].append(_render_claim(display_text, spans, metric_set))

    sections_html: list[str] = []
    for key in _SECTIONS:
        claims = buckets[key]
        if not claims:
            continue
        title = html.escape(str(section_titles.get(key, key)))
        items = "\n".join(f"<p>{item}</p>" for item in claims)
        sections_html.append(f"<section><h2>{title}</h2>\n{items}\n</section>")

    assumptions = _assumptions(memo, findings_by_id, metric_set)
    assumptions_html = ""
    if assumptions:
        lis = "\n".join(f"<li>{html.escape(a)}</li>" for a in assumptions)
        assumptions_html = f"<div class='assumptions'><h3>What we assumed</h3><ul>{lis}</ul></div>"

    stamp = ""
    if approval is not None:
        when = approval.approved_at.date() if approval.approved_at else date.today()
        stamp = html.escape(
            str(copy.get("approval_stamp", "")).format(
                name=approval.approved_by, date=when.isoformat()
            )
        )

    title_tpl = (copy.get("ui", {}).get("review", {}) or {}).get("title", "")
    period_tpl = (copy.get("ui", {}).get("review", {}) or {}).get("period", "")
    heading = html.escape(str(title_tpl).format(business=name)) if title_tpl else html.escape(name)
    period = (
        html.escape(str(period_tpl).format(month=_month_label(last_month)))
        if period_tpl and last_month
        else ""
    )

    return _template(TEMPLATE_PATH.resolve()).format(
        lang=html.escape(context.language or "en"),
        title=heading,
        period=period,
        sections="\n".join(sections_html),
        assumptions=assumptions_html,
        projection_label=html.escape(str(copy.get("projection_label", ""))),
        stamp=stamp,
        disclaimer=html.escape(str(copy.get("disclaimer", ""))),
    )


__all__ = ["memo_html"]
