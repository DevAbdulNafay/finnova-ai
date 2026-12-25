"""Build small CSV and XLSX uploads in memory for the ingest tests.

Nothing here touches the data directory: every fixture is built from strings so a
test can say exactly which header, row or cell it is about. The real files in
``data/`` are used by the manifest and synthetic tests.
"""

from __future__ import annotations

import json
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook

from client_translator.ingest.sources import Files, SourceFile

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
INVALID = DATA / "invalid"
SYNTHETIC = DATA / "synthetic"
MANIFEST = json.loads((INVALID / "manifest.json").read_text(encoding="utf-8"))
CASES: list[dict[str, object]] = MANIFEST["cases"]

PNL_CATEGORIES = (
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
BS_CATEGORIES = (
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


def month_range(count: int = 12, start: tuple[int, int] = (2025, 11)) -> list[str]:
    """Return ``count`` consecutive ``YYYY-MM`` names starting at ``start``."""
    year, month = start
    names: list[str] = []
    for _ in range(count):
        names.append(f"{year:04d}-{month:02d}")
        month += 1
        if month == 13:
            year, month = year + 1, 1
    return names


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def raw_csv(header: list[str], rows: list[list[object]]) -> bytes:
    """Build CSV bytes from an explicit header and explicit rows."""
    lines = [",".join(header)]
    lines.extend(",".join(_text(cell) for cell in row) for row in rows)
    return ("\n".join(lines) + "\n").encode()


def csv_source(
    months: list[str],
    rows: list[tuple[str, str | None, list[object]]],
    *,
    account: bool = True,
    name: str = "table.csv",
) -> SourceFile:
    header = ["category"] + (["account"] if account else []) + list(months)
    body: list[list[object]] = []
    for category, label, values in rows:
        if len(values) != len(months):
            raise AssertionError(
                f"row {category!r} has {len(values)} values for {len(months)} months"
            )
        body.append([category] + ([label or ""] if account else []) + list(values))
    return SourceFile.from_bytes(name, raw_csv(header, body))


def valid_pnl_rows(months: list[str]) -> list[tuple[str, str | None, list[object]]]:
    count = len(months)
    return [
        ("revenue", "Sales", [1000.0] * count),
        ("cogs", "Stock", [500.0] * count),
        ("payroll", "Wages", [200.0] * count),
    ]


def valid_bs_rows(months: list[str]) -> list[tuple[str, str | None, list[object]]]:
    count = len(months)
    return [
        ("cash", "Bank", [1000.0] * count),
        ("equity", "Owner", [1000.0] * count),
    ]


def files(
    *,
    pnl_months: list[str],
    pnl_rows: list[tuple[str, str | None, list[object]]] | None = None,
    bs_months: list[str] | None = None,
    bs_rows: list[tuple[str, str | None, list[object]]] | None = None,
    account: bool = True,
) -> Files:
    """A CSV pair, clean by default, with rows that can be overridden."""
    balance_months = list(bs_months) if bs_months is not None else list(pnl_months)
    return Files(
        pnl=csv_source(
            list(pnl_months),
            list(pnl_rows) if pnl_rows is not None else valid_pnl_rows(pnl_months),
            account=account,
        ),
        balance_sheet=csv_source(
            balance_months,
            list(bs_rows) if bs_rows is not None else valid_bs_rows(balance_months),
            account=account,
        ),
    )


def clean_files(count: int = 12, start: tuple[int, int] = (2025, 11)) -> Files:
    return files(pnl_months=month_range(count, start))


def workbook_source(
    sheets: dict[str, tuple[list[str], list[list[object]]]],
    *,
    name: str = "book.xlsx",
) -> SourceFile:
    workbook = Workbook()
    workbook.remove(workbook.active)
    for title, (header, rows) in sheets.items():
        sheet = workbook.create_sheet(title)
        sheet.append(header)
        for row in rows:
            sheet.append(row)
    buffer = BytesIO()
    workbook.save(buffer)
    return SourceFile.from_bytes(name, buffer.getvalue())


def workbook_files(
    months: list[str] | None = None,
    *,
    pnl_title: str = "P&L",
    bs_title: str = "Balance Sheet",
    pnl_rows: list[tuple[str, str | None, list[object]]] | None = None,
    bs_rows: list[tuple[str, str | None, list[object]]] | None = None,
) -> Files:
    names = list(months) if months is not None else month_range()
    pnl = list(pnl_rows) if pnl_rows is not None else valid_pnl_rows(names)
    bs = list(bs_rows) if bs_rows is not None else valid_bs_rows(names)
    header = ["category", "account", *names]
    return Files(
        workbook=workbook_source(
            {
                pnl_title: (
                    header,
                    [[category, label or "", *values] for category, label, values in pnl],
                ),
                bs_title: (
                    header,
                    [[category, label or "", *values] for category, label, values in bs],
                ),
            }
        )
    )


def manifest_files(case: dict[str, object]) -> Files:
    pnl = INVALID / str(case["pnl"])
    balance = INVALID / str(case["balance_sheet"])
    return Files(
        pnl=SourceFile.from_path(pnl),
        balance_sheet=SourceFile.from_path(balance),
    )


def csv_rows(path: Path) -> list[list[str]]:
    import csv

    with path.open(newline="", encoding="utf-8-sig") as handle:
        return list(csv.reader(handle))
