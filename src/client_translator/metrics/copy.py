"""Metric labels, period phrases, reasons and assumption text.

Text lives in ``config/copy_en.yaml`` (AGENTS.md), never in the engine. Keys are
looked up by ``catalog.MetricSpec`` and a missing key is a programming error, so
the catalog test resolves every key up front.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "copy_en.yaml"


@dataclass(frozen=True, slots=True)
class MetricCopy:
    labels: dict[str, str]
    periods: dict[str, str]
    categories: dict[str, str]
    reasons: dict[str, str]
    projection_lines: tuple[str, ...]
    projection_volatility: str
    whatif: dict[str, str]

    def period(self, key: str) -> str:
        return self.periods[key]

    def category(self, key: str) -> str:
        return self.categories[key]

    def label(self, key: str, *, category: str | None = None, period: str) -> str:
        base = self.labels[key]
        if category is not None:
            base = base.format(category=self.categories[category])
        return f"{base}, {self.periods[period]}"

    def reason(self, key: str, **fields: str) -> str:
        return self.reasons[key].format(**fields)

    def whatif_text(self, key: str, **fields: str) -> str:
        return self.whatif[key].format(**fields)

    def projection_assumption(self, volatility_cv: float | None, caveat: float) -> str:
        lines = list(self.projection_lines)
        if volatility_cv is not None and volatility_cv > caveat:
            lines.append(self.projection_volatility)
        return " ".join(lines)


@lru_cache(maxsize=4)
def _load(path: Path) -> MetricCopy:
    data: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    metrics = data["metrics"]
    assumptions = data["assumptions"]
    return MetricCopy(
        labels=dict(metrics["labels"]),
        periods=dict(metrics["periods"]),
        categories=dict(metrics["categories"]),
        reasons=dict(metrics["reasons"]),
        projection_lines=tuple(assumptions["projection_series"]),
        projection_volatility=str(assumptions["projection_volatility"]),
        whatif={key: str(value) for key, value in assumptions["whatif"].items()},
    )


def load_metric_copy(path: str | Path | None = None) -> MetricCopy:
    resolved = Path(path) if path is not None else CONFIG_PATH
    return _load(resolved.resolve())


__all__ = ["MetricCopy", "load_metric_copy"]
