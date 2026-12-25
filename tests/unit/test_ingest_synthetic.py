"""The three synthetic businesses load clean, from CSV pairs and from workbooks."""

from __future__ import annotations

import pytest
from ingest_helpers import BS_CATEGORIES, PNL_CATEGORIES, SYNTHETIC

from client_translator.ingest import check, load
from client_translator.ingest.sources import Files, SourceFile

SLUGS = ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting")
EXPECTED_MONTHS = [f"2025-{month:02d}" for month in (11, 12)] + [
    f"2026-{month:02d}" for month in range(1, 11)
]


def csv_files(slug: str) -> Files:
    folder = SYNTHETIC / slug
    return Files(
        pnl=SourceFile.from_path(folder / "pnl.csv"),
        balance_sheet=SourceFile.from_path(folder / "balance_sheet.csv"),
    )


def workbook_files(slug: str) -> Files:
    return Files(workbook=SourceFile.from_path(SYNTHETIC / slug / f"{slug}.xlsx"))


@pytest.mark.parametrize("slug", SLUGS)
def test_csv_pair_has_no_errors_and_no_warnings(slug: str) -> None:
    report = check(csv_files(slug))
    assert report.issues == [], [issue.model_dump() for issue in report.issues]
    assert report.ok


@pytest.mark.parametrize("slug", SLUGS)
def test_workbook_has_no_errors_and_no_warnings(slug: str) -> None:
    report = check(workbook_files(slug))
    assert report.issues == [], [issue.model_dump() for issue in report.issues]


@pytest.mark.parametrize("slug", SLUGS)
def test_financials_shape(slug: str) -> None:
    financials = load(csv_files(slug))
    assert financials.months == EXPECTED_MONTHS
    assert set(financials.pnl) == set(PNL_CATEGORIES)
    assert set(financials.bs) == set(BS_CATEGORIES)
    for table in (financials.pnl, financials.bs):
        for series in table.values():
            assert list(series) == EXPECTED_MONTHS
            assert all(isinstance(value, float) for value in series.values())


@pytest.mark.parametrize("slug", SLUGS)
def test_csv_and_workbook_load_the_same_financials(slug: str) -> None:
    assert load(csv_files(slug)) == load(workbook_files(slug))


@pytest.mark.parametrize("slug", SLUGS)
def test_loading_twice_is_deterministic(slug: str) -> None:
    assert load(csv_files(slug)) == load(csv_files(slug))


def test_rows_with_the_same_category_are_summed() -> None:
    financials = load(csv_files("greenleaf_grocer"))
    # pnl.csv has two revenue rows: 57904 (shop) and 24816 (online) in 2025-11.
    assert financials.pnl["revenue"]["2025-11"] == 57904.0 + 24816.0
    assert financials.pnl["revenue"]["2026-10"] == 63857.0 + 27367.0
