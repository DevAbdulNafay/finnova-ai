"""The category taxonomy from ``config/taxonomy.yaml``.

Mapping is normalisation only: case, spaces, underscores and hyphens are ignored,
so "Other Income" and "other-income" both mean ``other_income``. A name that is
still not in the taxonomy is an E105 error; it is never guessed at.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from .codes import PNL

CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "taxonomy.yaml"


@dataclass(frozen=True, slots=True)
class Taxonomy:
    pnl: tuple[str, ...]
    balance_sheet: tuple[str, ...]

    def categories(self, sheet: str) -> tuple[str, ...]:
        return self.pnl if sheet == PNL else self.balance_sheet

    def canonical(self, sheet: str, value: str) -> str | None:
        name = "_".join(value.strip().lower().replace("-", " ").replace("_", " ").split())
        return name if name in self.categories(sheet) else None


@lru_cache(maxsize=4)
def _load(path: Path) -> Taxonomy:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return Taxonomy(pnl=tuple(data["pnl"]), balance_sheet=tuple(data["balance_sheet"]))


def load_taxonomy(path: str | Path | None = None) -> Taxonomy:
    resolved = Path(path) if path is not None else CONFIG_PATH
    return _load(resolved.resolve())
