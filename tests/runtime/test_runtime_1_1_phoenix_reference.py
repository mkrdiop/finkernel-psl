"""End-to-end Phoenix PSL/FIR 1.1 reference conformance scenarios.

These tests deliberately use the versioned Phoenix FIR fixture and the generic
FK-RUNTIME/1.1 event builder/reducer. They do not alter PSL/FIR 1.0 artifacts.
"""
from __future__ import annotations

import json
from pathlib import Path

from finkernel.fir.v1_1.models import FIR11Contract
from finkernel.runtime.scheduler import CalendarBundle, CalendarDefinition
from finkernel.runtime.v1_1.events import EventStream
from finkernel.runtime.v1_1.calendar import (
    build_lifecycle_event_stream,
    build_observation_plan,
)
from finkernel.runtime.v1_1.reducer import reduce_lifecycle


FIR_FIXTURE = Path(__file__).parents[1] / "fixtures" / "fir_1_1_phoenix.json"
CONTRACT_HASH = "f" * 64
INITIAL_FIXINGS = {
    "initial_fixing_official_close": {"NKY": "100", "SPX": "100", "SX5E": "100"}
}


def phoenix_contract() -> FIR11Contract:
    return FIR11Contract.model_validate_json(FIR_FIXTURE.read_text(encoding="utf-8"))


def phoenix_calendar() -> CalendarBundle:
    return CalendarBundle(
        "FK-PHOENIX-REFERENCE-CALENDAR",
        "TARGET-2027-2033-v1",
        (
            CalendarDefinition(
                calendar_id="TARGET",
                version="TARGET-TEST-1",
                source="Deterministic Phoenix reference calendar",
                supported_from="2027-01-01",
                supported_through="2033-12-31",
                weekend_days=(5, 6),
                holidays=frozenset({"2027-12-25"}),
            ),
        ),
    )


def reference_fixings(contract: FIR11Contract, final_worst: str = "0.55"):
    """Two missed coupons build memory; observations 3-19 pay; final misses."""
    plan = build_observation_plan(
        contract, phoenix_calendar(),
        expected_hash=phoenix_calendar().content_hash,
    )
    assert len(plan) == 20, "Phoenix quarterly reference schedule must contain 20 observations"
    snapshots = {}
    for slot in plan:
        if slot.index == 1:
            worst = "0.65"
        elif slot.index == 2:
            worst = "0.68"
        elif slot.index == 20:
            worst = final_worst
        else:
            worst = "0.80"
        snapshots[slot.effective_date] = {
            "NKY": worst, "SPX": "0.95", "SX5E": "0.97"
        }
    return snapshots


def run_reference_scenario(final_worst: str = "0.55"):
    contract = phoenix_contract()
    calendar = phoenix_calendar()
    observations = reference_fixings(contract, final_worst)
    stream = build_lifecycle_event_stream(
        contract,
        CONTRACT_HASH,
        calendar,
        INITIAL_FIXINGS,
        observations,
        expected_hash=calendar.content_hash,
    )
    result = reduce_lifecycle(
        contract=contract,
        contract_hash=CONTRACT_HASH,
        events=stream,
        initial_fixings=INITIAL_FIXINGS,
        calendar_bundle=calendar,
        expected_calendar_bundle_hash=calendar.content_hash,
    )
    return contract, calendar, stream, result


