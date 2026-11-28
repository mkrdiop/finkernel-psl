"""SFI-13 lifecycle reducer, trace and ledger conformance tests."""
from __future__ import annotations

import copy
import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from finkernel.fir.hashing import compute_canonical_hash
from finkernel.fir.models import FIRContract, FIRDocument, FIRProvenance
from finkernel.runtime.lifecycle import (
    FixingRecord,
    FixingSnapshot,
    LifecycleReducer,
    LifecycleState,
)
from finkernel.runtime.scheduler import (
    CalendarBundle,
    CalendarDefinition,
    EventScheduler,
    adjust_business_day,
)
from finkernel.runtime.ledger import CashflowEntry, CashflowLedger


GOLDEN = json.loads(
    (Path(__file__).parents[1] / "golden" / "phoenix_fir_v1.json").read_text(encoding="utf-8")
)


def make_document(
    *,
    priority=None,
    autocall_start=2,
    unpaid_coupon_policy="pay_all",
    notional="36500",
    first_observation="2027-04-15",
    day_count="ACT_365F",
    equality_treatment="protected",
    barrier_level="0.6",
):
    raw = copy.deepcopy(GOLDEN)
    raw["terms"]["notional"]["amount"] = notional
    raw["observation_schedule"]["first_observation"] = first_observation
    raw["components"][1]["params"]["start_observation"] = autocall_start
    raw["execution_terms"]["autocall_redemption"]["unpaid_coupon_policy"] = unpaid_coupon_policy
    raw["execution_terms"]["coupon"]["day_count"] = day_count
    raw["execution_terms"]["maturity_redemption"]["equality_treatment"] = equality_treatment
    raw["components"][2]["params"]["barrier_level"] = barrier_level
    if priority is not None:
        raw["execution_terms"]["same_date_priority"] = list(priority)
    contract = FIRContract.model_validate(raw)
    document = FIRDocument(
        contract=contract,
        contract_hash=compute_canonical_hash(contract),
        provenance=FIRProvenance(
            compilation_id="sfi13-test",
            compiled_at="2026-01-01T00:00:00+00:00",
            compiler_version="1.0.0",
            psl_version="1.0",
            fir_version="1.0",
            source_hash="0" * 64,
        ),
    )
    return document


@pytest.fixture
def scheduler():
    calendar = CalendarDefinition(
        calendar_id="TARGET",
        version="test-1",
        source="SFI-13 deterministic test calendar",
        supported_from="2026-01-01",
        supported_through="2033-12-31",
        weekend_days=(5, 6),
        holidays=frozenset(),
    )
    return EventScheduler(CalendarBundle("SFI13-TEST", "1.0", (calendar,)))


def make_fixings(document, scheduler, overrides=None):
    contract = document.contract
    terms = contract.execution_terms.performance
    records = []
    initial_date = terms.initial_fixing_date
    for underlying in contract.underlyings:
        records.append(FixingRecord(
            record_id=f"initial-{underlying.id}",
            underlying_id=underlying.id,
            fixing_date=initial_date,
            source=terms.initial_fixing_source,
            value="100",
            price_field=terms.price_field,
            currency=underlying.currency,
        ))
    schedule = scheduler.build_schedule(contract)
    dates = {item.adjusted_date for item in schedule}
    capital = any(item.id == "capital_redemption" for item in contract.components)
    if capital:
        observation_calendar = scheduler.calendars.resolve(contract.observation_schedule.calendar)
        maturity = adjust_business_day(
            date.fromisoformat(contract.terms.maturity_date),
            contract.observation_schedule.business_day_convention,
            observation_calendar,
        )
        dates.add(maturity)
    overrides = overrides or {}
    for fixing_date in sorted(dates):
        value = overrides.get(fixing_date.isoformat(), "100")
        for underlying in contract.underlyings:
            records.append(FixingRecord(
                record_id=f"{underlying.id}-{fixing_date.isoformat()}",
                underlying_id=underlying.id,
                fixing_date=fixing_date.isoformat(),
                source=terms.initial_fixing_source,
                value=value,
                price_field=terms.price_field,
                currency=underlying.currency,
            ))
    return FixingSnapshot(tuple(records))


def run(document, scheduler, fixings):
    return LifecycleReducer().execute(document, scheduler, fixings)


