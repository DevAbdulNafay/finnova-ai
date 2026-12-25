"""Threshold loader: generic values, segment overrides, inheritance."""

from __future__ import annotations

from client_translator.findings import load_thresholds


def test_generic_thresholds_match_config() -> None:
    th = load_thresholds("generic")
    assert th.min_share == 3.0
    assert th.rent_alert_share == 12.0
    assert th.ar_min_days == 30
    assert th.inv_high_days == 90
    assert th.cushion_weeks == 8
    assert th.cash_floor_weeks == 4


def test_retail_overrides_and_inherits() -> None:
    th = load_thresholds("retail")
    # Overridden by the retail block.
    assert th.rent_alert_share == 10.0
    assert th.ar_min_days == 10
    assert th.inv_high_days == 60
    # Inherited from generic.
    assert th.cushion_weeks == 8
    assert th.min_share == 3.0
    assert th.whatif_days == 10


def test_unknown_segment_falls_back_to_generic() -> None:
    assert load_thresholds("does_not_exist") == load_thresholds("generic")
