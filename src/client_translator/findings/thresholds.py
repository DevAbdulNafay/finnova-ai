"""Alert thresholds with segment overrides (docs/FINDINGS.md section 4).

Loads ``config/thresholds.yaml`` and merges the segment override block onto the
generic block, the same merge the metrics engine uses in ``metrics/settings.py``.
These are alert thresholds, never industry benchmarks.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "thresholds.yaml"

_KEYS = (
    "min_share",
    "rent_alert_share",
    "ar_rise_days",
    "ar_min_days",
    "ar_high_days",
    "inv_rise_days",
    "inv_min_days",
    "inv_high_days",
    "cushion_weeks",
    "cash_floor_weeks",
    "whatif_days",
    "volatility_caveat_cv",
)


@dataclass(frozen=True, slots=True)
class Thresholds:
    min_share: float
    rent_alert_share: float
    ar_rise_days: float
    ar_min_days: float
    ar_high_days: float
    inv_rise_days: float
    inv_min_days: float
    inv_high_days: float
    cushion_weeks: float
    cash_floor_weeks: float
    whatif_days: float
    volatility_caveat_cv: float


def _merged(data: dict[str, Any], segment: str) -> dict[str, Any]:
    generic = dict(data.get("generic", {}))
    override = data.get(segment)
    if isinstance(override, dict) and segment != "generic":
        generic.update(override)
    return generic


@lru_cache(maxsize=8)
def _load(path: Path, segment: str) -> Thresholds:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    merged = _merged(data, segment)
    return Thresholds(**{key: float(merged[key]) for key in _KEYS})


def load_thresholds(segment: str = "generic", path: str | Path | None = None) -> Thresholds:
    resolved = Path(path) if path is not None else CONFIG_PATH
    return _load(resolved.resolve(), segment)


__all__ = ["Thresholds", "load_thresholds"]
