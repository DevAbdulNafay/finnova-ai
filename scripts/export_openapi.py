"""Write api/openapi.json from the FastAPI app (docs/DECISIONS.md D18)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from api.main import app  # noqa: E402


def main() -> None:
    output = ROOT / "api" / "openapi.json"
    output.write_text(
        json.dumps(app.openapi(), indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {output}")


if __name__ == "__main__":
    main()
