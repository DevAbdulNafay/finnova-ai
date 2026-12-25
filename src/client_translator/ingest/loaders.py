"""Read an upload into ``Financials`` and collect every validation issue.

``parse`` never raises for a problem with the data: it collects issues. ``load``
is the strict door (Financials or ``IngestError``) and ``check`` is the reporting
door that always returns a ``ValidationReport``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from client_translator.schema import Financials, ValidationIssue, ValidationReport

from . import codes
from .codes import BALANCE_SHEET as BS
from .codes import PNL
from .evidence import Evidence, TableFacts
from .readers import (
    BS_SHEET_NAMES,
    PNL_SHEET_NAMES,
    ReadError,
    Sheet,
    find_sheet,
    read_csv,
    read_workbook,
)
from .sources import Files
from .taxonomy import Taxonomy, load_taxonomy
from .validate import validate

NUMBER = re.compile(r"^[+-]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?$")
MONTH = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])$")
DATE_LIKE = re.compile(r"^\d{4}-(?:0[1-9]|1[0-2])-\d{2}(?:[ T].*)?$")


class IngestError(Exception):
    """The upload cannot be used. Carries the report; the message holds only counts."""

    def __init__(self, report: ValidationReport) -> None:
        self.report = report
        super().__init__(f"{len(report.errors)} validation error(s)")


@dataclass(frozen=True, slots=True)
class ParsedInput:
    report: ValidationReport
    financials: Financials | None
    evidence: Evidence


@dataclass(frozen=True, slots=True)
class _Table:
    data: dict[str, dict[str, float]]
    facts: TableFacts


def parse(files: Files, taxonomy: Taxonomy | None = None) -> ParsedInput:
    tax = taxonomy or load_taxonomy()
    issues: list[ValidationIssue] = []
    sheets: dict[str, Sheet | None] = {PNL: None, BS: None}

    if files.workbook is not None:
        try:
            book = read_workbook(files.workbook)
        except ReadError:
            issues.append(codes.make_issue("E101", "e101_unreadable_workbook"))
            return ParsedInput(ValidationReport(issues=codes.sort_issues(issues)), None, Evidence())
        sheets[PNL] = find_sheet(book, PNL_SHEET_NAMES)
        sheets[BS] = find_sheet(book, BS_SHEET_NAMES)
        for sheet in (PNL, BS):
            if sheets[sheet] is None:
                issues.append(codes.make_issue("E101", "e101_missing_sheet", sheet=sheet))
    else:
        for sheet, source in ((PNL, files.pnl), (BS, files.balance_sheet)):
            if source is None:
                issues.append(codes.make_issue("E101", "e101_missing_file", sheet=sheet))
                continue
            try:
                sheets[sheet] = read_csv(source)
            except ReadError:
                issues.append(codes.make_issue("E101", "e101_unreadable", sheet=sheet))

    tables: dict[str, _Table | None] = {}
    for sheet in (PNL, BS):
        current = sheets[sheet]
        if current is None:
            tables[sheet] = None
            continue
        table_issues, table = _parse_table(current, sheet, tax)
        issues.extend(table_issues)
        tables[sheet] = table

    evidence = Evidence(
        pnl=tables[PNL].facts if tables[PNL] is not None else TableFacts(),
        balance_sheet=tables[BS].facts if tables[BS] is not None else TableFacts(),
    )
    pnl_table = tables[PNL]
    balance_table = tables[BS]
    if issues or pnl_table is None or balance_table is None:
        return ParsedInput(ValidationReport(issues=codes.sort_issues(issues)), None, evidence)

    shared = set(balance_table.facts.months)
    months = [month for month in pnl_table.facts.months if month in shared]
    financials = Financials(
        pnl={
            category: {month: values[month] for month in months}
            for category, values in pnl_table.data.items()
        },
        bs={
            category: {month: values[month] for month in months}
            for category, values in balance_table.data.items()
        },
        months=months,
    )
    return ParsedInput(ValidationReport(), financials, evidence)


def load(files: Files) -> Financials:
    parsed = parse(files)
    if parsed.financials is None:
        raise IngestError(parsed.report)
    report = validate(parsed.financials, parsed.evidence)
    if not report.ok:
        raise IngestError(_merge(parsed.report, report))
    return parsed.financials


def check(files: Files) -> ValidationReport:
    parsed = parse(files)
    if parsed.financials is None:
        return ValidationReport(issues=codes.sort_issues(parsed.report.issues))
    return _merge(parsed.report, validate(parsed.financials, parsed.evidence))


def _merge(parsed: ValidationReport, validated: ValidationReport) -> ValidationReport:
    return ValidationReport(issues=codes.sort_issues([*parsed.issues, *validated.issues]))


def _parse_table(
    sheet: Sheet,
    role: str,
    tax: Taxonomy,
) -> tuple[list[ValidationIssue], _Table | None]:
    issues: list[ValidationIssue] = []
    header = sheet.header
    if not header or header[0] is None or _header_name(header[0]) != "category":
        issues.append(codes.make_issue("E102", "e102_no_category", sheet=role, row=1, column=1))
        return issues, None

    start = (
        2
        if len(header) > 1 and header[1] is not None and _header_name(header[1]) == "account"
        else 1
    )
    months: list[str] = []
    columns: list[int] = []
    for index in range(start, len(header)):
        cell = header[index]
        column = index + 1
        if cell is None:
            if _column_has_data(sheet, index):
                issues.append(
                    codes.make_issue("E102", "e102_bad_month", sheet=role, row=1, column=column)
                )
            continue
        month = _month_name(cell)
        if month is None:
            issues.append(
                codes.make_issue("E102", "e102_bad_month", sheet=role, row=1, column=column)
            )
            continue
        months.append(month)
        columns.append(column)

    if not months:
        issues.append(codes.make_issue("E102", "e102_no_months", sheet=role, row=1))
        return issues, None

    issues.extend(_month_sequence_issues(role, months, columns))
    data, facts = _read_rows(sheet, role, tax, months, columns, issues)
    return issues, _Table(data=data, facts=facts)


def _header_name(value: str) -> str:
    return " ".join(value.strip().lower().replace("_", " ").split())


def _month_name(value: str) -> str | None:
    text = value.strip()
    if MONTH.match(text):
        return text
    if DATE_LIKE.match(text):
        return text[:7]
    return None


def _month_number(name: str) -> int:
    return int(name[:4]) * 12 + int(name[5:7])


def _column_has_data(sheet: Sheet, index: int) -> bool:
    return any(index < len(row) and row[index] is not None for row in sheet.rows)


def _month_sequence_issues(
    role: str,
    months: list[str],
    columns: list[int],
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    seen: dict[str, int] = {}
    duplicated: set[str] = set()
    for month, column in zip(months, columns, strict=True):
        if month in seen:
            issues.append(
                codes.make_issue(
                    "E103",
                    "e103_duplicate",
                    sheet=role,
                    row=1,
                    column=column,
                    previous=seen[month],
                )
            )
            duplicated.add(month)
        else:
            seen[month] = column
    for index in range(1, len(months)):
        previous = months[index - 1]
        month = months[index]
        if previous in duplicated or month in duplicated:
            continue
        if _month_number(month) - _month_number(previous) != 1:
            issues.append(
                codes.make_issue(
                    "E103",
                    "e103_gap",
                    sheet=role,
                    row=1,
                    column=columns[index],
                    previous=columns[index - 1],
                )
            )
    return issues


def _number(cell: str) -> float | None:
    text = cell.strip()
    if not NUMBER.match(text):
        return None
    return float(text.replace(",", ""))


def _read_rows(
    sheet: Sheet,
    role: str,
    tax: Taxonomy,
    months: list[str],
    columns: list[int],
    issues: list[ValidationIssue],
) -> tuple[dict[str, dict[str, float]], TableFacts]:
    data: dict[str, dict[str, float]] = {}
    blank_rows: list[int] = []
    negative_cells: list[tuple[int, int]] = []
    valid = tax.categories(role)

    for offset, row in enumerate(sheet.rows):
        row_number = offset + 2
        category_cell = row[0] if row else None
        if category_cell is None:
            continue
        category = tax.canonical(role, category_cell)
        if category is None:
            issues.append(
                codes.make_issue(
                    "E105",
                    "e105",
                    sheet=role,
                    row=row_number,
                    valid=", ".join(valid),
                )
            )
            continue
        series = data.setdefault(category, dict.fromkeys(months, 0.0))
        blank = True
        for month, column in zip(months, columns, strict=True):
            cell = row[column - 1] if column - 1 < len(row) else None
            if cell is None:
                continue
            blank = False
            value = _number(cell)
            if value is None:
                issues.append(
                    codes.make_issue("E106", "e106", sheet=role, row=row_number, column=column)
                )
                continue
            if value < 0 and role == PNL:
                negative_cells.append((row_number, column))
            series[month] += value
        if blank:
            blank_rows.append(row_number)

    facts = TableFacts(
        months=tuple(months),
        month_columns=tuple(columns),
        blank_rows=tuple(blank_rows),
        negative_cells=tuple(negative_cells),
    )
    return data, facts


__all__ = [
    "IngestError",
    "ParsedInput",
    "check",
    "load",
    "parse",
]
