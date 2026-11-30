"""FK-RUNTIME/1.2 reference reducer; no external side effects."""
from .reducer import FIR12Runtime, LifecycleState, RuntimeResult, RUNTIME_VERSION
from .events import EventEnvelope, validate_and_order_events
__all__=["FIR12Runtime","LifecycleState","RuntimeResult","RUNTIME_VERSION","EventEnvelope","validate_and_order_events"]
