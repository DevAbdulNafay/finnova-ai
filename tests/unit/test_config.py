"""Config YAML files match the values in the specs."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config"


def load(name: str) -> dict[str, Any]:
    data = yaml.safe_load((CONFIG / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return data


def test_taxonomy_categories_match_spec() -> None:
    taxonomy = load("taxonomy.yaml")
    assert list(taxonomy["pnl"]) == [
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
    ]
    assert list(taxonomy["balance_sheet"]) == [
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
    ]


def test_thresholds_match_findings_spec() -> None:
    thresholds = load("thresholds.yaml")
    assert thresholds["generic"] == {
        "min_share": 3.0,
        "rent_alert_share": 12.0,
        "ar_rise_days": 7,
        "ar_min_days": 30,
        "ar_high_days": 60,
        "inv_rise_days": 10,
        "inv_min_days": 30,
        "inv_high_days": 90,
        "cushion_weeks": 8,
        "cash_floor_weeks": 4,
        "whatif_days": 10,
        "volatility_caveat_cv": 25,
    }
    assert thresholds["retail"] == {
        "rent_alert_share": 10.0,
        "ar_min_days": 10,
        "inv_min_days": 30,
        "inv_high_days": 60,
    }


def test_action_library_matches_findings_spec() -> None:
    actions = load("actions.yaml")["actions"]
    assert set(actions) == {
        "chase_receivables",
        "reduce_stock",
        "review_rent",
        "review_payroll_hours",
        "review_marketing_return",
        "review_cost_line",
        "review_pricing_and_supplier_costs",
        "build_cash_cushion",
        "review_sales_drivers",
        "monthly_cash_check",
        "book_review_call",
    }
