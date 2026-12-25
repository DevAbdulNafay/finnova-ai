"""Every case in data/invalid/manifest.json yields exactly its codes and nothing else.

The manifest is the fixture contract: ``expected_codes`` plus ``secondary_codes``
must be the complete set of codes for the case. Messages must name a row and a
column (or the table) without echoing any header text or cell value from the file.
"""

from __future__ import annotations

import re

import pytest
from ingest_helpers import CASES, INVALID, csv_rows, manifest_files

from client_translator.ingest import IngestError, check, load

CASE_IDS = [str(case["case"]) for case in CASES]

CODES_IN_MANIFEST = {
    code
    for case in CASES
    for code in [*case["expected_codes"], *case["secondary_codes"]]  # type: ignore[index]
}

ALL_CODES = {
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
}


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_case_produces_exactly_its_codes(case: dict[str, object]) -> None:
    report = check(manifest_files(case))
    expected = set(case["expected_codes"]) | set(case["secondary_codes"])  # type: ignore[arg-type]
    assert set(report.codes) == expected
    for code in case["expected_codes"]:  # type: ignore[union-attr]
        assert code in report.codes


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_errors_block_and_warning_only_cases_pass(case: dict[str, object]) -> None:
    report = check(manifest_files(case))
    has_error = any(code.startswith("E") for code in case["expected_codes"])  # type: ignore[union-attr]
    assert report.ok is not has_error
    if has_error:
        assert report.errors
    else:
        assert report.errors == []


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_every_issue_has_its_level_and_a_message(case: dict[str, object]) -> None:
    report = check(manifest_files(case))
    assert report.issues
    for issue in report.issues:
        assert issue.level == ("error" if issue.code.startswith("E") else "warning")
        assert issue.message.strip()
        assert "{" not in issue.message and "}" not in issue.message
        assert issue.code in ALL_CODES


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_load_refuses_every_error_case(case: dict[str, object]) -> None:
    files = manifest_files(case)
    has_error = any(code.startswith("E") for code in case["expected_codes"])  # type: ignore[union-attr]
    if has_error:
        with pytest.raises(IngestError) as caught:
            load(files)
        assert set(caught.value.report.codes) == set(check(files).codes)
    else:
        assert load(files).months


def test_manifest_covers_every_code_except_e101() -> None:
    assert CODES_IN_MANIFEST | {"E101"} == ALL_CODES


def test_manifest_files_all_exist() -> None:
    for case in CASES:
        assert (INVALID / str(case["pnl"])).is_file(), case["case"]
        assert (INVALID / str(case["balance_sheet"])).is_file(), case["case"]


def _forbidden_tokens(path) -> set[str]:
    """Month headers, account labels and cell values: none may appear in a message."""
    rows = csv_rows(path)
    tokens = {cell.strip() for cell in rows[0][1:] if cell.strip()}
    tokens.update(row[1].strip() for row in rows[1:] if len(row) > 1 and row[1].strip())
    for row in rows[1:]:
        for cell in row[2:]:
            text = cell.strip()
            if not text:
                continue
            if len(text) >= 4 or not re.fullmatch(r"-?\d+(?:\.\d+)?", text):
                tokens.add(text)
    return tokens


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_messages_never_echo_cell_values_or_header_text(case: dict[str, object]) -> None:
    forbidden = _forbidden_tokens(INVALID / str(case["pnl"]))
    forbidden |= _forbidden_tokens(INVALID / str(case["balance_sheet"]))
    for issue in check(manifest_files(case)).issues:
        for token in forbidden:
            assert token not in issue.message, (case["case"], issue.code, token)


def test_report_codes_are_sorted() -> None:
    for case in CASES:
        codes = check(manifest_files(case)).codes
        assert codes == sorted(codes)
