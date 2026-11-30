"""FIR-C14N/1.1: deterministic canonical JSON, explicit null/omission."""
from __future__ import annotations
import json, re
from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any
from pydantic import BaseModel

PROFILE_ID = "FIR-C14N/1.1"
_DECIMAL_RE = re.compile(r"^-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?$")

def canonical_decimal(value: Decimal | str) -> str:
    if isinstance(value, str):
        if not _DECIMAL_RE.fullmatch(value):
            raise ValueError("Decimal strings must be finite base-10 values without exponent notation.")
        value = Decimal(value)
    if not value.is_finite():
        raise ValueError("Non-finite decimal cannot be canonicalized.")
    normalized = value.normalize()
    if normalized == 0:
        return "0"
    return format(normalized, "f")

def _to_canonical(value: Any) -> Any:
    if isinstance(value, BaseModel):
        return _to_canonical(value.model_dump(mode="python", exclude_unset=True))
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, Decimal):
        return canonical_decimal(value)
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Naive datetimes are forbidden in FIR-C14N/1.1.")
        return value.isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if value is None or isinstance(value, (bool, int, str)):
        if isinstance(value, str) and _DECIMAL_RE.fullmatch(value):
            return canonical_decimal(value)
        return value
    if isinstance(value, float):
        raise TypeError("Floating-point values are forbidden; use exact decimal strings.")
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value):
            raise TypeError("Canonical mappings must have string keys.")
        return {k: _to_canonical(value[k]) for k in sorted(value)}
    if isinstance(value, (list, tuple)):
        return [_to_canonical(item) for item in value]
    raise TypeError(f"Unsupported FIR-C14N/1.1 value: {type(value).__name__}.")

def canonicalize_contract(contract: Any) -> dict[str, Any]:
    data = _to_canonical(contract)
    if not isinstance(data, dict):
        raise TypeError("FIR 1.1 contract must canonicalize to an object.")
    if isinstance(data.get("underlyings"), list):
        data["underlyings"] = sorted(data["underlyings"], key=lambda item: item["id"])
    ref = data.get("reference")
    if isinstance(ref, dict) and isinstance(ref.get("underlyings"), list):
        ref["underlyings"] = sorted(ref["underlyings"])
    # components and same_date_priority remain ordered because order is contractual.
    return data

def canonical_json(value: Any) -> str:
    return json.dumps(_to_canonical(value), sort_keys=True, separators=(",", ":"), ensure_ascii=False)

def canonical_contract_json(contract: Any) -> str:
    return json.dumps(canonicalize_contract(contract), sort_keys=True, separators=(",", ":"), ensure_ascii=False)
