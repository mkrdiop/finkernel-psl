"""SFI-14 executable reference fixture conformance tests.

These tests validate the separate exact-coupon PSL 1.0 reference fixture
without changing frozen compiler or runtime semantics.
"""
from __future__ import annotations

import copy
import json
from datetime import date
from decimal import Decimal
from itertools import permutations
from pathlib import Path

import pytest
import yaml

from finkernel.fir.canonicalizer import canonical_json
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

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "examples" / "sfi14_executable_reference" / "sfi14_executable_reference.yaml"
GOLDEN = ROOT / "tests" / "golden" / "sfi14_executable_reference_contract.canonical.json"
FIXINGS = ROOT / "tests" / "fixtures" / "sfi14_synthetic_fixings_v1.json"
CALENDAR = ROOT / "tests" / "fixtures" / "sfi14_target_calendar_2027_2028.json"


@pytest.fixture(scope="module")
def source():
    return FIXTURE.read_text(encoding="utf-8")


@pytest.fixture
def compiled(compiler, source):
    result = compiler.compile(source)
    assert result.success, [item.format() for item in result.diagnostics]
    return result.fir


@pytest.fixture(scope="module")
def scheduler():
    manifest = json.loads(CALENDAR.read_text(encoding="utf-8"))
    calendars = tuple(
        CalendarDefinition(
            calendar_id=item["calendar_id"],
            version=item["version"],
            source=item["source"],
            supported_from=item["supported_from"],
            supported_through=item["supported_through"],
            weekend_days=tuple(item["weekend_days"]),
            holidays=frozenset(item["holidays"]),
        )
        for item in manifest["calendars"]
    )
    return EventScheduler(
        CalendarBundle(manifest["bundle_id"], manifest["version"], calendars)
    )


def make_fixings(document, scheduler, overrides=None):
    contract = document.contract
    terms = contract.execution_terms.performance
    records = []
    initial = json.loads(FIXINGS.read_text(encoding="utf-8"))
    for underlying in contract.underlyings:
        records.append(FixingRecord(
            record_id=f"initial-{underlying.id}",
            underlying_id=underlying.id,
            fixing_date=terms.initial_fixing_date,
            source=terms.initial_fixing_source,
            value=initial["initial_prices"][underlying.id],
            price_field=terms.price_field,
            currency=underlying.currency,
        ))

    overrides = overrides or {}
    manifest_observations = {
        item["date"]: item["prices"] for item in initial["observations"]
    }
    dates = {item.adjusted_date for item in scheduler.build_schedule(contract)}
    for fixing_date in sorted(dates):
        date_key = fixing_date.isoformat()
        values = overrides.get(date_key) or manifest_observations[date_key]
        for underlying in contract.underlyings:
            value = values[underlying.id]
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


def test_fixture_compiles_to_fir_1_0_golden(compiler, source):
    result = compiler.compile(source)
    assert result.success, [item.format() for item in result.diagnostics]
    expected = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert json.loads(canonical_json(result.fir.contract)) == expected
    assert result.fir.provenance.psl_version == "1.0"
    assert result.fir.provenance.fir_version == "1.0"
    assert result.fir.provenance.compiler_version == "1.0.0"
    repeated = compiler.compile(source)
    assert repeated.success
    assert repeated.fir.contract_hash == result.fir.contract_hash
    assert repeated.fir.provenance.source_hash == result.fir.provenance.source_hash


def test_fixture_is_distinct_from_phoenix_and_preserves_frozen_contract():
    phoenix = json.loads(
        (ROOT / "tests" / "golden" / "phoenix_contract.canonical.json").read_text(encoding="utf-8")
    )
    fixture = json.loads(GOLDEN.read_text(encoding="utf-8"))
    assert fixture["product"]["id"] != phoenix["product"]["id"]
    assert fixture["terms"]["notional"] == phoenix["terms"]["notional"]
    assert fixture["product"]["subtype"] == "phoenix_autocallable"
    assert len(fixture["underlyings"]) == 3
    assert fixture["terms"]["inception_date"] == "2027-01-14"
    assert fixture["terms"]["maturity_date"] == "2028-01-14"


def test_exact_coupon_arithmetic_and_one_year_schedule(compiled, scheduler):
    contract = compiled.contract
    schedule = scheduler.build_schedule(contract)
    dates = [date.fromisoformat(contract.terms.inception_date)] + [
        item.adjusted_date for item in schedule
    ]
    accrual_days = [(right - left).days for left, right in zip(dates, dates[1:])]
    assert len(schedule) == 4
    assert accrual_days == [90, 91, 92, 92]
    assert sum(accrual_days) == 365
    assert Decimal(contract.terms.notional.amount) * Decimal("0.1095") / Decimal(365) == Decimal("30")


