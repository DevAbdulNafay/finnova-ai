"""Generate the seeded synthetic businesses used by the demo and the evaluation.

Source of truth: docs/DATA_AND_EVAL.md section 1.

The generator is deterministic (SEED = 2026) and the balance sheet balances by
construction: cash is the residual from the accounting identity, so every month
satisfies assets == liabilities + equity exactly. Money is whole USD integers.

Output layout (relative to --out, default <repo>/data):

    synthetic/<slug>/pnl.csv
    synthetic/<slug>/balance_sheet.csv
    synthetic/<slug>/<slug>.xlsx
    synthetic/<slug>/ground_truth.json
    templates/financials_template.xlsx
    invalid/<case>_pnl.csv, <case>_balance_sheet.csv, manifest.json

Run:  uv run python scripts/generate_synthetic.py
"""

from __future__ import annotations

import argparse
import calendar
import csv
import json
import random
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

SEED = 2026

MONTHS: tuple[tuple[int, int], ...] = (
    (2025, 11),
    (2025, 12),
    (2026, 1),
    (2026, 2),
    (2026, 3),
    (2026, 4),
    (2026, 5),
    (2026, 6),
    (2026, 7),
    (2026, 8),
    (2026, 9),
    (2026, 10),
)
MONTH_LABELS: tuple[str, ...] = tuple(f"{year}-{month:02d}" for year, month in MONTHS)
MONTH_DAYS: tuple[int, ...] = tuple(calendar.monthrange(year, month)[1] for year, month in MONTHS)

PNL_CATEGORIES: tuple[str, ...] = (
    "revenue",
    "other_income",
    "cogs",
    "payroll",
    "rent",
    "marketing",
    "utilities",
    "other_opex",
    "depreciation",
    "interest",
    "tax",
)

BS_CATEGORIES: tuple[str, ...] = (
    "cash",
    "accounts_receivable",
    "inventory",
    "other_current_assets",
    "fixed_assets",
    "accounts_payable",
    "short_term_debt",
    "other_current_liabilities",
    "long_term_debt",
    "equity",
)

BS_LABELS: dict[str, str] = {
    "cash": "Cash and bank",
    "accounts_receivable": "Accounts receivable",
    "inventory": "Inventory",
    "other_current_assets": "Prepayments and deposits",
    "fixed_assets": "Fixed assets",
    "accounts_payable": "Accounts payable",
    "short_term_debt": "Short-term debt",
    "other_current_liabilities": "Accruals",
    "long_term_debt": "Long-term debt",
    "equity": "Owner's equity",
}

PNL_LABELS: dict[str, dict[str, str]] = {
    "greenleaf_grocer": {
        "other_income": "Other income",
        "cogs": "Wholesale stock",
        "payroll": "Store wages",
        "rent": "Shop lease",
        "marketing": "Local advertising",
        "utilities": "Utilities",
        "other_opex": "Insurance and admin",
        "depreciation": "Equipment depreciation",
        "interest": "Loan interest",
        "tax": "Income tax",
    },
    "needle_and_thread_boutique": {
        "other_income": "Other income",
        "cogs": "Fabric and stock",
        "payroll": "Shop wages",
        "rent": "Shop lease",
        "marketing": "Marketing",
        "utilities": "Utilities",
        "other_opex": "Insurance and admin",
        "depreciation": "Fixtures depreciation",
        "interest": "Loan interest",
        "tax": "Income tax",
    },
    "ridgeline_contracting": {
        "other_income": "Other income",
        "cogs": "Materials and subcontractors",
        "payroll": "Crew wages",
        "rent": "Yard and office rent",
        "marketing": "Marketing",
        "utilities": "Utilities",
        "other_opex": "Equipment and admin",
        "depreciation": "Equipment depreciation",
        "interest": "Credit line interest",
        "tax": "Income tax",
    },
}

# Revenue may be split across several account rows; ingest sums them.
REVENUE_SPLITS: dict[str, tuple[tuple[str, float], ...]] = {
    "greenleaf_grocer": (("Shop sales", 0.7), ("Online sales", 0.3)),
    "needle_and_thread_boutique": (("Boutique sales", 1.0),),
    "ridgeline_contracting": (("Contract billings", 1.0),),
}

FIXED_TIMESTAMP = datetime(2026, 1, 1, 0, 0, 0)
HEADER_FILL = PatternFill("solid", fgColor="E8EEF4")


