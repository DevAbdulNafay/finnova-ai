"""One focused test per validation code, using uploads built in memory.

The manifest fixtures already prove each code on a realistic file; these tests pin
the exact condition, the row and column numbers, the boundary values and the rule
that no message echoes header text or a cell value.
"""

from __future__ import annotations

import pytest
from ingest_helpers import (
    clean_files,
    csv_source,
    files,
    month_range,
    raw_csv,
    valid_bs_rows,
    valid_pnl_rows,
    workbook_files,
    workbook_source,
)
from pydantic import ValidationError

from client_translator.ingest import check, load, validate
from client_translator.ingest.sources import Files, SourceFile
from client_translator.schema import Financials, ValidationIssue

# Header layout: category is column 1, account is column 2, the first month is column 3.
FIRST_MONTH_COLUMN = 3


def raw_files(header: list[str], rows: list[list[object]], bs_months: list[str]) -> Files:
    """A CSV P&L with an explicit header, paired with a clean balance sheet."""
    return Files(
        pnl=SourceFile.from_bytes("pnl.csv", raw_csv(header, rows)),
        balance_sheet=csv_source(list(bs_months), valid_bs_rows(list(bs_months))),
    )


# --- E101 missing file or sheet ------------------------------------------------


def test_e101_when_pnl_is_not_supplied() -> None:
    report = check(Files(balance_sheet=clean_files().balance_sheet))
    assert report.codes == ["E101"]
    assert report.issues[0].sheet == "pnl"
    assert "P&L" in report.issues[0].message


def test_e101_when_balance_sheet_is_not_supplied() -> None:
    report = check(Files(pnl=clean_files().pnl))
    assert report.codes == ["E101"]
    assert report.issues[0].sheet == "balance_sheet"


def test_e101_when_nothing_is_supplied() -> None:
    report = check(Files())
    assert report.codes == ["E101"]
    assert len(report.issues) == 2
    assert {issue.sheet for issue in report.issues} == {"pnl", "balance_sheet"}


def test_e101_when_workbook_lacks_a_sheet() -> None:
    months = month_range()
    header = ["category", "account", *months]
    only_pnl = workbook_source(
        {
            "P&L": (
                header,
                [
                    [category, label or "", *values]
                    for category, label, values in valid_pnl_rows(months)
                ],
            )
        }
    )
    report = check(Files(workbook=only_pnl))
    assert report.codes == ["E101"]
    assert report.issues[0].sheet == "balance_sheet"
    assert "Balance Sheet" in report.issues[0].message


def test_e101_when_workbook_has_no_recognised_sheets() -> None:
    source = workbook_source(
        {"Sheet1": (["category", "account", "2025-11"], [["revenue", "Sales", 1]])}
    )
    report = check(Files(workbook=source))
    assert report.codes == ["E101"]
    assert len(report.issues) == 2


def test_e101_when_workbook_cannot_be_read() -> None:
    report = check(Files(workbook=SourceFile.from_bytes("book.xlsx", b"this is not a workbook")))
    assert report.codes == ["E101"]
    assert "workbook" in report.issues[0].message.lower()


def test_workbook_and_csv_together_is_a_programming_error() -> None:
    with pytest.raises(ValueError):
        Files(workbook=workbook_files().workbook, pnl=clean_files().pnl)


# --- E102 header ---------------------------------------------------------------


def test_e102_bad_month_header_names_the_column() -> None:
    # Same shape as the manifest fixture: one bad header, then consecutive months.
    header = ["category", "account", "Nov-2025", "2025-12", "2026-01"]
    rows = [["revenue", "Sales", 1000, 1000, 1000]]
    report = check(raw_files(header, rows, ["2025-12", "2026-01"]))
    assert report.codes == ["E102"]
    issue = report.issues[0]
    assert issue.row == 1
    assert issue.column == 3
    assert "Column 3" in issue.message
    assert "Nov-2025" not in issue.message


def test_e102_when_there_are_no_month_columns() -> None:
    report = check(raw_files(["category", "account"], [["revenue", "Sales"]], []))
    assert report.codes == ["E102"]
    assert report.issues[0].row == 1


def test_e102_when_the_category_header_is_missing() -> None:
    report = check(
        raw_files(["type", "account", "2025-11"], [["revenue", "Sales", 1000]], ["2025-11"])
    )
    assert report.codes == ["E102"]
    assert report.issues[0].row == 1


