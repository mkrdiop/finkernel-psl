"""Version-isolated contractual runtime primitives for FK-RUNTIME/1.1."""

from .rounding import (
    SettlementRoundingResult,
    decimal_text,
    exact_decimal,
    round_for_payment_obligation,
)

RUNTIME_VERSION = "FK-RUNTIME/1.1"
EVENT_SCHEMA_VERSION = "FK-EVENT/1.1"

__all__ = [
    "EVENT_SCHEMA_VERSION",
    "RUNTIME_VERSION",
    "SettlementRoundingResult",
    "decimal_text",
    "exact_decimal",
    "round_for_payment_obligation",
]