def test_autocall_coupon_memory_is_paid_once_and_principal_is_created(scheduler):
    document = make_document()
    schedule = scheduler.build_schedule(document.contract)
    overrides = {
        schedule[0].adjusted_date.isoformat(): "60",
        schedule[1].adjusted_date.isoformat(): "100",
    }
    result = run(document, scheduler, make_fixings(document, scheduler, overrides))

    assert result.state == LifecycleState.TERMINATED_AUTOCALL
    assert [(entry.cashflow_type, entry.amount) for entry in result.ledger.entries] == [
        ("COUPON", Decimal("1810")),
        ("PRINCIPAL", Decimal("36500")),
    ]
    assert result.ledger.entries[0].accrual_start_date == "2027-01-15"
    assert result.ledger.entries[0].accrual_end_date == schedule[1].adjusted_date.isoformat()
    assert all(entry.settlement_status == "UNSETTLED" for entry in result.ledger.entries)
    settlement_events = [item for item in result.trace if item.event_kind == "CASHFLOW_SETTLEMENT"]
    assert len(settlement_events) == len(result.ledger.entries)
    assert all(item.phase == 2 for item in settlement_events)
    terminal_sequence = next(item.sequence for item in result.trace if item.termination_reason == "AUTOCALL_TRIGGERED")
    assert all(item.sequence > terminal_sequence for item in settlement_events)
    reconciled = result.reconcile()
    assert sum(Decimal(row[4]) for row in reconciled if row[1] == "COUPON") == Decimal("1810")
    assert sum(Decimal(row[4]) for row in reconciled if row[1] == "PRINCIPAL") == Decimal("36500")


def test_autocall_before_coupon_pays_only_existing_memory(scheduler):
    document = make_document(priority=("autocall", "coupon", "capital_redemption"))
    schedule = scheduler.build_schedule(document.contract)
    overrides = {
        schedule[0].adjusted_date.isoformat(): "60",
        schedule[1].adjusted_date.isoformat(): "100",
    }
    result = run(document, scheduler, make_fixings(document, scheduler, overrides))

    assert result.state == LifecycleState.TERMINATED_AUTOCALL
    assert [(entry.cashflow_type, entry.amount) for entry in result.ledger.entries] == [
        ("COUPON", Decimal("900")),
        ("PRINCIPAL", Decimal("36500")),
    ]
    assert result.ledger.entries[0].accrual_end_date == schedule[0].adjusted_date.isoformat()
    suppressed = [
        item for item in result.trace
        if item.event_kind == "COUPON_EVALUATION"
        and item.suppression_reason == "CONTRACT_ALREADY_TERMINAL"
    ]
    assert suppressed


def test_autocall_forfeit_policy_does_not_emit_unpaid_coupon(scheduler):
    document = make_document(
        priority=("autocall", "coupon", "capital_redemption"),
        unpaid_coupon_policy="forfeit",
    )
    schedule = scheduler.build_schedule(document.contract)
    overrides = {
        schedule[0].adjusted_date.isoformat(): "60",
        schedule[1].adjusted_date.isoformat(): "100",
    }
    result = run(document, scheduler, make_fixings(document, scheduler, overrides))
    assert result.state == LifecycleState.TERMINATED_AUTOCALL
    assert [entry.cashflow_type for entry in result.ledger.entries] == ["PRINCIPAL"]


def test_maturity_redemption_and_equality_treatment_are_explicit(scheduler):
    protected = make_document(autocall_start=20, equality_treatment="protected", barrier_level="0.8")
    maturity = protected.contract.terms.maturity_date
    result = run(
        protected, scheduler,
        make_fixings(protected, scheduler, {maturity: "80"}),
    )
    assert result.state == LifecycleState.MATURED
    principal = [entry for entry in result.ledger.entries if entry.cashflow_type == "PRINCIPAL"][-1]
    assert principal.amount == Decimal("36500")
    protected_trace = next(item for item in result.trace if item.event_kind == "MATURITY_EVALUATION")
    assert protected_trace.condition_evaluations[0].operator == "GTE"
    assert protected_trace.condition_evaluations[0].result is True

    unprotected = make_document(autocall_start=20, equality_treatment="unprotected", barrier_level="0.8")
    result = run(
        unprotected, scheduler,
        make_fixings(unprotected, scheduler, {maturity: "80"}),
    )
    principal = [entry for entry in result.ledger.entries if entry.cashflow_type == "PRINCIPAL"][-1]
    assert principal.amount == Decimal("29200")
    unprotected_trace = next(item for item in result.trace if item.event_kind == "MATURITY_EVALUATION")
    assert unprotected_trace.condition_evaluations[0].operator == "GT"
    assert unprotected_trace.condition_evaluations[0].result is False


