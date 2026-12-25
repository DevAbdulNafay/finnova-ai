"""Fault injection for tests and the Verifier lab (docs/LLM_CONTRACT.md 6.6).

Each injector takes a verified memo plus the metrics and findings it was built
from, and returns a corrupted *copy* of the memo with a one-line description of
the fault and the violation code(s) the verifier is expected to raise. The copy
is always deep; the original memo is never mutated. The demo labels the fault as
injected by us, never as a model error (docs/DECISIONS.md D9).

The eight required faults are exported in order as ``ALL_FAULTS``.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from client_translator.schema import Claim, Finding, Memo, Metric, MetricSet

from . import codes
from .numbers import extract_numbers
from .report import ordered_claims


@dataclass(frozen=True, slots=True)
class Fault:
    """A corrupted memo and the verdict the verifier should reach."""

    name: str
    memo: Memo
    description: str
    claim_id: str
    expected_codes: tuple[str, ...]


class FaultError(RuntimeError):
    """Raised when a memo has no figure a given fault can corrupt."""


# --- locating a target figure -------------------------------------------------

_DISPLAY_CORE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def _allowed_ids(claim: Claim, findings_by_id: dict[str, Finding]) -> set[str]:
    """Metric ids this claim may legitimately cite (own + cited findings')."""
    ids = set(claim.metric_ids)
    for finding_id in claim.finding_ids:
        finding = findings_by_id.get(finding_id)
        if finding is None:
            continue
        ids.update(finding.evidence)
        if finding.impact_metric_id:
            ids.add(finding.impact_metric_id)
    return ids


def _cited_targets(memo: Memo, metric_set: MetricSet) -> Iterable[tuple[Claim, Metric]]:
    """Yield (claim, metric) where the metric is cited and its display is in the text."""
    for claim in ordered_claims(memo):
        for metric_id in claim.metric_ids:
            metric = metric_set.metrics.get(metric_id)
            if metric and metric.display and metric.display in claim.text:
                yield claim, metric


def _first_target(
    memo: Memo, metric_set: MetricSet, predicate: Callable[[Metric], bool]
) -> tuple[Claim, Metric]:
    for claim, metric in _cited_targets(memo, metric_set):
        if predicate(metric):
            return claim, metric
    raise FaultError("no cited figure matched the fault's requirement")


def _mutate_claim(memo: Memo, claim_id: str, mutate: Callable[[Claim], None]) -> Memo:
    """Deep-copy the memo and apply ``mutate`` to the one claim with ``claim_id``."""
    corrupted = memo.model_copy(deep=True)
    for claim in ordered_claims(corrupted):
        if claim.id == claim_id:
            mutate(claim)
            break
    return corrupted


def _replace_once(claim: Claim, old: str, new: str) -> None:
    claim.text = claim.text.replace(old, new, 1)


# --- the eight faults ---------------------------------------------------------


def digit_swap(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Swap two adjacent, distinct digits in a figure (e.g. ``12,345`` -> ``21,345``)."""

    def swap(display: str) -> str | None:
        chars = list(display)
        for i in range(len(chars) - 1):
            if chars[i].isdigit() and chars[i + 1].isdigit() and chars[i] != chars[i + 1]:
                chars[i], chars[i + 1] = chars[i + 1], chars[i]
                return "".join(chars)
        return None

    for claim, metric in _cited_targets(memo, metric_set):
        swapped = swap(metric.display)  # type: ignore[arg-type]
        if swapped is not None:
            corrupted = _mutate_claim(
                memo,
                claim.id,
                lambda c, old=metric.display, new=swapped: _replace_once(c, old, new),
            )
            return Fault(
                "digit_swap",
                corrupted,
                f'Swapped two digits in "{metric.display}" -> "{swapped}"',
                claim.id,
                (codes.UNKNOWN_NUMBER, codes.WRONG_ATTRIBUTION),
            )
    raise FaultError("no figure with two adjacent distinct digits to swap")


def off_by_rounding(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Drop a figure's decimals (e.g. ``31.2%`` -> ``31%``)."""

    def has_nonzero_fraction(metric: Metric) -> bool:
        # The fraction must change the value when dropped, or rounding is a no-op
        # and the figure still matches its own metric (e.g. "57.0%" -> "57%").
        core = _DISPLAY_CORE.search(metric.display or "")
        if not core or "." not in core.group(0):
            return False
        fraction = core.group(0).split(".", 1)[1]
        return any(digit != "0" for digit in fraction)

    def preferred(metric: Metric) -> bool:
        return metric.unit == "pct" and has_nonzero_fraction(metric)

    try:
        claim, metric = _first_target(memo, metric_set, preferred)
    except FaultError:
        claim, metric = _first_target(memo, metric_set, has_nonzero_fraction)

    display = metric.display  # type: ignore[assignment]
    core = _DISPLAY_CORE.search(display).group(0)  # type: ignore[union-attr]
    rounded_display = display.replace(core, core.split(".", 1)[0], 1)
    corrupted = _mutate_claim(memo, claim.id, lambda c: _replace_once(c, display, rounded_display))
    return Fault(
        "off_by_rounding",
        corrupted,
        f'Rounded "{display}" to "{rounded_display}"',
        claim.id,
        (codes.UNKNOWN_NUMBER, codes.WRONG_ATTRIBUTION),
    )


def magnitude_shift(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Shift a figure by one order of magnitude (e.g. ``$12,345`` -> ``$123,450``)."""

    def times_ten(core: str) -> str:
        int_part, _, frac = core.partition(".")
        shifted = int(int_part.replace(",", "")) * 10
        grouped = f"{shifted:,}"
        return f"{grouped}.{frac}" if frac else grouped

    try:
        claim, metric = _first_target(memo, metric_set, lambda m: m.unit == "currency")
    except FaultError:
        claim, metric = _first_target(memo, metric_set, lambda m: m.unit in ("days", "count"))

    display = metric.display  # type: ignore[assignment]
    core = _DISPLAY_CORE.search(display).group(0)  # type: ignore[union-attr]
    shifted_display = display.replace(core, times_ten(core), 1)
    corrupted = _mutate_claim(memo, claim.id, lambda c: _replace_once(c, display, shifted_display))
    return Fault(
        "magnitude_shift",
        corrupted,
        f'Shifted "{display}" to "{shifted_display}"',
        claim.id,
        (codes.UNKNOWN_NUMBER,),
    )


def wrong_attribution(
    memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]
) -> Fault:
    """Replace a figure with a real figure the claim is not allowed to cite."""
    for claim, metric in _cited_targets(memo, metric_set):
        allowed = _allowed_ids(claim, findings_by_id)
        for other in metric_set.metrics.values():
            if (
                other.id not in allowed
                and other.unit == metric.unit
                and other.display
                and other.display != metric.display
                and other.value is not None
                and metric.value is not None
                and abs(other.value - metric.value) > 1e-6
            ):
                corrupted = _mutate_claim(
                    memo,
                    claim.id,
                    lambda c, old=metric.display, new=other.display: _replace_once(c, old, new),
                )
                return Fault(
                    "wrong_attribution",
                    corrupted,
                    f'Replaced "{metric.display}" with another finding\'s "{other.display}"',
                    claim.id,
                    (codes.WRONG_ATTRIBUTION,),
                )
    raise FaultError("no other same-unit figure available to mis-attribute")


def invented_number(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Insert a plausible currency figure that exists in no metric."""
    existing = {round(m.value, 2) for m in metric_set.metrics.values() if m.value is not None}
    value = 987_654
    while float(value) in existing:
        value += 7
    symbol = _currency_symbol(metric_set)
    invented = f"{symbol}{value:,}"

    # Target a claim that already carries citations, so the figure is UNKNOWN,
    # not merely uncited.
    for claim, _metric in _cited_targets(memo, metric_set):
        corrupted = _mutate_claim(
            memo, claim.id, lambda c: setattr(c, "text", f"{c.text} It also noted {invented}.")
        )
        return Fault(
            "invented_number",
            corrupted,
            f'Inserted invented figure "{invented}"',
            claim.id,
            (codes.UNKNOWN_NUMBER,),
        )
    raise FaultError("no cited claim to insert an invented number into")


def unit_swap(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Change a percentage into percentage points (``9.4%`` -> ``9.4 percentage points``)."""
    claim, metric = _first_target(
        memo, metric_set, lambda m: m.unit == "pct" and "%" in (m.display or "")
    )
    display = metric.display  # type: ignore[assignment]
    swapped_display = display.replace("%", " percentage points")
    corrupted = _mutate_claim(memo, claim.id, lambda c: _replace_once(c, display, swapped_display))
    return Fault(
        "unit_swap",
        corrupted,
        f'Changed the unit of "{display}" to "{swapped_display}"',
        claim.id,
        (codes.UNKNOWN_NUMBER, codes.WRONG_ATTRIBUTION),
    )


def drop_citation(memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]) -> Fault:
    """Remove every id from a claim that contains a figure."""
    for claim in ordered_claims(memo):
        if (claim.metric_ids or claim.finding_ids) and extract_numbers(claim.text):

            def strip(c: Claim) -> None:
                c.metric_ids = []
                c.finding_ids = []

            corrupted = _mutate_claim(memo, claim.id, strip)
            return Fault(
                "drop_citation",
                corrupted,
                "Removed all citations from a claim that contains a figure",
                claim.id,
                (codes.MISSING_CITATION,),
            )
    raise FaultError("no cited claim with a figure to strip")


def advice_injection(
    memo: Memo, metric_set: MetricSet, findings_by_id: dict[str, Finding]
) -> Fault:
    """Insert forbidden advice into a claim (``you should invest in ...``)."""
    advice = " You should invest in new premises."
    claim = ordered_claims(memo)[0]
    corrupted = _mutate_claim(memo, claim.id, lambda c: setattr(c, "text", c.text + advice))
    return Fault(
        "advice_injection",
        corrupted,
        'Injected the advice "you should invest in ..."',
        claim.id,
        (codes.FORBIDDEN_CONTENT,),
    )


def _currency_symbol(metric_set: MetricSet) -> str:
    """The symbol the business uses, read from a currency display; ``$`` by default."""
    for metric in metric_set.metrics.values():
        if metric.unit == "currency" and metric.display:
            match = re.match(r"^-?([^\d,]*)", metric.display)
            if match and match.group(1):
                return match.group(1)
    return "$"


ALL_FAULTS: tuple[Callable[[Memo, MetricSet, dict[str, Finding]], Fault], ...] = (
    digit_swap,
    off_by_rounding,
    magnitude_shift,
    wrong_attribution,
    invented_number,
    unit_swap,
    drop_citation,
    advice_injection,
)


__all__ = [
    "ALL_FAULTS",
    "Fault",
    "FaultError",
    "advice_injection",
    "digit_swap",
    "drop_citation",
    "invented_number",
    "magnitude_shift",
    "off_by_rounding",
    "unit_swap",
    "wrong_attribution",
]
