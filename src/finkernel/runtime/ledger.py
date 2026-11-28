"""Immutable contractual cashflow ledger for the PSL 1.0 runtime."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Iterable


@dataclass(frozen=True)
class CashflowEntry:
    entry_id: str
    cashflow_type: str
    source_event_id: str
    component_id: str
    amount: Decimal
    currency: str
    direction: str
    contractual_event_date: str
    payment_date: str
    accrual_start_date: str | None
    accrual_end_date: str | None
    calculation_inputs: tuple[tuple[str, str], ...]
    rounding_evidence: str
    settlement_status: str = "UNSETTLED"

    def __post_init__(self) -> None:
        object.__setattr__(self, "calculation_inputs", tuple(self.calculation_inputs))
        if not self.entry_id or not self.source_event_id or not self.component_id:
            raise ValueError("Cashflow identity and source event are required")
        if self.cashflow_type not in {"COUPON", "PRINCIPAL"}:
            raise ValueError(f"Unsupported cashflow type: {self.cashflow_type}")
        if not isinstance(self.amount, Decimal) or not self.amount.is_finite() or self.amount <= 0:
            raise ValueError("Cashflow amount must be a positive finite Decimal")
        if not self.currency or self.direction != "ISSUER_TO_HOLDER":
            raise ValueError("Cashflow currency and explicit direction are required")
        if self.settlement_status != "UNSETTLED":
            raise ValueError("SFI-13 does not assert external settlement evidence")
        if not self.rounding_evidence:
            raise ValueError("Rounding evidence is required")

    @property
    def amount_text(self) -> str:
        text = format(self.amount, "f")
        if "." in text:
            text = text.rstrip("0").rstrip(".")
        return text or "0"


@dataclass(frozen=True)
class CashflowLedger:
    """Append-only value object; adding an entry returns a new ledger."""

    entries: tuple[CashflowEntry, ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(self, "entries", tuple(self.entries))
        ids = [entry.entry_id for entry in self.entries]
        actions = [
            (entry.source_event_id, entry.cashflow_type, entry.component_id)
            for entry in self.entries
        ]
        if len(ids) != len(set(ids)):
            raise ValueError("Duplicate cashflow entry ID")
        if len(actions) != len(set(actions)):
            raise ValueError("Duplicate contractual action booking")

    def add(self, entry: CashflowEntry) -> "CashflowLedger":
        return CashflowLedger(self.entries + (entry,))

    def reconcile(self, trace: Iterable[object]) -> tuple[tuple[str, str, str, str, str], ...]:
        """Verify one-to-one trace linkage and return event-level ledger totals."""
        emitted: dict[str, str] = {}
        trace_events: set[str] = set()
        for record in trace:
            event_id = getattr(record, "event_id", None)
            if event_id is None:
                continue
            trace_events.add(event_id)
            for entry_id in getattr(record, "ledger_entry_ids", ()):
                if entry_id in emitted:
                    raise ValueError(f"Ledger entry {entry_id} is emitted by multiple trace records")
                emitted[entry_id] = event_id

        ledger_ids = {entry.entry_id for entry in self.entries}
        if ledger_ids != set(emitted):
            raise ValueError("Ledger entries and trace-emitted entry IDs do not reconcile")

        totals: dict[tuple[str, str, str, str], Decimal] = {}
        for entry in self.entries:
            if entry.source_event_id not in trace_events:
                raise ValueError(f"Cashflow {entry.entry_id} has no source trace event")
            if emitted.get(entry.entry_id) != entry.source_event_id:
                raise ValueError(f"Cashflow {entry.entry_id} source event mismatch")
            key = (
                entry.source_event_id, entry.cashflow_type,
                entry.currency, entry.direction,
            )
            totals[key] = totals.get(key, Decimal("0")) + entry.amount

        return tuple(
            (event_id, cashflow_type, currency, direction, format(amount, "f"))
            for (event_id, cashflow_type, currency, direction), amount in sorted(totals.items())
        )