def test_e102_for_an_extra_named_column() -> None:
    months = month_range()
    rows = [["revenue", "Sales", *[1000.0] * 12, "checked"]]
    report = check(raw_files(["category", "account", *months, "notes"], rows, months))
    assert report.codes == ["E102"]
    assert report.issues[0].column == 15


def test_e102_for_data_in_an_unheaded_column() -> None:
    months = month_range()
    rows = [["revenue", "Sales", *[1000.0] * 12, "99"]]
    report = check(raw_files(["category", "account", *months, ""], rows, months))
    assert report.codes == ["E102"]
    assert report.issues[0].column == 15


# --- E103 months not contiguous or duplicated ----------------------------------


def test_e103_duplicate_month() -> None:
    months = month_range()
    duplicated = [*months[:6], months[5], *months[6:]]
    report = check(files(pnl_months=duplicated))
    assert report.codes == ["E103"]
    issue = report.issues[0]
    assert issue.row == 1
    assert issue.column == 9
    assert "columns 8 and 9" in issue.message


def test_e103_missing_month() -> None:
    months = month_range()
    gapped = [*months[:4], *months[5:]]
    report = check(files(pnl_months=gapped))
    assert report.codes == ["E103"]
    assert report.issues[0].column == 7
    assert "columns 6 and 7" in report.issues[0].message


def test_e103_out_of_order_months() -> None:
    months = month_range()
    swapped = [months[1], months[0], *months[2:]]
    report = check(files(pnl_months=swapped))
    assert report.codes == ["E103"]
    assert report.issues[0].column == 4


# --- E104 fewer than six months ------------------------------------------------


def test_e104_five_months_blocks_and_warns() -> None:
    report = check(clean_files(5))
    assert set(report.codes) == {"E104", "W202", "W206"}
    e104 = [issue for issue in report.issues if issue.code == "E104"]
    assert len(e104) == 2
    assert {issue.sheet for issue in e104} == {"pnl", "balance_sheet"}
    assert not report.ok


def test_six_months_is_usable() -> None:
    assert "E104" not in set(check(clean_files(6)).codes)


# --- E105 unknown category -----------------------------------------------------


def test_e105_unknown_pnl_category_lists_valid_categories() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            pnl_rows=[
                ("revenue", "Sales", [1000.0] * 12),
                ("cogs", "Stock", [500.0] * 12),
                ("payroll", "Wages", [200.0] * 12),
                ("advertising", "Ads", [100.0] * 12),
            ],
        )
    )
    assert report.codes == ["E105"]
    issue = report.issues[0]
    assert issue.sheet == "pnl"
    assert issue.row == 5
    assert "Row 5" in issue.message
    assert "revenue" in issue.message
    assert "advertising" not in issue.message


def test_e105_unknown_balance_sheet_category() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            bs_rows=[
                ("cash", "Bank", [1000.0] * 12),
                ("equity", "Owner", [1000.0] * 12),
                ("goodwill", "Goodwill", [1.0] * 12),
            ],
        )
    )
    assert report.codes == ["E105"]
    assert report.issues[0].sheet == "balance_sheet"
    assert report.issues[0].row == 4


def test_taxonomy_matching_is_case_and_space_tolerant() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            pnl_rows=[
                (" Revenue ", "Sales", [1000.0] * 12),
                ("Other-Income", "Other", [0.0] * 12),
                ("COGS", "Stock", [500.0] * 12),
            ],
            bs_rows=[
                ("Accounts Receivable", "Debtors", [0.0] * 12),
                ("cash", "Bank", [1000.0] * 12),
                ("equity", "Owner", [1000.0] * 12),
            ],
        )
    )
    assert report.codes == []


# --- E106 non-numeric cell -----------------------------------------------------


def test_e106_text_in_a_number_names_row_and_column() -> None:
    values: list[object] = [1000.0] * 12
    values[5] = "n/a"
    report = check(files(pnl_months=month_range(), pnl_rows=[("revenue", "Sales", values)]))
    assert report.codes == ["E106"]
    issue = report.issues[0]
    assert issue.row == 2
    assert issue.column == FIRST_MONTH_COLUMN + 5
    assert "Row 2, column 8" in issue.message
    assert "n/a" not in issue.message


