"""Computing twice gives identical output (docs/METRICS.md section 6)."""

from __future__ import annotations

import json

from metrics_helpers import context, synthetic_financials

from client_translator.metrics import compute_metrics
from client_translator.schema import Financials

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")


def test_two_runs_are_identical() -> None:
    financials = synthetic_financials("greenleaf_grocer")
    first = compute_metrics(financials, context(segment="retail")).model_dump()
    second = compute_metrics(financials, context(segment="retail")).model_dump()
    assert first == second


def test_category_order_does_not_matter() -> None:
    financials = synthetic_financials("ridgeline_contracting")
    shuffled = Financials(
        pnl=dict(reversed(list(financials.pnl.items()))),
        bs=dict(reversed(list(financials.bs.items()))),
        months=list(financials.months),
    )
    first = compute_metrics(financials, context()).model_dump()
    second = compute_metrics(shuffled, context()).model_dump()
    assert first == second


def test_output_serialises_without_nan() -> None:
    for slug in SLUGS:
        result = compute_metrics(synthetic_financials(slug), context())
        payload = json.dumps(result.model_dump(), allow_nan=False)
        assert "NaN" not in payload
        assert "Infinity" not in payload
