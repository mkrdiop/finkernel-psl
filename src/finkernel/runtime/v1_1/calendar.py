"""Version-pinned calendar and observation-plan integration for FK-RUNTIME/1.1.

The immutable CalendarBundle is shared with the scheduler's calendar primitives;
the PSL 1.0 EventScheduler itself is deliberately not used.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from typing import Mapping

from finkernel.runtime.scheduler import (
    CalendarBundle, CalendarRegistry, ScheduleDate, build_observation_schedule,
    resolve_settlement_date,
)

from .events import EventStream, build_event


class RuntimeCalendarError(ValueError):
    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True)
class ObservationSlot:
    index: int
    nominal_date: str
    effective_date: str
    accrual_start_date: str


def resolve_bundle(calendars: CalendarBundle | CalendarRegistry, *,
                   bundle_id: str | None = None, bundle_version: str | None = None,
                   expected_hash: str | None = None) -> CalendarBundle:
    if isinstance(calendars, CalendarRegistry):
        if not bundle_id or not bundle_version:
            raise RuntimeCalendarError("FK-RUNTIME-E-CALENDAR-002",
                                       "Calendar registry selection requires explicit bundle ID and version")
        bundle = calendars.get_bundle(bundle_id, bundle_version, expected_hash)
    else:
        if bundle_id is not None or bundle_version is not None:
            raise RuntimeCalendarError("FK-RUNTIME-E-CALENDAR-003",
                                       "Bundle selectors are valid only with CalendarRegistry")
        bundle = calendars
        if expected_hash is not None and bundle.content_hash != expected_hash:
            raise RuntimeCalendarError("FK-RUNTIME-E-CALENDAR-004", "Calendar bundle hash mismatch")
    return bundle


def build_observation_plan(contract, calendars: CalendarBundle | CalendarRegistry, *,
                           bundle_id: str | None = None, bundle_version: str | None = None,
                           expected_hash: str | None = None) -> tuple[ObservationSlot, ...]:
    bundle = resolve_bundle(calendars, bundle_id=bundle_id,
                            bundle_version=bundle_version, expected_hash=expected_hash)
    spec = contract.observation_schedule
    try:
        calendar = bundle.resolve(spec.calendar)
        dates = build_observation_schedule(
            spec.first_observation, contract.terms.maturity_date,
            spec.frequency, spec.business_day_convention, calendar,
        )
    except Exception as exc:
        raise RuntimeCalendarError("FK-RUNTIME-E-SCHEDULE-001", str(exc)) from exc
    previous = date.fromisoformat(contract.terms.inception_date)
    slots = []
    for item in dates:
        slots.append(ObservationSlot(
            index=item.observation_index,
            nominal_date=item.nominal_date.isoformat(),
            effective_date=item.adjusted_date.isoformat(),
            accrual_start_date=previous.isoformat(),
        ))
        previous = item.adjusted_date
    return tuple(slots)


def settlement_due_date(anchor: date, contract, bundle: CalendarBundle) -> str:
    terms = contract.terms.settlement
    execution = contract.execution_terms
    try:
        calendar = bundle.resolve(execution.settlement_calendar)
        result = resolve_settlement_date(
            anchor, terms.payment_lag, terms.payment_lag_unit,
            execution.settlement_business_day_convention, calendar,
        )
    except Exception as exc:
        raise RuntimeCalendarError("FK-RUNTIME-E-CALENDAR-005", str(exc)) from exc
    return result.adjusted_payment_date.isoformat()


def build_lifecycle_event_stream(contract, contract_hash: str,
                                 calendars: CalendarBundle | CalendarRegistry,
                                 initial_fixings: Mapping[str, Mapping[str, str]], 
                                 observation_fixings: Mapping[str, Mapping[str, str]], *,
                                 bundle_id: str | None = None,
                                 bundle_version: str | None = None,
                                 expected_hash: str | None = None) -> EventStream:
    """Create the deterministic fixing/maturity event stream from contract schedule.

    Fixing values are exact decimal strings indexed by effective ISO observation
    date. The initial fixing mapping is keyed by the contract's fixing source.
    """
    bundle = resolve_bundle(calendars, bundle_id=bundle_id,
                            bundle_version=bundle_version, expected_hash=expected_hash)
    performance = contract.execution_terms.performance
    if performance.initial_fixing_source not in initial_fixings:
        raise RuntimeCalendarError("FK-RUNTIME-E-FIXING-004", "Initial fixing snapshot is missing")
    slots = build_observation_plan(contract, bundle, expected_hash=bundle.content_hash)
    events = []
    initial_date = performance.initial_fixing_date
    events.append(build_event(
        event_kind="INITIAL_FIXING", contract_hash=contract_hash,
        effective_date=initial_date, source_reference=performance.initial_fixing_source,
        payload={"fixings": dict(initial_fixings[performance.initial_fixing_source]),
                 "calendar_bundle_id": bundle.bundle_id,
                 "calendar_bundle_version": bundle.version,
                 "calendar_bundle_hash": bundle.content_hash},
        sequence=0,
    ))
    for slot in slots:
        fixing = observation_fixings.get(slot.effective_date)
        if fixing is None:
            raise RuntimeCalendarError("FK-RUNTIME-E-FIXING-005",
                                       f"Observation fixing missing for {slot.effective_date}")
        events.append(build_event(
            event_kind="OBSERVATION_FIXING", contract_hash=contract_hash,
            effective_date=slot.effective_date,
            source_reference=f"observation:{slot.index}:{slot.effective_date}",
            payload={"performances": dict(fixing),
                     "accrual_start_date": slot.accrual_start_date,
                     "nominal_date": slot.nominal_date,
                     "observation_index": slot.index,
                     "calendar_bundle_id": bundle.bundle_id,
                     "calendar_bundle_version": bundle.version,
                     "calendar_bundle_hash": bundle.content_hash},
            sequence=slot.index,
        ))
    maturity = contract.terms.maturity_date
    events.append(build_event(
        event_kind="MATURITY_REDEMPTION", contract_hash=contract_hash,
        effective_date=maturity, source_reference=f"maturity:{maturity}",
        payload={"performances": dict(observation_fixings.get(maturity, {})),
                 "calendar_bundle_id": bundle.bundle_id,
                 "calendar_bundle_version": bundle.version,
                 "calendar_bundle_hash": bundle.content_hash},
        sequence=2**31 - 1,
    ))
    ordered = tuple(sorted(events, key=lambda e: (e.effective_date, e.sequence, e.event_id)))
    return EventStream(ordered)
