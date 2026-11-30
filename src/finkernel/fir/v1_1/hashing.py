"""Versioned, domain-separated SHA-256 for FIR 1.1."""
from __future__ import annotations
import hashlib
from typing import Any
from .canonicalizer import canonical_contract_json, canonical_json

_PREFIX = b"FINKERNEL\\x00FIR/1.1\\x00"
_RECORD_DOMAINS = {"COUPON_MEMORY_BALANCE","PAYMENT_OBLIGATION","SETTLEMENT_EVIDENCE","MATURITY_DISPOSITION_EVIDENCE"}

def compute_contract_hash(contract: Any) -> str:
    payload = _PREFIX + b"CONTRACT\\x00" + canonical_contract_json(contract).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()

def compute_record_hash(record: Any, domain: str) -> str:
    if domain not in _RECORD_DOMAINS:
        raise ValueError(f"Unsupported FIR 1.1 record hash domain: {domain}")
    payload = _PREFIX + domain.encode("ascii") + b"\\x00" + canonical_json(record).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()
