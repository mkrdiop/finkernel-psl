from datetime import date
from itertools import permutations
from types import SimpleNamespace as NS

import pytest

from finkernel.runtime.scheduler import (
    CalendarBundle,
    CalendarDefinition,
    CalendarRegistry,
    EventScheduler,
    SchedulerError,
    ScheduledEvent,
    adjust_business_day,
    build_observation_schedule,
    deterministic_event_id,
    generate_nominal_dates,
    order_events,
    resolve_settlement_date,
)


@pytest.fixture
def calendar():
    return CalendarDefinition(
        calendar_id="TEST",
        version="2024.1",
        source="SFI-12 test fixture",
        supported_from="2020-01-01",
        supported_through="2035-12-31",
        weekend_days=(5, 6),
        holidays=frozenset({"2024-05-27"}),
    )


@pytest.fixture
def bundle(calendar):
    other = CalendarDefinition(
        calendar_id="SETTLEMENT",
        version="2024.1",
        source="Independent settlement test fixture",
        supported_from="2020-01-01",
        supported_through="2035-12-31",
        weekend_days=(5, 6),
        holidays=frozenset({"2024-05-28"}),
    )
    return CalendarBundle("TEST-BUNDLE", "1.0", (calendar, other))


def test_registry_requires_exact_historical_bundle_version(bundle):
    older = CalendarBundle("TEST-BUNDLE", "0.9", bundle.calendars)
    registry = CalendarRegistry((older, bundle))
    assert registry.get_bundle("TEST-BUNDLE", "0.9") is older
    assert registry.get_bundle("TEST-BUNDLE", "1.0", bundle.content_hash) is bundle
    with pytest.raises(SchedulerError, match="CALENDAR_BUNDLE_VERSION_MISSING"):
        registry.get_bundle("TEST-BUNDLE", "latest")
    with pytest.raises(SchedulerError, match="CALENDAR_BUNDLE_VERSION_REQUIRED"):
        EventScheduler(registry)
    scheduler = EventScheduler(registry, bundle_id="TEST-BUNDLE", bundle_version="1.0")
    assert scheduler.calendars is bundle


def test_calendar_bundle_is_content_addressed_and_immutable(bundle):
    assert len(bundle.content_hash) == 64
    assert bundle.content_hash == CalendarBundle(
        "TEST-BUNDLE", "1.0", tuple(reversed(bundle.calendars))
    ).content_hash
    assert bundle.resolve("TEST").calendar_id == "TEST"
    with pytest.raises(SchedulerError, match="CALENDAR_HASH_MISMATCH"):
        bundle.resolve("TEST", "0" * 64)
    with pytest.raises(SchedulerError, match="CALENDAR_MISSING"):
        bundle.resolve("UNKNOWN")


@pytest.mark.parametrize(
    ("anchor", "frequency", "expected"),
    [
        ("2024-01-31", "monthly", ["2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30"]),
        ("2024-01-31", "quarterly", ["2024-01-31", "2024-04-30", "2024-07-31", "2024-10-31"]),
        ("2024-01-31", "semi_annual", ["2024-01-31", "2024-07-31", "2025-01-31"]),
        ("2024-01-31", "annual", ["2024-01-31", "2025-01-31", "2026-01-31"]),
        ("2024-01-30", "monthly", ["2024-01-30", "2024-02-29", "2024-03-30", "2024-04-30", "2024-05-30"]),
    ],
)
def test_anchored_nominal_schedule(anchor, frequency, expected):
    actual = generate_nominal_dates(anchor, expected[-1], frequency)
    assert [item.isoformat() for item in actual] == expected


