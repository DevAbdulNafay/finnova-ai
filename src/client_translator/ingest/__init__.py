"""File loaders, taxonomy mapping and validation (Milestone 2).

Public surface:

- ``load(files)`` returns ``Financials`` or raises ``IngestError`` when the upload
  has an error-level issue. Warnings do not block.
- ``validate(financials)`` applies the rules to an already-parsed table.
- ``check(files)`` always returns a ``ValidationReport``; the API uses this.
"""

from .codes import BALANCE_SHEET, CODE_ORDER, PNL, level_for, table_label
from .evidence import Evidence, TableFacts
from .loaders import IngestError, ParsedInput, check, load, parse
from .sources import Files, SourceFile
from .taxonomy import Taxonomy, load_taxonomy
from .validate import validate

__all__ = [
    "BALANCE_SHEET",
    "CODE_ORDER",
    "PNL",
    "Evidence",
    "Files",
    "IngestError",
    "ParsedInput",
    "SourceFile",
    "TableFacts",
    "Taxonomy",
    "check",
    "level_for",
    "load",
    "load_taxonomy",
    "parse",
    "table_label",
    "validate",
]