@dataclass(frozen=True)
class BusinessSpec:
    """Parameters for one synthetic business.

    Every value has a default so the spec can be written with keywords only.
    """

    slug: str
    name: str
    segment: str
    required: tuple[str, ...]
    allowed_extra: tuple[str, ...]
    notes: str
    revenue_start: int = 0
    revenue_growth: float = 0.0
    revenue_noise: float = 0.02
    seasonal: dict[tuple[int, int], float] = field(default_factory=dict)
    cogs_ratio: float | None = None
    cogs_ratio_jitter: float | None = None
    gm_start: float | None = None
    gm_end: float | None = None
    payroll_start: int = 0
    payroll_growth: float = 0.0
    rent: int = 0
    rent_after_step: int | None = None
    rent_step_index: int = 99
    marketing_start: int = 0
    marketing_end: int | None = None
    utilities: int = 0
    other_opex: int = 0
    depreciation: int = 0
    interest: int = 0
    ar_days: float = 0.0
    ar_days_end: float | None = None
    ap_days: float = 0.0
    ap_days_end: float | None = None
    inventory_days: float = 0.0
    inventory_days_end: float | None = None
    owner_draws: int = 0
    debt_repayment: int = 0
    opening_cash: int = 0
    opening_fixed_assets: int = 0
    opening_long_term_debt: int = 0
    short_term_debt: int = 0
    short_term_debt_end: int | None = None
    other_current_assets: int = 0
    other_current_liabilities: int = 0


@dataclass
class Row:
    category: str
    account: str
    values: list[int | str]


@dataclass
class Table:
    months: list[str]
    rows: list[Row]


@dataclass
class InvalidCase:
    name: str
    pnl: Table
    balance_sheet: Table
    expected_codes: list[str]
    secondary_codes: list[str]
    description: str


GREENLEAF = BusinessSpec(
    slug="greenleaf_grocer",
    name="Greenleaf Grocer",
    segment="retail",
    required=("inventory_piling", "expense_outgrowing_revenue:rent", "growth_eating_cash"),
    allowed_extra=(
        "net_margin_slide",
        "cash_cover_low",
        "cash_falling_projection",
        "margin_steady",
        "rent_heavy",
        "sales_growing_healthily",
    ),
    notes=(
        "Stock days rise from 22 to 44 while sales grow, and rent steps up 60% in month 7. "
        "The stock build, owner draws and debt repayment turn the last-quarter cash change "
        "negative."
    ),
    revenue_start=80_000,
    revenue_growth=0.012,
    revenue_noise=0.02,
    seasonal={(2025, 11): 1.05, (2025, 12): 1.15, (2026, 1): 0.92},
    cogs_ratio=0.72,
    cogs_ratio_jitter=0.005,
    payroll_start=11_500,
    payroll_growth=0.004,
    rent=4_500,
    rent_after_step=7_200,
    rent_step_index=6,
    marketing_start=800,
    utilities=1_700,
    other_opex=2_400,
    depreciation=600,
    interest=250,
    ar_days=2,
    ap_days=18,
    inventory_days=22,
    inventory_days_end=44,
    owner_draws=4_000,
    debt_repayment=1_000,
    opening_cash=110_000,
    opening_fixed_assets=45_000,
    opening_long_term_debt=20_000,
    short_term_debt=0,
    other_current_assets=2_500,
    other_current_liabilities=1_800,
)

NEEDLE = BusinessSpec(
    slug="needle_and_thread_boutique",
    name="Needle and Thread Boutique",
    segment="retail",
    required=("margin_slide", "expense_outgrowing_revenue:marketing"),
    allowed_extra=("net_margin_slide", "cash_cushion_healthy"),
    notes=(
        "Gross margin slides from 58% to 49% while marketing rises from $1,500 to $3,900 a "
        "month. Cash cover stays above 12 weeks."
    ),
    revenue_start=36_000,
    revenue_growth=0.003,
    revenue_noise=0.02,
    seasonal={(2025, 11): 1.10, (2025, 12): 1.35, (2026, 1): 0.80, (2026, 2): 0.85},
    gm_start=0.58,
    gm_end=0.49,
    payroll_start=7_500,
    rent=3_200,
    marketing_start=1_500,
    marketing_end=3_900,
    utilities=600,
    other_opex=1_800,
    depreciation=350,
    ar_days=1,
    ap_days=25,
    inventory_days=70,
    owner_draws=600,
    opening_cash=90_000,
    opening_fixed_assets=28_000,
    other_current_assets=1_500,
    other_current_liabilities=1_200,
)