def test_missing_fixing_fails_preflight_without_cashflows(scheduler):
    document = make_document()
    snapshot = make_fixings(document, scheduler)
    missing = snapshot.records[:-1]
    result = run(document, scheduler, FixingSnapshot(missing))
    assert result.state == LifecycleState.FAILED
    assert not result.ledger.entries
    assert result.diagnostics[0].code == "MISSING_FIXING"


def test_duplicate_fixing_fails_preflight(scheduler):
    document = make_document()
    snapshot = make_fixings(document, scheduler)
    result = run(document, scheduler, FixingSnapshot(snapshot.records + (snapshot.records[0],)))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "DUPLICATE_FIXING_RECORD_ID"


def test_coupon_amount_requiring_rounding_fails_closed(scheduler):
    document = make_document(notional="100000")
    result = run(document, scheduler, make_fixings(document, scheduler))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "COUPON_PRECISION_UNREPRESENTABLE"
    assert not result.ledger.entries


def test_unresolved_stub_and_30_360_are_execution_ineligible(scheduler):
    stub = make_document(first_observation="2027-05-15")
    result = run(stub, scheduler, make_fixings(stub, scheduler))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "EXECUTION_INELIGIBLE_STUB"

    thirty = make_document(day_count="30_360")
    result = run(thirty, scheduler, make_fixings(thirty, scheduler))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "EXECUTION_INELIGIBLE_DAY_COUNT"


def test_same_inputs_produce_identical_run_trace_and_ledger(scheduler):
    document = make_document()
    fixings = make_fixings(document, scheduler)
    first = run(document, scheduler, fixings)
    second = run(document, scheduler, fixings)
    assert first.run_id == second.run_id
    assert first.trace == second.trace
    assert first.ledger == second.ledger


def test_fixing_snapshot_hash_is_order_independent_and_rejects_float():
    records = (
        FixingRecord("r1", "U1", "2027-01-01", "SRC", "100", "PRICE", "close", "USD"),
        FixingRecord("r2", "U2", "2027-01-01", "SRC", "101", "PRICE", "close", "EUR"),
    )
    assert FixingSnapshot(records).content_hash == FixingSnapshot(tuple(reversed(records))).content_hash
    with pytest.raises(ValueError):
        FixingRecord("r3", "U3", "2027-01-01", "SRC", 100.1, "PRICE", "close", "USD")


def test_ledger_rejects_duplicate_contractual_action():
    entry = CashflowEntry(
        entry_id="one",
        cashflow_type="COUPON",
        source_event_id="event-one",
        component_id="coupon",
        amount=Decimal("10"),
        currency="EUR",
        direction="ISSUER_TO_HOLDER",
        contractual_event_date="2027-04-15",
        payment_date="2027-04-20",
        accrual_start_date="2027-01-15",
        accrual_end_date="2027-04-15",
        calculation_inputs=(("annual_rate", "0.1"),),
        rounding_evidence="exact",
    )
    duplicate_action = replace(entry, entry_id="two")
    with pytest.raises(ValueError, match="Duplicate contractual action"):
        CashflowLedger((entry, duplicate_action))


@pytest.mark.parametrize(
    "priority",
    list(__import__("itertools").permutations(
        ("coupon", "autocall", "capital_redemption")
    )),
)
def test_all_six_same_date_priorities_drive_terminal_reduction(scheduler, priority):
    # The final observation, autocall evaluation and maturity redemption share one date.
    document = make_document(priority=priority, autocall_start=20)
    schedule = scheduler.build_schedule(document.contract)
    assert len(schedule) == 20
    result = run(document, scheduler, make_fixings(document, scheduler))

    expected = (
        LifecycleState.TERMINATED_AUTOCALL
        if priority.index("autocall") < priority.index("capital_redemption")
        else LifecycleState.MATURED
    )
    assert result.state == expected
    assert result.reconcile()


