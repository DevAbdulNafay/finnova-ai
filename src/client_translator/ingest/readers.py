"""Turn an uploaded file into rows of text without interpreting them.

Reading stops at ``Sheet``: the header and the raw cell text. Taxonomy mapping,
month parsing and number parsing belong to ``loaders``. Nothing here logs a cell.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from io import BytesIO, StringIO
from zipfile import BadZipFile

from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException

from .sources import SourceFile

PNL_SHEET_NAMES = ("p&l", "pnl", "profit and loss", "profit & loss", "p and l")
BS_SHEET_NAMES = ("balance sheet", "bs", "balance")


class ReadError(Exception):
    """The upload could not be turned into rows."""


@dataclass(frozen=True, slots=True)
class Sheet:
    header: tuple[str | None, ...]
    rows: tuple[tuple[str | None, ...], ...]


def _cell(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value.strip() or None
    return str(value)


def _table(rows: list[tuple[str | None, ...]]) -> Sheet:
    if not rows:
        return Sheet(header=(), rows=())
    return Sheet(header=rows[0], rows=tuple(rows[1:]))


def read_csv(source: SourceFile) -> Sheet:
    try:
        text = source.content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ReadError("the file is not valid UTF-8 text") from exc
    reader = csv.reader(StringIO(text))
    return _table([tuple(_cell(cell) for cell in row) for row in reader])


def read_workbook(source: SourceFile) -> dict[str, Sheet]:
    try:
        workbook = load_workbook(BytesIO(source.content), read_only=True, data_only=True)
        try:
            return {
                worksheet.title: _table(
                    [
                        tuple(_cell(cell) for cell in row)
                        for row in worksheet.iter_rows(values_only=True)
                    ]
                )
                for worksheet in workbook.worksheets
            }
        finally:
            workbook.close()
    except (BadZipFile, InvalidFileException, KeyError, ValueError, OSError) as exc:
        raise ReadError("the workbook is not readable") from exc


def normalise_sheet_name(name: str) -> str:
    return " ".join(name.strip().lower().replace("_", " ").split())


def find_sheet(sheets: dict[str, Sheet], aliases: tuple[str, ...]) -> Sheet | None:
    for title, sheet in sheets.items():
        if normalise_sheet_name(title) in aliases:
            return sheet
    return None
