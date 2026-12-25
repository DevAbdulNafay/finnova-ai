"""The threshold values the metric engine needs (docs/METRICS.md section 3).

M4 owns the full rule-threshold loader; this reads only the four values used by
projections and the volatility caveat, merging the segment override block.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "thresholds.yaml"

REQUIRED_KEYS = (
    "cash_floor_weeks",
    "whatif_days",
    "cushion_weeks",
    "volatility_caveat_cv",
)


@dataclass(frozen=True, slots=True)
class MetricSettings:
    cash_floor_weeks: float
    whatif_days: float
    cushion_weeks: float
    volatility_caveat_cv: float


def _merged(data: dict[str, Any], segment: str) -> dict[str, Any]:
    generic = dict(data.get("generic", {}))
    override = data.get(segment)
    if isinstance(override, dict) and segment != "generic":
        generic.update(override)
    return generic


@lru_cache(maxsize=8)
def _load(path: Path, segment: str) -> MetricSettings:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    merged = _merged(data, segment)
    return MetricSettings(
        cash_floor_weeks=float(merged["cash_floor_weeks"]),
        whatif_days=float(merged["whatif_days"]),
        cushion_weeks=float(merged["cushion_weeks"]),
        volatility_caveat_cv=float(merged["volatility_caveat_cv"]),
    )


def load_metric_settings(
    segment: str = "generic",
    path: str | Path | None = None,
) -> MetricSettings:
    resolved = Path(path) if path is not None else CONFIG_PATH
    return _load(resolved.resolve(), segment)


__all__ = ["MetricSettings", "load_metric_settings"]
