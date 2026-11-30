import json
from pathlib import Path
import pytest

from finkernel.fir.v1_1.models import FIR11Contract
from finkernel.runtime.scheduler import CalendarBundle, CalendarDefinition
from finkernel.runtime.v1_1.events import EventStream, build_event
from finkernel.runtime.v1_1.reducer import reduce_lifecycle


FIXTURE = Path(__file__).parents[1] / "fixtures" / "fir_1_1_phoenix.json"


def contract_with(*, priority=("coupon", "autocall", "capital_redemption"),
                  autocall_coupon_policy="pay_all"):
    raw = json.loads(FIXTURE.read_text(encoding="utf-8"))
    raw["components"][0]["params"]["condition"]["threshold"] = "1.1"
    raw["execution_terms"]["same_date_priority"] = list(priority)
    raw["execution_terms"]["autocall_redemption"]["unpaid_coupon_policy"] = autocall_coupon_policy
    return FIR11Contract.model_validate_json(json.dumps(raw))


def calendar():
    return CalendarBundle("FK-TEST-CALENDAR", "2027-2033-v1", (
        CalendarDefinition("TARGET", "TARGET-TEST-1", "test calendar",
            "2027-01-01", "2033-12-31", (5, 6), frozenset()),
    ))


def event(kind, day, source, payload, seq):
    return build_event(event_kind=kind, contract_hash="b" * 64,
        effective_date=day, source_reference=source,
        payload={**payload, "calendar_bundle_hash": calendar().content_hash}, sequence=seq)


def run(priority, policy="pay_all"):
    c, cal = contract_with(priority=priority, autocall_coupon_policy=policy), calendar()
    source = c.execution_terms.performance.initial_fixing_source
    events = EventStream((
        event("INITIAL_FIXING", "2027-01-14", source, {"fixings": {"NKY": "100", "SPX": "100", "SX5E": "100"}}, 0),
        event("OBSERVATION_FIXING", "2027-04-15", "obs-1",
            {"performances": {"NKY": "0.6", "SPX": "0.6", "SX5E": "0.6"},
             "accrual_start_date": "2027-01-15", "observation_index": 1}, 1),
        event("OBSERVATION_FIXING", "2027-07-15", "obs-2",
            {"performances": {"NKY": "1.0", "SPX": "1.0", "SX5E": "1.0"},
             "accrual_start_date": "2027-04-15", "observation_index": 2}, 2),
    ))
    return reduce_lifecycle(contract=c, contract_hash="b" * 64, events=events,
        initial_fixings={source: {"NKY": "100", "SPX": "100", "SX5E": "100"}}, calendar_bundle=cal,
        expected_calendar_bundle_hash=cal.content_hash)


def test_autocall_after_coupon_pays_current_period_and_memory():
    result = run(("coupon", "autocall", "capital_redemption"))
    assert result.state.status == "TERMINATED_AUTOCALL"
    assert len(result.state.obligations) == 1
    assert len(result.state.principal_obligations) == 1
    assert result.state.coupon_memory == "0"


def test_autocall_before_coupon_suppresses_current_coupon_period():
    result = run(("autocall", "coupon", "capital_redemption"))
    assert result.state.status == "TERMINATED_AUTOCALL"
    assert len(result.state.obligations) == 1
    assert len(result.state.principal_obligations) == 1
    # Only the previously accumulated first-period coupon is paid.
    assert result.state.obligations[0].exact_amount == "2465.753424657534246575342466"


def test_autocall_forfeit_discards_unpaid_memory():
    result = run(("autocall", "coupon", "capital_redemption"), "forfeit")
    assert result.state.status == "TERMINATED_AUTOCALL"
    assert result.state.obligations == ()
    assert len(result.state.principal_obligations) == 1
    assert result.state.coupon_memory == "0"
