import json
from dataclasses import replace
from pathlib import Path

import pytest

from finkernel.fir.v1_1.models import FIR11Contract
from finkernel.runtime.scheduler import CalendarBundle, CalendarDefinition
from finkernel.runtime.v1_1.calendar import build_observation_plan, build_lifecycle_event_stream
from finkernel.runtime.v1_1.events import EventStream, build_event
from finkernel.runtime.v1_1.reducer import LifecycleError, RuntimeState, reduce_lifecycle


FIXTURE = Path(__file__).parents[1] / "fixtures" / "fir_1_1_phoenix.json"


def make_contract():
    return FIR11Contract.model_validate_json(FIXTURE.read_text(encoding="utf-8"))


def make_calendar():
    return CalendarBundle("FK-TEST-CALENDAR", "2027-2033-v1", (
        CalendarDefinition(
            calendar_id="TARGET", version="TARGET-TEST-1",
            source="Deterministic runtime test calendar",
            supported_from="2027-01-01", supported_through="2033-12-31",
            weekend_days=(5, 6), holidays=frozenset({"2027-12-25"}),
        ),
    ))


def make_event(kind, day, source, payload, sequence):
    return build_event(event_kind=kind, contract_hash="a" * 64,
        effective_date=day, source_reference=source,
        payload={**payload, "calendar_bundle_hash": make_calendar().content_hash}, sequence=sequence)


def test_observation_plan_uses_versioned_calendar_and_anchored_schedule():
    contract, calendar = make_contract(), make_calendar()
    plan = build_observation_plan(contract, calendar, expected_hash=calendar.content_hash)
    assert plan[0].nominal_date == "2027-04-15"
    assert plan[0].accrual_start_date == "2027-01-15"
    assert plan[1].accrual_start_date == plan[0].effective_date
    with pytest.raises(Exception):
        build_observation_plan(contract, calendar, expected_hash="0" * 64)


def test_business_day_settlement_and_existing_obligation_survives_maturity():
    contract, calendar = make_contract(), make_calendar()
    source = contract.execution_terms.performance.initial_fixing_source
    initial = make_event("INITIAL_FIXING", "2027-01-14", source,
                         {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0)
    obs = make_event("OBSERVATION_FIXING", "2027-04-15", "observation:1",
        {"performances": {"NKY": "0.80", "SPX": "0.80", "SX5E": "0.80"},
         "accrual_start_date": "2027-01-15", "observation_index": 1}, 1)
    maturity = make_event("MATURITY_REDEMPTION", "2032-01-15", "maturity",
        {"performances": {"NKY": "0.80", "SPX": "0.80", "SX5E": "0.80"}}, 2)
    stream = EventStream((initial, obs, maturity))
    result = reduce_lifecycle(contract=contract, contract_hash="a" * 64,
        events=stream, initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
        calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash)
    assert result.state.status == "MATURED"
    assert len(result.state.obligations) == 1
    assert result.state.obligations[0].due_date == "2027-04-20"
    assert len(result.state.principal_obligations) == 1
    assert result.state.principal_obligations[0].due_date == "2032-01-20"
    assert result.state.obligations[0].obligation_id == result.state.obligations[0].provenance.record_id


def test_replay_is_idempotent_and_retains_event_hashes():
    contract, calendar = make_contract(), make_calendar()
    source = contract.execution_terms.performance.initial_fixing_source
    event = make_event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0)
    first = reduce_lifecycle(contract=contract, contract_hash="a" * 64,
        events=EventStream((event,)), initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
        calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash)
    second = reduce_lifecycle(contract=contract, contract_hash="a" * 64,
        events=EventStream((event,)), initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
        calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash,
        state=first.state)
    assert second.state == first.state
    assert second.replayed_event_ids == (event.event_id,)


