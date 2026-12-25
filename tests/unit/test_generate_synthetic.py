"""Milestone 1 checks for the seeded synthetic data."""

from __future__ import annotations

import csv
import importlib.util
import json
import sys
from pathlib import Path

import pytest
from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"


def _load_generator():
    module_path = ROOT / "scripts" / "generate_synthetic.py"
    module_spec = importlib.util.spec_from_file_location("generate_synthetic", module_path)
    assert module_spec is not None and module_spec.loader is not None
    module = importlib.util.module_from_spec(module_spec)
    # Dataclasses resolves string annotations through sys.modules, so register first.
    sys.modules[module_spec.name] = module
    module_spec.loader.exec_module(module)
    return module


GS = _load_generator()
SLUGS = [spec.slug for spec in GS.BUSINESSES]

EXPECTED_TRUTH = {
    "greenleaf_grocer": {
        "required": ["inventory_piling", "expense_outgrowing_revenue:rent", "growth_eating_cash"],
        "allowed_extra": [
            "net_margin_slide",
            "cash_cover_low",
            "cash_falling_projection",
            "margin_steady",
            "rent_heavy",
            "sales_growing_healthily",
        ],
    },
    "needle_and_thread_boutique": {
        "required": ["margin_slide", "expense_outgrowing_revenue:marketing"],
        "allowed_extra": ["net_margin_slide", "cash_cushion_healthy"],
    },
    "ridgeline_contracting": {
        "required": [
            "receivables_stretching",
            "cash_cover_low",
            "cash_falling_projection",
            "growth_eating_cash",
        ],
        "allowed_extra": [
            "liquidity_tight",
            "net_margin_slide",
            "sales_growing_healthily",
            "margin_steady",
        ],
    },
}


def read_table(path: Path) -> tuple[list[str], list[list[str]]]:
    with path.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.reader(handle))
    return rows[0], rows[1:]


def totals(path: Path) -> dict[str, list[int]]:
    _, rows = read_table(path)
    table: dict[str, list[int]] = {}
    for row in rows:
        values = [int(value) for value in row[2:]]
        table.setdefault(row[0], [0] * len(values))
        table[row[0]] = [
            current + value for current, value in zip(table[row[0]], values, strict=True)
        ]
    return table


def _workbook_values(path: Path) -> dict[str, list[list[object]]]:
    workbook = load_workbook(path)
    return {
        sheet.title: [[cell.value for cell in row] for row in sheet.iter_rows()]
        for sheet in workbook.worksheets
    }


@pytest.fixture(scope="session")
def generated(tmp_path_factory: pytest.TempPathFactory) -> Path:
    out = tmp_path_factory.mktemp("synthetic")
    GS.generate_all(out)
    return out


def test_months_and_categories(generated: Path) -> None:
    for slug in SLUGS:
        for filename, categories in (
            ("pnl.csv", GS.PNL_CATEGORIES),
            ("balance_sheet.csv", GS.BS_CATEGORIES),
        ):
            header, rows = read_table(generated / "synthetic" / slug / filename)
            assert header == ["category", "account", *GS.MONTH_LABELS]
            seen: list[str] = []
            for row in rows:
                assert row[0] in categories
                if row[0] not in seen:
                    seen.append(row[0])
                for value in row[2:]:
                    int(value)
            assert seen == list(categories)


def test_balance_sheet_balances(generated: Path) -> None:
    for slug in SLUGS:
        bs = totals(generated / "synthetic" / slug / "balance_sheet.csv")
        for index, label in enumerate(GS.MONTH_LABELS):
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
            assert assets == claims, f"{slug} {label}: {assets} != {claims}"
        assert min(bs["cash"]) > 0
        assert min(bs["equity"]) > 0


def test_balance_sheet_values_are_non_negative(generated: Path) -> None:
    for slug in SLUGS:
        bs = totals(generated / "synthetic" / slug / "balance_sheet.csv")
        for category in GS.BS_CATEGORIES:
            if category == "equity":
                continue
            assert min(bs[category]) >= 0, f"{slug} {category}"


def _days(
    pnl: dict[str, list[int]], bs: dict[str, list[int]], index: int, category: str, base: str
) -> float:
    window = range(max(0, index - 2), index + 1)
    base_sum = sum(pnl[base][i] for i in window)
    days = sum(GS.MONTH_DAYS[i] for i in window)
    return bs[category][index] / (base_sum / days)


def test_working_capital_day_targets(generated: Path) -> None:
    for spec in GS.BUSINESSES:
        pnl = totals(generated / "synthetic" / spec.slug / "pnl.csv")
        bs = totals(generated / "synthetic" / spec.slug / "balance_sheet.csv")
        ar_start = _days(pnl, bs, 2, "accounts_receivable", "revenue")
        ar_last = _days(pnl, bs, 11, "accounts_receivable", "revenue")
        inv_start = _days(pnl, bs, 2, "inventory", "cogs")
        inv_last = _days(pnl, bs, 11, "inventory", "cogs")
        ap_start = _days(pnl, bs, 2, "accounts_payable", "cogs")
        ap_last = _days(pnl, bs, 11, "accounts_payable", "cogs")

        assert abs(ar_start - GS.days_at(spec, "ar", 2)) <= 0.5
        assert abs(ar_last - GS.days_at(spec, "ar", 11)) <= 0.5
        assert abs(inv_start - GS.days_at(spec, "inventory", 2)) <= 0.5
        assert abs(inv_last - GS.days_at(spec, "inventory", 11)) <= 0.5
        assert abs(ap_start - GS.days_at(spec, "ap", 2)) <= 0.5
        assert abs(ap_last - GS.days_at(spec, "ap", 11)) <= 0.5

        if spec.slug == "greenleaf_grocer":
            assert inv_last - inv_start >= 15
        elif spec.slug == "needle_and_thread_boutique":
            assert abs(inv_last - inv_start) <= 5
        else:
            assert ar_last - ar_start >= 15
            assert ar_last >= 55


