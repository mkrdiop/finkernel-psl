"""FIR/1.2 additive execution kernel.

The legacy FIR/1.0 and FIR/1.1 imports remain unchanged.
"""
from .core import (
    SET,
    HARD_LIMITS,
    ExactRatio,
    FIR12Error,
    FIR12Runtime,
    RationalAmount,
    CompiledContractArtifact,
    RuntimeResult,
    accrue,
    canonical_bytes,
    domain_hash,
    event_hash,
    make_obligation,
    order_events,
    parse_strict_json,
    profile_hash,
    record_hash,
    settlement_projection,
    validate_event,
    validate_profile,
)

__all__ = [
    "SET", "HARD_LIMITS", "ExactRatio", "FIR12Error", "FIR12Runtime",
    "RationalAmount", "CompiledContractArtifact", "RuntimeResult", "accrue",
    "canonical_bytes", "domain_hash", "event_hash", "make_obligation",
    "order_events", "parse_strict_json", "profile_hash", "record_hash",
    "settlement_projection", "validate_event", "validate_profile",
]