def test_replay_collision_is_rejected():
    contract, calendar = make_contract(), make_calendar()
    source = contract.execution_terms.performance.initial_fixing_source
    event = make_event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0)
    first = reduce_lifecycle(contract=contract, contract_hash="a" * 64,
        events=EventStream((event,)), initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
        calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash)
    collision = make_event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "999"}}, 0)
    object.__setattr__(collision, "event_id", event.event_id)
    with pytest.raises(LifecycleError, match="different event hash"):
        reduce_lifecycle(contract=contract, contract_hash="a" * 64,
            events=EventStream((collision,)), initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
            calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash,
            state=first.state)


def test_missing_calendar_hash_fails_closed():
    contract, calendar = make_contract(), make_calendar()
    with pytest.raises(LifecycleError, match="Calendar bundle hash"):
        reduce_lifecycle(contract=contract, contract_hash="a" * 64,
            events=EventStream(()), initial_fixings={},
            calendar_bundle=calendar, expected_calendar_bundle_hash="0" * 64)


@pytest.mark.parametrize(("action", "expected_obligations", "expected_forfeited"), [
    ("pay_all", 1, "0"),
    ("forfeit", 0, "2465.753424657534246575342466"),
])
def test_maturity_disposition_is_explicit_and_evidenced(action, expected_obligations, expected_forfeited):
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    raw["execution_terms"]["maturity_redemption"]["coupon_memory_disposition"]["action"] = action
    contract, calendar = FIR11Contract.model_validate_json(json.dumps(raw)), make_calendar()
    source = contract.execution_terms.performance.initial_fixing_source
    initial = make_event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0)
    observation = make_event("OBSERVATION_FIXING", "2027-04-15", "obs-1",
        {"performances": {"NKY": "0.6", "SPX": "0.6", "SX5E": "0.6"},
         "accrual_start_date": "2027-01-15", "observation_index": 1}, 1)
    maturity = make_event("MATURITY_REDEMPTION", "2032-01-15", "maturity",
        {"performances": {"NKY": "0.6", "SPX": "0.6", "SX5E": "0.6"}}, 2147483647)
    result = reduce_lifecycle(contract=contract, contract_hash="a" * 64,
        events=EventStream((initial, observation, maturity)),
        initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}}, calendar_bundle=calendar,
        expected_calendar_bundle_hash=calendar.content_hash)
    assert len(result.state.obligations) == expected_obligations
    assert result.state.disposition.action == action
    assert result.state.disposition.forfeited_amount == expected_forfeited
    assert result.state.coupon_memory == "0"


def test_event_stream_is_generated_from_contract_schedule_and_fixing_snapshots():
    contract, calendar = make_contract(), make_calendar()
    plan = build_observation_plan(contract, calendar, expected_hash=calendar.content_hash)
    source = contract.execution_terms.performance.initial_fixing_source
    observations = {
        slot.effective_date: {"NKY": "0.95", "SPX": "0.96", "SX5E": "0.97"}
        for slot in plan
    }
    stream = build_lifecycle_event_stream(
        contract, "c" * 64, calendar,
        {source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
        observations, expected_hash=calendar.content_hash,
    )
    assert len(stream.events) == len(plan) + 2
    assert stream.events[0].event_kind == "INITIAL_FIXING"
    assert stream.events[-1].event_kind == "MATURITY_REDEMPTION"
    assert all(json.loads(event.payload_json)["calendar_bundle_hash"] == calendar.content_hash
               for event in stream.events)


def test_contract_derived_observation_date_is_enforced():
    contract, calendar = make_contract(), make_calendar()
    source = contract.execution_terms.performance.initial_fixing_source
    initial = make_event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0)
    wrong = make_event("OBSERVATION_FIXING", "2027-04-16", "obs-1",
        {"performances": {"NKY": "0.8", "SPX": "0.8", "SX5E": "0.8"},
         "accrual_start_date": "2027-01-15", "observation_index": 1}, 1)
    with pytest.raises(LifecycleError, match="contract-derived schedule"):
        reduce_lifecycle(contract=contract, contract_hash="a" * 64,
            events=EventStream((initial, wrong)), initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}},
            calendar_bundle=calendar, expected_calendar_bundle_hash=calendar.content_hash)
