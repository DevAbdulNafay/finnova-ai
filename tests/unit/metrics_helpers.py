"""Fixtures and helpers for the metrics tests.

Two ways to get ``Financials``: a builder for hand-computed fixtures and the
real synthetic CSVs, loaded through ingest exactly as the API will.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path

from ingest_helpers import BS_CATEGORIES, PNL_CATEGORIES, SYNTHETIC, month_range

from client_translator.ingest import load
from client_translator.ingest.sources import Files, SourceFile
from client_translator.metrics import compute_metrics
from client_translator.schema import BusinessContext, Financials, Metric, MetricSet

SEGMENTS = {
    "greenleaf_grocer": "retail",
    "needle_and_thread_boutique": "retail",
    "ridgeline_contracting": "generic",
}

Series = Sequence[float] | Mapping[str, float]


def _table(
    categories: Sequence[str],
    months: Sequence[str],
    overrides,
) -> dict[str, dict[str, float]]:
    data = {category: dict.fromkeys(months, 0.0) for category in categories}
    for category, series in (overrides or {}).items():
        if category not in data:
            raise KeyError(f"unknown category in fixture: {category}")
        if isinstance(series, Mapping):
            for month, value in series.items():
                data[category][month] = float(value)
        else:
            values = list(series)
            if len(values) != len(months):
                raise AssertionError(
                    f"{category} has {len(values)} values for {len(months)} months"
                )
            data[category] = {
                month: float(value) for month, value in zip(months, values, strict=True)
            }
    return data


def financials_for(months: Sequence[str], *, pnl=None, bs=None) -> Financials:
    names = list(months)
    return Financials(
        pnl=_table(PNL_CATEGORIES, names, pnl),
        bs=_table(BS_CATEGORIES, names, bs),
        months=names,
    )


def financials(
    count: int = 12,
    start: tuple[int, int] = (2025, 11),
    *,
    pnl=None,
    bs=None,
) -> Financials:
    return financials_for(month_range(count, start), pnl=pnl, bs=bs)


def context(segment: str = "generic", currency_symbol: str = "$") -> BusinessContext:
    return BusinessContext(
        name="Test Business",
        currency_code="USD",
        currency_symbol=currency_symbol,
        segment=segment,
    )


def synthetic_financials(slug: str) -> Financials:
    folder: Path = SYNTHETIC / slug
    return load(
        Files(
            pnl=SourceFile.from_path(folder / "pnl.csv"),
            balance_sheet=SourceFile.from_path(folder / "balance_sheet.csv"),
        )
    )


def synthetic_metrics(slug: str) -> MetricSet:
    return compute_metrics(synthetic_financials(slug), context(segment=SEGMENTS[slug]))


def by_key(metric_set: MetricSet) -> dict[str, Metric]:
    return {metric.key: metric for metric in metric_set.metrics.values()}


def metric(metric_set: MetricSet, key: str) -> Metric:
    return by_key(metric_set)[key]


def dump_metric_set(metric_set: MetricSet) -> dict[str, dict[str, object]]:
    """A golden-file record: everything the contract promises, value rounded for storage."""
    return {
        value.id: {
            "key": value.key,
            "unit": value.unit,
            "kind": value.kind,
            "status": value.status,
            "value": None if value.value is None else round(value.value, 6),
            "display": value.display,
            "direction": value.direction,
            "reason": value.reason,
            "assumption": value.assumption,
        }
        for value in metric_set.metrics.values()
    }
