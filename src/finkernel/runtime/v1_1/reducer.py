"""Deterministic, immutable PSL 1.1 lifecycle reducer."""
from __future__ import annotations
import hashlib
import json
import uuid
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Mapping

from finkernel.fir.v1_1.models import (
    FIR11CouponMemoryBalance, FIR11PaymentObligation,
    FIR11MaturityDispositionEvidence, FIR11RecordProvenance,
)
from finkernel.runtime.v1_1.calendar import build_observation_plan, settlement_due_date
from finkernel.runtime.scheduler import CalendarBundle
from .events import EVENT_SCHEMA_VERSION, EventStream, RuntimeEvent
from .rounding import decimal_text, exact_decimal, round_for_payment_obligation

RUNTIME_VERSION = "FK-RUNTIME/1.1"
_NAMESPACE = uuid.UUID("d57a1d10-c62c-4d48-a36a-6b1b93f41a11")


class LifecycleError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class PrincipalPaymentObligation:
    """Runtime-level principal obligation; separate from coupon-memory FIR records."""
    obligation_id: str
    product_id: str
    contract_hash: str
    exact_amount: str
    settlement_amount: str
    currency: str
    precision: int
    rounding_mode: str
    rounding_difference: str
    created_at: str
    due_date: str
    source_event_id: str
    source_event_hash: str
    provenance: FIR11RecordProvenance


@dataclass(frozen=True)
class RuntimeState:
    status: str = "ACTIVE"
    coupon_memory: str = "0"
    memory_source_event_ids: tuple[str, ...] = ()
    obligations: tuple[FIR11PaymentObligation, ...] = ()
    principal_obligations: tuple[PrincipalPaymentObligation, ...] = ()
    memory_records: tuple[FIR11CouponMemoryBalance, ...] = ()
    disposition: FIR11MaturityDispositionEvidence | None = None
    processed_event_ids: tuple[str, ...] = ()
    processed_event_hashes: tuple[tuple[str, str], ...] = ()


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
        record_id=record_id, recorded_at=event.effective_date + "T00:00:00Z",
        source_event_id=event.event_id, source_event_hash=event.event_hash,
        contract_hash=contract_hash, psl_version="1.1", fir_version="1.1",
        runtime_contract_version=RUNTIME_VERSION, event_schema_version=EVENT_SCHEMA_VERSION,
        canonicalization_profile="FIR-C14N/1.1", conformance_profile="FK-CONFORMANCE/1.1",
    )


def _condition(value: Decimal, operator: str, threshold: Decimal) -> bool:
    if operator == "GTE": return value >= threshold
    if operator == "GT": return value > threshold
    if operator == "LTE": return value <= threshold
    if operator == "LT": return value < threshold
    raise LifecycleError("FK-RUNTIME-E-CONDITION-001", f"Unsupported condition operator {operator!r}")


def _day_fraction(start: date, end: date, convention: str) -> Decimal:
    if end <= start:
        raise LifecycleError("FK-RUNTIME-E-ACCRUAL-001", "Accrual end must be after accrual start")
    if convention == "ACT_360": return Decimal((end - start).days) / Decimal(360)
    if convention == "ACT_365F": return Decimal((end - start).days) / Decimal(365)
    if convention == "30_360":
        d1 = min(start.day, 30)
        d2 = min(end.day, 30) if d1 == 30 else end.day
        return Decimal((end.year-start.year)*360 + (end.month-start.month)*30 + d2-d1) / Decimal(360)
    raise LifecycleError("FK-RUNTIME-E-ACCRUAL-002", "Unsupported day-count convention")