def test_target_calendar_manifest_is_pinned_and_covers_all_contract_dates(compiled, scheduler):
    manifest = json.loads(CALENDAR.read_text(encoding="utf-8"))
    assert manifest["bundle_id"] == scheduler.calendars.bundle_id
    assert manifest["version"] == scheduler.calendars.version
    assert scheduler.calendars.content_hash
    schedule = scheduler.build_schedule(compiled.contract)
    for item in schedule:
        scheduler.calendars.resolve("TARGET")
        scheduler.settlement_date(compiled.contract, item.adjusted_date)
    assert schedule[-1].adjusted_date.isoformat() == compiled.contract.terms.maturity_date


def test_baseline_complete_lifecycle_coupon_ledger_and_reconciliation(compiled, scheduler):
    result = run(compiled, scheduler, make_fixings(compiled, scheduler))
    assert result.state == LifecycleState.MATURED
    coupons = [item for item in result.ledger.entries if item.cashflow_type == "COUPON"]
    principal = [item for item in result.ledger.entries if item.cashflow_type == "PRINCIPAL"]
    assert [item.amount for item in coupons] == [
        Decimal("2700"), Decimal("2730"), Decimal("2760"), Decimal("2760")
    ]
    assert sum((item.amount for item in coupons), Decimal("0")) == Decimal("10950")
    assert [item.amount for item in principal] == [Decimal("100000")]
    assert all(item.settlement_status == "UNSETTLED" for item in result.ledger.entries)
    assert len(result.reconcile()) == len(result.ledger.entries)


def test_coupon_memory_accumulates_and_releases_exactly_once(compiled, scheduler):
    schedule = scheduler.build_schedule(compiled.contract)
    overrides = {
        schedule[0].adjusted_date.isoformat(): {item.id: "40" for item in compiled.contract.underlyings},
        schedule[1].adjusted_date.isoformat(): {item.id: "60" for item in compiled.contract.underlyings},
    }
    result = run(compiled, scheduler, make_fixings(compiled, scheduler, overrides))
    coupons = [item for item in result.ledger.entries if item.cashflow_type == "COUPON"]
    assert coupons[0].amount == Decimal("5430")
    assert coupons[0].accrual_start_date == compiled.contract.terms.inception_date
    assert coupons[0].accrual_end_date == schedule[1].adjusted_date.isoformat()
    assert len({item.source_event_id for item in coupons}) == len(coupons)


def test_autocall_from_second_observation_pays_memory_once_and_terminates(compiled, scheduler):
    schedule = scheduler.build_schedule(compiled.contract)
    overrides = {
        schedule[0].adjusted_date.isoformat(): {item.id: "40" for item in compiled.contract.underlyings},
        schedule[1].adjusted_date.isoformat(): {item.id: "100" for item in compiled.contract.underlyings},
    }
    result = run(compiled, scheduler, make_fixings(compiled, scheduler, overrides))
    assert result.state == LifecycleState.TERMINATED_AUTOCALL
    coupons = [item for item in result.ledger.entries if item.cashflow_type == "COUPON"]
    principal = [item for item in result.ledger.entries if item.cashflow_type == "PRINCIPAL"]
    assert [item.amount for item in coupons] == [Decimal("5430")]
    assert [item.amount for item in principal] == [Decimal("100000")]
    assert any(item.suppression_reason == "CONTRACT_ALREADY_TERMINAL" for item in result.trace)
    assert len(principal) == 1


@pytest.mark.parametrize(
    ("performance", "expected_principal"),
    [("0.80", "100000"), ("0.60", "100000"), ("0.50", "50000")],
)
def test_maturity_above_equal_and_below_capital_barrier(
    compiled, scheduler, performance, expected_principal
):
    maturity = compiled.contract.terms.maturity_date
    values = {item.id: str(Decimal(performance) * Decimal("100")) for item in compiled.contract.underlyings}
    result = run(compiled, scheduler, make_fixings(compiled, scheduler, {maturity: values}))
    assert result.state == LifecycleState.MATURED
    principal = [item for item in result.ledger.entries if item.cashflow_type == "PRINCIPAL"]
    assert principal[-1].amount == Decimal(expected_principal)


def test_unresolved_coupon_memory_at_maturity_fails_closed(compiled, scheduler):
    overrides = {
        item.adjusted_date.isoformat(): {underlying.id: "40" for underlying in compiled.contract.underlyings}
        for item in scheduler.build_schedule(compiled.contract)
    }
    result = run(compiled, scheduler, make_fixings(compiled, scheduler, overrides))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[-1].code == "UNRESOLVED_MATURITY_COUPON_MEMORY"
    assert not [item for item in result.ledger.entries if item.cashflow_type == "PRINCIPAL"]


def test_missing_and_duplicate_fixings_fail_closed(compiled, scheduler):
    snapshot = make_fixings(compiled, scheduler)
    missing = FixingSnapshot(snapshot.records[:-1])
    result = run(compiled, scheduler, missing)
    assert result.state == LifecycleState.FAILED
    assert not result.ledger.entries

    duplicate = FixingSnapshot(snapshot.records + (snapshot.records[0],))
    result = run(compiled, scheduler, duplicate)
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "DUPLICATE_FIXING_RECORD_ID"


