"""Immutable, deterministic event contract for FK-EVENT/1.1."""
from __future__ import annotations
import hashlib
import json
from dataclasses import dataclass
from datetime import date
from typing import Any, Mapping

EVENT_SCHEMA_VERSION = "FK-EVENT/1.1"
EVENT_KINDS = frozenset({"INITIAL_FIXING", "OBSERVATION_FIXING", "MATURITY_REDEMPTION"})

def _canonical(value: Any) -> Any:
    if isinstance(value, dict):
        return {str(k): _canonical(value[k]) for k in sorted(value)}
    if isinstance(value, (tuple, list)):
        return [_canonical(v) for v in value]
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        raise TypeError("FK-EVENT/1.1 forbids binary floating-point payloads")
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"Unsupported event payload value: {type(value).__name__}")

def canonical_event_json(value: Any) -> str:
    if hasattr(value, "to_dict"):
        value = value.to_dict()
    return json.dumps(_canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)

@dataclass(frozen=True)
class RuntimeEvent:
    event_id: str
    event_schema_version: str
    event_kind: str
    contract_hash: str
    effective_date: str
    source_reference: str
    payload_json: str
    sequence: int

    def __post_init__(self) -> None:
        if self.event_schema_version != EVENT_SCHEMA_VERSION:
            raise ValueError("FK-EVENT/1.1 requires event_schema_version FK-EVENT/1.1")
        if self.event_kind not in EVENT_KINDS:
            raise ValueError(f"Unsupported FK-EVENT/1.1 event kind: {self.event_kind}")
        date.fromisoformat(self.effective_date)
        if not self.event_id or not self.contract_hash or not self.source_reference:
            raise ValueError("Event identity, contract hash and source reference are required")
        if self.sequence < 0:
            raise ValueError("Event sequence must be non-negative")
        if canonical_event_json(json.loads(self.payload_json)) != self.payload_json:
            raise ValueError("Event payload must be canonical JSON")
        identity = {
            "event_schema_version": self.event_schema_version,
            "event_kind": self.event_kind,
            "contract_hash": self.contract_hash,
            "effective_date": self.effective_date,
            "source_reference": self.source_reference,
            "payload": json.loads(self.payload_json),
            "sequence": self.sequence,
        }
        identity_bytes = (b"FINKERNEL" + bytes([0]) + EVENT_SCHEMA_VERSION.encode()
                          + bytes([0]) + b"IDENTITY" + bytes([0])
                          + canonical_event_json(identity).encode("utf-8"))
        if hashlib.sha256(identity_bytes).hexdigest() != self.event_id:
            raise ValueError("Event ID does not match its canonical identity")

    @property
    def event_hash(self) -> str:
        raw = b"FINKERNEL" + bytes([0]) + EVENT_SCHEMA_VERSION.encode() + bytes([0]) + b"EVENT" + bytes([0]) + canonical_event_json(self.to_dict()).encode("utf-8")
        return hashlib.sha256(raw).hexdigest()

    def to_dict(self) -> dict[str, Any]:
        return {
            "event_id": self.event_id, "event_schema_version": self.event_schema_version,
            "event_kind": self.event_kind, "contract_hash": self.contract_hash,
            "effective_date": self.effective_date, "source_reference": self.source_reference,
            "payload": json.loads(self.payload_json), "sequence": self.sequence,
        }

def build_event(*, event_kind: str, contract_hash: str, effective_date: str,
                source_reference: str, payload: Mapping[str, Any], sequence: int) -> RuntimeEvent:
    identity = {
        "event_schema_version": EVENT_SCHEMA_VERSION, "event_kind": event_kind,
        "contract_hash": contract_hash, "effective_date": effective_date,
        "source_reference": source_reference, "payload": _canonical(dict(payload)),
        "sequence": sequence,
    }
    event_id_payload = b"FINKERNEL" + bytes([0]) + EVENT_SCHEMA_VERSION.encode() + bytes([0]) + b"IDENTITY" + bytes([0]) + canonical_event_json(identity).encode("utf-8")
    event_id = hashlib.sha256(event_id_payload).hexdigest()
    return RuntimeEvent(event_id, EVENT_SCHEMA_VERSION, event_kind, contract_hash,
                        effective_date, source_reference, canonical_event_json(payload), sequence)

@dataclass(frozen=True)
class EventStream:
    events: tuple[RuntimeEvent, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "events", tuple(self.events))
        ids = [event.event_id for event in self.events]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate event identity in FK-EVENT/1.1 stream")
        if tuple(sorted(self.events, key=lambda e: (e.effective_date, e.sequence, e.event_id))) != self.events:
            raise ValueError("FK-EVENT/1.1 stream must be in deterministic date/sequence order")
        if len({event.contract_hash for event in self.events}) > 1:
            raise ValueError("An event stream cannot mix contract hashes")
