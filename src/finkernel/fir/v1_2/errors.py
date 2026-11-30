"""Stable FIR/1.2 error envelope."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
@dataclass(frozen=True)
class FIR12Error(Exception):
    code: str
    layer: str
    message_key: str
    context: dict[str, Any] | None = None
    retryability: str = "AFTER_INPUT_CHANGE"
    state_committed: bool = False
    def __str__(self) -> str: return f"{self.code}: {self.message_key}"
    def to_dict(self) -> dict[str, Any]:
        result = {"code": self.code, "layer": self.layer, "message_key": self.message_key, "retryability": self.retryability, "state_committed": False}
        if self.context: result["context"] = self.context
        return result
def fail(code: str, layer: str, message_key: str, **context: Any) -> None:
    raise FIR12Error(code, layer, message_key, context or None)