RIDGELINE = BusinessSpec(
    slug="ridgeline_contracting",
    name="Ridgeline Contracting",
    segment="generic",
    required=(
        "receivables_stretching",
        "cash_cover_low",
        "cash_falling_projection",
        "growth_eating_cash",
    ),
    allowed_extra=(
        "liquidity_tight",
        "net_margin_slide",
        "sales_growing_healthily",
        "margin_steady",
    ),
    notes=(
        "Receivable days stretch from 38 to 63 as sales grow, and the credit line rises from "
        "$20,000 to $55,000. Cash cover falls below 4 weeks and the simple trend projection "
        "goes negative in month 3."
    ),
    revenue_start=120_000,
    revenue_growth=0.008,
    revenue_noise=0.18,
    cogs_ratio=0.62,
    payroll_start=28_000,
    payroll_growth=0.006,
    rent=4_000,
    marketing_start=1_200,
    utilities=1_500,
    other_opex=9_000,
    depreciation=500,
    ar_days=38,
    ar_days_end=63,
    ap_days=30,
    ap_days_end=35,
    inventory_days=0,
    owner_draws=3_000,
    opening_cash=80_000,
    opening_fixed_assets=35_000,
    short_term_debt=20_000,
    short_term_debt_end=55_000,
    other_current_assets=3_000,
    other_current_liabilities=5_000,
)

BUSINESSES: tuple[BusinessSpec, ...] = (GREENLEAF, NEEDLE, RIDGELINE)


def _uniform(rng: random.Random, spread: float) -> float:
    return rng.uniform(1 - spread, 1 + spread)


def days_at(spec: BusinessSpec, key: str, index: int) -> float:
    """Target days for ``key`` ("ar", "ap" or "inventory") at month ``index``."""

    start = float(getattr(spec, f"{key}_days"))
    end = getattr(spec, f"{key}_days_end")
    if end is None:
        return start
    return start + (float(end) - start) * index / (len(MONTHS) - 1)


def trailing_window(index: int) -> range:
    """The current month plus the two before it (what the metrics engine calls L3M)."""

    return range(max(0, index - 2), index + 1)


def _avg_daily(values: Sequence[int], index: int) -> float:
    window = trailing_window(index)
    return sum(values[i] for i in window) / sum(MONTH_DAYS[i] for i in window)


def build_pnl(spec: BusinessSpec, rng: random.Random) -> dict[str, list[int]]:
    """Build the P&L. Random draws happen in a fixed order for reproducibility."""

    n = len(MONTHS)
    revenue: list[int] = []
    cogs: list[int] = []
    payroll: list[int] = []
    rent: list[int] = []
    marketing: list[int] = []
    utilities: list[int] = []
    other_opex: list[int] = []

    for index in range(n):
        season = spec.seasonal.get(MONTHS[index], 1.0)
        revenue_value = (
            spec.revenue_start
            * (1 + spec.revenue_growth) ** index
            * season
            * _uniform(rng, spec.revenue_noise)
        )

        if spec.gm_start is not None:
            assert spec.gm_end is not None
            margin = spec.gm_start + (spec.gm_end - spec.gm_start) * index / (n - 1)
            cogs_value = revenue_value * (1 - margin) * _uniform(rng, 0.02)
        elif spec.cogs_ratio_jitter is not None:
            assert spec.cogs_ratio is not None
            jitter = rng.uniform(-spec.cogs_ratio_jitter, spec.cogs_ratio_jitter)
            cogs_value = revenue_value * (spec.cogs_ratio + jitter)
        else:
            assert spec.cogs_ratio is not None
            cogs_value = revenue_value * spec.cogs_ratio * _uniform(rng, 0.02)

        revenue.append(round(revenue_value))
        cogs.append(round(cogs_value))
        payroll.append(
            round(spec.payroll_start * (1 + spec.payroll_growth) ** index * _uniform(rng, 0.02))
        )
        rent_base = (
            spec.rent if index < spec.rent_step_index else (spec.rent_after_step or spec.rent)
        )
        rent.append(round(rent_base * _uniform(rng, 0.02)))

        marketing_base = spec.marketing_start
        if spec.marketing_end is not None:
            marketing_base = spec.marketing_start + (
                spec.marketing_end - spec.marketing_start
            ) * index / (n - 1)
        marketing.append(round(marketing_base * _uniform(rng, 0.02)))
        utilities.append(round(spec.utilities * _uniform(rng, 0.02)))
        other_opex.append(round(spec.other_opex * _uniform(rng, 0.02)))

    return {
        "revenue": revenue,
        "other_income": [0] * n,
        "cogs": cogs,
        "payroll": payroll,
        "rent": rent,
        "marketing": marketing,
        "utilities": utilities,
        "other_opex": other_opex,
        "depreciation": [spec.depreciation] * n,
        "interest": [spec.interest] * n,
        "tax": [0] * n,
    }