def test_numbers_accept_thousands_separators() -> None:
    months = month_range()
    header = ["category", "account", *months]
    rows = [
        ["revenue", "Sales", '"1,234"', *[1000.0] * 11],
        ["cogs", "Stock", *[500.0] * 12],
    ]
    files_obj = raw_files(header, rows, months)
    assert check(files_obj).codes == []
    assert load(files_obj).pnl["revenue"][months[0]] == 1234.0


def test_a_short_row_is_read_as_blank_cells() -> None:
    months = month_range()
    header = ["category", "account", *months]
    rows = [
        ["revenue", "Shop", *[1000.0] * 12],
        ["revenue", "Online", 500],
    ]
    files_obj = raw_files(header, rows, months)
    assert check(files_obj).codes == []
    financials = load(files_obj)
    assert financials.pnl["revenue"][months[0]] == 1500.0
    assert financials.pnl["revenue"][months[1]] == 1000.0


# --- E107 no revenue or no cash ------------------------------------------------


def test_e107_without_revenue_rows() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            pnl_rows=[("cogs", "Stock", [500.0] * 12), ("payroll", "Wages", [200.0] * 12)],
        )
    )
    assert report.codes == ["E107"]
    assert report.issues[0].sheet == "pnl"


def test_e107_without_cash_rows() -> None:
    report = check(files(pnl_months=month_range(), bs_rows=[("equity", "Owner", [0.0] * 12)]))
    assert report.codes == ["E107"]
    assert report.issues[0].sheet == "balance_sheet"


# --- E108 the two tables share fewer than six months ---------------------------


def test_e108_misaligned_tables_do_not_also_claim_too_few_months() -> None:
    report = check(files(pnl_months=month_range(), bs_months=month_range(12, start=(2026, 7))))
    assert set(report.codes) == {"E108", "W206"}
    assert "E104" not in report.codes
    assert "W202" not in report.codes
    e108 = next(issue for issue in report.issues if issue.code == "E108")
    assert e108.sheet is None
    assert "4 months" in e108.message


# --- W201 the balance sheet does not balance -----------------------------------


def test_w201_exactly_one_percent_is_tolerated() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            bs_rows=[("cash", "Bank", [100_000.0] * 12), ("equity", "Owner", [99_000.0] * 12)],
        )
    )
    assert report.codes == []


def test_w201_over_tolerance_names_the_column() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            bs_rows=[("cash", "Bank", [100_000.0] * 12), ("equity", "Owner", [98_999.0] * 12)],
        )
    )
    assert report.codes == ["W201"]
    assert report.ok
    assert len(report.issues) == 12
    assert report.issues[0].column == FIRST_MONTH_COLUMN
    for issue in report.issues:
        for value in ("100000", "98999", "1001"):
            assert value not in issue.message


def test_w201_small_assets_use_one_unit_tolerance() -> None:
    tolerated = check(
        files(
            pnl_months=month_range(),
            bs_rows=[("cash", "Bank", [50.0] * 12), ("equity", "Owner", [49.0] * 12)],
        )
    )
    assert tolerated.codes == []
    over = check(
        files(
            pnl_months=month_range(),
            bs_rows=[("cash", "Bank", [50.0] * 12), ("equity", "Owner", [48.5] * 12)],
        )
    )
    assert over.codes == ["W201"]


# --- W202 fewer than twelve months --------------------------------------------


def test_w202_eleven_months() -> None:
    report = check(clean_files(11))
    assert report.codes == ["W202"]
    assert report.ok


def test_twelve_months_is_quiet() -> None:
    assert check(clean_files(12)).codes == []


# --- W203 negative P&L value ---------------------------------------------------


def test_w203_negative_pnl_cell_names_row_and_column() -> None:
    values: list[object] = [1000.0] * 12
    values[2] = -500.0
    report = check(files(pnl_months=month_range(), pnl_rows=[("revenue", "Sales", values)]))
    assert report.codes == ["W203"]
    issue = report.issues[0]
    assert issue.row == 2
    assert issue.column == FIRST_MONTH_COLUMN + 2
    assert "-500" not in issue.message


def test_negative_equity_is_not_a_warning() -> None:
    report = check(
        files(
            pnl_months=month_range(),
            bs_rows=[
                ("cash", "Bank", [1000.0] * 12),
                ("accounts_payable", "Suppliers", [2000.0] * 12),
                ("equity", "Owner", [-1000.0] * 12),
            ],
        )
    )
    assert "W203" not in report.codes


