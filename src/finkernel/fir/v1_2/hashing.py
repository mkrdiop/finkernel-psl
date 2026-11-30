"""Domain-separated SHA-256 functions for FIR/1.2 artifacts."""
from __future__ import annotations
import hashlib
from typing import Any
from .canonicalizer import canonical_bytes
FIR_RECORD_DOMAIN = "FIR-C14N/1.2"
EVENT_DOMAIN = "FK-EVENT/1.2"
PROFILE_DOMAIN = "FK-EXEC-PROFILE/1.2"
CCA_DOMAIN = "FK-CCA/1.2"
CORPUS_DOMAIN = "FK-CONFORMANCE-CORPUS/1.2"
def domain_hash(domain: str, payload: Any) -> str:
    if not domain or not domain.isascii(): raise ValueError("Hash domain must be non-empty ASCII")
    return hashlib.sha256(domain.encode("ascii") + b"\x00" + canonical_bytes(payload)).hexdigest()
def hash_bytes(domain: str, payload: bytes) -> str:
    if not domain or not domain.isascii(): raise ValueError("Hash domain must be non-empty ASCII")
    return hashlib.sha256(domain.encode("ascii") + b"\x00" + payload).hexdigest()
def record_hash(record: dict[str, Any]) -> str:
    value = dict(record); value.pop("record_hash", None)
    return domain_hash(FIR_RECORD_DOMAIN, value)