def _make_obligation(*, amount: Decimal, event: RuntimeEvent, contract,
                     contract_hash: str, balance_ids: tuple[str, ...],
                     action_key: str, calendar_bundle: CalendarBundle) -> FIR11PaymentObligation:
    terms = contract.execution_terms.coupon
    rounded = round_for_payment_obligation(amount, currency=terms.settlement_currency,
        precision=terms.settlement_precision, rounding_mode=terms.rounding_mode)
    obligation_id = _uuid(contract_hash + ":" + event.event_id + ":" + action_key)
    return FIR11PaymentObligation(
        record_type="payment_obligation", obligation_id=obligation_id,
        product_id=contract.product.id, contract_hash=contract_hash,
        source_memory_balance_ids=balance_ids, exact_amount=rounded.exact_amount,
        settlement_amount=rounded.settlement_amount, settlement_currency=rounded.currency,
        settlement_precision=rounded.precision, rounding_mode=rounded.rounding_mode,
        rounding_difference=rounded.rounding_difference,
        created_at=event.effective_date + "T00:00:00Z",
        due_date=settlement_due_date(date.fromisoformat(event.effective_date), contract, calendar_bundle),
        provenance=_provenance(record_id=obligation_id, event=event, contract_hash=contract_hash),
    )


def _make_principal_obligation(*, amount: Decimal, event: RuntimeEvent, contract,
                               contract_hash: str, action_key: str,
                               calendar_bundle: CalendarBundle) -> PrincipalPaymentObligation:
    terms = contract.execution_terms.coupon
    rounded = round_for_payment_obligation(amount, currency=terms.settlement_currency,
        precision=terms.settlement_precision, rounding_mode=terms.rounding_mode)
    obligation_id = _uuid(contract_hash + ":" + event.event_id + ":" + action_key)
    return PrincipalPaymentObligation(
        obligation_id=obligation_id, product_id=contract.product.id,
        contract_hash=contract_hash, exact_amount=rounded.exact_amount,
        settlement_amount=rounded.settlement_amount, currency=rounded.currency,
        precision=rounded.precision, rounding_mode=rounded.rounding_mode,
        rounding_difference=rounded.rounding_difference,
        created_at=event.effective_date + "T00:00:00Z",
        due_date=settlement_due_date(date.fromisoformat(event.effective_date), contract, calendar_bundle),
        source_event_id=event.event_id, source_event_hash=event.event_hash,
        provenance=_provenance(record_id=obligation_id, event=event, contract_hash=contract_hash),
    )


def _performance_values(payload: dict, expected: set[str]) -> list[Decimal]:
    values = payload.get("performances")
    if not isinstance(values, dict) or set(values) != expected:
        raise LifecycleError("FK-RUNTIME-E-FIXING-002",
                             "Fixing payload must contain exactly one performance for every referenced underlying")
    parsed = [exact_decimal(values[key]) for key in sorted(expected)]
    if any(value <= 0 for value in parsed):
        raise LifecycleError("FK-RUNTIME-E-FIXING-003", "Performance values must be positive")
    return parsed


