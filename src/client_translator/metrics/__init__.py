"""Metric catalog, computation, projection and formatting (Milestone 3).

Public surface:

- ``CATALOG`` is the ordered list of every metric; IDs never shift.
- ``compute_metrics(financials, context)`` returns a ``MetricSet`` with one
  ``Metric`` per catalog ID, formatted and with availability resolved.
- ``format_metric`` is the only function that turns a number into display text.
"""

from .catalog import BY_KEY, CATALOG, MetricSpec
from .charts import chart_series
from .client_charts import build_client_charts
from .compute import compute_metrics
from .formatting import Formatted, format_metric
from .settings import MetricSettings, load_metric_settings

__all__ = [
    "BY_KEY",
    "CATALOG",
    "Formatted",
    "MetricSettings",
    "MetricSpec",
    "build_client_charts",
    "chart_series",
    "compute_metrics",
    "format_metric",
    "load_metric_settings",
]
