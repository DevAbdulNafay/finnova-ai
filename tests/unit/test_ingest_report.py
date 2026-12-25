"""The report contract, the message templates and the "never log a value" rule."""

from __future__ import annotations

import logging
import re

import pytest
import yaml
from ingest_helpers import CASES, ROOT, manifest_files

from client_translator.ingest import IngestError, check, load
from client_translator.ingest.codes import CODE_ORDER
from client_translator.ingest.messages import templates
from client_translator.ingest.taxonomy import load_taxonomy
from client_translator.schema import ValidationIssue, ValidationReport

INGEST = ROOT / "src" / "client_translator" / "ingest"
CONFIG = ROOT / "config"
PLACEHOLDERS = {"row", "column", "previous", "count", "table", "valid"}


def test_report_round_trips_as_json() -> None:
    report = ValidationReport(
        issues=[
            ValidationIssue(
                code="E102", level="error", message="Column 4 is not a month.", row=1, column=4
            ),
            ValidationIssue(
                code="W202", level="warning", message="The P&L has 10 months.", sheet="pnl"
            ),
        ]
    )
    assert ValidationReport.model_validate_json(report.model_dump_json()) == report


def test_codes_are_unique_and_sorted() -> None:
    report = ValidationReport(
        issues=[
            ValidationIssue(code="W202", level="warning", message="b"),
            ValidationIssue(code="E101", level="error", message="a"),
            ValidationIssue(code="W202", level="warning", message="c"),
        ]
    )
    assert report.codes == ["E101", "W202"]


def test_ok_depends_only_on_errors() -> None:
    warning = ValidationIssue(code="W202", level="warning", message="b")
    error = ValidationIssue(code="E101", level="error", message="a")
    assert ValidationReport(issues=[warning]).ok is True
    assert ValidationReport(issues=[warning, error]).ok is False
    assert ValidationReport().issues == []


def test_every_code_has_a_message_template() -> None:
    available = templates()
    for code in CODE_ORDER:
        assert any(key.startswith(code.lower()) for key in available), code


def test_every_placeholder_is_known() -> None:
    used = {
        field for template in templates().values() for field in re.findall(r"\{(\w+)\}", template)
    }
    assert used <= PLACEHOLDERS


def test_taxonomy_comes_from_config() -> None:
    config = yaml.safe_load((CONFIG / "taxonomy.yaml").read_text(encoding="utf-8"))
    taxonomy = load_taxonomy()
    assert list(taxonomy.pnl) == list(config["pnl"])
    assert list(taxonomy.balance_sheet) == list(config["balance_sheet"])


def test_ingest_never_writes_to_stdout_or_a_log(capsys, caplog) -> None:
    caplog.set_level(logging.DEBUG)
    for case in CASES:
        check(manifest_files(case))
        if any(code.startswith("E") for code in case["expected_codes"]):  # type: ignore[union-attr]
            with pytest.raises(IngestError):
                load(manifest_files(case))
        else:
            load(manifest_files(case))
    captured = capsys.readouterr()
    assert captured.out == ""
    assert captured.err == ""
    assert caplog.records == []


def test_ingest_source_has_no_print_or_logging() -> None:
    for path in sorted(INGEST.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        assert "print(" not in text, path
        assert "import logging" not in text, path
        assert "logging." not in text, path


def test_ingest_imports_no_web_or_database_code() -> None:
    forbidden = ("fastapi", "starlette", "sqlalchemy", "alembic", "api.")
    for path in sorted(INGEST.glob("*.py")):
        text = path.read_text(encoding="utf-8")
        for name in forbidden:
            assert name not in text, (path, name)


def test_ingest_error_message_holds_counts_not_values() -> None:
    case = next(item for item in CASES if item["case"] == "e106_text_in_number")
    with pytest.raises(IngestError) as caught:
        load(manifest_files(case))
    assert caught.value.report.ok is False
    assert "n/a" not in str(caught.value)
    assert "57904" not in str(caught.value)


def test_checking_the_same_upload_twice_gives_the_same_report() -> None:
    case = next(item for item in CASES if item["case"] == "w201_unbalanced")
    assert check(manifest_files(case)) == check(manifest_files(case))
