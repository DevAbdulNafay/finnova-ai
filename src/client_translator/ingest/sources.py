"""Uploaded bytes, held in memory only (docs/SPEC.md section 9).

A ``SourceFile`` is never written to disk and its name is never used in a message,
a log line or an LLM call. The name is only used to keep two uploads apart.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class SourceFile:
    name: str
    content: bytes

    @classmethod
    def from_path(cls, path: str | Path) -> SourceFile:
        resolved = Path(path)
        return cls(name=resolved.name, content=resolved.read_bytes())

    @classmethod
    def from_bytes(cls, name: str, content: bytes) -> SourceFile:
        return cls(name=name, content=bytes(content))


@dataclass(frozen=True, slots=True)
class Files:
    """Either two CSV files, or one workbook with a P&L and a Balance Sheet sheet."""

    pnl: SourceFile | None = None
    balance_sheet: SourceFile | None = None
    workbook: SourceFile | None = None

    def __post_init__(self) -> None:
        if self.workbook is not None and (self.pnl is not None or self.balance_sheet is not None):
            raise ValueError("supply either two CSV files or one workbook, not both")

    @classmethod
    def from_paths(cls, pnl: str | Path, balance_sheet: str | Path) -> Files:
        return cls(pnl=SourceFile.from_path(pnl), balance_sheet=SourceFile.from_path(balance_sheet))

    @classmethod
    def from_workbook(cls, workbook: str | Path) -> Files:
        return cls(workbook=SourceFile.from_path(workbook))