def test_schedule_preserves_indices_and_rejects_adjusted_date_collision(calendar):
    result = build_observation_schedule(
        "2024-05-31", "2024-06-02", "monthly", "following", calendar
    )
    assert result[0].observation_index == 1
    assert result[0].nominal_date == date(2024, 5, 31)
    assert result[0].adjusted_date == date(2024, 5, 31)

    from datetime import timedelta
    blocked = frozenset(
        (date(2024, 1, 1) + timedelta(days=offset)).isoformat()
        for offset in range(32)
    )
    long_holiday_calendar = CalendarDefinition(
        calendar_id="LONG-CLOSED", version="1", source="collision fixture",
        supported_from="2024-01-01", supported_through="2024-04-30",
        weekend_days=(5, 6), holidays=blocked,
    )
    with pytest.raises(SchedulerError, match="SCHEDULE_COLLISION"):
        build_observation_schedule(
            "2024-01-01", "2024-02-01", "monthly", "following", long_holiday_calendar
        )


@pytest.mark.parametrize(
    ("day", "convention", "expected"),
    [
        ("2024-06-01", "following", "2024-06-03"),
        ("2024-06-01", "preceding", "2024-05-31"),
        ("2024-08-31", "modified_following", "2024-08-30"),
        ("2024-06-01", "modified_preceding", "2024-06-03"),
        ("2024-06-01", "unadjusted", "2024-06-01"),
    ],
)
def test_business_day_conventions(calendar, day, convention, expected):
    actual = adjust_business_day(date.fromisoformat(day), convention, calendar)
    assert actual.isoformat() == expected


def test_calendar_range_fails_closed(calendar):
    with pytest.raises(SchedulerError, match="CALENDAR_OUT_OF_RANGE"):
        adjust_business_day(date(2036, 1, 1), "following", calendar)


@pytest.mark.parametrize(
    ("anchor", "lag", "unit", "convention", "expected"),
    [
        ("2024-05-24", 2, "business_days", "following", "2024-05-29"),
        ("2024-05-24", 3, "calendar_days", "following", "2024-05-28"),
        ("2024-05-25", 0, "calendar_days", "following", "2024-05-28"),
        ("2024-06-01", 0, "calendar_days", "preceding", "2024-05-31"),
        ("2024-06-03", 1, "business_days", "following", "2024-06-04"),
    ],
)
def test_settlement_date_lag(calendar, anchor, lag, unit, convention, expected):
    result = resolve_settlement_date(anchor, lag, unit, convention, calendar)
    assert result.adjusted_payment_date.isoformat() == expected
    assert result.anchor_date.isoformat() == anchor
    assert result.lag_count == lag
    assert result.lag_unit == unit


def _event(kind, day, role=None, index=None, component_id=None, event_id=None):
    return ScheduledEvent(
        schema_version="1.0",
        kind=kind,
        event_id=event_id or f"{kind}-{day}-{role}-{index}",
        contract_hash="contract-hash",
        component_id=component_id,
        component_role=role,
        observation_index=index,
        nominal_date=None,
        effective_date=date.fromisoformat(day),
        payment_date=None,
        priority_rank=None,
        calendar_bundle_hash="calendar-hash",
        fixing_snapshot_hash=None,
        payload_json="{}",
    )


def test_event_ordering_phases_then_priority_and_stable_ties():
    events = [
        _event("CASHFLOW_SETTLEMENT", "2024-06-03"),
        _event("AUTOCALL_EVALUATION", "2024-06-03", "autocall", 1, "a"),
        _event("OBSERVATION_FIXING", "2024-06-03", index=1),
        _event("COUPON_EVALUATION", "2024-06-03", "coupon", 1, "c"),
    ]
    ordered = order_events(events, ["coupon", "autocall", "capital_redemption"])
    assert [item.kind for item in ordered] == [
        "OBSERVATION_FIXING", "COUPON_EVALUATION",
        "AUTOCALL_EVALUATION", "CASHFLOW_SETTLEMENT",
    ]


@pytest.mark.parametrize("priority", list(permutations(
    ["coupon", "autocall", "capital_redemption"]
)))
def test_all_six_same_date_priorities_are_accepted(priority):
    events = [
        _event("COUPON_EVALUATION", "2024-06-03", "coupon", 1, "coupon"),
        _event("AUTOCALL_EVALUATION", "2024-06-03", "autocall", 1, "autocall"),
        _event("MATURITY_EVALUATION", "2024-06-03", "capital_redemption", 1, "capital"),
    ]
    ordered = order_events(events, priority)
    assert [item.component_role for item in ordered] == list(priority)


