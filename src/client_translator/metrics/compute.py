"""Compute every metric in the catalog for one business (docs/METRICS.md).

The engine never emits NaN or infinity: every division is guarded, every
formula returns ``Result``, and a non-finite result becomes ``not_available``.
Numbers are formatted once, by ``formatting.format_metric``.
"""

from __future__ import annotations

import math

from client_translator.schema import BusinessContext, Financials, Metric, MetricSet

from . import projection
from .catalog import BY_KEY, CATALOG, MetricSpec
from .copy import MetricCopy, load_metric_copy
from .formatting import format_metric
from .result import Result, Unavailable
from .series import (
    OPEX_CATEGORIES,
    avg_daily,
    cash_costs_total,
    combine,
    current_assets,
    current_liabilities,
    gross_profit_total,
    net_profit_total,
    revenue_total,
    stdev,
    total,
    value_at,
)
from .settings import MetricSettings, load_metric_settings
from .windows import Windows, windows

PROJECTION_MONTHS = ("m1", "m2", "m3")


class _Engine:
    def __init__(
        self,
        financials: Financials,
        context: BusinessContext,
        settings: MetricSettings,
        copy: MetricCopy,
    ) -> None:
        self.fin = financials
        self.context = context
        self.settings = settings
        self.copy = copy
        self.win: Windows = windows(financials.months)
        self._volatility: Result | None = None

    # ---------------------------------------------------------------- helpers
    def _unavailable(self, key: str, **fields: str) -> Unavailable:
        return Unavailable(self.copy.reason(key, **fields))

    def _period(self, key: str) -> str:
        return self.copy.period(key)

    def _window(self, key: str | None) -> tuple[str, ...]:
        if key in ("l3m", "last"):
            return self.win.l3m
        if key == "p3m":
            return self.win.p3m
        if key in ("f3m", "start"):
            if self.win.f3m is None:
                raise ValueError("the first-3-months window is not available")
            return self.win.f3m
        if key == "yoy":
            if self.win.yoy is None:
                raise ValueError("the year-on-year window is not available")
            return self.win.yoy
        raise ValueError(f"unknown window: {key!r}")

    def _cash_last(self) -> float:
        return value_at(self.fin.bs, "cash", self.win.last_month)

    def _monthly_cash_costs(self) -> float:
        return cash_costs_total(self.fin, self.win.l3m) / 3

    def _monthly_change(self) -> float:
        return (self._cash_last() - value_at(self.fin.bs, "cash", self.win.p3m_end_month)) / 3

    def _projected(self) -> tuple[float, float, float]:
        return projection.projected_cash(self._cash_last(), self._monthly_change())

    # --------------------------------------------------------------- formulas
    def _margin(self, kind: str, window: str) -> Result:
        months = self._window(window)
        revenue = revenue_total(self.fin, months)
        if revenue <= 0:
            return self._unavailable("no_sales", period=self._period(window))
        profit = (
            gross_profit_total(self.fin, months)
            if kind == "gross"
            else net_profit_total(self.fin, months)
        )
        return profit / revenue * 100

    def _margin_change(self, kind: str, comparison: str) -> Result:
        base = "p3m" if comparison == "l3m_vs_p3m" else "f3m"
        return combine(
            self._margin(kind, "l3m"),
            self._margin(kind, base),
            lambda last, first: last - first,
        )

    def _growth(
        self,
        categories: tuple[str, ...],
        base_window: str,
        reason_key: str,
        category: str | None = None,
    ) -> Result:
        base_months = self._window(base_window)
        base_total = total(self.fin.pnl, categories, base_months)
        last_total = total(self.fin.pnl, categories, self.win.l3m)
        if base_total <= 0:
            period_key = "yoy_l3m" if base_window == "yoy" else base_window
            fields = {"period": self._period(period_key)}
            if category is not None:
                fields["category"] = self.copy.category(category).lower()
            return Unavailable(self.copy.reason(reason_key, **fields))
        return (last_total / base_total - 1) * 100

    def _share(self, categories: tuple[str, ...], window: str) -> Result:
        months = self._window(window)
        revenue = revenue_total(self.fin, months)
        if revenue <= 0:
            return self._unavailable("no_sales", period=self._period(window))
        return total(self.fin.pnl, categories, months) / revenue * 100

    def _mom(self) -> Result:
        values = [value_at(self.fin.pnl, "revenue", month) for month in self.win.months]
        previous = values[-2]
        if previous <= 0:
            return self._unavailable("no_base_sales", period=self._period("last_vs_previous_month"))
        return (values[-1] / previous - 1) * 100

    def _volatility_cv(self) -> Result:
        if self._volatility is not None:
            return self._volatility
        values = [value_at(self.fin.pnl, "revenue", month) for month in self.win.months]
        mean = sum(values) / len(values)
        if mean <= 0:
            result: Result = self._unavailable("no_sales", period=self._period("all_months"))
        else:
            result = stdev(values) / mean * 100
        self._volatility = result
        return result

    def _ratio(self, window: str, quick: bool) -> Result:
        month = self.win.last_month if window == "last" else self.win.f3m_end_month
        liabilities = current_liabilities(self.fin, month)
        if liabilities == 0:
            return self._unavailable("no_short_term_liabilities")
        if quick:
            assets = value_at(self.fin.bs, "cash", month) + value_at(
                self.fin.bs, "accounts_receivable", month
            )
        else:
            assets = current_assets(self.fin, month)
        return assets / liabilities

    def _day_metric(
        self,
        balance_category: str,
        base_categories: tuple[str, ...],
        window: str,
        reason_key: str,
    ) -> Result:
        months = self._window(window)
        period_key = {"last": "l3m", "start": "f3m"}.get(window, window)
        daily = avg_daily(self.fin.pnl, base_categories, months)
        if daily <= 0:
            return self._unavailable(reason_key, period=self._period(period_key))
        return value_at(self.fin.bs, balance_category, months[-1]) / daily

    def _conversion(self, window: str) -> Result:
        parts = [
            self._day_metric("accounts_receivable", ("revenue",), window, "no_sales"),
            self._day_metric("inventory", ("cogs",), window, "no_cogs"),
            self._day_metric("accounts_payable", ("cogs",), window, "no_cogs"),
        ]
        for part in parts:
            if isinstance(part, Unavailable):
                return part
        receivable, inventory, payable = parts
        return receivable + inventory - payable

    def _day_change(
        self,
        balance_category: str,
        base_categories: tuple[str, ...],
        reason: str,
    ) -> Result:
        return combine(
            self._day_metric(balance_category, base_categories, "l3m", reason),
            self._day_metric(balance_category, base_categories, "f3m", reason),
            lambda last, first: last - first,
        )

    def _cash(self, window: str | None) -> Result:
        if window == "last":
            month = self.win.last_month
        elif window == "start":
            month = self.win.f3m_end_month
        elif window == "p3m_end":
            month = self.win.p3m_end_month
        else:
            raise ValueError(f"unknown cash window: {window!r}")
        return value_at(self.fin.bs, "cash", month)

    def _cover(self, scale: float) -> Result:
        costs = self._monthly_cash_costs()
        if costs <= 0:
            return self._unavailable("no_cash_costs", period=self._period("l3m"))
        return self._cash_last() / costs * scale

    def _runway(self) -> Result:
        change = self._monthly_change()
        if change >= 0:
            return self._unavailable("cash_not_falling")
        return self._cash_last() / -change

    def _projected_cover(self) -> Result:
        costs = self._monthly_cash_costs()
        if costs <= 0:
            return self._unavailable("no_cash_costs", period=self._period("l3m"))
        return self._projected()[2] / costs * projection.WEEKS_PER_MONTH

    def _crossing_month(self, kind: str) -> Result:
        if kind == "floor":
            threshold = (
                self.settings.cash_floor_weeks
                * self._monthly_cash_costs()
                / projection.WEEKS_PER_MONTH
            )
        else:
            threshold = 0.0
        month = projection.first_month_below(self._projected(), threshold)
        if month is None:
            return self._unavailable("not_within_3_months")
        return float(month)

    def _whatif_share_back(self, category: str) -> Result:
        change = combine(
            self._share((category,), "l3m"),
            self._share((category,), "f3m"),
            lambda last, first: last - first,
        )
        if isinstance(change, Unavailable):
            return change
        monthly_revenue = revenue_total(self.fin, self.win.l3m) / 3
        return projection.expense_back_to_start(change, monthly_revenue)

    def _whatif_margin_back(self) -> Result:
        change = combine(
            self._margin("gross", "l3m"),
            self._margin("gross", "f3m"),
            lambda last, first: last - first,
        )
        if isinstance(change, Unavailable):
            return change
        monthly_revenue = revenue_total(self.fin, self.win.l3m) / 3
        return projection.margin_back_to_start(change, monthly_revenue)

    def _cushion_gap(self) -> Result:
        return projection.cash_cushion_gap(
            self.settings.cushion_weeks,
            self._monthly_cash_costs(),
            self._cash_last(),
        )

    # ---------------------------------------------------------------- dispatch
    def evaluate(self, spec: MetricSpec) -> Result:
        if spec.requires_f3m and self.win.f3m is None:
            return self._unavailable("needs_9_months")
        if spec.requires_yoy and self.win.yoy is None:
            return self._unavailable("needs_24_months")

        match spec.family:
            case "revenue":
                return revenue_total(self.fin, self._window(spec.window))
            case "gross_profit":
                return gross_profit_total(self.fin, self._window(spec.window))
            case "net_profit":
                return net_profit_total(self.fin, self._window(spec.window))
            case "gross_margin_pct":
                return self._margin("gross", spec.window or "l3m")
            case "net_margin_pct":
                return self._margin("net", spec.window or "l3m")
            case "revenue_growth_pct":
                base = "p3m" if spec.window == "l3m_vs_p3m" else "f3m"
                return self._growth(("revenue",), base, "no_base_sales")
            case "gross_margin_change_pp":
                return self._margin_change("gross", spec.window or "l3m_vs_p3m")
            case "net_margin_change_pp":
                return self._margin_change("net", spec.window or "l3m_vs_p3m")
            case "revenue_mom_pct":
                return self._mom()
            case "revenue_yoy_pct":
                return self._growth(("revenue",), "yoy", "no_base_sales")
            case "revenue_volatility_cv":
                return self._volatility_cv()
            case "expense":
                if spec.category is None:
                    raise ValueError("expense metric without a category")
                return total(self.fin.pnl, (spec.category,), self.win.l3m)
            case "expense_share_pct":
                if spec.category is None:
                    raise ValueError("expense share metric without a category")
                return self._share((spec.category,), spec.window or "l3m")
            case "expense_growth_pct":
                if spec.category is None:
                    raise ValueError("expense growth metric without a category")
                base = "p3m" if spec.window == "l3m_vs_p3m" else "f3m"
                return self._growth((spec.category,), base, "no_base_expense", spec.category)
            case "expense_share_change_pp":
                if spec.category is None:
                    raise ValueError("expense share change metric without a category")
                base = "p3m" if spec.window == "l3m_vs_p3m" else "f3m"
                return combine(
                    self._share((spec.category,), "l3m"),
                    self._share((spec.category,), base),
                    lambda last, first: last - first,
                )
            case "expense_growth_gap_pp":
                if spec.category is None:
                    raise ValueError("expense growth gap metric without a category")
                return combine(
                    self._growth((spec.category,), "f3m", "no_base_expense", spec.category),
                    self._growth(("revenue",), "f3m", "no_base_sales"),
                    lambda expense, revenue: expense - revenue,
                )
            case "opex_share_pct":
                return self._share(OPEX_CATEGORIES, spec.window or "l3m")
            case "current_assets":
                return current_assets(self.fin, self.win.last_month)
            case "current_liabilities":
                return current_liabilities(self.fin, self.win.last_month)
            case "current_ratio" | "quick_ratio":
                return self._ratio(spec.window or "last", spec.family == "quick_ratio")
            case "receivable_days":
                return self._day_metric(
                    "accounts_receivable", ("revenue",), spec.window or "last", "no_sales"
                )
            case "inventory_days":
                return self._day_metric("inventory", ("cogs",), spec.window or "last", "no_cogs")
            case "payable_days":
                return self._day_metric(
                    "accounts_payable", ("cogs",), spec.window or "last", "no_cogs"
                )
            case "cash_conversion_days":
                return self._conversion(spec.window or "last")
            case "receivable_days_change":
                return self._day_change("accounts_receivable", ("revenue",), "no_sales")
            case "inventory_days_change":
                return self._day_change("inventory", ("cogs",), "no_cogs")
            case "payable_days_change":
                return self._day_change("accounts_payable", ("cogs",), "no_cogs")
            case "cash":
                return self._cash(spec.window)
            case "net_cash_change_avg_monthly":
                return self._monthly_change()
            case "avg_monthly_cash_costs":
                return self._monthly_cash_costs()
            case "cash_cover_weeks":
                return self._cover(projection.WEEKS_PER_MONTH)
            case "cash_cover_months":
                return self._cover(1.0)
            case "cash_runway_months":
                return self._runway()
            case "proj_cash":
                index = PROJECTION_MONTHS.index(spec.window or "m1")
                return self._projected()[index]
            case "proj_cash_cover_weeks":
                return self._projected_cover()
            case "proj_zero_month":
                return self._crossing_month("zero")
            case "proj_below_floor_month":
                return self._crossing_month("floor")
            case "whatif_receivables_faster":
                return projection.receivables_faster(
                    self.settings.whatif_days,
                    avg_daily(self.fin.pnl, ("revenue",), self.win.l3m),
                )
            case "whatif_inventory_lower":
                return projection.inventory_lower(
                    self.settings.whatif_days,
                    avg_daily(self.fin.pnl, ("cogs",), self.win.l3m),
                )
            case "whatif_expense_back_to_start":
                if spec.category is None:
                    raise ValueError("what-if expense metric without a category")
                return self._whatif_share_back(spec.category)
            case "whatif_margin_back_to_start":
                return self._whatif_margin_back()
            case "whatif_cash_cushion_gap":
                return self._cushion_gap()
            case _:
                raise ValueError(f"no evaluator for metric family: {spec.family!r}")

    # --------------------------------------------------------------- assembly
    def _assumption(self, spec: MetricSpec) -> str | None:
        key = spec.assumption_key
        if key is None:
            return None
        if key == "projection":
            volatility = self._volatility_cv()
            cv = None if isinstance(volatility, Unavailable) else volatility
            return self.copy.projection_assumption(cv, self.settings.volatility_caveat_cv)
        if key in ("whatif_receivables_faster", "whatif_inventory_lower"):
            return self.copy.whatif_text(
                key.removeprefix("whatif_"), n=_count(self.settings.whatif_days)
            )
        if key == "whatif_expense_back_to_start":
            if spec.category is None:
                raise ValueError("what-if expense metric without a category")
            category = self.copy.category(spec.category).lower()
            return self.copy.whatif_text(key.removeprefix("whatif_"), category=category)
        if key == "whatif_cash_cushion_gap":
            return self.copy.whatif_text(
                key.removeprefix("whatif_"), weeks=_count(self.settings.cushion_weeks)
            )
        return self.copy.whatif_text(key.removeprefix("whatif_"))

    def build(self, spec: MetricSpec, outcome: Result) -> Metric:
        label = self.copy.label(spec.label_key, category=spec.category, period=spec.period_key)
        period_label = self.copy.period(spec.period_key)
        assumption = self._assumption(spec)
        if isinstance(outcome, Unavailable):
            return self._metric(spec, label, period_label, None, outcome.reason, assumption)
        value = float(outcome)
        if not math.isfinite(value):
            return self._metric(
                spec,
                label,
                period_label,
                None,
                self.copy.reason("not_finite"),
                assumption,
            )
        formatted = format_metric(
            spec.unit,
            value,
            currency_symbol=self.context.currency_symbol,
            change=spec.change,
        )
        return Metric(
            id=spec.id,
            key=spec.key,
            label=label,
            value=value,
            unit=spec.unit,
            period_label=period_label,
            status="ok",
            reason=None,
            kind=spec.kind,
            assumption=assumption,
            display=formatted.display,
            direction=formatted.direction,
        )

    def _metric(
        self,
        spec: MetricSpec,
        label: str,
        period_label: str,
        value: float | None,
        reason: str | None,
        assumption: str | None,
    ) -> Metric:
        return Metric(
            id=spec.id,
            key=spec.key,
            label=label,
            value=value,
            unit=spec.unit,
            period_label=period_label,
            status="ok" if value is not None else "not_available",
            reason=reason,
            kind=spec.kind,
            assumption=assumption,
            display=None,
            direction=None,
        )


def _count(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else str(value)


def compute_metrics(
    financials: Financials,
    context: BusinessContext,
    *,
    settings: MetricSettings | None = None,
    copy: MetricCopy | None = None,
) -> MetricSet:
    """Compute every catalog metric. The set always has every ID, in catalog order."""
    engine = _Engine(
        financials,
        context,
        settings or load_metric_settings(context.segment),
        copy or load_metric_copy(),
    )
    metrics: dict[str, Metric] = {}
    for spec in CATALOG:
        metrics[spec.id] = engine.build(spec, engine.evaluate(spec))
    return MetricSet(metrics=metrics)


__all__ = ["BY_KEY", "CATALOG", "compute_metrics"]
