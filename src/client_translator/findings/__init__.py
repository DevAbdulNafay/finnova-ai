"""Rule-based findings and memo plan selection (Milestone 4).

Public surface:

- ``detect(metric_set, thresholds)`` returns every finding, deduped, sorted and
  ``F01..`` numbered.
- ``plan(findings, metric_set, thresholds)`` selects the memo's headline, leaks,
  cash item, two actions and optional strength.
- ``load_thresholds(segment)`` loads the segment's alert thresholds.

The LLM never runs here; code decides every finding and action.
"""

from .detect import detect
from .plan import plan
from .thresholds import Thresholds, load_thresholds

__all__ = ["Thresholds", "detect", "load_thresholds", "plan"]
