"""The narration input carries only aggregated, plan-referenced data.

Proves AGENTS.md invariant 2 for the narration boundary: no business name and no
raw account label ever reaches the structure the model is given, only the plan's
findings and the metrics they cite, with each figure as its exact display string.
"""

from __future__ import annotations

import csv

import pytest
from ingest_helpers import SYNTHETIC
from metrics_helpers import SEGMENTS, synthetic_financials
from metrics_helpers import context as make_context
from verify_helpers import synthetic_case

from client_translator.privacy import build_narration_input, load_action_meanings

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def _account_labels(slug: str) -> set[str]:
    """The business-specific account names from the raw CSVs.

    Only multi-word labels are scanned: a single-word label such as ``Marketing``
    is a bare taxonomy-category name that generic product copy (metric labels,
    action meanings) legitimately contains, so it is not a privacy signal. The
    descriptive names a real ledger uses (``Shop sales``, ``Wholesale stock``,
    ``Local advertising``) are what must never reach the model.
    """
    labels: set[str] = set()
    for name in ("pnl.csv", "balance_sheet.csv"):
        with open(SYNTHETIC / slug / name, newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                label = row["account"]
                if " " in label:
                    labels.add(label)
    return labels


def _input_for(slug: str):
    _, plan, metric_set, findings_by_id = synthetic_case(slug)
    context = make_context(segment=SEGMENTS[slug])
    months = synthetic_financials(slug).months
    narration_input = build_narration_input(plan, findings_by_id, metric_set, context, months)
    return narration_input, metric_set, plan


@pytest.mark.parametrize("slug", SLUGS)
def test_no_business_name_or_account_labels_leak(slug: str) -> None:
    narration_input, _, _ = _input_for(slug)
    payload = narration_input.model_dump_json()

    assert "Test Business" not in payload  # the name in metrics_helpers.context
    assert narration_input.business_placeholder == "{{BUSINESS}}"
    for label in _account_labels(slug):
        assert label not in payload, f"account label leaked into narration input: {label!r}"


@pytest.mark.parametrize("slug", SLUGS)
def test_only_plan_referenced_metrics_with_exact_display(slug: str) -> None:
    narration_input, metric_set, _ = _input_for(slug)

    cited: set[str] = set()
    for finding in narration_input.findings:
        cited.update(finding.evidence)
        if finding.impact:
            cited.add(finding.impact)

    assert narration_input.metrics, "expected at least one metric"
    for metric in narration_input.metrics:
        assert metric.id in cited, f"{metric.id} is not cited by any plan finding"
        source = metric_set.metrics[metric.id]
        assert metric.display == source.display  # exact, character for character
        assert source.display is not None


@pytest.mark.parametrize("slug", SLUGS)
def test_periods_and_actions(slug: str) -> None:
    narration_input, _, plan = _input_for(slug)

    # 12-month synthetic data: every window, including first-3-months, is present.
    assert " to " in narration_input.periods.last3
    assert " to " in narration_input.periods.previous3
    assert narration_input.periods.first3 is not None

    meanings = load_action_meanings()
    seen = {action.action_key: action.meaning for action in narration_input.actions}
    for choice in plan.actions:
        assert choice.action_key in seen
        assert seen[choice.action_key] == meanings[choice.action_key]


def test_period_formatting_spans_and_single_month() -> None:
    from client_translator.privacy.narration import _format_period

    assert _format_period(["2026-08", "2026-09", "2026-10"]) == "Aug to Oct 2026"
    assert _format_period(["2025-12", "2026-01"]) == "Dec 2025 to Jan 2026"
    assert _format_period(["2026-10"]) == "Oct 2026"
