"""Deterministic, immutable PSL 1.1 lifecycle reducer.

The reducer consumes pre-scheduled, versioned events and exact decimal fixing
payloads. It never imports or mutates the PSL 1.0 reducer.
"""
from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from typing import Mapping

from finkernel.fir.v1_1.models import (
    FIR11CouponMemoryBalance, FIR11PaymentObligation,
    FIR11MaturityDispositionEvidence, FIR11RecordProvenance,
)
from .events import EVENT_SCHEMA_VERSION, EventStream, RuntimeEvent
from .rounding import decimal_text, exact_decimal, round_for_payment_obligation

RUNTIME_VERSION = "FK-RUNTIME/1.1"
_NAMESPACE = uuid.UUID("d57a1d10-c62c-4d48-a36a-6b1b93f41a11")


class LifecycleError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class RuntimeState:
    status: str = "ACTIVE"
    coupon_memory: str = "0"
    memory_source_event_ids: tuple[str, ...] = ()
    obligations: tuple[FIR11PaymentObligation, ...] = ()
    memory_records: tuple[FIR11CouponMemoryBalance, ...] = ()
    disposition: FIR11MaturityDispositionEvidence | None = None
    processed_event_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class LifecycleResult:
    runtime_version: str
    event_schema_version: str
    contract_hash: str
    state: RuntimeState
    replayed_event_ids: tuple[str, ...] = ()


def _uuid(value: str) -> str:
    return str(uuid.uuid5(_NAMESPACE, value))


def _provenance(*, record_id: str, event: RuntimeEvent, contract_hash: str) -> FIR11RecordProvenance:
    return FIR11RecordProvenance(
        record_id=record_id,
        recorded_at=event.effective_date + "T00:00:00Z",
        source_event_id=event.event_id,
        source_event_hash=event.event_hash,
        contract_hash=contract_hash,
        psl_version="1.1",
        fir_version="1.1",
        runtime_contract_version=RUNTIME_VERSION,
        event_schema_version=EVENT_SCHEMA_VERSION,
        canonicalization_profile="FIR-C14N/1.1",
        conformance_profile="FK-CONFORMANCE/1.1",
    )


def _condition(value: Decimal, operator: str, threshold: Decimal) -> bool:
    return {
        "GTE": value >= threshold, "GT": value > threshold,
        "LTE": value <= threshold, "LT": value < threshold,
    }[operator]


def _day_fraction(start: date, end: date, convention: str) -> Decimal:
    if end <= start:
        raise LifecycleError("FK-RUNTIME-E-ACCRUAL-001", "Accrual end must be after accrual start")
    if convention == "ACT_360":
        return Decimal((end - start).days) / Decimal(360)
    if convention == "ACT_365F":
        return Decimal((end - start).days) / Decimal(365)
    if convention == "30_360":
        d1 = min(start.day, 30)
        d2 = min(end.day, 30) if d1 == 30 else end.day
        days = (end.year - start.year) * 360 + (end.month - start.month) * 30 + d2 - d1
        return Decimal(days) / Decimal(360)
    raise LifecycleError("FK-RUNTIME-E-ACCRUAL-002", "Unsupported day-count convention")


def _due_date(event_date: date, lag: int, unit: str) -> str:
    if unit == "calendar_days":
        return (event_date + timedelta(days=lag)).isoformat()
    # Business-day lags require a versioned holiday-calendar provider. Fail
    # closed rather than approximating TARGET/NYSE/TOKYO/LONDON holidays.
    raise LifecycleError("FK-RUNTIME-E-CALENDAR-001", "Business-day settlement requires a bound calendar provider")


def _make_obligation(*, amount: Decimal, event: RuntimeEvent, contract,
                     contract_hash: str, balance_ids: tuple[str, ...],
                     action_key: str) -> FIR11PaymentObligation | None:
    terms = contract.execution_terms.coupon
    rounded = round_for_payment_obligation(
        amount, currency=terms.settlement_currency,
        precision=terms.settlement_precision, rounding_mode=terms.rounding_mode,
    )
    obligation_id = _uuid(contract_hash + ":" + event.event_id + ":" + action_key)
    record = FIR11PaymentObligation(
        record_type="payment_obligation",
        obligation_id=obligation_id,
        product_id=contract.product.id,
        contract_hash=contract_hash,
        source_memory_balance_ids=balance_ids,
        exact_amount=rounded.exact_amount,
        settlement_amount=rounded.settlement_amount,
        settlement_currency=rounded.currency,
        settlement_precision=rounded.precision,
        rounding_mode=rounded.rounding_mode,
        rounding_difference=rounded.rounding_difference,
        created_at=event.effective_date + "T00:00:00Z",
        due_date=_due_date(date.fromisoformat(event.effective_date),
                           contract.terms.settlement.payment_lag,
                           contract.terms.settlement.payment_lag_unit),
        provenance=_provenance(record_id=obligation_id, event=event, contract_hash=contract_hash),
    )
    return record


