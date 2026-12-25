"""Facts about the uploaded cells that ``Financials`` cannot carry.

``Financials`` holds numbers, so it cannot say which source row was blank or where
a negative value sat. Evidence records just those locations, never cell values.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .codes import PNL


@dataclass(frozen=True, slots=True)
class TableFacts:
    months: tuple[str, ...] = ()
    month_columns: tuple[int, ...] = ()
    blank_rows: tuple[int, ...] = ()
    negative_cells: tuple[tuple[int, int], ...] = ()


@dataclass(frozen=True, slots=True)
class Evidence:
    pnl: TableFacts = field(default_factory=TableFacts)
    balance_sheet: TableFacts = field(default_factory=TableFacts)

    def facts(self, sheet: str) -> TableFacts:
        return self.pnl if sheet == PNL else self.balance_sheet

    def column_of(self, sheet: str, month: str) -> int | None:
        facts = self.facts(sheet)
        if month not in facts.months:
            return None
        return facts.month_columns[facts.months.index(month)]
