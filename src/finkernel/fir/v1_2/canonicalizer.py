"""FIR-C14N/1.2 canonical JSON profile."""
from __future__ import annotations
import json
from dataclasses import asdict, is_dataclass
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any
from pydantic import BaseModel
MAX_SAFE_INTEGER = 9_007_199_254_740_991
def _reject_surrogates(value: str) -> None:
    if any(0xD800 <= ord(ch) <= 0xDFFF for ch in value): raise ValueError("Unpaired surrogate code points are forbidden")
def to_canonical(value: Any) -> Any:
    if isinstance(value, BaseModel): return to_canonical(value.model_dump(mode="python", exclude_unset=True))
    if is_dataclass(value): return to_canonical(asdict(value))
    if isinstance(value, Enum): return to_canonical(value.value)
    if isinstance(value, datetime):
        if value.tzinfo is None or value.utcoffset() is None: raise ValueError("Naive datetime is forbidden")
        return value.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    if isinstance(value, date): return value.isoformat()
    if value is None or isinstance(value, (bool, str)):
        if isinstance(value, str): _reject_surrogates(value)
        return value
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER: raise ValueError("JSON integer exceeds FIR-C14N/1.2 safe integer bound")
        return value
    if isinstance(value, float): raise TypeError("Floating-point values are forbidden in FIR-C14N/1.2")
    if isinstance(value, dict):
        if not all(isinstance(k, str) for k in value): raise TypeError("Canonical object keys must be strings")
        result = {}
        for key in sorted(value):
            _reject_surrogates(key); result[key] = to_canonical(value[key])
        return result
    if isinstance(value, (tuple, list)): return [to_canonical(item) for item in value]
    raise TypeError(f"Unsupported canonical value: {type(value).__name__}")
def canonical_json(value: Any) -> str:
    return json.dumps(to_canonical(value), ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)
def canonical_bytes(value: Any) -> bytes: return canonical_json(value).encode("utf-8")
def parse_json_strict(raw: str | bytes) -> Any:
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result: raise ValueError("DUPLICATE_OBJECT_KEY")
            result[key] = value
        return result
    def reject_number(token): raise ValueError("INVALID_JSON_NUMBER")
    def parse_int(token):
        value = int(token)
        if abs(value) > MAX_SAFE_INTEGER: raise ValueError("INVALID_JSON_NUMBER")
        return value
    text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    if text.startswith("\ufeff"): raise ValueError("UTF8_BOM_FORBIDDEN")
    value = json.loads(text, object_pairs_hook=pairs, parse_float=reject_number, parse_constant=reject_number, parse_int=parse_int)
    return to_canonical(value)
