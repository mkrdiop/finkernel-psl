"""Immutable lifecycle trace records."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ConditionEvaluation:
    condition_id: str
    reference: str
    operator: str
    left_operand: str
    right_operand: str
    result: bool


@dataclass(frozen=True)
class LifecycleTraceRecord:
    sequence: int
    run_id: str
    event_id: str | None
    event_kind: str
    effective_date: str | None
    previous_state: str
    next_state: str
    input_references: tuple[str, ...] = ()
    condition_evaluations: tuple[ConditionEvaluation, ...] = ()
    coupon_memory_before: str = "0"
    coupon_memory_after: str = "0"
    ledger_entry_ids: tuple[str, ...] = ()
    termination_reason: str | None = None
    suppression_reason: str | None = None
    diagnostic_code: str | None = None
    nominal_date: str | None = None
    payment_date: str | None = None
    component_id: str | None = None
    observation_index: int | None = None
    phase: int | None = None
    priority_rank: int | None = None
    ordering_key: tuple[str, ...] = ()
    contract_hash: str = ""
    calendar_bundle_hash: str = ""
    fixing_snapshot_hash: str = ""
    calendar_bundle_id: str = ""
    calendar_bundle_version: str = ""
    runtime_version: str = "1.0.0"
    event_schema_version: str = "1.0"

    def __post_init__(self) -> None:
        object.__setattr__(self, "input_references", tuple(self.input_references))
        object.__setattr__(self, "condition_evaluations", tuple(self.condition_evaluations))
        object.__setattr__(self, "ledger_entry_ids", tuple(self.ledger_entry_ids))
        object.__setattr__(self, "ordering_key", tuple(self.ordering_key))
        if self.sequence < 0 or not self.run_id:
            raise ValueError("Trace sequence and run identity are required")