def build_balance_sheet(spec: BusinessSpec, pnl: dict[str, list[int]]) -> dict[str, list[int]]:
    """Build the balance sheet with cash as the balancing item.

    Opening equity is the plug that makes the opening identity hold; after that,
    the recurrences in docs/DATA_AND_EVAL.md section 1 keep every month balanced.
    """

    n = len(MONTHS)
    revenue = pnl["revenue"]
    cogs = pnl["cogs"]
    depreciation = pnl["depreciation"]

    ar = [round(days_at(spec, "ar", i) * _avg_daily(revenue, i)) for i in range(n)]
    inventory = [round(days_at(spec, "inventory", i) * _avg_daily(cogs, i)) for i in range(n)]
    ap = [round(days_at(spec, "ap", i) * _avg_daily(cogs, i)) for i in range(n)]

    ar_open = round(days_at(spec, "ar", 0) * revenue[0] / MONTH_DAYS[0])
    inventory_open = round(days_at(spec, "inventory", 0) * cogs[0] / MONTH_DAYS[0])
    ap_open = round(days_at(spec, "ap", 0) * cogs[0] / MONTH_DAYS[0])

    if spec.short_term_debt_end is not None:
        short_term_debt = [
            round(
                spec.short_term_debt
                + (spec.short_term_debt_end - spec.short_term_debt) * i / (n - 1)
            )
            for i in range(n)
        ]
    else:
        short_term_debt = [spec.short_term_debt] * n

    net_profit = [
        revenue[i]
        + pnl["other_income"][i]
        - cogs[i]
        - pnl["payroll"][i]
        - pnl["rent"][i]
        - pnl["marketing"][i]
        - pnl["utilities"][i]
        - pnl["other_opex"][i]
        - depreciation[i]
        - pnl["interest"][i]
        - pnl["tax"][i]
        for i in range(n)
    ]

    opening_assets = (
        spec.opening_cash
        + ar_open
        + inventory_open
        + spec.other_current_assets
        + spec.opening_fixed_assets
    )
    opening_claims = (
        ap_open
        + spec.short_term_debt
        + spec.other_current_liabilities
        + spec.opening_long_term_debt
    )

    cash_value = spec.opening_cash
    equity_value = opening_assets - opening_claims
    fixed_assets_value = spec.opening_fixed_assets
    long_term_debt_value = spec.opening_long_term_debt
    previous_ar, previous_inventory, previous_ap = ar_open, inventory_open, ap_open
    previous_short_term_debt = spec.short_term_debt

    cash: list[int] = []
    equity: list[int] = []
    fixed_assets: list[int] = []
    long_term_debt: list[int] = []

    for i in range(n):
        cash_value = (
            cash_value
            + net_profit[i]
            + depreciation[i]
            - (ar[i] - previous_ar)
            - (inventory[i] - previous_inventory)
            + (ap[i] - previous_ap)
            + (short_term_debt[i] - previous_short_term_debt)
            - spec.debt_repayment
            - spec.owner_draws
        )
        equity_value = equity_value + net_profit[i] - spec.owner_draws
        fixed_assets_value = fixed_assets_value - depreciation[i]
        long_term_debt_value = long_term_debt_value - spec.debt_repayment

        cash.append(cash_value)
        equity.append(equity_value)
        fixed_assets.append(fixed_assets_value)
        long_term_debt.append(long_term_debt_value)

        previous_ar, previous_inventory, previous_ap = ar[i], inventory[i], ap[i]
        previous_short_term_debt = short_term_debt[i]

    return {
        "cash": cash,
        "accounts_receivable": ar,
        "inventory": inventory,
        "other_current_assets": [spec.other_current_assets] * n,
        "fixed_assets": fixed_assets,
        "accounts_payable": ap,
        "short_term_debt": short_term_debt,
        "other_current_liabilities": [spec.other_current_liabilities] * n,
        "long_term_debt": long_term_debt,
        "equity": equity,
    }