def test_phoenix_full_reference_lifecycle_and_maturity_below_barrier():
    contract, calendar, stream, result = run_reference_scenario("0.55")

    assert len(stream.events) == 22  # initial + 20 quarterly observations + maturity
    assert stream.events[0].event_kind == "INITIAL_FIXING"
    assert sum(e.event_kind == "OBSERVATION_FIXING" for e in stream.events) == 20
    assert stream.events[-1].event_kind == "MATURITY_REDEMPTION"
    assert result.runtime_version == "FK-RUNTIME/1.1"
    assert result.event_schema_version == "FK-EVENT/1.1"
    assert result.state.status == "MATURED"
    assert result.state.coupon_memory == "0"

    # Observations 1-2 and 20 miss the coupon condition. The accumulated
    # memory is paid at observation 3 and the final residual at maturity.
    assert len(result.state.obligations) == 18
    assert result.state.obligations[-1].exact_amount != "0"
    assert result.state.disposition.action == "pay_all"
    assert result.state.disposition.forfeited_amount == "0"
    assert len(result.state.principal_obligations) == 1
    principal = result.state.principal_obligations[0]
    assert principal.exact_amount == "55000"
    assert principal.settlement_amount == "55000"
    assert principal.precision == 2
    assert principal.currency == "EUR"
    assert principal.due_date >= contract.terms.maturity_date

    # Each generated financial record carries traceable event and contract
    # provenance, with the explicitly versioned 1.1 profiles.
    events_by_id = {event.event_id: event for event in stream.events}
    records = (*result.state.obligations, *result.state.memory_records, principal,
               result.state.disposition)
    assert records
    for record in records:
        provenance = record.provenance
        assert provenance.contract_hash == CONTRACT_HASH
        assert provenance.source_event_id in events_by_id
        assert provenance.source_event_hash == events_by_id[provenance.source_event_id].event_hash
        assert provenance.psl_version == "1.1"
        assert provenance.fir_version == "1.1"
        assert provenance.runtime_contract_version == "FK-RUNTIME/1.1"
        assert provenance.event_schema_version == "FK-EVENT/1.1"
        assert provenance.canonicalization_profile == "FIR-C14N/1.1"
        assert provenance.conformance_profile == "FK-CONFORMANCE/1.1"

    assert all(item.contract_hash == CONTRACT_HASH for item in result.state.obligations)
    assert all(item.settlement_currency == "EUR" for item in result.state.obligations)
    assert all(item.settlement_precision == 2 for item in result.state.obligations)


def test_phoenix_maturity_barrier_equality_is_protected_end_to_end():
    _, _, _, result = run_reference_scenario("0.60")

    assert result.state.status == "MATURED"
    assert result.state.disposition.action == "pay_all"
    principal = result.state.principal_obligations[-1]
    # The reference contract explicitly treats equality with the 60% barrier
    # as protected, so maturity principal remains 100% of notional.
    assert principal.exact_amount == "100000"
    assert principal.settlement_amount == "100000"
    assert principal.precision == 2


def test_phoenix_reference_stream_and_reduction_are_deterministic_and_replay_safe():
    contract, calendar, stream_a, result_a = run_reference_scenario("0.55")
    stream_b = build_lifecycle_event_stream(
        contract,
        CONTRACT_HASH,
        calendar,
        INITIAL_FIXINGS,
        reference_fixings(contract, "0.55"),
        expected_hash=calendar.content_hash,
    )
    assert stream_a == stream_b

    replay = reduce_lifecycle(
        contract=contract,
        contract_hash=CONTRACT_HASH,
        events=stream_b,
        initial_fixings=INITIAL_FIXINGS,
        calendar_bundle=calendar,
        expected_calendar_bundle_hash=calendar.content_hash,
        state=result_a.state,
    )
    assert replay.state == result_a.state
    assert replay.replayed_event_ids == tuple(event.event_id for event in stream_b.events)



def test_phoenix_autocall_terminates_integrated_contract_stream():
    contract = phoenix_contract()
    calendar = phoenix_calendar()
    observations = reference_fixings(contract, "0.80")
    plan = build_observation_plan(
        contract, calendar, expected_hash=calendar.content_hash
    )
    observations[plan[1].effective_date] = {
        "NKY": "1.0", "SPX": "1.0", "SX5E": "1.0"
    }
    first_two = build_lifecycle_event_stream(
        contract,
        CONTRACT_HASH,
        calendar,
        INITIAL_FIXINGS,
        observations,
        expected_hash=calendar.content_hash,
    )
    # The second observation reaches the autocall trigger. Later scheduled
    # events are intentionally not submitted after terminal product status.
    events = EventStream(tuple(
        event for event in first_two.events
        if event.event_kind == "INITIAL_FIXING"
        or (event.event_kind == "OBSERVATION_FIXING"
            and json.loads(event.payload_json).get("observation_index") <= 2)
    ))
    result = reduce_lifecycle(
        contract=contract,
        contract_hash=CONTRACT_HASH,
        events=events,
        initial_fixings=INITIAL_FIXINGS,
        calendar_bundle=calendar,
        expected_calendar_bundle_hash=calendar.content_hash,
    )

    assert result.state.status == "TERMINATED_AUTOCALL"
    assert len(result.state.obligations) == 1
    assert len(result.state.principal_obligations) == 1
    assert result.state.principal_obligations[0].exact_amount == "100000"
    assert result.state.coupon_memory == "0"
    assert result.state.principal_obligations[0].provenance.source_event_id == events.events[-1].event_id