def test_invalid_priority_and_unknown_event_fail_closed():
    with pytest.raises(SchedulerError, match="INVALID_SAME_DATE_PRIORITY"):
        order_events([], ["coupon", "coupon", "autocall"])
    with pytest.raises(SchedulerError, match="UNKNOWN_EVENT_KIND"):
        order_events([_event("UNKNOWN", "2024-06-03")],
                     ["coupon", "autocall", "capital_redemption"])


def test_event_identity_requires_complete_tuple_and_is_stable():
    identity = {
        "contract_hash": "abc", "schema_version": "1.0", "kind": "OBSERVATION_FIXING",
        "component_id": None, "observation_index": 1, "nominal_date": "2024-06-03",
        "effective_date": "2024-06-03", "payment_date": None,
        "calendar_bundle_hash": "calendar", "fixing_snapshot_hash": None,
    }
    assert deterministic_event_id(identity) == deterministic_event_id(dict(reversed(list(identity.items()))))
    assert len(deterministic_event_id(identity)) == 64
    with pytest.raises(SchedulerError, match="INCOMPLETE_EVENT_IDENTITY"):
        deterministic_event_id({"contract_hash": "abc"})


def _contract():
    coupon = NS(id="coupon", kind="memory_coupon")
    autocall = NS(id="autocall", kind="autocall")
    capital = NS(id="capital_redemption", kind="conditional_capital_protection")
    return NS(
        fir_version="1.0",
        terms=NS(
            maturity_date="2024-04-30",
            settlement=NS(payment_lag=2, payment_lag_unit="business_days"),
        ),
        observation_schedule=NS(
            first_observation="2024-01-31", frequency="monthly",
            calendar="TEST", business_day_convention="unadjusted",
        ),
        execution_terms=NS(
            performance=NS(initial_fixing_date="2024-01-15",
                           initial_fixing_source="VENDOR-X", price_field="close"),
            same_date_priority=["coupon", "autocall", "capital_redemption"],
            settlement_calendar="SETTLEMENT",
            settlement_business_day_convention="following",
        ),
        components=[coupon, autocall, capital],
    )


def test_scheduler_builds_fir_events_with_separate_calendar_roles(bundle):
    scheduler = EventScheduler(bundle)
    contract = _contract()
    schedule = scheduler.build_schedule(contract)
    assert [item.nominal_date.isoformat() for item in schedule] == [
        "2024-01-31", "2024-02-29", "2024-03-31", "2024-04-30"
    ]
    events = scheduler.build_events(contract, "contract-sha", "fixing-sha")
    assert events == scheduler.build_events(contract, "contract-sha", "fixing-sha")
    assert all(item.calendar_bundle_hash == bundle.content_hash for item in events)
    assert all(item.fixing_snapshot_hash == "fixing-sha" for item in events)
    assert sum(item.kind == "INITIAL_FIXING" for item in events) == 1
    assert sum(item.kind == "OBSERVATION_FIXING" for item in events) == 4
    assert sum(item.kind == "COUPON_EVALUATION" for item in events) == 4
    assert sum(item.kind == "AUTOCALL_EVALUATION" for item in events) == 4
    assert sum(item.kind == "MATURITY_EVALUATION" for item in events) == 1
    maturity = next(item for item in events if item.kind == "MATURITY_EVALUATION")
    assert maturity.payment_date == date(2024, 5, 2)
    assert maturity.payload["calendar_bundle_id"] == "TEST-BUNDLE"
    assert maturity.payload["calendar_bundle_version"] == "1.0"
    assert maturity.payload["observation_calendar_id"] == "TEST"
    assert maturity.payload["settlement_calendar_id"] == "SETTLEMENT"


def test_scheduler_rejects_unknown_fir_version(bundle):
    contract = _contract()
    contract.fir_version = "2.0"
    with pytest.raises(SchedulerError, match="UNSUPPORTED_FIR_VERSION"):
        EventScheduler(bundle).build_schedule(contract)
