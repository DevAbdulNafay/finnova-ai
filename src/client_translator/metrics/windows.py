"""L3M, P3M, F3M and year-on-year windows (docs/SPEC.md section 3).

Day counts are real calendar days, so a 31-day month counts 31 and February
counts 28 or 29. Month names are always ``YYYY-MM``.
"""

from __future__ import annotations

import calendar
from collections.abc import Sequence
from dataclasses import dataclass

MONTH_NAME_LENGTH = 7


def parse_month(name: str) -> tuple[int, int]:
    if len(name) != MONTH_NAME_LENGTH or name[4] != "-":
        raise ValueError(f"not a YYYY-MM month: {name!r}")
    year = int(name[:4])
    month = int(name[5:7])
    if not 1 <= month <= 12:
        raise ValueError(f"not a YYYY-MM month: {name!r}")
    return year, month


def month_name(year: int, month: int) -> str:
    return f"{year:04d}-{month:02d}"


def shift_month(name: str, delta: int) -> str:
    """Move ``name`` by ``delta`` months (negative moves into the past)."""
    year, month = parse_month(name)
    index = year * 12 + (month - 1) + delta
    return month_name(index // 12, index % 12 + 1)


def days_in_month(name: str) -> int:
    year, month = parse_month(name)
    return calendar.monthrange(year, month)[1]


def window_days(months: Sequence[str]) -> int:
    return sum(days_in_month(month) for month in months)


@dataclass(frozen=True, slots=True)
class Windows:
    """The windows a computation uses. ``f3m``/``yoy`` are ``None`` when unavailable."""

    months: tuple[str, ...]
    l3m: tuple[str, ...]
    p3m: tuple[str, ...]
    f3m: tuple[str, ...] | None
    yoy: tuple[str, ...] | None

    @property
    def last_month(self) -> str:
        return self.months[-1]

    @property
    def f3m_end_month(self) -> str:
        if self.f3m is None:
            raise ValueError("the first-3-months window is not available")
        return self.f3m[-1]

    @property
    def p3m_end_month(self) -> str:
        return self.p3m[-1]

    def days(self, months: Sequence[str]) -> int:
        return window_days(months)


def windows(months: Sequence[str]) -> Windows:
    """Build the windows. N must be at least 6 (docs/SPEC.md section 3)."""
    names = tuple(months)
    if len(names) < 6:
        raise ValueError("at least 6 months are required to compute metrics")
    if len(set(names)) != len(names):
        raise ValueError("month names must be unique")
    l3m = names[-3:]
    p3m = names[-6:-3]
    f3m = names[:3] if len(names) >= 9 else None
    yoy: tuple[str, ...] | None = None
    if len(names) >= 24:
        candidates = tuple(shift_month(month, -12) for month in l3m)
        if all(month in names for month in candidates):
            yoy = candidates
    return Windows(months=names, l3m=l3m, p3m=p3m, f3m=f3m, yoy=yoy)


__all__ = [
    "Windows",
    "days_in_month",
    "month_name",
    "parse_month",
    "shift_month",
    "window_days",
    "windows",
]
