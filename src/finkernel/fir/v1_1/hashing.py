"""Versioned, domain-separated SHA-256 for FIR 1.1."""
from __future__ import annotations
import hashlib
from typing import Any
from pydantic import BaseModel
from .canonicalizer import canonical_contract_json, canonical_json

_PREFIX = b"FINKERNEL\x00FIR/1.1\x00"
_RECORD_DOMAINS = {
    "COUPON_MEMORY_BALANCE": "coupon_memory_balance",
    "PAYMENT_OBLIGATION": "payment_obligation",
    "SETTLEMENT_EVIDENCE": "settlement_evidence",
    "MATURITY_DISPOSITION_EVIDENCE": "maturity_disposition_evidence",
}

def compute_contract_hash(contract: Any) -> str:
    payload = _PREFIX + b"CONTRACT\x00" + canonical_contract_json(contract).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def compute_configuration_hash(configuration: Any) -> str:
    if not isinstance(configuration, dict):
        raise TypeError("FIR 1.1 configuration must be an object.")
    payload = _PREFIX + b"CONFIGURATION\x00" + canonical_json(configuration).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def compute_record_hash(record: Any, domain: str) -> str:
    expected_type = _RECORD_DOMAINS.get(domain)
    if expected_type is None:
        raise ValueError(f"Unsupported FIR 1.1 record hash domain: {domain}")
    actual_type = record.record_type if isinstance(record, BaseModel) else record.get("record_type") if isinstance(record, dict) else None
    if actual_type != expected_type:
        raise ValueError(f"Hash domain {domain} cannot be used for record_type {actual_type!r}.")
    payload = _PREFIX + domain.encode("ascii") + b"\x00" + canonical_json(record).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
