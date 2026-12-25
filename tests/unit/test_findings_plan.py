"""Dedupe, ordering and plan-selection tests (docs/FINDINGS.md section 5)."""

from __future__ import annotations

from findings_helpers import metric_set

from client_translator.findings import detect, load_thresholds, plan
from client_translator.findings.detect import _dedupe, _sort
from client_translator.schema import Finding

TH = load_thresholds("generic")


def _finding(
    rule_key: str,
    severity: str,
    polarity: str,
    group: str,
    *,
    subject: str | None = None,
    impact: str | None = None,
) -> Finding:
    return Finding(
        id="",
        rule_key=rule_key,
        severity=severity,  # type: ignore[arg-type]
        polarity=polarity,  # type: ignore[arg-type]
        group=group,  # type: ignore[arg-type]
        subject=subject,
        evidence=[],
        impact_metric_id=impact,
        action_key=None,
        assumptions=[],
    )


# --------------------------------------------------------------------- dedupe


def test_dedupe_keeps_higher_severity_for_same_key() -> None:
    out = _dedupe(
        [
            _finding("a", "medium", "bad", "profit"),
            _finding("b", "high", "bad", "profit"),
        ]
    )
    assert len(out) == 1 and out[0].severity == "high"


def test_dedupe_keeps_both_polarities_in_a_group() -> None:
    out = _dedupe(
        [
            _finding("net_margin_slide", "medium", "bad", "profit"),
            _finding("margin_steady", "info", "good", "profit"),
        ]
    )
    assert len(out) == 2


def test_dedupe_keeps_distinct_subjects() -> None:
    out = _dedupe(
        [
            _finding(
                "receivables_stretching", "high", "bad", "working_capital", subject="receivables"
            ),
            _finding("growth_eating_cash", "medium", "bad", "working_capital", subject="growth"),
        ]
    )
    assert len(out) == 2


# ----------------------------------------------------------------------- sort


def test_sort_orders_by_severity_then_priority() -> None:
    findings = [
        _finding("rent_heavy", "medium", "bad", "expense", subject="rent"),
        _finding("cash_falling_projection", "high", "bad", "cash", subject="projection"),
        _finding("margin_slide", "medium", "bad", "profit"),
    ]
    out = _sort(metric_set(), findings)
    assert [f.rule_key for f in out] == ["cash_falling_projection", "margin_slide", "rent_heavy"]


def test_sort_tie_breaks_on_impact_value_descending() -> None:
    ms = metric_set(
        {
            "expense_share_pct.marketing.l3m": 5.0,
            "expense_share_change_pp.marketing.l3m_vs_f3m": 2.0,
            "expense_growth_gap_pp.marketing.l3m_vs_f3m": 20.0,
            "whatif.expense_back_to_start.marketing": 9000.0,
            "expense_share_pct.utilities.l3m": 5.0,
            "expense_share_change_pp.utilities.l3m_vs_f3m": 2.0,
            "expense_growth_gap_pp.utilities.l3m_vs_f3m": 20.0,
            "whatif.expense_back_to_start.utilities": 100.0,
        }
    )
    bad = [f for f in detect(ms, TH) if f.polarity == "bad"]
    assert [f.subject for f in bad] == ["marketing", "utilities"]


# ------------------------------------------------------------------ assign ids


def test_ids_are_assigned_in_sorted_order() -> None:
    ms = metric_set(
        {
            "current_ratio.last": 1.1,
            "cash.last": 1000.0,
            "net_cash_change_avg_monthly.l3m": 50.0,
            "proj_cash.m3": 1050.0,
            "cash_cover_weeks.last": 20.0,
        }
    )
    findings = detect(ms, TH)
    assert [f.id for f in findings] == [f"F{i:02d}" for i in range(1, len(findings) + 1)]


# ------------------------------------------------------------- plan selection


