"""Version-isolated contractual runtime API for FK-RUNTIME/1.1."""
from .calendar import (
    ObservationSlot, RuntimeCalendarError, build_lifecycle_event_stream,
    build_observation_plan, resolve_bundle, settlement_due_date,
)
from .dispatch import RuntimeDispatch, RuntimeVersionTuple, UnsupportedRuntimeVersion, dispatch_runtime
from .events import EVENT_SCHEMA_VERSION, EventStream, RuntimeEvent, build_event
from .reducer import (
    LifecycleError, LifecycleResult, PrincipalPaymentObligation, RuntimeState,
    reduce_lifecycle,
)
from .rounding import SettlementRoundingResult, decimal_text, exact_decimal, round_for_payment_obligation

RUNTIME_VERSION = "FK-RUNTIME/1.1"

__all__ = [
    "EVENT_SCHEMA_VERSION", "RUNTIME_VERSION", "ObservationSlot",
    "RuntimeCalendarError", "build_lifecycle_event_stream", "build_observation_plan",
    "resolve_bundle", "settlement_due_date", "RuntimeDispatch", "RuntimeVersionTuple",
    "UnsupportedRuntimeVersion", "dispatch_runtime", "EventStream", "RuntimeEvent",
    "build_event", "LifecycleError", "LifecycleResult", "PrincipalPaymentObligation",
    "RuntimeState", "reduce_lifecycle", "SettlementRoundingResult", "decimal_text",
    "exact_decimal", "round_for_payment_obligation",
]
