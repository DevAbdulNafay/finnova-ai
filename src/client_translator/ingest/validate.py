"""Every validation rule in docs/SPEC.md section 2.

The conditions follow the spec, with two readings recorded in docs/DECISIONS.md:
E104 and W202 count each table's own months, while E108 and W206 count the months
the two tables share. Warnings are only reported for data that parsed cleanly.

Rules that need a source location (W203, W204) take ``Evidence``; without it they
still report from ``Financials`` alone, just without a row or column.
"""

from __future__ import annotations

from client_translator.schema import Financials, ValidationIssue, ValidationReport

from . import codes
from .codes import BALANCE_SHEET as BS
from .codes import PNL
from .evidence import Evidence

MIN_MONTHS = 6
RECOMMENDED_MONTHS = 12
VS_START_MONTHS = 9
BALANCE_TOLERANCE_SHARE = 0.01
BALANCE_TOLERANCE_FLOOR = 1.0

ASSET_CATEGORIES = (
    "cash",
    "accounts_receivable",
    "inventory",
    "other_current_assets",
    "fixed_assets",
)
LIABILITY_CATEGORIES = (
    "accounts_payable",
    "short_term_debt",
    "other_current_liabilities",
    "long_term_debt",
)


def validate(financials: Financials, evidence: Evidence | None = None) -> ValidationReport:
    issues: list[ValidationIssue] = []
    months = list(financials.months)
    if evidence is None:
        pnl_months = list(months)
        balance_months = list(months)
    else:
        pnl_months = list(evidence.pnl.months)
        balance_months = list(evidence.balance_sheet.months)

    for sheet, names in ((PNL, pnl_months), (BS, balance_months)):
        if len(names) < MIN_MONTHS:
            issues.append(codes.make_issue("E104", "e104", sheet=sheet, count=len(names)))

    if "revenue" not in financials.pnl:
        issues.append(codes.make_issue("E107", "e107_no_revenue", sheet=PNL))
    if "cash" not in financials.bs:
        issues.append(codes.make_issue("E107", "e107_no_cash", sheet=BS))

    if evidence is not None and set(pnl_months) != set(balance_months) and len(months) < MIN_MONTHS:
        issues.append(codes.make_issue("E108", "e108", count=len(months)))

    issues.extend(_balance_sheet_issues(financials, months, evidence))

    for sheet, names in ((PNL, pnl_months), (BS, balance_months)):
        if len(names) < RECOMMENDED_MONTHS:
            issues.append(codes.make_issue("W202", "w202", sheet=sheet, count=len(names)))

    issues.extend(_negative_issues(financials, evidence))
    issues.extend(_blank_row_issues(evidence))
    issues.extend(_zero_revenue_issues(financials, months, evidence))

    if len(months) < VS_START_MONTHS:
        issues.append(codes.make_issue("W206", "w206", count=len(months)))

    return ValidationReport(issues=codes.sort_issues(issues))


def _total(table: dict[str, dict[str, float]], categories: tuple[str, ...], month: str) -> float:
    return sum(table.get(category, {}).get(month, 0.0) for category in categories)


def _balance_sheet_issues(
    financials: Financials,
    months: list[str],
    evidence: Evidence | None,
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    without_column = False
    for month in months:
        assets = _total(financials.bs, ASSET_CATEGORIES, month)
        liabilities = _total(financials.bs, LIABILITY_CATEGORIES, month)
        equity = financials.bs.get("equity", {}).get(month, 0.0)
        difference = abs(assets - (liabilities + equity))
        tolerance = max(BALANCE_TOLERANCE_SHARE * abs(assets), BALANCE_TOLERANCE_FLOOR)
        if difference <= tolerance:
            continue
        column = evidence.column_of(BS, month) if evidence is not None else None
        if column is None:
            without_column = True
        else:
            issues.append(codes.make_issue("W201", "w201", sheet=BS, column=column))
    if without_column:
        issues.append(codes.make_issue("W201", "w201_any", sheet=BS))
    return issues


def _negative_issues(
    financials: Financials,
    evidence: Evidence | None,
) -> list[ValidationIssue]:
    if evidence is not None:
        return [
            codes.make_issue("W203", "w203", sheet=PNL, row=row, column=column)
            for row, column in evidence.pnl.negative_cells
        ]
    negative = any(value < 0 for series in financials.pnl.values() for value in series.values())
    return [codes.make_issue("W203", "w203_any", sheet=PNL)] if negative else []


def _blank_row_issues(evidence: Evidence | None) -> list[ValidationIssue]:
    if evidence is None:
        return []
    issues: list[ValidationIssue] = []
    for sheet, facts in ((PNL, evidence.pnl), (BS, evidence.balance_sheet)):
        for row in facts.blank_rows:
            issues.append(codes.make_issue("W204", "w204", sheet=sheet, row=row))
    return issues


def _zero_revenue_issues(
    financials: Financials,
    months: list[str],
    evidence: Evidence | None,
) -> list[ValidationIssue]:
    revenue = financials.pnl.get("revenue")
    if revenue is None:
        return []
    issues: list[ValidationIssue] = []
    without_column = False
    for month in months:
        if revenue.get(month, 0.0) != 0.0:
            continue
        column = evidence.column_of(PNL, month) if evidence is not None else None
        if column is None:
            without_column = True
        else:
            issues.append(codes.make_issue("W205", "w205", sheet=PNL, column=column))
    if without_column:
        issues.append(codes.make_issue("W205", "w205_any", sheet=PNL))
    return issues
