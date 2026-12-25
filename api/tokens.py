"""Access tokens (docs/SPEC.md section 5A, docs/DECISIONS.md D15).

A token is ``secrets.token_urlsafe(32)``; only its SHA-256 hex digest is stored.
Tokens are never logged.
"""

from __future__ import annotations

import hashlib
import secrets


def new_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


__all__ = ["hash_token", "new_token"]