# --- W204 a blank row ----------------------------------------------------------


def test_w204_blank_row_is_a_warning_and_loads_as_zero() -> None:
    months = month_range()
    files_obj = files(
        pnl_months=months,
        pnl_rows=[
            ("revenue", "Sales", [1000.0] * 12),
            ("cogs", "Stock", [500.0] * 12),
            ("payroll", "Wages", [200.0] * 12),
            ("other_income", "Other", [None] * 12),
        ],
    )
    report = check(files_obj)
    assert report.codes == ["W204"]
    assert report.ok
    issue = report.issues[0]
    assert issue.sheet == "pnl"
    assert issue.row == 5
    assert "Row 5" in issue.message
    assert load(files_obj).pnl["other_income"] == dict.fromkeys(months, 0.0)


def test_a_partly_blank_row_is_not_blank() -> None:
    values: list[object] = [1000.0] * 12
    values[3] = None
    files_obj = files(
        pnl_months=month_range(),
        pnl_rows=[("revenue", "Shop", values), ("revenue", "Online", [500.0] * 12)],
    )
    assert check(files_obj).codes == []
    assert load(files_obj).pnl["revenue"][month_range()[3]] == 500.0


# --- W205 revenue is zero in a month ------------------------------------------


def test_w205_zero_revenue_month_names_the_column() -> None:
    values: list[object] = [1000.0] * 12
    values[4] = 0.0
    report = check(files(pnl_months=month_range(), pnl_rows=[("revenue", "Sales", values)]))
    assert report.codes == ["W205"]
    issue = report.issues[0]
    assert issue.column == FIRST_MONTH_COLUMN + 4
    assert "column 7" in issue.message


# --- W206 fewer than nine common months ---------------------------------------


def test_w206_eight_months() -> None:
    assert set(check(clean_files(8)).codes) == {"W202", "W206"}


def test_nine_months_has_no_w206() -> None:
    assert check(clean_files(9)).codes == ["W202"]


# --- workbook sheet names ------------------------------------------------------


@pytest.mark.parametrize(
    ("pnl_title", "bs_title"),
    [
        ("P&L", "Balance Sheet"),
        ("PnL", "BS"),
        ("Profit and Loss", "Balance"),
        ("profit & loss", "balance sheet"),
    ],
)
def test_sheet_names_are_tolerated(pnl_title: str, bs_title: str) -> None:
    report = check(workbook_files(pnl_title=pnl_title, bs_title=bs_title))
    assert report.codes == []


# --- ordering and the degraded validate() signature ----------------------------


def test_issues_are_sorted_by_code_then_row() -> None:
    negative: list[object] = [1000.0] * 12
    negative[0] = -1.0
    report = check(
        files(
            pnl_months=month_range(),
            pnl_rows=[
                ("revenue", "Sales", negative),
                ("cogs", "Stock", negative),
                ("payroll", "Wages", [200.0] * 12),
                ("other_income", "Other", [None] * 12),
            ],
        )
    )
    keys = [(issue.code, issue.row) for issue in report.issues]
    assert keys == [("W203", 2), ("W203", 3), ("W204", 5)]


def test_validate_works_from_financials_alone() -> None:
    months = month_range()
    financials = Financials(
        pnl={"revenue": dict.fromkeys(months, 100.0)},
        bs={"cash": dict.fromkeys(months, 1000.0), "equity": dict.fromkeys(months, 900.0)},
        months=months,
    )
    report = validate(financials)
    assert report.codes == ["W201"]
    assert report.issues[0].column is None
    assert "{" not in report.issues[0].message


def test_validate_never_invents_errors_for_clean_financials() -> None:
    months = month_range()
    financials = Financials(
        pnl={"revenue": dict.fromkeys(months, 100.0)},
        bs={"cash": dict.fromkeys(months, 1000.0), "equity": dict.fromkeys(months, 1000.0)},
        months=months,
    )
    assert validate(financials).issues == []


def test_validation_issue_rejects_unknown_fields() -> None:
    with pytest.raises(ValidationError):
        ValidationIssue(code="E101", level="error", message="x", unexpected=True)  # type: ignore[call-arg]
