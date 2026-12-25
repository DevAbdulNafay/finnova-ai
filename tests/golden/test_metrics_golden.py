"""Golden metric outputs for the three synthetic businesses (docs/METRICS.md 6.5)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from metrics_helpers import dump_metric_set, synthetic_metrics

from client_translator.metrics import CATALOG

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden" / "metrics"
SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


@pytest.mark.parametrize("slug", SLUGS)
def test_golden_metrics(slug: str) -> None:
    stored = json.loads((GOLDEN / f"{slug}.json").read_text(encoding="utf-8"))
    actual = dump_metric_set(synthetic_metrics(slug))

    assert stored["business"] == slug
    assert list(actual) == [spec.id for spec in CATALOG]
    expected_metrics = stored["metrics"]
    assert list(expected_metrics) == list(actual)

    for metric_id, expected in expected_metrics.items():
        current = actual[metric_id]
        assert current["key"] == expected["key"], metric_id
        assert current["unit"] == expected["unit"], metric_id
        assert current["kind"] == expected["kind"], metric_id
        assert current["status"] == expected["status"], metric_id
        assert current["display"] == expected["display"], metric_id
        assert current["direction"] == expected["direction"], metric_id
        assert current["reason"] == expected["reason"], metric_id
        assert current["assumption"] == expected["assumption"], metric_id
        if expected["value"] is None:
            assert current["value"] is None, metric_id
        else:
            assert current["value"] == pytest.approx(expected["value"], abs=1e-6), metric_id


@pytest.mark.parametrize("slug", SLUGS)
def test_golden_files_cover_the_whole_catalog(slug: str) -> None:
    stored = json.loads((GOLDEN / f"{slug}.json").read_text(encoding="utf-8"))
    assert len(stored["metrics"]) == len(CATALOG)