def test_plan_no_issues_uses_generic_actions() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": 0.0,
            "gross_margin_change_pp.l3m_vs_p3m": 0.0,
            "revenue_growth_pct.l3m_vs_f3m": 0.0,
            "net_cash_change_avg_monthly.l3m": 100.0,
            "cash_cover_weeks.last": 20.0,
            "current_ratio.last": 2.0,
            "cash.last": 5000.0,
            "proj_cash.m3": 5200.0,
        }
    )
    findings = detect(ms, TH)
    result = plan(findings, ms, TH)
    assert result.headline_finding is None
    assert result.leak_findings == []
    assert [a.action_key for a in result.actions] == ["monthly_cash_check", "book_review_call"]
    assert result.strength_finding is not None  # margin_steady


def test_plan_single_liquidity_issue() -> None:
    ms = metric_set(
        {
            "current_ratio.last": 1.1,
            "cash.last": 1000.0,
            "net_cash_change_avg_monthly.l3m": 50.0,
            "proj_cash.m3": 1050.0,
            "cash_cover_weeks.last": 20.0,
        }
    )
    findings = detect(ms, TH)
    result = plan(findings, ms, TH)
    headline = next(f for f in findings if f.id == result.headline_finding)
    assert headline.rule_key == "liquidity_tight"
    assert result.leak_findings == []  # liquidity is not a leak group
    assert result.cash_finding == headline.id
    assert [a.action_key for a in result.actions] == ["build_cash_cushion", "monthly_cash_check"]


def test_plan_two_findings_sharing_an_action_key() -> None:
    ms = metric_set(
        {
            "cash_cover_weeks.last": 2.0,
            "cash.last": 500.0,
            "net_cash_change_avg_monthly.l3m": -100.0,
            "proj_zero_month": 3.0,
            "proj_cash.m3": -50.0,
            "whatif.cash_cushion_gap": 5000.0,
        }
    )
    findings = detect(ms, TH)
    result = plan(findings, ms, TH)
    # Both cash findings map to build_cash_cushion; the second slot falls back.
    assert [a.action_key for a in result.actions] == ["build_cash_cushion", "monthly_cash_check"]


def test_plan_caps_leaks_at_three() -> None:
    ms = metric_set(
        {
            "gross_margin_change_pp.l3m_vs_f3m": -3.0,
            "gross_margin_change_pp.l3m_vs_p3m": -1.0,
            "whatif.margin_back_to_start": 500.0,
            "expense_share_pct.marketing.l3m": 5.0,
            "expense_share_change_pp.marketing.l3m_vs_f3m": 2.0,
            "expense_growth_gap_pp.marketing.l3m_vs_f3m": 20.0,
            "whatif.expense_back_to_start.marketing": 400.0,
            "expense_share_pct.utilities.l3m": 5.0,
            "expense_share_change_pp.utilities.l3m_vs_f3m": 2.0,
            "expense_growth_gap_pp.utilities.l3m_vs_f3m": 20.0,
            "whatif.expense_back_to_start.utilities": 300.0,
            "expense_share_pct.payroll.l3m": 5.0,
            "expense_share_change_pp.payroll.l3m_vs_f3m": 2.0,
            "expense_growth_gap_pp.payroll.l3m_vs_f3m": 20.0,
            "whatif.expense_back_to_start.payroll": 200.0,
            "current_ratio.last": 1.1,
        }
    )
    findings = detect(ms, TH)
    result = plan(findings, ms, TH)
    assert len(result.leak_findings) == 3  # capped, even with 4 leak-group findings
    headline = next(f for f in findings if f.id == result.headline_finding)
    # liquidity_tight (priority 3) outranks margin_slide (4) at equal severity.
    assert headline.rule_key == "liquidity_tight"


# ------------------------------------------------------------------ determinism


def test_detect_is_deterministic() -> None:
    ms = metric_set(
        {
            "cash_cover_weeks.last": 2.0,
            "cash.last": 500.0,
            "net_cash_change_avg_monthly.l3m": -100.0,
            "proj_zero_month": 3.0,
            "proj_cash.m3": -50.0,
            "whatif.cash_cushion_gap": 5000.0,
        }
    )
    assert detect(ms, TH) == detect(ms, TH)