def reduce_lifecycle(*, contract, contract_hash: str, events: EventStream,
                     initial_fixings: Mapping[str, object],
                     calendar_bundle: CalendarBundle,
                     expected_calendar_bundle_hash: str,
                     state: RuntimeState | None = None) -> LifecycleResult:
    """Reduce a fully scheduled FK-EVENT/1.1 stream with hash-aware replay."""
    if contract.fir_version != "1.1" or len(contract_hash) != 64 or any(ch not in "0123456789abcdef" for ch in contract_hash):
        raise LifecycleError("FK-RUNTIME-E-VERSION-001", "A FIR 1.1 contract and SHA-256 contract hash are required")
    if (len(expected_calendar_bundle_hash) != 64 or any(ch not in "0123456789abcdef" for ch in expected_calendar_bundle_hash)
            or calendar_bundle.content_hash != expected_calendar_bundle_hash):
        raise LifecycleError("FK-RUNTIME-E-CALENDAR-004", "Calendar bundle hash does not match the contract-bound hash")
    calendar_bundle.resolve(contract.execution_terms.settlement_calendar)
    calendar_bundle.resolve(contract.observation_schedule.calendar)
    observation_plan = build_observation_plan(contract, calendar_bundle, expected_hash=expected_calendar_bundle_hash)
    slots_by_index = {slot.index: slot for slot in observation_plan}
    state = state or RuntimeState()
    if state.status != "ACTIVE" and events.events:
        # A pure replay of already-processed events is allowed below; new events are not.
        known = dict(state.processed_event_hashes)
        if any(e.event_id not in known or known[e.event_id] != e.event_hash for e in events.events):
            raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "Terminal lifecycle state cannot accept new events")
    if any(e.contract_hash != contract_hash for e in events.events):
        raise LifecycleError("FK-RUNTIME-E-HASH-001", "Event contract hash does not match runtime contract")

    processed_hashes = dict(state.processed_event_hashes)
    if set(state.processed_event_ids) != set(processed_hashes):
        raise LifecycleError("FK-RUNTIME-E-REPLAY-001", "Persisted event IDs and event hashes are incomplete or inconsistent")
    obligations = list(state.obligations)
    principal_obligations = list(state.principal_obligations)
    memory_records = list(state.memory_records)
    memory = exact_decimal(state.coupon_memory)
    source_ids = list(state.memory_source_event_ids)
    replayed = []
    status, disposition = state.status, state.disposition

    coupons = [c for c in contract.components if c.kind == "MEMORY_COUPON"]
    autocalls = [c for c in contract.components if c.kind == "AUTOCALL"]
    protections = [c for c in contract.components if c.kind == "CONDITIONAL_CAPITAL_PROTECTION"]
    if len(coupons) != 1 or len(protections) != 1 or len(autocalls) > 1:
        raise LifecycleError("FK-RUNTIME-E-POLICY-001", "Contract requires exactly one memory coupon and capital protection, and at most one autocall")
    coupon, protection = coupons[0], protections[0]
    policy = coupon.params.memory
    if policy.enabled and policy.unpaid_coupon != "accumulate":
        raise LifecycleError("FK-RUNTIME-E-POLICY-002", "Invalid coupon memory accumulation policy")
    if contract.execution_terms.maturity_redemption.coupon_memory_disposition.action not in {"pay_all", "forfeit"}:
        raise LifecycleError("FK-RUNTIME-E-POLICY-003", "Explicit maturity disposition is required")
    expected_underlyings = set(contract.reference.underlyings)
    if not expected_underlyings:
        raise LifecycleError("FK-RUNTIME-E-FIXING-006", "Contract reference underlyings are empty")

    for event in events.events:
        prior_hash = processed_hashes.get(event.event_id)
        if prior_hash is not None:
            if prior_hash != event.event_hash:
                raise LifecycleError("FK-RUNTIME-E-REPLAY-COLLISION-001",
                                     "Previously processed event ID was replayed with a different event hash")
            replayed.append(event.event_id)
            continue
        if event.event_id in state.processed_event_ids:
            raise LifecycleError("FK-RUNTIME-E-REPLAY-001", "Processed event has no retained event hash")
        if status != "ACTIVE":
            raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "New event received after terminal lifecycle state")
        event_date = date.fromisoformat(event.effective_date)
        payload = json.loads(event.payload_json)
        if payload.get("calendar_bundle_hash") != expected_calendar_bundle_hash:
            raise LifecycleError("FK-RUNTIME-E-CALENDAR-006", "Event calendar bundle hash is missing or mismatched")

        if event.event_kind == "INITIAL_FIXING":
            if event.source_reference not in initial_fixings or event.effective_date != contract.execution_terms.performance.initial_fixing_date:
                raise LifecycleError("FK-RUNTIME-E-FIXING-001", "Initial fixing source or contractual fixing date is missing/mismatched")
            fixing_snapshot = payload.get("fixings")
            if not isinstance(fixing_snapshot, dict) or set(fixing_snapshot) != expected_underlyings:
                raise LifecycleError("FK-RUNTIME-E-FIXING-007", "Initial fixing snapshot must contain exactly the contract underlyings")
            expected_snapshot = initial_fixings[event.source_reference]
            if not isinstance(expected_snapshot, Mapping) or dict(expected_snapshot) != fixing_snapshot:
                raise LifecycleError("FK-RUNTIME-E-FIXING-008", "Initial fixing event does not match the supplied source snapshot")
            for fixing_value in fixing_snapshot.values():
                if exact_decimal(fixing_value) <= 0:
                    raise LifecycleError("FK-RUNTIME-E-FIXING-009", "Initial fixing values must be positive exact decimals")
        elif event.event_kind == "OBSERVATION_FIXING":
            slot = slots_by_index.get(int(payload.get("observation_index", -1)))
            if slot is None or slot.effective_date != event.effective_date or slot.accrual_start_date != payload.get("accrual_start_date"):
                raise LifecycleError("FK-RUNTIME-E-SCHEDULE-001", "Observation event does not match the contract-derived schedule")
            values = _performance_values(payload, expected_underlyings)
            worst = min(values)
            observation_index = int(payload.get("observation_index", event.sequence))
            autocall_triggered = bool(autocalls) and observation_index >= autocalls[0].params.start_observation and _condition(
                worst, autocalls[0].params.trigger.operator,
                exact_decimal(autocalls[0].params.trigger.threshold))
            priority = tuple(contract.execution_terms.same_date_priority)
            if len(priority) != 3 or set(priority) != {"coupon", "autocall", "capital_redemption"}:
                raise LifecycleError("FK-RUNTIME-E-PRIORITY-001", "Same-date priority must define coupon, autocall and capital redemption exactly once")
            autocall_precedes_coupon = autocall_triggered and priority.index("autocall") < priority.index("coupon")

            def issue_memory_payment(action_key: str) -> None:
                nonlocal memory, source_ids
                if memory <= 0:
                    return
                bal_id = _uuid(contract_hash + ":" + event.event_id + ":" + action_key + ":balance")
                memory_records.append(FIR11CouponMemoryBalance(
                    record_type="coupon_memory_balance", balance_id=bal_id,
                    product_id=contract.product.id, contract_hash=contract_hash,
                    currency=contract.execution_terms.coupon.settlement_currency,
                    exact_amount=decimal_text(memory), as_of=event.effective_date,
                    source_event_ids=tuple(dict.fromkeys(source_ids or [event.event_id])),
                    provenance=_provenance(record_id=bal_id, event=event, contract_hash=contract_hash),
                ))
                obligations.append(_make_obligation(amount=memory, event=event, contract=contract,
                    contract_hash=contract_hash, balance_ids=(bal_id,), action_key=action_key,
                    calendar_bundle=calendar_bundle))
                memory, source_ids = Decimal("0"), []

            if autocall_precedes_coupon:
                # Contractual priority suppresses the current coupon evaluation;
                # only previously accumulated memory is eligible for disposition.
                if contract.execution_terms.autocall_redemption.unpaid_coupon_policy == "pay_all":
                    issue_memory_payment("autocall-memory-payment")
                else:
                    memory, source_ids = Decimal("0"), []
                status = "TERMINATED_AUTOCALL"
            else:
                start = date.fromisoformat(payload["accrual_start_date"])
                fraction = _day_fraction(start, event_date, contract.execution_terms.coupon.day_count)
                exact_coupon = (exact_decimal(contract.terms.notional.amount)
                                * exact_decimal(coupon.params.annual_rate) * fraction)
                accrued = exact_coupon + memory
                eligible = _condition(worst, coupon.params.condition.operator,
                                      exact_decimal(coupon.params.condition.threshold))
                if eligible and accrued > 0:
                    balance_id = _uuid(contract_hash + ":" + event.event_id + ":coupon-balance")
                    memory_records.append(FIR11CouponMemoryBalance(
                        record_type="coupon_memory_balance", balance_id=balance_id,
                        product_id=contract.product.id, contract_hash=contract_hash,
                        currency=contract.execution_terms.coupon.settlement_currency,
                        exact_amount=decimal_text(accrued), as_of=event.effective_date,
                        source_event_ids=tuple(dict.fromkeys(source_ids + [event.event_id])),
                        provenance=_provenance(record_id=balance_id, event=event, contract_hash=contract_hash),
                    ))
                    obligations.append(_make_obligation(amount=accrued, event=event, contract=contract,
                        contract_hash=contract_hash, balance_ids=(balance_id,), action_key="coupon-payment",
                        calendar_bundle=calendar_bundle))
                    memory, source_ids = Decimal("0"), []
                elif policy.enabled:
                    memory, source_ids = accrued, source_ids + [event.event_id]
                else:
                    memory, source_ids = Decimal("0"), []

                if autocall_triggered:
                    status = "TERMINATED_AUTOCALL"
                    if contract.execution_terms.autocall_redemption.unpaid_coupon_policy == "pay_all":
                        issue_memory_payment("autocall-memory-payment")
                    else:
                        memory, source_ids = Decimal("0"), []

            if autocall_triggered:
                principal = exact_decimal(contract.terms.notional.amount) * exact_decimal(
                    contract.execution_terms.autocall_redemption.principal_fraction)
                principal_obligations.append(_make_principal_obligation(
                    amount=principal, event=event, contract=contract, contract_hash=contract_hash,
                    action_key="autocall-principal", calendar_bundle=calendar_bundle))
        elif event.event_kind == "MATURITY_REDEMPTION":
            if event.effective_date != contract.terms.maturity_date:
                raise LifecycleError("FK-RUNTIME-E-SCHEDULE-002", "Maturity event date does not match the contractual maturity")
            if status != "ACTIVE":
                raise LifecycleError("FK-RUNTIME-E-TERMINAL-001", "Maturity event after terminal autocall")
            values = _performance_values(payload, expected_underlyings)
            worst = min(values)
            action = contract.execution_terms.maturity_redemption.coupon_memory_disposition.action
            eligible_memory = memory
            obligation_ids = ()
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
                obligation = _make_obligation(amount=eligible_memory, event=event, contract=contract,
                    contract_hash=contract_hash, balance_ids=(bal_id,), action_key="maturity-memory-payment",
                    calendar_bundle=calendar_bundle)
                obligations.append(obligation)
                obligation_ids = (obligation.obligation_id,)
            elif action == "forfeit":
                forfeited = eligible_memory
            disposition_id = _uuid(contract_hash + ":" + event.event_id + ":maturity-disposition")
            disposition = FIR11MaturityDispositionEvidence(
                record_type="maturity_disposition_evidence", disposition_id=disposition_id,
                product_id=contract.product.id, contract_hash=contract_hash, action=action,
                maturity_date=event.effective_date, eligible_coupon_memory_amount=decimal_text(eligible_memory),
                currency=contract.execution_terms.coupon.settlement_currency,
                payment_obligation_ids=obligation_ids, forfeited_amount=decimal_text(forfeited),
                provenance=_provenance(record_id=disposition_id, event=event, contract_hash=contract_hash),
            )
            barrier = exact_decimal(protection.params.barrier_level)
            maturity_terms = contract.execution_terms.maturity_redemption
            protected = worst >= barrier if maturity_terms.equality_treatment == "protected" else worst > barrier
            principal_amount = (exact_decimal(contract.terms.notional.amount)
                * exact_decimal(maturity_terms.above_barrier_principal_fraction)
                if protected else exact_decimal(contract.terms.notional.amount) * worst)
            principal_obligations.append(_make_principal_obligation(
                amount=principal_amount, event=event, contract=contract, contract_hash=contract_hash,
                action_key="maturity-principal", calendar_bundle=calendar_bundle))
            memory, source_ids, status = Decimal("0"), [], "MATURED"
        else:
            raise LifecycleError("FK-RUNTIME-E-EVENT-001", f"Unsupported event kind {event.event_kind!r}")

        processed_hashes[event.event_id] = event.event_hash

    new_state = RuntimeState(
        status=status, coupon_memory=decimal_text(memory),
        memory_source_event_ids=tuple(dict.fromkeys(source_ids)),
        obligations=tuple(obligations), principal_obligations=tuple(principal_obligations),
        memory_records=tuple(memory_records), disposition=disposition,
        processed_event_ids=tuple(sorted(processed_hashes)),
        processed_event_hashes=tuple(sorted(processed_hashes.items())),
    )
    return LifecycleResult(RUNTIME_VERSION, EVENT_SCHEMA_VERSION, contract_hash,
                           new_state, tuple(replayed))