def reduce_lifecycle(*, contract, contract_hash: str, events: EventStream,
                     initial_fixings: Mapping[str, str | Decimal],
                     state: RuntimeState | None = None) -> LifecycleResult:
    """Reduce a deterministic event stream; identical replays are no-ops."""
    if contract.fir_version != "1.1" or len(contract_hash) != 64:
        raise LifecycleError("FK-RUNTIME-E-VERSION-001", "A FIR 1.1 contract and SHA-256 contract hash are required")
    state = state or RuntimeState()
    if state.status != "ACTIVE":
        if events.events:
            raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "Terminal lifecycle state cannot accept new events")
        return LifecycleResult(RUNTIME_VERSION, EVENT_SCHEMA_VERSION, contract_hash, state)
    if any(e.contract_hash != contract_hash for e in events.events):
        raise LifecycleError("FK-RUNTIME-E-HASH-001", "Event contract hash does not match runtime contract")
    processed = set(state.processed_event_ids)
    obligations = list(state.obligations)
    memory_records = list(state.memory_records)
    memory = exact_decimal(state.coupon_memory)
    source_ids = list(state.memory_source_event_ids)
    replayed: list[str] = []
    status = state.status
    disposition = state.disposition

    coupons = [c for c in contract.components if c.kind == "MEMORY_COUPON"]
    autocalls = [c for c in contract.components if c.kind == "AUTOCALL"]
    if len(coupons) != 1:
        raise LifecycleError("FK-RUNTIME-E-POLICY-001", "Exactly one memory coupon component is required")
    coupon = coupons[0]
    policy = coupon.params.memory
    if policy.enabled and policy.unpaid_coupon != "accumulate":
        raise LifecycleError("FK-RUNTIME-E-POLICY-002", "Missing or invalid coupon memory accumulation policy")
    if not contract.execution_terms.maturity_redemption.coupon_memory_disposition.action:
        raise LifecycleError("FK-RUNTIME-E-POLICY-003", "Explicit maturity disposition is required")

    previous_date = None
    for event in events.events:
        if event.event_id in processed:
            replayed.append(event.event_id)
            continue
        event_date = date.fromisoformat(event.effective_date)
        if previous_date and event_date < previous_date:
            raise LifecycleError("FK-RUNTIME-E-ORDER-001", "Events must be processed chronologically")
        previous_date = event_date
        payload = json.loads(event.payload_json)
        if event.event_kind == "INITIAL_FIXING":
            if event.source_reference not in initial_fixings:
                raise LifecycleError("FK-RUNTIME-E-FIXING-001", "Initial fixing source is missing")
            continue
        if event.event_kind == "OBSERVATION_FIXING":
            if status != "ACTIVE":
                raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "Observation received after termination")
            fixing_values = payload.get("performances")
            if not isinstance(fixing_values, dict) or not fixing_values:
                raise LifecycleError("FK-RUNTIME-E-FIXING-002", "Observation requires exact performance values")
            values = [exact_decimal(v) for v in fixing_values.values()]
            if any(v <= 0 for v in values):
                raise LifecycleError("FK-RUNTIME-E-FIXING-003", "Performance values must be positive")
            worst = min(values)
            threshold = coupon.params.condition.threshold
            eligible = _condition(worst, coupon.params.condition.operator, threshold)
            start = date.fromisoformat(payload["accrual_start_date"])
            fraction = _day_fraction(start, event_date, contract.execution_terms.coupon.day_count)
            exact_coupon = contract.terms.notional.amount * coupon.params.annual_rate * fraction
            accrued = exact_coupon + memory
            if eligible and accrued > 0:
                balance_id = _uuid(contract_hash + ":" + event.event_id + ":coupon-balance")
                source_event_ids = tuple(dict.fromkeys(source_ids + [event.event_id]))
                memory_records.append(FIR11CouponMemoryBalance(
                    record_type="coupon_memory_balance", balance_id=balance_id,
                    product_id=contract.product.id, contract_hash=contract_hash,
                    currency=contract.execution_terms.coupon.settlement_currency,
                    exact_amount=decimal_text(accrued), as_of=event.effective_date,
                    source_event_ids=source_event_ids,
                    provenance=_provenance(record_id=balance_id, event=event, contract_hash=contract_hash),
                ))
                obligations.append(_make_obligation(
                    amount=accrued, event=event, contract=contract, contract_hash=contract_hash,
                    balance_ids=(balance_id,), action_key="coupon-payment",
                ))
                memory = Decimal("0")
                source_ids = []
            elif policy.enabled:
                memory = accrued
                source_ids.append(event.event_id)
            else:
                memory = Decimal("0")
            if autocalls:
                ac = autocalls[0]
                if event.sequence >= ac.params.start_observation and _condition(
                    worst, ac.params.trigger.operator, ac.params.trigger.threshold
                ):
                    status = "TERMINATED_AUTOCALL"
                    unpaid_policy = contract.execution_terms.autocall_redemption.unpaid_coupon_policy
                    if memory > 0 and unpaid_policy == "pay_all":
                        # Existing memory is converted once; principal redemption
                        # is deliberately outside the coupon obligation ledger here.
                        bal_id = _uuid(contract_hash + ":" + event.event_id + ":autocall-memory")
                        memory_records.append(FIR11CouponMemoryBalance(
                            record_type="coupon_memory_balance", balance_id=bal_id,
                            product_id=contract.product.id, contract_hash=contract_hash,
                            currency=contract.execution_terms.coupon.settlement_currency,
                            exact_amount=decimal_text(memory), as_of=event.effective_date,
                            source_event_ids=tuple(dict.fromkeys(source_ids or [event.event_id])),
                            provenance=_provenance(record_id=bal_id, event=event, contract_hash=contract_hash),
                        ))
                        obligations.append(_make_obligation(
                            amount=memory, event=event, contract=contract, contract_hash=contract_hash,
                            balance_ids=(bal_id,), action_key="autocall-memory-payment",
                        ))
                    memory = Decimal("0")
                    source_ids = []
        elif event.event_kind == "MATURITY_REDEMPTION":
            if status != "ACTIVE":
                raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "Maturity event after terminal autocall")
            action = contract.execution_terms.maturity_redemption.coupon_memory_disposition.action
            eligible_memory = memory
            obligation_ids: tuple[str, ...] = ()
            forfeited = Decimal("0")
            if eligible_memory > 0 and action == "pay_all":
                bal_id = _uuid(contract_hash + ":" + event.event_id + ":maturity-memory")
                memory_records.append(FIR11CouponMemoryBalance(
                    record_type="coupon_memory_balance", balance_id=bal_id,
                    product_id=contract.product.id, contract_hash=contract_hash,
                    currency=contract.execution_terms.coupon.settlement_currency,
                    exact_amount=decimal_text(eligible_memory), as_of=event.effective_date,
                    source_event_ids=tuple(dict.fromkeys(source_ids or [event.event_id])),
                    provenance=_provenance(record_id=bal_id, event=event, contract_hash=contract_hash),
                ))
                obligation = _make_obligation(
                    amount=eligible_memory, event=event, contract=contract, contract_hash=contract_hash,
                    balance_ids=(bal_id,), action_key="maturity-memory-payment",
                )
                obligations.append(obligation)
                obligation_ids = (obligation.obligation_id,)
            elif action == "forfeit":
                forfeited = eligible_memory
            disposition_id = _uuid(contract_hash + ":" + event.event_id + ":maturity-disposition")
            disposition = FIR11MaturityDispositionEvidence(
                record_type="maturity_disposition_evidence", disposition_id=disposition_id,
                product_id=contract.product.id, contract_hash=contract_hash, action=action,
                maturity_date=event.effective_date,
                eligible_coupon_memory_amount=decimal_text(eligible_memory),
                currency=contract.execution_terms.coupon.settlement_currency,
                payment_obligation_ids=obligation_ids,
                forfeited_amount=decimal_text(forfeited),
                provenance=_provenance(record_id=disposition_id, event=event, contract_hash=contract_hash),
            )
            memory = Decimal("0")
            source_ids = []
            status = "MATURED"
        processed.add(event.event_id)

    new_state = RuntimeState(
        status=status, coupon_memory=decimal_text(memory),
        memory_source_event_ids=tuple(dict.fromkeys(source_ids)),
        obligations=tuple(obligations), memory_records=tuple(memory_records),
        disposition=disposition, processed_event_ids=tuple(sorted(processed)),
    )
    return LifecycleResult(RUNTIME_VERSION, EVENT_SCHEMA_VERSION, contract_hash, new_state, tuple(replayed))