@pytest.mark.parametrize(
    ("convention", "base_quote", "observation_fx"),
    [
        ("product_per_underlying", ("JPY", "EUR"), "5"),
        ("underlying_per_product", ("EUR", "JPY"), "3.2"),
    ],
)
def test_fx_converted_performance_uses_explicit_quote_convention(
    scheduler, convention, base_quote, observation_fx,
):
    raw = copy.deepcopy(GOLDEN)
    raw["terms"]["notional"]["amount"] = "36500"
    performance = raw["execution_terms"]["performance"]
    performance.update({
        "fx_treatment": "convert_to_product_currency",
        "fx_fixing_date_rule": "initial_and_observation_fixings",
        "fx_fixing_source": "FX-SOURCE",
        "fx_quote_convention": convention,
    })
    contract = FIRContract.model_validate(raw)
    document = FIRDocument(
        contract=contract,
        contract_hash=compute_canonical_hash(contract),
        provenance=FIRProvenance(
            compilation_id="sfi13-fx-test",
            compiled_at="2026-01-01T00:00:00+00:00",
            compiler_version="1.0.0",
            psl_version="1.0",
            fir_version="1.0",
            source_hash="0" * 64,
        ),
    )
    records = []
    initial_date = performance["initial_fixing_date"]
    for underlying in contract.underlyings:
        records.append(FixingRecord(
            f"initial-{underlying.id}", underlying.id, initial_date,
            performance["initial_fixing_source"], "100", "PRICE",
            performance["price_field"], underlying.currency,
        ))
    dates = {item.adjusted_date for item in scheduler.build_schedule(contract)}
    observation_calendar = scheduler.calendars.resolve(contract.observation_schedule.calendar)
    maturity = adjust_business_day(
        date.fromisoformat(contract.terms.maturity_date),
        contract.observation_schedule.business_day_convention,
        observation_calendar,
    )
    dates.add(maturity)
    for fixing_date in sorted(dates):
        for underlying in contract.underlyings:
            price = "70" if underlying.currency != contract.product.currency else "100"
            records.append(FixingRecord(
                f"{underlying.id}-{fixing_date.isoformat()}",
                underlying.id, fixing_date.isoformat(),
                performance["initial_fixing_source"], price, "PRICE",
                performance["price_field"], underlying.currency,
            ))
            if underlying.currency != contract.product.currency:
                base, quote = (
                    (underlying.currency, contract.product.currency)
                    if convention == "product_per_underlying"
                    else (contract.product.currency, underlying.currency)
                )
                fx_value = observation_fx
                records.append(FixingRecord(
                    f"fx-{underlying.id}-{fixing_date.isoformat()}",
                    underlying.id, fixing_date.isoformat(), "FX-SOURCE",
                    fx_value, "FX", None, None, base, quote,
                ))
    initial_fx_value = "4"
    for underlying in contract.underlyings:
        if underlying.currency != contract.product.currency:
            base, quote = base_quote if underlying.id == contract.underlyings[0].id else (
                (underlying.currency, contract.product.currency)
                if convention == "product_per_underlying"
                else (contract.product.currency, underlying.currency)
            )
            records.append(FixingRecord(
                f"fx-initial-{underlying.id}", underlying.id, initial_date,
                "FX-SOURCE", initial_fx_value, "FX", None, None, base, quote,
            ))
    result = run(document, scheduler, FixingSnapshot(tuple(records)))
    assert result.state == LifecycleState.MATURED
    first_coupon = next(item for item in result.trace if item.event_kind == "COUPON_EVALUATION")
    assert first_coupon.condition_evaluations[0].left_operand == "0.875"