def test_identical_inputs_produce_identical_run_trace_and_ledger(compiled, scheduler):
    fixings = make_fixings(compiled, scheduler)
    first = run(compiled, scheduler, fixings)
    second = run(compiled, scheduler, fixings)
    assert first.run_id == second.run_id
    assert first.trace == second.trace
    assert first.ledger == second.ledger
    assert first.fixing_snapshot_hash == second.fixing_snapshot_hash
    assert first.calendar_bundle_hash == second.calendar_bundle_hash


def test_all_same_date_priority_permutations_are_supported(compiler, source, scheduler):
    base = yaml.safe_load(source)
    maturity = base["contract"]["maturity_date"]
    for priority in permutations(("coupon", "autocall", "capital_redemption")):
        candidate = copy.deepcopy(base)
        candidate["execution"]["same_date_priority"] = list(priority)
        candidate["payoff"]["components"][0]["condition"]["threshold"] = 0.7
        candidate["payoff"]["components"][1]["eligibility"]["start_observation"] = 4
        candidate["payoff"]["components"][1]["trigger"]["threshold"] = 0.8
        result = compiler.compile(yaml.safe_dump(candidate, sort_keys=False))
        assert result.success, [item.format() for item in result.diagnostics]
        schedule = scheduler.build_schedule(result.fir.contract)
        overrides = {
            maturity: {item.id: "85" for item in result.fir.contract.underlyings}
        }
        execution = run(result.fir, scheduler, make_fixings(result.fir, scheduler, overrides))
        expected = (
            LifecycleState.TERMINATED_AUTOCALL
            if priority.index("autocall") < priority.index("capital_redemption")
            else LifecycleState.MATURED
        )
        assert execution.state == expected
        assert execution.reconcile()


def test_due_dates_are_obligations_not_settlement_confirmation(compiled, scheduler):
    result = run(compiled, scheduler, make_fixings(compiled, scheduler))
    assert all(item.settlement_status == "UNSETTLED" for item in result.ledger.entries)
    settlement_events = [item for item in result.trace if item.event_kind == "CASHFLOW_SETTLEMENT"]
    assert len(settlement_events) == len(result.ledger.entries)


def test_fixing_snapshot_rejects_duplicate_fixing_key_with_distinct_record_ids(compiled, scheduler):
    snapshot = make_fixings(compiled, scheduler)
    first = snapshot.records[0]
    duplicate_key = FixingRecord(
        record_id="different-record-id-same-fixing",
        underlying_id=first.underlying_id,
        fixing_date=first.fixing_date,
        source=first.source,
        value=first.value,
        price_field=first.price_field,
        currency=first.currency,
    )
    result = run(compiled, scheduler, FixingSnapshot(snapshot.records + (duplicate_key,)))
    assert result.state == LifecycleState.FAILED
    assert result.diagnostics[0].code == "DUPLICATE_FIXING"


def test_trace_links_contract_calendar_fixings_and_ledger(compiled, scheduler):
    fixings = make_fixings(compiled, scheduler)
    result = run(compiled, scheduler, fixings)
    event = next(item for item in result.trace if item.event_id is not None)
    assert event.contract_hash == compiled.contract_hash
    assert event.calendar_bundle_hash == scheduler.calendars.content_hash
    assert event.calendar_bundle_id == scheduler.calendars.bundle_id
    assert event.calendar_bundle_version == scheduler.calendars.version
    assert event.fixing_snapshot_hash == fixings.content_hash
    assert result.fixing_snapshot_hash == fixings.content_hash
    assert any(reference.startswith("FIR_CONTRACT:") for reference in event.input_references)
    assert result.reconcile()


def test_each_contractual_payment_uses_three_target_business_days(compiled, scheduler):
    calendar = scheduler.calendars.resolve("TARGET")
    for item in scheduler.build_schedule(compiled.contract):
        resolved = scheduler.settlement_date(compiled.contract, item.adjusted_date)
        assert resolved.lag_count == 3
        assert resolved.lag_unit == "business_days"
        cursor = item.adjusted_date
        business_days = 0
        from datetime import timedelta
        while business_days < 3:
            cursor += timedelta(days=1)
            if cursor.weekday() not in calendar.weekend_days and cursor.isoformat() not in calendar.holidays:
                business_days += 1
        assert resolved.adjusted_payment_date == cursor



def test_calendar_out_of_range_is_rejected(compiler, source, scheduler):
    candidate = yaml.safe_load(source)
    candidate["contract"]["maturity_date"] = "2029-01-14"
    result = compiler.compile(yaml.safe_dump(candidate, sort_keys=False))
    assert result.success, [item.format() for item in result.diagnostics]
    with pytest.raises(ValueError, match="CALENDAR_OUT_OF_RANGE"):
        scheduler.build_schedule(result.fir.contract)
