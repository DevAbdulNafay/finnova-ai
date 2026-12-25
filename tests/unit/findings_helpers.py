"""Helpers for the findings tests.

Build a ``MetricSet`` straight from ``{key: value}`` so a rule's boundary can be
set exactly without reverse-engineering raw financials. Only the metrics a test
names are present; a rule that reads a missing key sees it as unavailable and
skips, which is exactly the real behaviour.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

from client_translator.metrics import BY_KEY
from client_translator.schema import Metric, MetricSet


def build_metric(
    key: str,
    value: float | None,
    *,
    status: str = "ok",
    assumption: str | None = None,
) -> Metric:
    spec = BY_KEY[key]
    ok = status == "ok"
    return Metric(
        id=spec.id,
        key=key,
        label=key,
        value=value if ok else None,
        unit=spec.unit,
        period_label="",
        status="ok" if ok else "not_available",
        reason=None if ok else "not available",
        kind=spec.kind,
        assumption=assumption,
        display=None if not ok or value is None else str(value),
        direction=None,
    )


def metric_set(
    values: Mapping[str, float] | None = None,
    *,
    unavailable: Iterable[str] = (),
    assumptions: Mapping[str, str] | None = None,
) -> MetricSet:
    values = values or {}
    assumptions = assumptions or {}
    metrics: dict[str, Metric] = {}
    for key, value in values.items():
        built = build_metric(key, float(value), assumption=assumptions.get(key))
        metrics[built.id] = built
    for key in unavailable:
        built = build_metric(key, None, status="not_available")
        metrics[built.id] = built
    return MetricSet(metrics=metrics)
