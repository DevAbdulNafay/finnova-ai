"""The catalog is ordered, complete, stable and fully described by config."""

from __future__ import annotations

import json
from pathlib import Path

from metrics_helpers import context, financials, synthetic_metrics

from client_translator.metrics import CATALOG, compute_metrics
from client_translator.metrics.copy import load_metric_copy

ROOT = Path(__file__).resolve().parents[2]
GOLDEN = ROOT / "tests" / "golden" / "metric_ids.json"


def test_ids_are_sequential_and_unique() -> None:
    assert len(CATALOG) == 112
    assert [spec.id for spec in CATALOG] == [f"M{index:02d}" for index in range(1, 113)]
    assert len({spec.key for spec in CATALOG}) == 112


def test_golden_key_to_id_map_matches() -> None:
    stored = json.loads(GOLDEN.read_text(encoding="utf-8"))
    actual = {spec.key: spec.id for spec in CATALOG}
    assert actual == stored
    assert list(stored) == [spec.key for spec in CATALOG]
    assert len(stored) == 112


def test_section_boundaries() -> None:
    def key(index: int) -> str:
        return CATALOG[index].key

    assert key(0) == "revenue.l3m"
    assert key(23) == "revenue_volatility_cv"
    assert key(24) == "expense.payroll.l3m"
    assert key(28) == "expense.other_opex.l3m"
    assert key(29) == "expense_share_pct.payroll.l3m"
    assert key(33) == "expense_share_pct.other_opex.l3m"
    assert key(39) == "expense_share_pct.payroll.f3m"
    assert key(44) == "expense_growth_pct.payroll.l3m_vs_p3m"
    assert key(68) == "expense_growth_gap_pp.other_opex.l3m_vs_f3m"
    assert key(69) == "opex_share_pct.l3m"
    assert key(71) == "opex_share_pct.f3m"
    assert key(72) == "current_assets.last"
    assert key(88) == "payable_days_change.l3m_vs_start"
    assert key(89) == "cash.last"
    assert key(96) == "cash_runway_months.at_trend"
    assert key(97) == "proj_cash.m1"
    assert key(102) == "proj_below_floor_month"
    assert key(103) == "whatif.receivables_faster"
    assert key(111) == "whatif.cash_cushion_gap"


def test_every_spec_resolves_its_copy_keys() -> None:
    copy = load_metric_copy()
    for spec in CATALOG:
        label = copy.label(spec.label_key, category=spec.category, period=spec.period_key)
        assert label
        assert copy.period(spec.period_key)
        if spec.category is not None:
            assert copy.category(spec.category)
        if spec.assumption_key == "projection":
            assert copy.projection_lines
        elif spec.assumption_key is not None:
            assert spec.assumption_key.removeprefix("whatif_") in copy.whatif


def test_whatif_and_projection_metrics_carry_an_assumption() -> None:
    result = compute_metrics(financials(), context())
    for spec in CATALOG:
        if spec.kind == "whatif" or spec.assumption_key is not None:
            assert spec.assumption_key is not None, spec.key
            assert result.metrics[spec.id].assumption, spec.key


def test_metric_set_contains_every_catalog_id_in_order() -> None:
    result = compute_metrics(financials(), context())
    assert list(result.metrics) == [spec.id for spec in CATALOG]
    assert all(result.metrics[spec.id].key == spec.key for spec in CATALOG)


def test_every_metric_has_the_documented_fields() -> None:
    for slug in ("greenleaf_grocer", "needle_and_thread_boutique", "ridgeline_contracting"):
        result = synthetic_metrics(slug)
        for value in result.metrics.values():
            assert value.id and value.key and value.label
            assert value.period_label
            assert value.unit in (
                "currency",
                "pct",
                "pp",
                "days",
                "weeks",
                "months",
                "ratio",
                "count",
            )
            assert value.kind in ("observed", "derived", "whatif")
            if value.status == "ok":
                assert value.value is not None
                assert value.display
                assert value.reason is None
            else:
                assert value.status == "not_available"
                assert value.value is None
                assert value.display is None
                assert value.direction is None
                assert value.reason


def test_kinds_follow_their_definitions() -> None:
    observed = {spec.key for spec in CATALOG if spec.kind == "observed"}
    assert observed == {"cash.last", "cash.start", "cash.p3m_end"}
    whatif = {spec.key for spec in CATALOG if spec.kind == "whatif"}
    assert len(whatif) == 9
    assert all(key.startswith("whatif.") for key in whatif)
