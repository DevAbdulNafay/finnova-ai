"""Number extraction, normalization and checking (Milestone 5a).

Public surface for the verifier. The retry/drop/fallback loop and multi-attempt
VerificationReport assembly live in Milestone 5b (narration); this package
provides the single-pass primitives they build on.
"""

from . import codes, faults
from .check import (
    ClaimResult,
    Span,
    VerifyResult,
    check_structure,
    verify_claim,
    verify_claim_detailed,
    verify_text,
    verify_text_detailed,
)
from .config import VerifierConfig, load_verifier_config
from .faults import ALL_FAULTS, Fault
from .numbers import Token, extract_numbers
from .report import ordered_claims, verify_memo

__all__ = [
    "ALL_FAULTS",
    "ClaimResult",
    "Fault",
    "Span",
    "Token",
    "VerifierConfig",
    "VerifyResult",
    "check_structure",
    "codes",
    "extract_numbers",
    "faults",
    "load_verifier_config",
    "ordered_claims",
    "verify_claim",
    "verify_claim_detailed",
    "verify_memo",
    "verify_text",
    "verify_text_detailed",
]