def _check_balance(spec: BusinessSpec, bs: dict[str, list[int]]) -> None:
    for index, label in enumerate(MONTH_LABELS):
        assets = (
            bs["cash"][index]
            + bs["accounts_receivable"][index]
            + bs["inventory"][index]
            + bs["other_current_assets"][index]
            + bs["fixed_assets"][index]
        )
        claims = (
            bs["accounts_payable"][index]
            + bs["short_term_debt"][index]
            + bs["other_current_liabilities"][index]
            + bs["long_term_debt"][index]
            + bs["equity"][index]
        )
        if assets != claims:
            raise ValueError(
                f"{spec.slug} {label}: assets {assets} != liabilities + equity {claims}"
            )
    if min(bs["cash"]) <= 0:
        raise ValueError(f"{spec.slug}: cash must stay positive")
    if min(bs["equity"]) <= 0:
        raise ValueError(f"{spec.slug}: equity must stay positive")


def pnl_table(spec: BusinessSpec, pnl: dict[str, list[int]]) -> Table:
    rows: list[Row] = []
    for category in PNL_CATEGORIES:
        if category == "revenue":
            splits = REVENUE_SPLITS[spec.slug]
            values = pnl["revenue"]
            remaining = list(values)
            for label, fraction in splits[:-1]:
                part = [round(value * fraction) for value in values]
                rows.append(Row(category, label, part))
                remaining = [value - share for value, share in zip(remaining, part, strict=True)]
            rows.append(Row(category, splits[-1][0], remaining))
        else:
            rows.append(Row(category, PNL_LABELS[spec.slug][category], list(pnl[category])))
    return Table(list(MONTH_LABELS), rows)


def bs_table(spec: BusinessSpec, bs: dict[str, list[int]]) -> Table:
    return Table(
        list(MONTH_LABELS),
        [Row(category, BS_LABELS[category], list(bs[category])) for category in BS_CATEGORIES],
    )


def write_table(path: Path, table: Table) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["category", "account", *table.months])
        for row in table.rows:
            writer.writerow([row.category, row.account, *row.values])


def _fill_sheet(worksheet, table: Table) -> None:  # type: ignore[no-untyped-def]
    worksheet.append(["category", "account", *table.months])
    for cell in worksheet[1]:
        cell.font = Font(bold=True)
        cell.fill = HEADER_FILL
    for row in table.rows:
        worksheet.append([row.category, row.account, *row.values])
    worksheet.freeze_panes = "C2"
    worksheet.column_dimensions["A"].width = 24
    worksheet.column_dimensions["B"].width = 30
    for index in range(len(table.months)):
        worksheet.column_dimensions[get_column_letter(3 + index)].width = 11
    for row_index in range(2, len(table.rows) + 2):
        for column_index in range(3, 3 + len(table.months)):
            cell = worksheet.cell(row=row_index, column=column_index)
            if isinstance(cell.value, int):
                cell.number_format = "#,##0"


def _new_workbook(title: str) -> Workbook:
    workbook = Workbook()
    workbook.properties.creator = "client-translator"
    workbook.properties.title = title
    workbook.properties.created = FIXED_TIMESTAMP
    workbook.properties.modified = FIXED_TIMESTAMP
    return workbook


def write_workbook(path: Path, pnl: Table, bs: Table) -> None:
    workbook = _new_workbook("Synthetic financials")
    pnl_sheet = workbook.active
    pnl_sheet.title = "P&L"
    _fill_sheet(pnl_sheet, pnl)
    bs_sheet = workbook.create_sheet("Balance Sheet")
    _fill_sheet(bs_sheet, bs)
    workbook.save(path)


def write_template(path: Path) -> None:
    workbook = _new_workbook("Financials template")
    for sheet_name, categories in (("P&L", PNL_CATEGORIES), ("Balance Sheet", BS_CATEGORIES)):
        if sheet_name == "P&L":
            worksheet = workbook.active
            worksheet.title = sheet_name
        else:
            worksheet = workbook.create_sheet(sheet_name)
        worksheet.append(["category", "account", *MONTH_LABELS])
        for cell in worksheet[1]:
            cell.font = Font(bold=True)
            cell.fill = HEADER_FILL
        for category in categories:
            worksheet.append([category, None, *([None] * len(MONTH_LABELS))])
        worksheet.freeze_panes = "C2"
        worksheet.column_dimensions["A"].width = 24
        worksheet.column_dimensions["B"].width = 30
        for index in range(len(MONTH_LABELS)):
            worksheet.column_dimensions[get_column_letter(3 + index)].width = 11
    workbook.save(path)


