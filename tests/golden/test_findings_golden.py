"""Golden findings and plan for the three synthetic businesses (docs/FINDINGS.md 6.6)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from metrics_helpers import SEGMENTS, synthetic_metrics

from client_translator.findings import detect, load_thresholds, plan
from client_translator.schema import Finding, MetricSet

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden" / "findings"
SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def truth_key(finding: Finding) -> str:
    """The ground-truth key: bare rule_key, except expense rules carry :subject."""
    if finding.rule_key == "expense_outgrowing_revenue":
        return f"{finding.rule_key}:{finding.subject}"
    return finding.rule_key


def _keys(metrics: MetricSet, ids: list[str]) -> list[str]:
    return [metrics.metrics[metric_id].key for metric_id in ids]


def dump(slug: str) -> dict[str, object]:
    metrics = synthetic_metrics(slug)
    thresholds = load_thresholds(SEGMENTS[slug])
    findings = detect(metrics, thresholds)
    memo_plan = plan(findings, metrics, thresholds)
    id_to_key = {finding.id: truth_key(finding) for finding in findings}

    findings_out = [
        {
            "id": finding.id,
            "rule_key": finding.rule_key,
            "subject": finding.subject,
            "severity": finding.severity,
            "polarity": finding.polarity,
            "group": finding.group,
            "evidence_keys": _keys(metrics, finding.evidence),
            "impact_key": (
                metrics.metrics[finding.impact_metric_id].key if finding.impact_metric_id else None
            ),
            "action_key": finding.action_key,
        }
        for finding in findings
    ]
    plan_out = {
        "headline": id_to_key.get(memo_plan.headline_finding)
        if memo_plan.headline_finding
        else None,
        "leaks": [id_to_key[fid] for fid in memo_plan.leak_findings],
        "cash": id_to_key.get(memo_plan.cash_finding),
        "actions": [
            {"action_key": action.action_key, "finding": id_to_key.get(action.finding_id)}
            for action in memo_plan.actions
        ],
        "strength": id_to_key.get(memo_plan.strength_finding)
        if memo_plan.strength_finding
        else None,
    }
    return {"business": slug, "findings": findings_out, "plan": plan_out}


@pytest.mark.parametrize("slug", SLUGS)
def test_golden_findings(slug: str) -> None:
    stored = json.loads((GOLDEN / f"{slug}.json").read_text(encoding="utf-8"))
    assert dump(slug) == stored
