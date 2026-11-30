"""Version-isolated contractual runtime primitives for FK-RUNTIME/1.1."""
from .dispatch import RuntimeDispatch, RuntimeVersionTuple, UnsupportedRuntimeVersion, dispatch_runtime
from .events import EVENT_SCHEMA_VERSION, EventStream, RuntimeEvent, build_event
from .reducer import LifecycleError, LifecycleResult, RuntimeState, reduce_lifecycle
from .rounding import SettlementRoundingResult, decimal_text, exact_decimal, round_for_payment_obligation

RUNTIME_VERSION = "FK-RUNTIME/1.1"

__all__ = [
    "EVENT_SCHEMA_VERSION", "RUNTIME_VERSION", "RuntimeDispatch",
    "RuntimeVersionTuple", "UnsupportedRuntimeVersion", "dispatch_runtime",
    "EventStream", "RuntimeEvent", "build_event", "LifecycleError",
    "LifecycleResult", "RuntimeState", "reduce_lifecycle",
    "SettlementRoundingResult", "decimal_text", "exact_decimal",
    "round_for_payment_obligation",
]
