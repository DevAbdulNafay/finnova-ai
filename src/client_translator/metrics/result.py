"""A metric value or a plain-language reason it is not available.

Every formula returns ``Result``. A division by zero or a missing base never
produces NaN or infinity: it returns ``Unavailable`` with a reason that is
rendered from ``config/copy_en.yaml``.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Unavailable:
    reason: str


Result = float | Unavailable