def ground_truth(spec: BusinessSpec) -> dict[str, object]:
    return {
        "business": spec.slug,
        "required": list(spec.required),
        "allowed_extra": list(spec.allowed_extra),
        "notes": spec.notes,
    }


def clone_table(table: Table) -> Table:
    return Table(
        list(table.months),
        [Row(row.category, row.account, list(row.values)) for row in table.rows],
    )


def without_month(table: Table, index: int) -> Table:
    return Table(
        [month for position, month in enumerate(table.months) if position != index],
        [
            Row(
                row.category,
                row.account,
                [value for position, value in enumerate(row.values) if position != index],
            )
            for row in table.rows
        ],
    )


def duplicate_month(table: Table, index: int) -> Table:
    months = list(table.months)
    months.insert(index, months[index])
    return Table(
        months,
        [
            Row(
                row.category,
                row.account,
                row.values[:index] + [row.values[index]] + row.values[index:],
            )
            for row in table.rows
        ],
    )


def truncate(table: Table, count: int) -> Table:
    return Table(
        table.months[:count],
        [Row(row.category, row.account, row.values[:count]) for row in table.rows],
    )


def rename_month(table: Table, index: int, label: str) -> Table:
    months = list(table.months)
    months[index] = label
    return Table(months, [Row(row.category, row.account, list(row.values)) for row in table.rows])


def relabel_months(table: Table, months: Sequence[str]) -> Table:
    return Table(
        list(months),
        [Row(row.category, row.account, list(row.values)) for row in table.rows],
    )


def _first_row(table: Table, category: str) -> Row:
    for row in table.rows:
        if row.category == category:
            return row
    raise KeyError(category)


def invalid_cases(base_pnl: Table, base_bs: Table) -> list[InvalidCase]:
    cases: list[InvalidCase] = []

    cases.append(
        InvalidCase(
            "e102_bad_month_header",
            rename_month(base_pnl, 0, "Nov-2025"),
            rename_month(base_bs, 0, "Nov-2025"),
            ["E102"],
            [],
            "A month column is not YYYY-MM.",
        )
    )
    cases.append(
        InvalidCase(
            "e103_missing_month",
            without_month(base_pnl, 5),
            without_month(base_bs, 5),
            ["E103"],
            [],
            "One month column is missing, so the months are not contiguous.",
        )
    )
    cases.append(
        InvalidCase(
            "e103_duplicate_month",
            duplicate_month(base_pnl, 5),
            duplicate_month(base_bs, 5),
            ["E103"],
            [],
            "One month column is duplicated.",
        )
    )
    cases.append(
        InvalidCase(
            "e104_five_months",
            truncate(base_pnl, 5),
            truncate(base_bs, 5),
            ["E104"],
            ["W202", "W206"],
            "Only five usable months.",
        )
    )

    unknown_category = clone_table(base_pnl)
    unknown_category.rows.append(
        Row("advertising", "Advertising", [100] * len(unknown_category.months))
    )
    cases.append(
        InvalidCase(
            "e105_unknown_category",
            unknown_category,
            clone_table(base_bs),
            ["E105"],
            [],
            "The P&L contains a category that is not in the taxonomy.",
        )
    )

    text_cell = clone_table(base_pnl)
    _first_row(text_cell, "revenue").values[5] = "n/a"
    cases.append(
        InvalidCase(
            "e106_text_in_number",
            text_cell,
            clone_table(base_bs),
            ["E106"],
            [],
            "A numeric cell contains text.",
        )
    )

    no_revenue = clone_table(base_pnl)
    no_revenue.rows = [row for row in no_revenue.rows if row.category != "revenue"]
    cases.append(
        InvalidCase(
            "e107_no_revenue",
            no_revenue,
            clone_table(base_bs),
            ["E107"],
            [],
            "The P&L has no revenue rows.",
        )
    )

    shifted_months = [f"2026-{month:02d}" for month in range(7, 13)] + [
        f"2027-{month:02d}" for month in range(1, 7)
    ]
    cases.append(
        InvalidCase(
            "e108_mismatched_months",
            clone_table(base_pnl),
            relabel_months(base_bs, shifted_months),
            ["E108"],
            ["W206"],
            "The P&L and balance sheet share only four months.",
        )
    )

    unbalanced = clone_table(base_bs)
    _first_row(unbalanced, "cash").values[5] += 10_000
    cases.append(
        InvalidCase(
            "w201_unbalanced",
            clone_table(base_pnl),
            unbalanced,
            ["W201"],
            [],
            "The balance sheet does not balance in one month.",
        )
    )
    cases.append(
        InvalidCase(
            "w202_ten_months",
            truncate(base_pnl, 10),
            truncate(base_bs, 10),
            ["W202"],
            [],
            "Ten months of data; trend metrics are less reliable.",
        )
    )

    negative = clone_table(base_pnl)
    _first_row(negative, "marketing").values[3] = -500
    cases.append(
        InvalidCase(
            "w203_negative_value",
            negative,
            clone_table(base_bs),
            ["W203"],
            [],
            "A P&L category contains a negative value.",
        )
    )

    blank_row = clone_table(base_pnl)
    _first_row(blank_row, "other_income").values = [""] * len(blank_row.months)
    cases.append(
        InvalidCase(
            "w204_blank_row",
            blank_row,
            clone_table(base_bs),
            ["W204"],
            [],
            "A category row is blank for all months.",
        )
    )

    zero_revenue = clone_table(base_pnl)
    for row in zero_revenue.rows:
        if row.category == "revenue":
            row.values[7] = 0
    cases.append(
        InvalidCase(
            "w205_zero_revenue",
            zero_revenue,
            clone_table(base_bs),
            ["W205"],
            [],
            "Revenue is zero in one month.",
        )
    )
    cases.append(
        InvalidCase(
            "w206_eight_months",
            truncate(base_pnl, 8),
            truncate(base_bs, 8),
            ["W206"],
            ["W202"],
            "Eight months of data; vs-start metrics are unavailable.",
        )
    )

    return cases


