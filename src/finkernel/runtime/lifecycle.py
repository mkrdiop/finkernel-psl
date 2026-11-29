"""Deterministic PSL 1.0 lifecycle reducer.

The reducer consumes the immutable SFI-12 event stream and a content-addressed
fixing snapshot. It performs contractual reduction only; it is not a valuation
or simulation engine.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from typing import Iterable

from finkernel.fir.hashing import compute_canonical_hash
from finkernel.runtime.ledger import CashflowEntry, CashflowLedger
from finkernel.runtime.scheduler import (
    EVENT_SCHEMA_VERSION,
    EventScheduler,
    ScheduledEvent,
    SchedulerError,
    adjust_business_day,
    deterministic_event_id,
    generate_nominal_dates,
    order_events,
)
from finkernel.runtime.trace import ConditionEvaluation, LifecycleTraceRecord


RUNTIME_VERSION = "1.0.0"
PRICE_FIELDS = {"close", "official_close", "adjusted_close"}
OPERATORS = {"GTE", "GT", "LTE", "LT"}


class LifecycleState(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    TERMINATED_AUTOCALL = "TERMINATED_AUTOCALL"
    MATURED = "MATURED"
    FAILED = "FAILED"


class RuntimeExecutionError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class RuntimeDiagnostic:
    code: str
    message: str
    event_id: str | None = None


@dataclass(frozen=True)
class FixingRecord:
    record_id: str
    underlying_id: str
    fixing_date: str
    source: str
    value: str | Decimal
    kind: str = "PRICE"
    price_field: str | None = None
    currency: str | None = None
    base_currency: str | None = None
    quote_currency: str | None = None

    def __post_init__(self) -> None:
        if not self.record_id or not self.underlying_id or not self.source:
            raise ValueError("Fixing record identity, underlying and source are required")
        date.fromisoformat(self.fixing_date)
        if isinstance(self.value, float) or isinstance(self.value, bool):
            raise ValueError("Fixing values must be supplied as exact decimal strings or Decimal")
        try:
            value = self.value if isinstance(self.value, Decimal) else Decimal(self.value)
        except Exception as exc:
            raise ValueError("Invalid fixing decimal value") from exc
        if not value.is_finite() or value <= 0:
            raise ValueError("Fixing value must be positive and finite")
        object.__setattr__(self, "value", _decimal_text(value))
        if self.kind == "PRICE":
            if self.price_field not in PRICE_FIELDS or not self.currency:
                raise ValueError("Price fixings require a supported price field and currency")
            if self.base_currency is not None or self.quote_currency is not None:
                raise ValueError("Price fixings cannot declare an FX currency pair")
        elif self.kind == "FX":
            if not self.base_currency or not self.quote_currency or self.base_currency == self.quote_currency:
                raise ValueError("FX fixings require distinct base and quote currencies")
            if self.price_field is not None:
                raise ValueError("FX fixings do not use a price field")
        else:
            raise ValueError(f"Unsupported fixing kind: {self.kind}")

    @property
    def decimal_value(self) -> Decimal:
        return Decimal(self.value)


@dataclass(frozen=True)
class FixingSnapshot:
    records: tuple[FixingRecord, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "records", tuple(self.records))
        if any(not isinstance(item, FixingRecord) for item in self.records):
            raise ValueError("Fixing snapshot records must be FixingRecord values")

    @property
    def content_hash(self) -> str:
        rows = []
        for item in sorted(self.records, key=lambda r: (
            r.kind, r.underlying_id, r.fixing_date, r.price_field or "",
            r.source, r.base_currency or "", r.quote_currency or "", r.record_id,
        )):
            rows.append({
                "record_id": item.record_id,
                "kind": item.kind,
                "underlying_id": item.underlying_id,
                "fixing_date": item.fixing_date,
                "source": item.source,
                "value": item.value,
                "price_field": item.price_field,
                "currency": item.currency,
                "base_currency": item.base_currency,
                "quote_currency": item.quote_currency,
            })
        canonical = json.dumps(rows, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class ExecutionResult:
    run_id: str
    state: LifecycleState
    ledger: CashflowLedger
    trace: tuple[LifecycleTraceRecord, ...]
    diagnostics: tuple[RuntimeDiagnostic, ...]
    contract_hash: str
    calendar_bundle_hash: str
    fixing_snapshot_hash: str
    calendar_bundle_id: str = ""
    calendar_bundle_version: str = ""
    runtime_version: str = RUNTIME_VERSION
    event_schema_version: str = EVENT_SCHEMA_VERSION

    def reconcile(self) -> tuple[tuple[str, str, str, str, str], ...]:
        return self.ledger.reconcile(self.trace)


def _decimal_text(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


def _fraction_decimal(value: Fraction) -> Decimal:
    """Convert only terminating rationals; never silently round."""
    denominator = value.denominator
    twos = fives = 0
    while denominator % 2 == 0:
        denominator //= 2
        twos += 1
    while denominator % 5 == 0:
        denominator //= 5
        fives += 1
    if denominator != 1:
        raise RuntimeExecutionError(
            "NON_TERMINATING_DECIMAL",
            "The exact contractual amount has no finite base-10 Decimal representation",
        )
    scale = max(twos, fives)
    numerator = value.numerator * (2 ** (scale - twos)) * (5 ** (scale - fives))
    sign = 1 if numerator < 0 else 0
    digits = tuple(int(char) for char in str(abs(numerator))) or (0,)
    return Decimal((sign, digits, -scale))


def _fraction_text(value: Fraction) -> str:
    try:
        return _decimal_text(_fraction_decimal(value))
    except RuntimeExecutionError:
        return f"{value.numerator}/{value.denominator}"


def _as_fraction(value: str | Decimal | int) -> Fraction:
    if isinstance(value, bool) or isinstance(value, float):
        raise RuntimeExecutionError("BINARY_FLOAT_FORBIDDEN", "Binary floating-point values are forbidden in contractual arithmetic")
    try:
        return Fraction(value if isinstance(value, Decimal) else Decimal(str(value)))
    except Exception as exc:
        raise RuntimeExecutionError("INVALID_DECIMAL_INPUT", f"Invalid exact decimal input: {value!r}") from exc


def _canonical_hash(payload: object) -> str:
    content = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


class _FixingIndex:
    def __init__(self, snapshot: FixingSnapshot):
        self.prices: dict[tuple[str, str, str, str], list[FixingRecord]] = {}
        self.fx: dict[tuple[str, str, str, str, str], list[FixingRecord]] = {}
        record_ids: set[str] = set()
        for record in snapshot.records:
            if record.record_id in record_ids:
                raise RuntimeExecutionError("DUPLICATE_FIXING_RECORD_ID", f"Duplicate fixing record ID {record.record_id}")
            record_ids.add(record.record_id)
            if record.kind == "PRICE":
                key = (record.underlying_id, record.fixing_date, record.price_field or "", record.source)
                self.prices.setdefault(key, []).append(record)
            else:
                key = (
                    record.underlying_id, record.fixing_date, record.source,
                    record.base_currency or "", record.quote_currency or "",
                )
                self.fx.setdefault(key, []).append(record)
        if any(len(values) != 1 for values in self.prices.values()):
            raise RuntimeExecutionError("DUPLICATE_FIXING", "Fixing snapshot contains duplicate price fixing keys")
        if any(len(values) != 1 for values in self.fx.values()):
            raise RuntimeExecutionError("DUPLICATE_FIXING", "Fixing snapshot contains duplicate FX fixing keys")

    def price(self, underlying_id: str, fixing_date: str, field: str, source: str, currency: str) -> FixingRecord:
        key = (underlying_id, fixing_date, field, source)
        values = self.prices.get(key, [])
        if not values:
            raise RuntimeExecutionError(
                "MISSING_FIXING",
                f"Missing price fixing for {underlying_id} on {fixing_date} ({field}/{source})",
            )
        record = values[0]
        if record.currency != currency:
            raise RuntimeExecutionError("FIXING_CURRENCY_MISMATCH", f"Price fixing currency mismatch for {underlying_id}")
        return record

    def fx_rate(
        self, underlying_id: str, fixing_date: str, source: str,
        base_currency: str, quote_currency: str,
    ) -> FixingRecord:
        key = (underlying_id, fixing_date, source, base_currency, quote_currency)
        values = self.fx.get(key, [])
        if not values:
            raise RuntimeExecutionError(
                "MISSING_FX_FIXING",
                f"Missing FX fixing for {underlying_id} on {fixing_date} ({base_currency}/{quote_currency})",
            )
        return values[0]


def _compare(left: Fraction, operator: str, right: Fraction) -> bool:
    if operator == "GTE":
        return left >= right
    if operator == "GT":
        return left > right
    if operator == "LTE":
        return left <= right
    if operator == "LT":
        return left < right
    raise RuntimeExecutionError("UNSUPPORTED_CONDITION_OPERATOR", f"Unsupported condition operator {operator!r}")


def _condition(
    condition_id: str, condition: dict, performance: Fraction, aggregation: str,
) -> ConditionEvaluation:
    expected_reference = "worst_of_performance" if aggregation == "WORST_OF" else "best_of_performance"
    if condition.get("reference") != expected_reference:
        raise RuntimeExecutionError(
            "CONDITION_REFERENCE_MISMATCH",
            f"{condition_id} must reference {expected_reference}",
        )
    operator = condition.get("operator")
    if operator not in OPERATORS:
        raise RuntimeExecutionError("UNSUPPORTED_CONDITION_OPERATOR", f"Unsupported operator {operator!r}")
    threshold = _as_fraction(condition.get("threshold"))
    if threshold <= 0 or threshold > 2:
        raise RuntimeExecutionError("INVALID_CONDITION_THRESHOLD", "PSL 1.0 condition threshold must be in (0, 2]")
    return ConditionEvaluation(
        condition_id=condition_id,
        reference=expected_reference,
        operator=operator,
        left_operand=_fraction_text(performance),
        right_operand=_fraction_text(threshold),
        result=_compare(performance, operator, threshold),
    )


def _entry(
    run_id: str,
    event: ScheduledEvent,
    cashflow_type: str,
    component_id: str,
    amount: Fraction,
    currency: str,
    accrual_start: str | None,
    accrual_end: str | None,
    calculation_inputs: dict[str, str],
    rounding_evidence: str,
) -> CashflowEntry:
    try:
        decimal_amount = _fraction_decimal(amount)
    except RuntimeExecutionError as exc:
        raise RuntimeExecutionError("CASHFLOW_DECIMAL_NOT_EXACT", str(exc)) from exc
    if decimal_amount <= 0:
        raise RuntimeExecutionError("NON_POSITIVE_CASHFLOW", "Contractual cashflow amount must be positive")
    entry_id = _canonical_hash({
        "run_id": run_id,
        "source_event_id": event.event_id,
        "cashflow_type": cashflow_type,
        "component_id": component_id,
    })
    return CashflowEntry(
        entry_id=entry_id,
        cashflow_type=cashflow_type,
        source_event_id=event.event_id,
        component_id=component_id,
        amount=decimal_amount,
        currency=currency,
        direction="ISSUER_TO_HOLDER",
        contractual_event_date=event.effective_date.isoformat(),
        payment_date=(event.payment_date or event.effective_date).isoformat(),
        accrual_start_date=accrual_start,
        accrual_end_date=accrual_end,
        calculation_inputs=tuple(sorted(calculation_inputs.items())),
        rounding_evidence=rounding_evidence,
    )


class LifecycleReducer:
    """Pure deterministic reducer over a validated FIR and immutable inputs."""

    def execute(
        self,
        fir_document,
        scheduler: EventScheduler,
        fixings: FixingSnapshot,
    ) -> ExecutionResult:
        contract_hash = getattr(fir_document, "contract_hash", "")
        calendar_bundle = getattr(scheduler, "calendars", None)
        calendar_hash = getattr(calendar_bundle, "content_hash", "")
        calendar_bundle_id = getattr(calendar_bundle, "bundle_id", "")
        calendar_bundle_version = getattr(calendar_bundle, "version", "")
        fixing_hash = fixings.content_hash
        run_id = _canonical_hash({
            "runtime_version": RUNTIME_VERSION,
            "event_schema_version": EVENT_SCHEMA_VERSION,
            "contract_hash": contract_hash,
            "calendar_bundle_id": calendar_bundle_id,
            "calendar_bundle_version": calendar_bundle_version,
            "calendar_bundle_hash": calendar_hash,
            "fixing_snapshot_hash": fixing_hash,
        })
        state = LifecycleState.PENDING
        ledger = CashflowLedger()
        trace: list[LifecycleTraceRecord] = []
        diagnostics: list[RuntimeDiagnostic] = []
        memory = Fraction(0)
        memory_start: str | None = None
        memory_end: str | None = None

        def add_trace(
            event: ScheduledEvent | None,
            previous: LifecycleState,
            next_state: LifecycleState,
            *,
            refs: Iterable[str] = (),
            conditions: Iterable[ConditionEvaluation] = (),
            memory_before: Fraction = Fraction(0),
            memory_after: Fraction = Fraction(0),
            entries: Iterable[str] = (),
            termination: str | None = None,
            suppression: str | None = None,
            diagnostic_code: str | None = None,
            event_kind: str | None = None,
        ) -> None:
            trace.append(LifecycleTraceRecord(
                sequence=len(trace),
                run_id=run_id,
                event_id=event.event_id if event else None,
                event_kind=event.kind if event else (event_kind or "PREFLIGHT"),
                effective_date=event.effective_date.isoformat() if event else None,
                previous_state=previous.value,
                next_state=next_state.value,
                input_references=(
                    f"FIR_CONTRACT:{contract_hash}",
                    f"CALENDAR_BUNDLE:{calendar_bundle_id}@{calendar_bundle_version}:{calendar_hash}",
                    f"FIXING_SNAPSHOT:{fixing_hash}",
                    *tuple(refs),
                ),
                condition_evaluations=tuple(conditions),
                coupon_memory_before=_fraction_text(memory_before),
                coupon_memory_after=_fraction_text(memory_after),
                ledger_entry_ids=tuple(entries),
                termination_reason=termination,
                suppression_reason=suppression,
                diagnostic_code=diagnostic_code,
                nominal_date=event.nominal_date.isoformat() if event and event.nominal_date else None,
                payment_date=event.payment_date.isoformat() if event and event.payment_date else None,
                component_id=event.component_id if event else None,
                observation_index=event.observation_index if event else None,
                phase=event.phase if event else None,
                priority_rank=event.priority_rank if event else None,
                ordering_key=(
                    (
                        event.effective_date.isoformat(),
                        str(event.phase),
                        str(event.priority_rank if event.priority_rank is not None else -1),
                        str(event.observation_index if event.observation_index is not None else -1),
                        event.component_id or "",
                        event.event_id,
                    ) if event else ()
                ),
                contract_hash=contract_hash,
                calendar_bundle_hash=calendar_hash,
                fixing_snapshot_hash=fixing_hash,
                calendar_bundle_id=calendar_bundle_id,
                calendar_bundle_version=calendar_bundle_version,
                runtime_version=RUNTIME_VERSION,
                event_schema_version=EVENT_SCHEMA_VERSION,
            ))

        try:
            contract, events, schedule_by_index, fixing_index = self._preflight(
                fir_document, scheduler, fixings, contract_hash, fixing_hash,
            )
            state = LifecycleState.ACTIVE
            add_trace(None, LifecycleState.PENDING, state, event_kind="PREFLIGHT")
        except (RuntimeExecutionError, SchedulerError, ValueError, TypeError, KeyError, AttributeError) as exc:
            code = getattr(exc, "code", "RUNTIME_PREFLIGHT_FAILED")
            diagnostics.append(RuntimeDiagnostic(code, str(exc)))
            state = LifecycleState.FAILED
            add_trace(
                None, LifecycleState.PENDING, state,
                diagnostic_code=code, event_kind="PREFLIGHT",
            )
            return ExecutionResult(
                run_id, state, ledger, tuple(trace), tuple(diagnostics),
                contract_hash, calendar_hash, fixing_hash,
                calendar_bundle_id, calendar_bundle_version,
            )

        performance_cache: dict[str, tuple[Fraction, tuple[str, ...]]] = {}
        initial_date = contract.execution_terms.performance.initial_fixing_date
        pending_events = list(events)
        seen_events: dict[str, ScheduledEvent] = {}
        event_cursor = 0
        while event_cursor < len(pending_events):
            event = pending_events[event_cursor]
            event_cursor += 1
            prior_event = seen_events.get(event.event_id)
            if prior_event is not None:
                if prior_event != event:
                    previous = state
                    code = "EVENT_ID_COLLISION"
                    diagnostics.append(RuntimeDiagnostic(
                        code,
                        f"Event ID {event.event_id} was reused with different event content",
                        event.event_id,
                    ))
                    state = LifecycleState.FAILED
                    add_trace(
                        event, previous, state, memory_before=memory,
                        memory_after=memory, diagnostic_code=code,
                    )
                    break
                # An exact duplicate is an idempotent no-op: it must not
                # mutate lifecycle state or create another trace/ledger entry.
                continue
            seen_events[event.event_id] = event
            if state == LifecycleState.FAILED:
                break
            if state in {LifecycleState.TERMINATED_AUTOCALL, LifecycleState.MATURED} and event.kind != "CASHFLOW_SETTLEMENT":
                add_trace(
                    event, state, state, memory_before=memory, memory_after=memory,
                    suppression="CONTRACT_ALREADY_TERMINAL",
                )
                continue

            previous = state
            memory_before = memory
            emitted: list[str] = []
            refs: tuple[str, ...] = ()
            conditions: tuple[ConditionEvaluation, ...] = ()
            termination: str | None = None
            try:
                if event.kind == "INITIAL_FIXING":
                    refs = self._initial_fixing_refs(contract, fixing_index)
                elif event.kind == "OBSERVATION_FIXING":
                    performance, refs = self._performance(
                        contract, fixing_index, initial_date, event.effective_date.isoformat(),
                    )
                    performance_cache[event.effective_date.isoformat()] = (performance, refs)
                elif event.kind == "COUPON_EVALUATION":
                    component = self._component(contract, event.component_id)
                    performance, refs = self._cached_performance(performance_cache, event)
                    condition = _condition(
                        f"{event.component_id}.condition",
                        component.params["condition"], performance,
                        contract.reference.aggregation,
                    )
                    conditions = (condition,)
                    start_date = (
                        contract.terms.inception_date if event.observation_index == 1
                        else schedule_by_index[event.observation_index - 1].adjusted_date.isoformat()
                    )
                    end_date = event.effective_date.isoformat()
                    days = (event.effective_date - date.fromisoformat(start_date)).days
                    if days <= 0:
                        raise RuntimeExecutionError("INVALID_ACCRUAL_PERIOD", "Coupon accrual period must contain positive days")
                    coupon_terms = contract.execution_terms.coupon
                    if coupon_terms.day_count == "ACT_365F":
                        basis = 365
                    elif coupon_terms.day_count == "ACT_360":
                        basis = 360
                    else:
                        raise RuntimeExecutionError("EXECUTION_INELIGIBLE_DAY_COUNT", "30_360 is execution-ineligible under PSL 1.0")
                    notional = _as_fraction(contract.terms.notional.amount)
                    annual_rate = _as_fraction(component.params["annual_rate"])
                    current_coupon = notional * annual_rate * Fraction(days, basis)
                    enabled = bool(component.params["memory"]["enabled"])
                    if condition.result:
                        amount = current_coupon + memory
                        if amount:
                            decimals = coupon_terms.rounding_decimals
                            if (amount * (10 ** decimals)).denominator != 1:
                                raise RuntimeExecutionError(
                                    "COUPON_PRECISION_UNREPRESENTABLE",
                                    "Coupon/memory amount is not exactly representable at the declared coupon precision; PSL 1.0 defines no rounding stage",
                                )
                            accrual_start = memory_start or start_date
                            entry = _entry(
                                run_id, event, "COUPON", event.component_id, amount,
                                contract.terms.settlement.currency, accrual_start, end_date,
                                {
                                    "annual_rate": component.params["annual_rate"],
                                    "notional": contract.terms.notional.amount,
                                    "accrual_days": str(days),
                                    "day_count": coupon_terms.day_count,
                                    "day_count_basis": str(basis),
                                    "current_period_coupon": _fraction_text(current_coupon),
                                    "memory_before": _fraction_text(memory),
                                    "exact_amount": _fraction_text(amount),
                                    "condition_result": "true",
                                    "performance": _fraction_text(performance),
                                    "condition_threshold": component.params["condition"]["threshold"],
                                    "rounding_decimals": str(decimals),
                                    "rounding_mode": coupon_terms.rounding_mode,
                                    "accrual_start_date": accrual_start,
                                    "current_period_start_date": start_date,
                                    "accrual_end_date": end_date,
                                    "observation_index": str(event.observation_index),
                                },
                                f"No rounding applied; exact amount is representable at {decimals} decimal places.",
                            )
                            ledger = ledger.add(entry)
                            emitted.append(entry.entry_id)
                        memory = Fraction(0)
                        memory_start = None
                        memory_end = None
                    elif enabled:
                        if memory == 0:
                            memory_start = start_date
                        memory += current_coupon
                        memory_end = end_date
                elif event.kind == "AUTOCALL_EVALUATION":
                    component = self._component(contract, event.component_id)
                    performance, refs = self._cached_performance(performance_cache, event)
                    start_observation = int(component.params["start_observation"])
                    if event.observation_index < start_observation:
                        conditions = (ConditionEvaluation(
                            f"{event.component_id}.eligibility", "observation_index",
                            "GTE", str(event.observation_index), str(start_observation), False,
                        ),)
                    else:
                        condition = _condition(
                            f"{event.component_id}.trigger",
                            component.params["trigger"], performance,
                            contract.reference.aggregation,
                        )
                        conditions = (condition,)
                        if condition.result:
                            policy = contract.execution_terms.autocall_redemption.unpaid_coupon_policy
                            coupon_component = self._coupon_component(contract)
                            if memory and policy == "pay_all":
                                coupon_terms = contract.execution_terms.coupon
                                decimals = coupon_terms.rounding_decimals
                                if (memory * (10 ** decimals)).denominator != 1:
                                    raise RuntimeExecutionError(
                                        "COUPON_PRECISION_UNREPRESENTABLE",
                                        "Unpaid coupon memory is not exactly representable at declared precision; PSL 1.0 defines no rounding stage",
                                    )
                                memory_entry = _entry(
                                    run_id, event, "COUPON", coupon_component.id, memory,
                                    contract.terms.settlement.currency, memory_start,
                                    memory_end or event.effective_date.isoformat(),
                                    {
                                        "unpaid_coupon_policy": policy,
                                        "memory_before": _fraction_text(memory),
                                        "exact_amount": _fraction_text(memory),
                                        "rounding_decimals": str(decimals),
                                        "rounding_mode": coupon_terms.rounding_mode,
                                        "accrual_start_date": memory_start or "",
                                        "accrual_end_date": memory_end or event.effective_date.isoformat(),
                                    },
                                    f"No rounding applied; exact memory amount is representable at {decimals} decimal places.",
                                )
                                ledger = ledger.add(memory_entry)
                                emitted.append(memory_entry.entry_id)
                            memory = Fraction(0)
                            memory_start = None
                            memory_end = None
                            redemption = _as_fraction(contract.terms.notional.amount) * _as_fraction(
                                contract.execution_terms.autocall_redemption.principal_fraction
                            )
                            principal = _entry(
                                run_id, event, "PRINCIPAL", event.component_id, redemption,
                                contract.terms.settlement.currency, None, None,
                                {
                                    "principal_fraction": contract.execution_terms.autocall_redemption.principal_fraction,
                                    "notional": contract.terms.notional.amount,
                                    "unpaid_coupon_policy": policy,
                                },
                                "No rounding applied; exact finite Decimal arithmetic; FIR 1.0 defines no principal rounding stage.",
                            )
                            ledger = ledger.add(principal)
                            emitted.append(principal.entry_id)
                            state = LifecycleState.TERMINATED_AUTOCALL
                            termination = "AUTOCALL_TRIGGERED"
                elif event.kind == "MATURITY_EVALUATION":
                    component = self._component(contract, event.component_id)
                    performance, refs = self._cached_performance(performance_cache, event)
                    if memory:
                        raise RuntimeExecutionError(
                            "UNRESOLVED_MATURITY_COUPON_MEMORY",
                            "PSL 1.0 does not define a maturity disposition for unpaid coupon memory",
                        )
                    barrier = _as_fraction(component.params["barrier_level"])
                    redemption_terms = contract.execution_terms.maturity_redemption
                    equality_protected = redemption_terms.equality_treatment == "protected"
                    above = performance > barrier or (performance == barrier and equality_protected)
                    conditions = (ConditionEvaluation(
                        f"{event.component_id}.maturity_barrier",
                        "worst_of_performance",
                        "GTE" if equality_protected else "GT",
                        _fraction_text(performance),
                        _fraction_text(barrier),
                        above,
                    ),)
                    if above:
                        amount = _as_fraction(contract.terms.notional.amount) * _as_fraction(
                            redemption_terms.above_barrier_principal_fraction
                        )
                        rule = "above_barrier_principal_fraction"
                    else:
                        amount = _as_fraction(contract.terms.notional.amount) * performance
                        rule = "below_barrier_worst_of_performance"
                    principal = _entry(
                        run_id, event, "PRINCIPAL", event.component_id, amount,
                        contract.terms.settlement.currency, None, None,
                        {
                            "barrier_level": component.params["barrier_level"],
                            "maturity_performance": _fraction_text(performance),
                            "equality_treatment": redemption_terms.equality_treatment,
                            "redemption_rule": rule,
                            "notional": contract.terms.notional.amount,
                        },
                        "No rounding applied; exact finite Decimal arithmetic; FIR 1.0 defines no principal rounding stage.",
                    )
                    ledger = ledger.add(principal)
                    emitted.append(principal.entry_id)
                    state = LifecycleState.MATURED
                    termination = "MATURITY_REDEMPTION_CREATED"
                elif event.kind == "CASHFLOW_SETTLEMENT":
                    # A due date is contractual scheduling, not proof of external payment.
                    payload = event.payload
                    ledger_entry_id = payload.get("ledger_entry_id")
                    entry = next(
                        (item for item in ledger.entries if item.entry_id == ledger_entry_id),
                        None,
                    )
                    if (
                        entry is None
                        or payload.get("source_event_id") != entry.source_event_id
                        or payload.get("settlement_status") != "UNSETTLED"
                        or payload.get("contractual_payment_date") != event.effective_date.isoformat()
                    ):
                        raise RuntimeExecutionError(
                            "INVALID_CASHFLOW_SETTLEMENT_EVENT",
                            "Settlement due event must reference an existing unsettled ledger entry and its exact payment date",
                        )
                    refs = (ledger_entry_id, f"SOURCE_EVENT:{entry.source_event_id}")
                else:
                    raise RuntimeExecutionError("UNKNOWN_EVENT_KIND", f"Unsupported runtime event {event.kind}")
            except (RuntimeExecutionError, SchedulerError, ValueError, TypeError, KeyError, AttributeError, ArithmeticError) as exc:
                code = getattr(exc, "code", "RUNTIME_INVARIANT_FAILURE")
                diagnostics.append(RuntimeDiagnostic(code, str(exc), event.event_id))
                state = LifecycleState.FAILED
                add_trace(
                    event, previous, state, refs=refs, conditions=conditions,
                    memory_before=memory_before, memory_after=memory,
                    entries=emitted, diagnostic_code=code,
                )
                break

            add_trace(
                event, previous, state, refs=refs, conditions=conditions,
                memory_before=memory_before, memory_after=memory,
                entries=emitted, termination=termination,
            )
            if emitted:
                settlement_events = []
                for entry_id in emitted:
                    entry = next(item for item in ledger.entries if item.entry_id == entry_id)
                    settlement_events.append(self._settlement_event(
                        event, entry, contract_hash, calendar_hash, fixing_hash,
                    ))
                remaining = pending_events[event_cursor:] + settlement_events
                pending_events = pending_events[:event_cursor] + list(
                    order_events(remaining, contract.execution_terms.same_date_priority)
                )

        try:
            ledger.reconcile(trace)
        except ValueError as exc:
            diagnostics.append(RuntimeDiagnostic("LEDGER_TRACE_RECONCILIATION_FAILED", str(exc)))
            previous = state
            state = LifecycleState.FAILED
            add_trace(
                None, previous, state, memory_before=memory, memory_after=memory,
                diagnostic_code="LEDGER_TRACE_RECONCILIATION_FAILED",
                event_kind="RECONCILIATION",
            )

        return ExecutionResult(
            run_id, state, ledger, tuple(trace), tuple(diagnostics),
            contract_hash, calendar_hash, fixing_hash,
            calendar_bundle_id, calendar_bundle_version,
        )


    def _settlement_event(self, source_event, entry, contract_hash, calendar_hash, fixing_hash):
        payment_date = date.fromisoformat(entry.payment_date)
        if payment_date < source_event.effective_date:
            raise RuntimeExecutionError(
                "SETTLEMENT_DATE_PRECEDES_EVENT",
                "A contractual payment date cannot precede the event that creates the obligation",
            )
        identity = {
            "contract_hash": contract_hash,
            "schema_version": EVENT_SCHEMA_VERSION,
            "kind": "CASHFLOW_SETTLEMENT",
            "component_id": entry.component_id,
            "observation_index": source_event.observation_index,
            "nominal_date": source_event.nominal_date.isoformat() if source_event.nominal_date else None,
            "effective_date": payment_date.isoformat(),
            "payment_date": payment_date.isoformat(),
            "calendar_bundle_hash": calendar_hash,
            "fixing_snapshot_hash": fixing_hash,
        }
        payload = {
            "ledger_entry_id": entry.entry_id,
            "source_event_id": entry.source_event_id,
            "cashflow_type": entry.cashflow_type,
            "contractual_payment_date": entry.payment_date,
            "settlement_status": "UNSETTLED",
        }
        return ScheduledEvent(
            schema_version=EVENT_SCHEMA_VERSION,
            kind="CASHFLOW_SETTLEMENT",
            event_id=deterministic_event_id(identity),
            contract_hash=contract_hash,
            component_id=entry.component_id,
            component_role=None,
            observation_index=source_event.observation_index,
            nominal_date=source_event.nominal_date,
            effective_date=payment_date,
            payment_date=payment_date,
            priority_rank=None,
            calendar_bundle_hash=calendar_hash,
            fixing_snapshot_hash=fixing_hash,
            payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
        )

    def _preflight(self, fir_document, scheduler, fixings, contract_hash, fixing_hash):
        if fir_document is None or not hasattr(fir_document, "contract") or not hasattr(fir_document, "provenance"):
            raise RuntimeExecutionError("INVALID_FIR_DOCUMENT", "A validated FIRDocument is required")
        contract = fir_document.contract
        provenance = fir_document.provenance
        if contract.fir_version != "1.0" or provenance.fir_version != "1.0" or provenance.psl_version != "1.0":
            raise RuntimeExecutionError("UNSUPPORTED_SCHEMA_VERSION", "Only PSL 1.0 / FIR 1.0 can be reduced")
        if compute_canonical_hash(contract) != contract_hash:
            raise RuntimeExecutionError("FIR_HASH_MISMATCH", "FIR contract hash does not match canonical contract content")
        performance_terms = contract.execution_terms.performance
        if performance_terms.formula != "price_over_initial" or performance_terms.price_field not in PRICE_FIELDS:
            raise RuntimeExecutionError("UNSUPPORTED_PERFORMANCE_FORMULA", "Only the declared PSL 1.0 price_over_initial formula and price fields are supported")
        if date.fromisoformat(performance_terms.initial_fixing_date) > date.fromisoformat(contract.observation_schedule.first_observation):
            raise RuntimeExecutionError("INVALID_INITIAL_FIXING_DATE", "Initial fixing date must not be later than first observation")
        if contract.terms.settlement.currency != contract.product.currency:
            raise RuntimeExecutionError("SETTLEMENT_CURRENCY_MISMATCH", "Settlement currency must equal product currency")
        if _as_fraction(contract.terms.notional.amount) <= 0:
            raise RuntimeExecutionError("INVALID_NOTIONAL", "Contract notional must be positive")
        treatment = performance_terms.fx_treatment
        fx_fields = (
            performance_terms.fx_fixing_date_rule,
            performance_terms.fx_fixing_source,
            performance_terms.fx_quote_convention,
        )
        quanto_fields = (
            performance_terms.quanto_rate,
            performance_terms.quanto_quote_convention,
        )
        if treatment == "local_currency":
            if any(value is not None for value in fx_fields + quanto_fields):
                raise RuntimeExecutionError("INVALID_FX_TERMS", "Local-currency performance must not carry FX or quanto terms")
        elif treatment == "convert_to_product_currency":
            if performance_terms.fx_fixing_date_rule != "initial_and_observation_fixings" or not performance_terms.fx_fixing_source:
                raise RuntimeExecutionError("INVALID_FX_TERMS", "FX-converted performance requires explicit initial/observation fixing source and date rule")
            if performance_terms.fx_quote_convention not in {"product_per_underlying", "underlying_per_product"} or any(value is not None for value in quanto_fields):
                raise RuntimeExecutionError("INVALID_FX_TERMS", "FX quote convention is invalid or quanto fields are present")
        elif treatment == "quanto":
            if _as_fraction(performance_terms.quanto_rate) <= 0 or performance_terms.quanto_quote_convention not in {"product_per_underlying", "underlying_per_product"}:
                raise RuntimeExecutionError("INVALID_QUANTO_TERMS", "Quanto requires a positive explicit rate and quote convention")
            if any(value is not None for value in fx_fields):
                raise RuntimeExecutionError("INVALID_QUANTO_TERMS", "Quanto terms must not contain spot FX fixing fields")
            foreign = {item.currency for item in contract.underlyings if item.currency != contract.product.currency}
            if len(foreign) > 1:
                raise RuntimeExecutionError("UNSUPPORTED_MULTI_CURRENCY_QUANTO", "PSL 1.0 supports one quanto rate for one foreign currency")
        else:
            raise RuntimeExecutionError("UNSUPPORTED_FX_TREATMENT", f"Unsupported FX treatment {treatment!r}")
        if not calendar_hash_is_valid(scheduler):
            raise RuntimeExecutionError("MISSING_CALENDAR_BUNDLE", "An immutable SFI-12 calendar bundle is required")
        if fixing_hash != fixings.content_hash:
            raise RuntimeExecutionError("FIXING_SNAPSHOT_HASH_MISMATCH", "Fixing snapshot hash changed during preflight")

        fixing_index = _FixingIndex(fixings)
        underlying_map = {item.id: item for item in contract.underlyings}
        if any(record.underlying_id not in underlying_map for record in fixings.records):
            raise RuntimeExecutionError("UNKNOWN_FIXING_UNDERLYING", "Fixing snapshot contains an undeclared underlying")
        for record in fixings.records:
            if record.kind == "PRICE" and record.currency != underlying_map[record.underlying_id].currency:
                raise RuntimeExecutionError(
                    "FIXING_CURRENCY_MISMATCH",
                    f"Fixing {record.record_id} currency does not match its declared underlying",
                )

        schedule = scheduler.build_schedule(contract)
        schedule_by_index = {item.observation_index: item for item in schedule}
        coupon_count = 0
        autocall_count = 0
        capital_count = 0
        coupon_terms = contract.execution_terms.coupon
        if coupon_terms.rounding_decimals < 0 or coupon_terms.rounding_decimals > 8:
            raise RuntimeExecutionError("INVALID_COUPON_ROUNDING", "Coupon rounding precision must be between 0 and 8")
        if coupon_terms.rounding_mode not in {"half_even", "half_up", "down"}:
            raise RuntimeExecutionError("UNSUPPORTED_COUPON_ROUNDING_MODE", "Unsupported PSL 1.0 coupon rounding mode")
        if (
            coupon_terms.accrual_start_rule != "inception_date_for_first_period_then_previous_observation"
            or coupon_terms.accrual_end_rule != "observation_date"
            or coupon_terms.payment_date_rule != "observation_date"
            or coupon_terms.stub_rule not in {"short_first", "long_first", "short_last", "long_last"}
        ):
            raise RuntimeExecutionError("UNSUPPORTED_COUPON_TERMS", "Coupon accrual, payment or stub rules are unsupported")
        for component in contract.components:
            kind = component.kind.casefold()
            if component.id == "autocall" or kind == "autocall":
                autocall_count += 1
                start_observation = component.params.get("start_observation")
                if type(start_observation) is not int or not 1 <= start_observation <= len(schedule):
                    raise RuntimeExecutionError("INVALID_AUTOCALL_ELIGIBILITY", "Autocall start observation must fall within the generated schedule")
                if component.params.get("terminate_product") is not True:
                    raise RuntimeExecutionError("INVALID_AUTOCALL_TERMINATION", "PSL 1.0 autocall must terminate the product")
                _condition("autocall.trigger", component.params.get("trigger"), Fraction(1), contract.reference.aggregation)
            if component.id == "coupon" or kind == "memory_coupon":
                coupon_count += 1
                rate = _as_fraction(component.params.get("annual_rate"))
                if rate < 0 or rate > 1:
                    raise RuntimeExecutionError("INVALID_COUPON_RATE", "Annual coupon rate must be in [0, 1]")
                _condition("coupon.condition", component.params.get("condition"), Fraction(1), contract.reference.aggregation)
                memory_terms = component.params.get("memory", {})
                if not isinstance(memory_terms, dict):
                    raise RuntimeExecutionError("INVALID_COUPON_MEMORY_POLICY", "Coupon memory terms must be a typed mapping")
                enabled = memory_terms.get("enabled")
                if type(enabled) is not bool:
                    raise RuntimeExecutionError("INVALID_COUPON_MEMORY_POLICY", "Coupon memory enabled flag must be explicit")
                if enabled and memory_terms.get("unpaid_coupon") != "accumulate":
                    raise RuntimeExecutionError("INVALID_COUPON_MEMORY_POLICY", "Enabled PSL 1.0 coupon memory must use accumulate")
                if not enabled and "unpaid_coupon" in memory_terms:
                    raise RuntimeExecutionError("INVALID_COUPON_MEMORY_POLICY", "Disabled coupon memory must not carry an unpaid-coupon policy")
            if component.id == "capital_redemption" or kind == "conditional_capital_protection":
                capital_count += 1
                barrier = _as_fraction(component.params.get("barrier_level"))
                if barrier <= 0 or barrier > 2 or component.params.get("observation") != "maturity":
                    raise RuntimeExecutionError("INVALID_MATURITY_BARRIER", "Capital protection requires a valid ratio barrier observed at maturity")
        if coupon_count > 1 or autocall_count > 1 or capital_count > 1:
            raise RuntimeExecutionError("UNSUPPORTED_MULTIPLE_COMPONENTS", "SFI-13 currently supports at most one component of each PSL 1.0 lifecycle role")
        if capital_count and contract.reference.aggregation != "WORST_OF":
            raise RuntimeExecutionError("UNSUPPORTED_MATURITY_AGGREGATION", "FIR 1.0 maturity redemption requires worst-of performance")
        if autocall_count:
            autocall_terms = contract.execution_terms.autocall_redemption
            if _as_fraction(autocall_terms.principal_fraction) <= 0 or autocall_terms.unpaid_coupon_policy not in {"pay_all", "forfeit"}:
                raise RuntimeExecutionError("INVALID_AUTOCALL_REDEMPTION", "Autocall redemption requires a positive principal fraction and explicit unpaid-coupon policy")
        if capital_count:
            maturity_terms = contract.execution_terms.maturity_redemption
            if (
                _as_fraction(maturity_terms.above_barrier_principal_fraction) <= 0
                or maturity_terms.below_barrier_formula != "worst_of_performance"
                or maturity_terms.equality_treatment not in {"protected", "unprotected"}
            ):
                raise RuntimeExecutionError("INVALID_MATURITY_REDEMPTION", "Maturity redemption terms are incomplete or unsupported")
        events = list(scheduler.build_events(contract, contract_hash, fixing_hash))

        capital_components = [
            item for item in contract.components
            if item.id == "capital_redemption" or item.kind.casefold() == "conditional_capital_protection"
        ]
        if capital_components:
            maturity_nominal = date.fromisoformat(contract.terms.maturity_date)
            observation_calendar = scheduler.calendars.resolve(contract.observation_schedule.calendar)
            maturity_effective = adjust_business_day(
                maturity_nominal,
                contract.observation_schedule.business_day_convention,
                observation_calendar,
            )
            if not any(
                item.kind == "OBSERVATION_FIXING" and item.effective_date == maturity_effective
                for item in events
            ):
                identity = {
                    "contract_hash": contract_hash,
                    "schema_version": EVENT_SCHEMA_VERSION,
                    "kind": "OBSERVATION_FIXING",
                    "component_id": None,
                    "observation_index": None,
                    "nominal_date": maturity_nominal.isoformat(),
                    "effective_date": maturity_effective.isoformat(),
                    "payment_date": None,
                    "calendar_bundle_hash": scheduler.calendars.content_hash,
                    "fixing_snapshot_hash": fixing_hash,
                }
                payload = {
                    "maturity_fixing": True,
                    "calendar_bundle_id": scheduler.calendars.bundle_id,
                    "calendar_bundle_version": scheduler.calendars.version,
                    "observation_calendar_id": contract.observation_schedule.calendar,
                    "settlement_calendar_id": contract.execution_terms.settlement_calendar,
                }
                events.append(ScheduledEvent(
                    schema_version=EVENT_SCHEMA_VERSION,
                    kind="OBSERVATION_FIXING",
                    event_id=deterministic_event_id(identity),
                    contract_hash=contract_hash,
                    component_id=None,
                    component_role=None,
                    observation_index=None,
                    nominal_date=maturity_nominal,
                    effective_date=maturity_effective,
                    payment_date=None,
                    priority_rank=None,
                    calendar_bundle_hash=scheduler.calendars.content_hash,
                    fixing_snapshot_hash=fixing_hash,
                    payload_json=json.dumps(payload, sort_keys=True, separators=(",", ":")),
                ))
        events = list(order_events(events, contract.execution_terms.same_date_priority))
        role_rank = {
            role: index for index, role in enumerate(contract.execution_terms.same_date_priority)
        }
        for event in events:
            if event.payment_date is not None and event.payment_date < event.effective_date:
                raise RuntimeExecutionError(
                    "SETTLEMENT_DATE_PRECEDES_EVENT",
                    f"Payment date for event {event.event_id} precedes its contractual event date",
                )
            expected_rank = role_rank.get(event.component_role) if event.component_role else None
            if (
                event.contract_hash != contract_hash
                or event.calendar_bundle_hash != scheduler.calendars.content_hash
                or event.fixing_snapshot_hash != fixing_hash
                or event.priority_rank != expected_rank
            ):
                raise RuntimeExecutionError("EVENT_PROVENANCE_MISMATCH", f"Event {event.event_id} does not match the selected run inputs")
            identity = {
                "contract_hash": event.contract_hash,
                "schema_version": event.schema_version,
                "kind": event.kind,
                "component_id": event.component_id,
                "observation_index": event.observation_index,
                "nominal_date": event.nominal_date.isoformat() if event.nominal_date else None,
                "effective_date": event.effective_date.isoformat(),
                "payment_date": event.payment_date.isoformat() if event.payment_date else None,
                "calendar_bundle_hash": event.calendar_bundle_hash,
                "fixing_snapshot_hash": event.fixing_snapshot_hash,
            }
            if deterministic_event_id(identity) != event.event_id:
                raise RuntimeExecutionError("EVENT_IDENTITY_MISMATCH", f"Event {event.event_id} has a non-canonical identity")

        coupon_components = [
            item for item in contract.components
            if item.id == "coupon" or item.kind.casefold() == "memory_coupon"
        ]
        if coupon_components:
            coupon_terms = contract.execution_terms.coupon
            if coupon_terms.day_count == "30_360":
                raise RuntimeExecutionError(
                    "EXECUTION_INELIGIBLE_DAY_COUNT",
                    "PSL 1.0 does not define the 30_360 variant; execution is rejected",
                )
            if coupon_terms.day_count not in {"ACT_360", "ACT_365F"}:
                raise RuntimeExecutionError("UNSUPPORTED_DAY_COUNT", f"Unsupported day count {coupon_terms.day_count}")
            regular_grid = generate_nominal_dates(
                contract.terms.inception_date,
                contract.terms.maturity_date,
                contract.observation_schedule.frequency,
            )
            first_observation = date.fromisoformat(contract.observation_schedule.first_observation)
            if len(regular_grid) < 2 or regular_grid[1] != first_observation or date.fromisoformat(contract.terms.maturity_date) not in regular_grid:
                raise RuntimeExecutionError(
                    "EXECUTION_INELIGIBLE_STUB",
                    "The contract requires a first or last stub period whose PSL 1.0 construction is unresolved",
                )

        # Validate all fixing inputs before any contractual cashflow can be emitted.
        self._initial_fixing_refs(contract, fixing_index)
        for event in events:
            if event.kind == "OBSERVATION_FIXING":
                self._performance(
                    contract, fixing_index,
                    contract.execution_terms.performance.initial_fixing_date,
                    event.effective_date.isoformat(),
                )
        return contract, tuple(events), schedule_by_index, fixing_index

    def _initial_fixing_refs(self, contract, fixing_index: _FixingIndex) -> tuple[str, ...]:
        performance_terms = contract.execution_terms.performance
        initial_date = performance_terms.initial_fixing_date
        product_currency = contract.product.currency
        refs: list[str] = []
        for underlying_id in contract.reference.underlyings:
            underlying = next(item for item in contract.underlyings if item.id == underlying_id)
            price = fixing_index.price(
                underlying_id, initial_date, performance_terms.price_field,
                performance_terms.initial_fixing_source, underlying.currency,
            )
            refs.append(price.record_id)
            if performance_terms.fx_treatment == "convert_to_product_currency" and underlying.currency != product_currency:
                base, quote = self._fx_pair(
                    underlying.currency, product_currency, performance_terms.fx_quote_convention,
                )
                fx = fixing_index.fx_rate(
                    underlying_id, initial_date, performance_terms.fx_fixing_source, base, quote,
                )
                refs.append(fx.record_id)
        return tuple(refs)

    def _performance(
        self, contract, fixing_index: _FixingIndex, initial_date: str, observation_date: str,
    ) -> tuple[Fraction, tuple[str, ...]]:
        terms = contract.execution_terms.performance
        product_currency = contract.product.currency
        ratios: list[Fraction] = []
        refs: list[str] = []
        foreign_currencies: set[str] = set()
        for underlying_id in contract.reference.underlyings:
            underlying = next(item for item in contract.underlyings if item.id == underlying_id)
            if underlying.currency != product_currency:
                foreign_currencies.add(underlying.currency)
            initial = fixing_index.price(
                underlying_id, initial_date, terms.price_field,
                terms.initial_fixing_source, underlying.currency,
            )
            observed = fixing_index.price(
                underlying_id, observation_date, terms.price_field,
                terms.initial_fixing_source, underlying.currency,
            )
            refs.extend((initial.record_id, observed.record_id))
            ratio = Fraction(observed.decimal_value) / Fraction(initial.decimal_value)

            if terms.fx_treatment == "convert_to_product_currency" and underlying.currency != product_currency:
                base, quote = self._fx_pair(
                    underlying.currency, product_currency, terms.fx_quote_convention,
                )
                initial_fx = fixing_index.fx_rate(
                    underlying_id, initial_date, terms.fx_fixing_source, base, quote,
                )
                observed_fx = fixing_index.fx_rate(
                    underlying_id, observation_date, terms.fx_fixing_source, base, quote,
                )
                refs.extend((initial_fx.record_id, observed_fx.record_id))
                initial_rate = Fraction(initial_fx.decimal_value)
                observed_rate = Fraction(observed_fx.decimal_value)
                if terms.fx_quote_convention == "product_per_underlying":
                    ratio *= observed_rate / initial_rate
                else:
                    ratio *= initial_rate / observed_rate
            elif terms.fx_treatment == "quanto" and underlying.currency != product_currency:
                # A single explicit quanto conversion factor applies at both endpoints;
                # it cancels in normalized price-over-initial performance.
                _as_fraction(terms.quanto_rate)
            elif terms.fx_treatment not in {"local_currency", "convert_to_product_currency", "quanto"}:
                raise RuntimeExecutionError("UNSUPPORTED_FX_TREATMENT", "Unsupported PSL 1.0 FX treatment")
            ratios.append(ratio)

        if terms.fx_treatment == "quanto" and len(foreign_currencies) > 1:
            raise RuntimeExecutionError(
                "UNSUPPORTED_MULTI_CURRENCY_QUANTO",
                "PSL 1.0 supports only one quanto rate for one distinct foreign underlying currency",
            )
        if not ratios:
            raise RuntimeExecutionError("EMPTY_REFERENCE_BASKET", "No reference underlyings are available")
        aggregate = min(ratios) if contract.reference.aggregation == "WORST_OF" else max(ratios)
        return aggregate, tuple(dict.fromkeys(refs))

    @staticmethod
    def _fx_pair(underlying_currency: str, product_currency: str, convention: str) -> tuple[str, str]:
        if convention == "product_per_underlying":
            return underlying_currency, product_currency
        if convention == "underlying_per_product":
            return product_currency, underlying_currency
        raise RuntimeExecutionError("UNSUPPORTED_FX_QUOTE_CONVENTION", f"Unsupported FX quote convention {convention!r}")

    @staticmethod
    def _component(contract, component_id: str | None):
        for component in contract.components:
            if component.id == component_id:
                return component
        raise RuntimeExecutionError("MISSING_COMPONENT", f"FIR component {component_id!r} is missing")

    @staticmethod
    def _coupon_component(contract):
        for component in contract.components:
            if component.id == "coupon" or component.kind.casefold() == "memory_coupon":
                return component
        raise RuntimeExecutionError("MISSING_COUPON_COMPONENT", "Autocall memory policy requires a coupon component")

    @staticmethod
    def _cached_performance(cache, event):
        key = event.effective_date.isoformat()
        if key not in cache:
            raise RuntimeExecutionError(
                "MISSING_PERFORMANCE_FIXING_EVENT",
                f"No phase-0 fixing event was processed for {key}",
            )
        return cache[key]


def calendar_hash_is_valid(scheduler) -> bool:
    calendars = getattr(scheduler, "calendars", None)
    return bool(
        calendars is not None
        and getattr(calendars, "bundle_id", None)
        and getattr(calendars, "version", None)
        and getattr(calendars, "content_hash", None)
    )