def test_quanto_uses_explicit_constant_rate_without_spot_fx_fixings(scheduler):
    raw = copy.deepcopy(GOLDEN)
    raw["terms"]["notional"]["amount"] = "36500"
    raw["underlyings"][1]["currency"] = "JPY"
    performance = raw["execution_terms"]["performance"]
    performance.update({
        "fx_treatment": "quanto",
        "fx_fixing_date_rule": None,
        "fx_fixing_source": None,
        "fx_quote_convention": None,
        "quanto_rate": "1.2",
        "quanto_quote_convention": "product_per_underlying",
    })
    contract = FIRContract.model_validate(raw)
    document = FIRDocument(
        contract=contract,
        contract_hash=compute_canonical_hash(contract),
        provenance=FIRProvenance(
            compilation_id="sfi13-quanto-test",
            compiled_at="2026-01-01T00:00:00+00:00",
            compiler_version="1.0.0",
            psl_version="1.0",
            fir_version="1.0",
            source_hash="0" * 64,
        ),
    )
    schedule = scheduler.build_schedule(contract)
    overrides = {item.adjusted_date.isoformat(): "80" for item in schedule}
    result = run(document, scheduler, make_fixings(document, scheduler, overrides))
    assert result.state == LifecycleState.MATURED
    first_coupon = next(item for item in result.trace if item.event_kind == "COUPON_EVALUATION")
    assert first_coupon.condition_evaluations[0].left_operand == "0.8"


def test_maturity_fails_closed_when_coupon_memory_has_no_disposition(scheduler):
    document = make_document(autocall_start=20)
    schedule = scheduler.build_schedule(document.contract)
    maturity_date = schedule[-1].adjusted_date.isoformat()
    result = run(
        document, scheduler,
        make_fixings(document, scheduler, {maturity_date: "60"}),
    )
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[-1].code == "UNRESOLVED_MATURITY_COUPON_MEMORY"
    assert not [entry for entry in result.ledger.entries if entry.cashflow_type == "PRINCIPAL"]


def test_trace_carries_full_input_provenance_and_event_ordering(scheduler):
    document = make_document()
    result = run(document, scheduler, make_fixings(document, scheduler))
    event_trace = next(item for item in result.trace if item.event_id is not None)
    assert event_trace.contract_hash == document.contract_hash
    assert event_trace.calendar_bundle_hash == scheduler.calendars.content_hash
    assert event_trace.calendar_bundle_id == scheduler.calendars.bundle_id
    assert event_trace.calendar_bundle_version == scheduler.calendars.version
    assert event_trace.fixing_snapshot_hash == result.fixing_snapshot_hash
    assert result.calendar_bundle_id == scheduler.calendars.bundle_id
    assert result.calendar_bundle_version == scheduler.calendars.version
    assert any(ref.startswith("FIR_CONTRACT:") for ref in event_trace.input_references)
    assert event_trace.phase == 0
    assert event_trace.ordering_key
    assert event_trace.nominal_date is not None


def test_payment_date_before_obligation_fails_preflight():
    document = make_document()
    contract = document.contract
    # Build a distinct immutable settlement calendar that is closed on the
    # first observation date, while the observation calendar remains open.
    observation_calendar = CalendarDefinition(
        calendar_id="TARGET",
        version="test-1",
        source="SFI-13 observation test calendar",
        supported_from="2026-01-01",
        supported_through="2033-12-31",
        weekend_days=(5, 6),
        holidays=frozenset(),
    )
    settlement_calendar = CalendarDefinition(
        calendar_id="SETTLEMENT",
        version="test-1",
        source="SFI-13 settlement test calendar",
        supported_from="2026-01-01",
        supported_through="2033-12-31",
        weekend_days=(5, 6),
        holidays=frozenset({"2027-04-15"}),
    )
    bundle = CalendarBundle("SFI13-PRECEDING", "1.0", (observation_calendar, settlement_calendar))
    scheduler = EventScheduler(bundle)
    raw = contract.model_dump()
    raw["terms"]["settlement"]["payment_lag"] = 0
    raw["terms"]["settlement"]["payment_lag_unit"] = "calendar_days"
    raw["execution_terms"]["settlement_calendar"] = "SETTLEMENT"
    raw["execution_terms"]["settlement_business_day_convention"] = "preceding"
    updated_contract = FIRContract.model_validate(raw)
    updated_document = FIRDocument(
        contract=updated_contract,
        contract_hash=compute_canonical_hash(updated_contract),
        provenance=document.provenance,
    )
    result = run(updated_document, scheduler, make_fixings(updated_document, scheduler))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "SETTLEMENT_DATE_PRECEDES_EVENT"
    assert not result.ledger.entries