def write_invalid(directory: Path, base_pnl: Table, base_bs: Table) -> None:
    manifest: dict[str, list[dict[str, object]]] = {"cases": []}
    for case in invalid_cases(base_pnl, base_bs):
        pnl_name = f"{case.name}_pnl.csv"
        bs_name = f"{case.name}_balance_sheet.csv"
        write_table(directory / pnl_name, case.pnl)
        write_table(directory / bs_name, case.balance_sheet)
        manifest["cases"].append(
            {
                "case": case.name,
                "pnl": pnl_name,
                "balance_sheet": bs_name,
                "expected_codes": case.expected_codes,
                "secondary_codes": case.secondary_codes,
                "description": case.description,
            }
        )
    (directory / "manifest.json").write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def generate_all(out: Path) -> None:
    """Write every generated file under ``out`` (the repo's data/ by default)."""

    out = Path(out)
    synthetic_dir = out / "synthetic"
    template_dir = out / "templates"
    invalid_dir = out / "invalid"
    for directory in (synthetic_dir, template_dir, invalid_dir):
        directory.mkdir(parents=True, exist_ok=True)

    base_pnl: Table | None = None
    base_bs: Table | None = None

    for spec in BUSINESSES:
        rng = random.Random(SEED)
        pnl = build_pnl(spec, rng)
        bs = build_balance_sheet(spec, pnl)
        _check_balance(spec, bs)

        pnl_data = pnl_table(spec, pnl)
        bs_data = bs_table(spec, bs)
        business_dir = synthetic_dir / spec.slug
        business_dir.mkdir(parents=True, exist_ok=True)
        write_table(business_dir / "pnl.csv", pnl_data)
        write_table(business_dir / "balance_sheet.csv", bs_data)
        write_workbook(business_dir / f"{spec.slug}.xlsx", pnl_data, bs_data)
        (business_dir / "ground_truth.json").write_text(
            json.dumps(ground_truth(spec), indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
            newline="\n",
        )

        if spec.slug == "greenleaf_grocer":
            base_pnl = pnl_data
            base_bs = bs_data

    if base_pnl is None or base_bs is None:
        raise RuntimeError("Greenleaf Grocer is required as the invalid-file base")

    write_template(template_dir / "financials_template.xlsx")
    write_invalid(invalid_dir, base_pnl, base_bs)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "data",
        help="Output directory (default: <repo>/data)",
    )
    args = parser.parse_args(argv)
    generate_all(args.out)
    print(f"Wrote synthetic data to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
