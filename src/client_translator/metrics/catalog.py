"""The ordered metric catalog (docs/METRICS.md section 2).

IDs are assigned by position in this file: section order, then the variants
written in each row, then per-category families in taxonomy order. The catalog
always contains every metric, so an ID never shifts between businesses. Text
keys point into ``config/copy_en.yaml``; no display text lives here.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from client_translator.schema import MetricKind, MetricUnit

CATEGORIES = ("payroll", "rent", "marketing", "utilities", "other_opex")
WINDOWS = ("l3m", "p3m", "f3m")
COMPARISONS = ("l3m_vs_p3m", "l3m_vs_f3m")


@dataclass(frozen=True, slots=True)
class MetricSpec:
    id: str
    key: str
    family: str
    unit: MetricUnit
    kind: MetricKind
    label_key: str
    period_key: str
    window: str | None = None
    category: str | None = None
    change: bool = False
    requires_f3m: bool = False
    requires_yoy: bool = False
    assumption_key: str | None = None


_RAW: list[dict[str, Any]] = []


def _add(
    key: str,
    *,
    family: str,
    unit: MetricUnit,
    kind: MetricKind,
    label_key: str,
    period_key: str,
    window: str | None = None,
    category: str | None = None,
    change: bool = False,
    requires_f3m: bool = False,
    requires_yoy: bool = False,
    assumption_key: str | None = None,
) -> None:
    _RAW.append(
        {
            "key": key,
            "family": family,
            "unit": unit,
            "kind": kind,
            "label_key": label_key,
            "period_key": period_key,
            "window": window,
            "category": category,
            "change": change,
            "requires_f3m": requires_f3m,
            "requires_yoy": requires_yoy,
            "assumption_key": assumption_key,
        }
    )


def _build() -> tuple[MetricSpec, ...]:
    # A. Revenue and profit (M01-M24).
    for window in WINDOWS:
        _add(
            f"revenue.{window}",
            family="revenue",
            unit="currency",
            kind="derived",
            label_key="revenue",
            period_key=window,
            window=window,
            requires_f3m=window == "f3m",
        )
    for base in ("gross_profit", "net_profit"):
        for window in WINDOWS:
            _add(
                f"{base}.{window}",
                family=base,
                unit="currency",
                kind="derived",
                label_key=base,
                period_key=window,
                window=window,
                requires_f3m=window == "f3m",
            )
    for base in ("gross_margin_pct", "net_margin_pct"):
        for window in WINDOWS:
            _add(
                f"{base}.{window}",
                family=base,
                unit="pct",
                kind="derived",
                label_key=base,
                period_key=window,
                window=window,
                requires_f3m=window == "f3m",
            )
    for comparison in COMPARISONS:
        _add(
            f"revenue_growth_pct.{comparison}",
            family="revenue_growth_pct",
            unit="pct",
            kind="derived",
            label_key="revenue_growth_pct",
            period_key=comparison,
            window=comparison,
            change=True,
            requires_f3m=comparison == "l3m_vs_f3m",
        )
    for base in ("gross_margin_change_pp", "net_margin_change_pp"):
        for comparison in COMPARISONS:
            _add(
                f"{base}.{comparison}",
                family=base,
                unit="pp",
                kind="derived",
                label_key=base,
                period_key=comparison,
                window=comparison,
                change=True,
                requires_f3m=comparison == "l3m_vs_f3m",
            )
    _add(
        "revenue_mom_pct.last",
        family="revenue_mom_pct",
        unit="pct",
        kind="derived",
        label_key="revenue_mom_pct",
        period_key="last_vs_previous_month",
        window="last",
        change=True,
    )
    _add(
        "revenue_yoy_pct.l3m",
        family="revenue_yoy_pct",
        unit="pct",
        kind="derived",
        label_key="revenue_yoy_pct",
        period_key="yoy_l3m",
        window="yoy",
        change=True,
        requires_yoy=True,
    )
    _add(
        "revenue_volatility_cv",
        family="revenue_volatility_cv",
        unit="pct",
        kind="derived",
        label_key="revenue_volatility_cv",
        period_key="all_months",
    )

    # B. Operating expense families (M25-M69) and total opex share (M70-M72).
    for category in CATEGORIES:
        _add(
            f"expense.{category}.l3m",
            family="expense",
            unit="currency",
            kind="derived",
            label_key="expense",
            period_key="l3m",
            window="l3m",
            category=category,
        )
    for window in WINDOWS:
        for category in CATEGORIES:
            _add(
                f"expense_share_pct.{category}.{window}",
                family="expense_share_pct",
                unit="pct",
                kind="derived",
                label_key="expense_share_pct",
                period_key=window,
                window=window,
                category=category,
                requires_f3m=window == "f3m",
            )
    for comparison in COMPARISONS:
        for category in CATEGORIES:
            _add(
                f"expense_growth_pct.{category}.{comparison}",
                family="expense_growth_pct",
                unit="pct",
                kind="derived",
                label_key="expense_growth_pct",
                period_key=comparison,
                window=comparison,
                category=category,
                change=True,
                requires_f3m=comparison == "l3m_vs_f3m",
            )
    for comparison in COMPARISONS:
        for category in CATEGORIES:
            _add(
                f"expense_share_change_pp.{category}.{comparison}",
                family="expense_share_change_pp",
                unit="pp",
                kind="derived",
                label_key="expense_share_change_pp",
                period_key=comparison,
                window=comparison,
                category=category,
                change=True,
                requires_f3m=comparison == "l3m_vs_f3m",
            )
    for category in CATEGORIES:
        _add(
            f"expense_growth_gap_pp.{category}.l3m_vs_f3m",
            family="expense_growth_gap_pp",
            unit="pp",
            kind="derived",
            label_key="expense_growth_gap_pp",
            period_key="l3m_vs_f3m",
            window="l3m_vs_f3m",
            category=category,
            change=True,
            requires_f3m=True,
        )
    for window in WINDOWS:
        _add(
            f"opex_share_pct.{window}",
            family="opex_share_pct",
            unit="pct",
            kind="derived",
            label_key="opex_share_pct",
            period_key=window,
            window=window,
            requires_f3m=window == "f3m",
        )

    # C. Liquidity and working capital (M73-M89).
    _add(
        "current_assets.last",
        family="current_assets",
        unit="currency",
        kind="derived",
        label_key="current_assets",
        period_key="last",
        window="last",
    )
    _add(
        "current_liabilities.last",
        family="current_liabilities",
        unit="currency",
        kind="derived",
        label_key="current_liabilities",
        period_key="last",
        window="last",
    )
    for family in ("current_ratio", "quick_ratio"):
        for window in ("last", "start"):
            _add(
                f"{family}.{window}",
                family=family,
                unit="ratio",
                kind="derived",
                label_key=family,
                period_key=window,
                window=window,
                requires_f3m=window == "start",
            )
    for family in (
        "receivable_days",
        "inventory_days",
        "payable_days",
        "cash_conversion_days",
    ):
        for window in ("last", "start"):
            _add(
                f"{family}.{window}",
                family=family,
                unit="days",
                kind="derived",
                label_key=family,
                period_key=window,
                window=window,
                requires_f3m=window == "start",
            )
    for family in (
        "receivable_days_change",
        "inventory_days_change",
        "payable_days_change",
    ):
        _add(
            f"{family}.l3m_vs_start",
            family=family,
            unit="days",
            kind="derived",
            label_key=family,
            period_key="l3m_vs_start",
            window="l3m_vs_start",
            change=True,
            requires_f3m=True,
        )

    # D. Cash (M90-M97).
    _add(
        "cash.last",
        family="cash",
        unit="currency",
        kind="observed",
        label_key="cash",
        period_key="last",
        window="last",
    )
    _add(
        "cash.start",
        family="cash",
        unit="currency",
        kind="observed",
        label_key="cash",
        period_key="start",
        window="start",
        requires_f3m=True,
    )
    _add(
        "cash.p3m_end",
        family="cash",
        unit="currency",
        kind="observed",
        label_key="cash",
        period_key="p3m_end",
        window="p3m_end",
    )
    _add(
        "net_cash_change_avg_monthly.l3m",
        family="net_cash_change_avg_monthly",
        unit="currency",
        kind="derived",
        label_key="net_cash_change_avg_monthly",
        period_key="l3m",
        window="l3m",
        change=True,
    )
    _add(
        "avg_monthly_cash_costs.l3m",
        family="avg_monthly_cash_costs",
        unit="currency",
        kind="derived",
        label_key="avg_monthly_cash_costs",
        period_key="l3m",
        window="l3m",
    )
    _add(
        "cash_cover_weeks.last",
        family="cash_cover_weeks",
        unit="weeks",
        kind="derived",
        label_key="cash_cover_weeks",
        period_key="last",
        window="last",
    )
    _add(
        "cash_cover_months.last",
        family="cash_cover_months",
        unit="months",
        kind="derived",
        label_key="cash_cover_months",
        period_key="last",
        window="last",
    )
    _add(
        "cash_runway_months.at_trend",
        family="cash_runway_months",
        unit="months",
        kind="derived",
        label_key="cash_runway_months",
        period_key="at_trend",
        window="at_trend",
        assumption_key="projection",
    )

    # E. Three-month projection (M98-M103).
    for month in ("m1", "m2", "m3"):
        _add(
            f"proj_cash.{month}",
            family="proj_cash",
            unit="currency",
            kind="derived",
            label_key="proj_cash",
            period_key=month,
            window=month,
            assumption_key="projection",
        )
    _add(
        "proj_cash_cover_weeks.m3",
        family="proj_cash_cover_weeks",
        unit="weeks",
        kind="derived",
        label_key="proj_cash_cover_weeks",
        period_key="m3",
        window="m3",
        assumption_key="projection",
    )
    _add(
        "proj_zero_month",
        family="proj_zero_month",
        unit="count",
        kind="derived",
        label_key="proj_zero_month",
        period_key="within_3_months",
        assumption_key="projection",
    )
    _add(
        "proj_below_floor_month",
        family="proj_below_floor_month",
        unit="count",
        kind="derived",
        label_key="proj_below_floor_month",
        period_key="within_3_months",
        assumption_key="projection",
    )

    # F. What-if impacts (M104-M112).
    _add(
        "whatif.receivables_faster",
        family="whatif_receivables_faster",
        unit="currency",
        kind="whatif",
        label_key="whatif_receivables_faster",
        period_key="l3m",
        window="l3m",
        assumption_key="whatif_receivables_faster",
    )
    _add(
        "whatif.inventory_lower",
        family="whatif_inventory_lower",
        unit="currency",
        kind="whatif",
        label_key="whatif_inventory_lower",
        period_key="l3m",
        window="l3m",
        assumption_key="whatif_inventory_lower",
    )
    for category in CATEGORIES:
        _add(
            f"whatif.expense_back_to_start.{category}",
            family="whatif_expense_back_to_start",
            unit="currency",
            kind="whatif",
            label_key="whatif_expense_back_to_start",
            period_key="l3m_vs_f3m",
            window="l3m_vs_f3m",
            category=category,
            requires_f3m=True,
            assumption_key="whatif_expense_back_to_start",
        )
    _add(
        "whatif.margin_back_to_start",
        family="whatif_margin_back_to_start",
        unit="currency",
        kind="whatif",
        label_key="whatif_margin_back_to_start",
        period_key="l3m_vs_f3m",
        window="l3m_vs_f3m",
        requires_f3m=True,
        assumption_key="whatif_margin_back_to_start",
    )
    _add(
        "whatif.cash_cushion_gap",
        family="whatif_cash_cushion_gap",
        unit="currency",
        kind="whatif",
        label_key="whatif_cash_cushion_gap",
        period_key="l3m",
        window="l3m",
        assumption_key="whatif_cash_cushion_gap",
    )

    specs: list[MetricSpec] = []
    seen: set[str] = set()
    for index, raw in enumerate(_RAW, start=1):
        spec = MetricSpec(id=f"M{index:02d}", **raw)
        if spec.key in seen:
            raise ValueError(f"duplicate metric key: {spec.key}")
        seen.add(spec.key)
        specs.append(spec)
    return tuple(specs)


CATALOG = _build()
BY_KEY = {spec.key: spec for spec in CATALOG}


__all__ = ["BY_KEY", "CATALOG", "MetricSpec"]
