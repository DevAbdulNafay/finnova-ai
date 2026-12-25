"""Built-in demo businesses (docs/SPEC.md section 5A).

Reads the demo registry from ``config/demos.yaml`` and loads a demo's synthetic
CSVs through the same ingest path as a real upload. Synthetic data only.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from client_translator.ingest import Files, SourceFile, load
from client_translator.schema import BusinessContext, Financials

ROOT = Path(__file__).resolve().parents[1]
DEMOS_PATH = ROOT / "config" / "demos.yaml"
SYNTHETIC_DIR = ROOT / "data" / "synthetic"


@dataclass(frozen=True, slots=True)
class Demo:
    slug: str
    name: str
    segment: str
    currency_code: str
    currency_symbol: str
    blurb: str

    def context(self) -> BusinessContext:
        return BusinessContext(
            name=self.name,
            currency_code=self.currency_code,
            currency_symbol=self.currency_symbol,
            segment=self.segment,  # type: ignore[arg-type]
        )


@lru_cache(maxsize=1)
def _load(path: Path) -> dict[str, Demo]:
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    demos = {}
    for spec in data.get("demos", []) or []:
        demo = Demo(
            slug=spec["slug"],
            name=spec["name"],
            segment=spec["segment"],
            currency_code=spec["currency_code"],
            currency_symbol=spec["currency_symbol"],
            blurb=spec.get("blurb", ""),
        )
        demos[demo.slug] = demo
    return demos


def list_demos() -> list[Demo]:
    return list(_load(DEMOS_PATH).values())


def get_demo(slug: str) -> Demo | None:
    return _load(DEMOS_PATH).get(slug)


def load_demo_financials(slug: str) -> Financials:
    folder = SYNTHETIC_DIR / slug
    return load(
        Files(
            pnl=SourceFile.from_path(folder / "pnl.csv"),
            balance_sheet=SourceFile.from_path(folder / "balance_sheet.csv"),
        )
    )


__all__ = ["Demo", "get_demo", "list_demos", "load_demo_financials"]