def test_deterministic_outputs(tmp_path: Path) -> None:
    first = tmp_path / "first"
    second = tmp_path / "second"
    GS.generate_all(first)
    GS.generate_all(second)
    for slug in SLUGS:
        for filename in ("pnl.csv", "balance_sheet.csv", "ground_truth.json"):
            assert (first / "synthetic" / slug / filename).read_bytes() == (
                second / "synthetic" / slug / filename
            ).read_bytes()
        assert _workbook_values(first / "synthetic" / slug / f"{slug}.xlsx") == _workbook_values(
            second / "synthetic" / slug / f"{slug}.xlsx"
        )


def test_committed_data_matches_generator(generated: Path) -> None:
    for slug in SLUGS:
        for filename in ("pnl.csv", "balance_sheet.csv"):
            committed = DATA / "synthetic" / slug / filename
            fresh = generated / "synthetic" / slug / filename
            assert committed.exists(), committed
            assert read_table(committed) == read_table(fresh)
        committed_truth = json.loads(
            (DATA / "synthetic" / slug / "ground_truth.json").read_text(encoding="utf-8")
        )
        fresh_truth = json.loads(
            (generated / "synthetic" / slug / "ground_truth.json").read_text(encoding="utf-8")
        )
        assert committed_truth == fresh_truth


def test_ground_truth_files(generated: Path) -> None:
    for slug, expected in EXPECTED_TRUTH.items():
        data = json.loads(
            (generated / "synthetic" / slug / "ground_truth.json").read_text(encoding="utf-8")
        )
        assert set(data) == {"business", "required", "allowed_extra", "notes"}
        assert data["business"] == slug
        assert data["required"] == expected["required"]
        assert data["allowed_extra"] == expected["allowed_extra"]
        assert isinstance(data["notes"], str) and data["notes"]


def test_template_workbook(generated: Path) -> None:
    workbook = load_workbook(generated / "templates" / "financials_template.xlsx")
    assert workbook.sheetnames == ["P&L", "Balance Sheet"]
    for sheet_name, categories in (
        ("P&L", GS.PNL_CATEGORIES),
        ("Balance Sheet", GS.BS_CATEGORIES),
    ):
        worksheet = workbook[sheet_name]
        header = [cell.value for cell in worksheet[1]]
        assert header == ["category", "account", *GS.MONTH_LABELS]
        assert [
            worksheet.cell(row=index + 2, column=1).value for index in range(len(categories))
        ] == list(categories)
        for row in worksheet.iter_rows(min_row=2):
            assert all(cell.value is None for cell in row[1:])


def test_invalid_files(generated: Path) -> None:
    invalid = generated / "invalid"
    manifest = json.loads((invalid / "manifest.json").read_text(encoding="utf-8"))
    cases = manifest["cases"]
    assert len(cases) == 14

    codes: set[str] = set()
    for case in cases:
        for key in ("pnl", "balance_sheet"):
            path = invalid / case[key]
            assert path.exists()
            header, _ = read_table(path)
            assert header[:2] == ["category", "account"]
        codes.update(case["expected_codes"])
    assert codes == {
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

    def case_table(name: str, kind: str) -> tuple[list[str], list[list[str]]]:
        entry = next(item for item in cases if item["case"] == name)
        return read_table(invalid / entry[kind])

    assert len(case_table("e104_five_months", "pnl")[0]) == 2 + 5
    assert len(case_table("w202_ten_months", "pnl")[0]) == 2 + 10
    assert len(case_table("w206_eight_months", "pnl")[0]) == 2 + 8
    assert len(case_table("e103_missing_month", "pnl")[0]) == 2 + 11

    duplicate_header = case_table("e103_duplicate_month", "pnl")[0]
    assert len(duplicate_header) == 2 + 13
    assert len(set(duplicate_header[2:])) == 12

    unknown_rows = case_table("e105_unknown_category", "pnl")[1]
    assert "advertising" in [row[0] for row in unknown_rows]

    text_rows = case_table("e106_text_in_number", "pnl")[1]
    assert "n/a" in [value for row in text_rows for value in row[2:]]

    no_revenue_rows = case_table("e107_no_revenue", "pnl")[1]
    assert "revenue" not in [row[0] for row in no_revenue_rows]

    pnl_months = case_table("e108_mismatched_months", "pnl")[0][2:]
    bs_months = case_table("e108_mismatched_months", "balance_sheet")[0][2:]
    assert len(set(pnl_months) & set(bs_months)) < 6

    zero_revenue = totals(invalid / "w205_zero_revenue_pnl.csv")
    assert 0 in zero_revenue["revenue"]

    negative = totals(invalid / "w203_negative_value_pnl.csv")
    assert min(negative["marketing"]) < 0

    _, blank_rows = case_table("w204_blank_row", "pnl")
    other_income = next(row for row in blank_rows if row[0] == "other_income")
    assert all(value == "" for value in other_income[2:])

    _, unbalanced_rows = case_table("w201_unbalanced", "balance_sheet")
    bs = {row[0]: [int(value) for value in row[2:]] for row in unbalanced_rows}
    index = 5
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
    assert assets != claims
