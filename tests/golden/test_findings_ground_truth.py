"""Ground-truth recall for the findings engine (docs/DATA_AND_EVAL.md E3).

For each synthetic business: every planted (``required``) finding must fire, and at
most one high-severity finding may fire that is in neither ``required`` nor
``allowed_extra``. These are the real measure of detection quality.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from metrics_helpers import SEGMENTS, synthetic_metrics

from client_translator.findings import detect, load_thresholds
from client_translator.schema import Finding

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "synthetic"
SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def truth_key(finding: Finding) -> str:
    if finding.rule_key == "expense_outgrowing_revenue":
        return f"{finding.rule_key}:{finding.subject}"
    return finding.rule_key


def _ground_truth(slug: str) -> dict[str, object]:
    return json.loads((DATA / slug / "ground_truth.json").read_text(encoding="utf-8"))


def _findings(slug: str) -> list[Finding]:
    metrics = synthetic_metrics(slug)
    return detect(metrics, load_thresholds(SEGMENTS[slug]))


@pytest.mark.parametrize("slug", SLUGS)
def test_every_required_finding_fires(slug: str) -> None:
    gt = _ground_truth(slug)
    fired = {truth_key(f) for f in _findings(slug)}
    missing = set(gt["required"]) - fired
    assert not missing, f"{slug}: required findings not detected: {sorted(missing)}"


@pytest.mark.parametrize("slug", SLUGS)
def test_at_most_one_unplanted_high_severity(slug: str) -> None:
    gt = _ground_truth(slug)
    allowed = set(gt["required"]) | set(gt["allowed_extra"])
    unplanted_high = sorted(
        truth_key(f)
        for f in _findings(slug)
        if f.severity == "high" and truth_key(f) not in allowed
    )
    assert len(unplanted_high) <= 1, f"{slug}: unplanted high-severity findings: {unplanted_high}"


@pytest.mark.parametrize("slug", SLUGS)
def test_recall_is_total(slug: str) -> None:
    """Problem-detection recall (bad-news findings only) is 100% of required."""
    gt = _ground_truth(slug)
    required = set(gt["required"])
    fired_bad = {truth_key(f) for f in _findings(slug) if f.polarity == "bad"}
    found = required & fired_bad
    recall = len(found) / len(required) if required else 1.0
    assert recall == 1.0
