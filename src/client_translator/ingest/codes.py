"""Codes, levels and issue construction for ingest validation."""

from __future__ import annotations

from typing import Any

from client_translator.schema import ValidationIssue, ValidationLevel

from .messages import render

PNL = "pnl"
BALANCE_SHEET = "balance_sheet"

CODE_ORDER: tuple[str, ...] = (
    "E101",
    "E102",
    "E103",
    "E104",
    "E105",
    "E106",
    "E107",
    "E108",
    "W201",
    "W202",
    "W203",
    "W204",
    "W205",
    "W206",
)


def table_label(sheet: str | None) -> str:
    return "P&L" if sheet == PNL else "Balance Sheet"


def level_for(code: str) -> ValidationLevel:
    return "error" if code.startswith("E") else "warning"


def make_issue(
    code: str,
    template: str,
    *,
    sheet: str | None = None,
    row: int | None = None,
    column: int | None = None,
    **fields: Any,
) -> ValidationIssue:
    values: dict[str, Any] = dict(fields)
    if sheet is not None:
        values.setdefault("table", table_label(sheet))
    if row is not None:
        values["row"] = row
    if column is not None:
        values["column"] = column
    return ValidationIssue(
        code=code,
        level=level_for(code),
        message=render(template, **values),
        sheet=sheet,  # type: ignore[arg-type]
        row=row,
        column=column,
    )


def sort_issues(issues: list[ValidationIssue]) -> list[ValidationIssue]:
    return sorted(
        issues,
        key=lambda issue: (
            issue.code,
            _sheet_rank(issue.sheet),
            issue.row or 0,
            issue.column or 0,
        ),
    )


def _sheet_rank(sheet: str | None) -> int:
    """P&L and cross-table issues first, then the Balance Sheet."""
    return 1 if sheet == BALANCE_SHEET else 0
