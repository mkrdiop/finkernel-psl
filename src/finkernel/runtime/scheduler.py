"""Deterministic PSL 1.0 schedule and event construction.

This module is intentionally limited to SFI-12: immutable calendar inputs,
anchored date schedules, settlement dates and deterministic event ordering.
It does not reduce contractual events or create cashflows.
"""
from __future__ import annotations

import calendar as month_calendar
import hashlib
import json
from dataclasses import dataclass
from datetime import date, timedelta
from enum import Enum
from typing import Iterable, Mapping, Sequence


EVENT_SCHEMA_VERSION = "1.0"
EVENT_PHASE = {
    "INITIAL_FIXING": 0,
    "OBSERVATION_FIXING": 0,
    "COUPON_EVALUATION": 1,
    "COUPON_PAYMENT": 1,
    "AUTOCALL_EVALUATION": 1,
    "AUTOCALL_REDEMPTION": 1,
    "MATURITY_EVALUATION": 1,
    "MATURITY_REDEMPTION": 1,
    "CASHFLOW_SETTLEMENT": 2,
}
FREQUENCY_MONTHS = {
    "monthly": 1,
    "quarterly": 3,
    "semi_annual": 6,
    "annual": 12,
}
BUSINESS_DAY_CONVENTIONS = {
    "unadjusted", "following", "preceding",
    "modified_following", "modified_preceding",
}


class SchedulerError(ValueError):
    """Stable, machine-readable scheduler failure."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


def _canonical_json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _iso(value: date | str) -> str:
    if isinstance(value, date):
        return value.isoformat()
    try:
        return date.fromisoformat(value).isoformat()
    except (TypeError, ValueError) as exc:
        raise SchedulerError("INVALID_DATE", f"Invalid ISO date: {value!r}") from exc


@dataclass(frozen=True)
class CalendarDefinition:
    """One immutable named calendar definition."""

    calendar_id: str
    version: str
    source: str
    supported_from: str
    supported_through: str
    weekend_days: tuple[int, ...]
    holidays: frozenset[str]

    def __post_init__(self) -> None:
        object.__setattr__(self, "weekend_days", tuple(self.weekend_days))
        object.__setattr__(self, "holidays", frozenset(self.holidays))
        start, end = date.fromisoformat(self.supported_from), date.fromisoformat(self.supported_through)
        if not self.calendar_id or not self.version or not self.source or start > end:
            raise SchedulerError("INVALID_CALENDAR_MANIFEST", "Calendar identity, provenance and range are required")
        if any(type(day) is not int or day < 0 or day > 6 for day in self.weekend_days):
            raise SchedulerError("INVALID_CALENDAR_MANIFEST", "Weekend days must be integers from 0 through 6")
        if len(set(self.weekend_days)) != len(self.weekend_days):
            raise SchedulerError("INVALID_CALENDAR_MANIFEST", "Weekend days must be unique")
        for holiday in self.holidays:
            date.fromisoformat(holiday)

    def canonical_manifest(self) -> dict:
        return {
            "calendar_id": self.calendar_id,
            "version": self.version,
            "source": self.source,
            "supported_from": self.supported_from,
            "supported_through": self.supported_through,
            "weekend_days": sorted(self.weekend_days),
            "holidays": sorted(self.holidays),
        }


@dataclass(frozen=True)
class CalendarBundle:
    """Immutable, content-addressed collection of calendar definitions."""

    bundle_id: str
    version: str
    calendars: tuple[CalendarDefinition, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "calendars", tuple(self.calendars))
        ids = [item.calendar_id for item in self.calendars]
        if not self.bundle_id or not self.version or len(ids) != len(set(ids)):
            raise SchedulerError("INVALID_CALENDAR_BUNDLE", "Bundle identity is required and calendar IDs must be unique")

    def canonical_manifest(self) -> dict:
        return {
            "bundle_id": self.bundle_id,
            "version": self.version,
            "calendars": [item.canonical_manifest() for item in sorted(self.calendars, key=lambda c: c.calendar_id)],
        }

    @property
    def content_hash(self) -> str:
        return hashlib.sha256(_canonical_json(self.canonical_manifest()).encode("utf-8")).hexdigest()

    def resolve(self, calendar_id: str, expected_hash: str | None = None) -> CalendarDefinition:
        if expected_hash is not None and expected_hash != self.content_hash:
            raise SchedulerError("CALENDAR_HASH_MISMATCH", "Calendar bundle hash does not match the requested hash")
        for item in self.calendars:
            if item.calendar_id == calendar_id:
                return item
        raise SchedulerError("CALENDAR_MISSING", f"Calendar {calendar_id!r} is absent from bundle {self.bundle_id!r}")


@dataclass(frozen=True)
class CalendarRegistry:
    """Immutable registry retaining exact historical bundle versions."""

    bundles: tuple[CalendarBundle, ...]

    def __post_init__(self) -> None:
        object.__setattr__(self, "bundles", tuple(self.bundles))
        keys = [(item.bundle_id, item.version) for item in self.bundles]
        if len(keys) != len(set(keys)):
            raise SchedulerError("DUPLICATE_CALENDAR_BUNDLE_VERSION", "Bundle ID/version pairs must be unique")

    def get_bundle(
        self, bundle_id: str, version: str, expected_hash: str | None = None
    ) -> CalendarBundle:
        for bundle in self.bundles:
            if bundle.bundle_id == bundle_id and bundle.version == version:
                if expected_hash is not None and bundle.content_hash != expected_hash:
                    raise SchedulerError("CALENDAR_HASH_MISMATCH", "Historical bundle hash does not match")
                return bundle
        raise SchedulerError(
            "CALENDAR_BUNDLE_VERSION_MISSING",
            f"Calendar bundle {bundle_id!r} version {version!r} is not registered",
        )

    def resolve(
        self, bundle_id: str, version: str, calendar_id: str,
        expected_hash: str | None = None,
    ) -> CalendarDefinition:
        return self.get_bundle(bundle_id, version, expected_hash).resolve(calendar_id)


@dataclass(frozen=True)
class ScheduleDate:
    observation_index: int
    nominal_date: date
    adjusted_date: date


@dataclass(frozen=True)
class SettlementDateResult:
    anchor_date: date
    lag_count: int
    lag_unit: str
    unadjusted_lag_date: date
    adjusted_payment_date: date


@dataclass(frozen=True)
class ScheduledEvent:
    """Immutable event envelope; payload is canonical JSON, not mutable state."""

    schema_version: str
    kind: str
    event_id: str
    contract_hash: str
    component_id: str | None
    component_role: str | None
    observation_index: int | None
    nominal_date: date | None
    effective_date: date
    payment_date: date | None
    priority_rank: int | None
    calendar_bundle_hash: str
    fixing_snapshot_hash: str | None
    payload_json: str

    @property
    def payload(self) -> dict:
        return json.loads(self.payload_json)

    @property
    def phase(self) -> int:
        return EVENT_PHASE[self.kind]


def is_business_day(day: date, calendar: CalendarDefinition) -> bool:
    _assert_in_range(day, calendar)
    return day.weekday() not in calendar.weekend_days and day.isoformat() not in calendar.holidays


def _assert_in_range(day: date, calendar: CalendarDefinition) -> None:
    if not date.fromisoformat(calendar.supported_from) <= day <= date.fromisoformat(calendar.supported_through):
        raise SchedulerError("CALENDAR_OUT_OF_RANGE", f"{day.isoformat()} is outside {calendar.calendar_id} supported range")


def adjust_business_day(day: date, convention: str, calendar: CalendarDefinition) -> date:
    _assert_in_range(day, calendar)
    if convention not in BUSINESS_DAY_CONVENTIONS:
        raise SchedulerError("UNSUPPORTED_BUSINESS_DAY_CONVENTION", f"Unsupported convention {convention!r}")
    if convention == "unadjusted" or is_business_day(day, calendar):
        return day

    def walk(direction: int) -> date:
        candidate = day
        while True:
            candidate += timedelta(days=direction)
            if is_business_day(candidate, calendar):
                return candidate

    if convention in {"following", "modified_following"}:
        result = walk(1)
        if convention == "modified_following" and result.month != day.month:
            return walk(-1)
        return result
    result = walk(-1)
    if convention == "modified_preceding" and result.month != day.month:
        return walk(1)
    return result


def generate_nominal_dates(anchor: date | str, maturity: date | str, frequency: str) -> tuple[date, ...]:
    """Generate from the original anchor through maturity, inclusive."""
    anchor_date, maturity_date = date.fromisoformat(_iso(anchor)), date.fromisoformat(_iso(maturity))
    if frequency not in FREQUENCY_MONTHS:
        raise SchedulerError("UNSUPPORTED_FREQUENCY", f"Unsupported PSL 1.0 frequency {frequency!r}")
    if anchor_date > maturity_date:
        raise SchedulerError("INVALID_SCHEDULE_RANGE", "First observation must not be after maturity")
    interval = FREQUENCY_MONTHS[frequency]
    anchor_eom = anchor_date.day == month_calendar.monthrange(anchor_date.year, anchor_date.month)[1]
    result: list[date] = []
    index = 0
    while True:
        month_index = anchor_date.year * 12 + anchor_date.month - 1 + index * interval
        year, month0 = divmod(month_index, 12)
        month = month0 + 1
        last_day = month_calendar.monthrange(year, month)[1]
        day = last_day if anchor_eom else min(anchor_date.day, last_day)
        candidate = date(year, month, day)
        if candidate > maturity_date:
            break
        result.append(candidate)
        index += 1
    return tuple(result)


def adjust_nominal_schedule(
    nominal_dates: Sequence[date | str],
    convention: str,
    calendar: CalendarDefinition,
) -> tuple[ScheduleDate, ...]:
    nominal = tuple(date.fromisoformat(_iso(item)) for item in nominal_dates)
    adjusted = tuple(adjust_business_day(item, convention, calendar) for item in nominal)
    if len(set(adjusted)) != len(adjusted):
        raise SchedulerError("SCHEDULE_COLLISION", "Distinct nominal observations share an adjusted date")
    return tuple(ScheduleDate(i + 1, n, a) for i, (n, a) in enumerate(zip(nominal, adjusted)))


def build_observation_schedule(
    anchor: date | str,
    maturity: date | str,
    frequency: str,
    convention: str,
    calendar: CalendarDefinition,
) -> tuple[ScheduleDate, ...]:
    nominal = generate_nominal_dates(anchor, maturity, frequency)
    return adjust_nominal_schedule(nominal, convention, calendar)


def resolve_settlement_date(
    anchor: date | str,
    lag_count: int,
    lag_unit: str,
    convention: str,
    calendar: CalendarDefinition,
) -> SettlementDateResult:
    anchor_date = date.fromisoformat(_iso(anchor))
    _assert_in_range(anchor_date, calendar)
    if not isinstance(lag_count, int) or lag_count < 0:
        raise SchedulerError("INVALID_PAYMENT_LAG", "Payment lag must be a non-negative integer")
    if lag_unit not in {"calendar_days", "business_days"}:
        raise SchedulerError("INVALID_PAYMENT_LAG_UNIT", f"Unsupported payment lag unit {lag_unit!r}")
    if lag_unit == "calendar_days":
        unadjusted = anchor_date + timedelta(days=lag_count)
        _assert_in_range(unadjusted, calendar)
    else:
        unadjusted = anchor_date
        added = 0
        while added < lag_count:
            unadjusted += timedelta(days=1)
            if is_business_day(unadjusted, calendar):
                added += 1
    adjusted = adjust_business_day(unadjusted, convention, calendar)
    return SettlementDateResult(anchor_date, lag_count, lag_unit, unadjusted, adjusted)


def deterministic_event_id(identity: Mapping[str, object]) -> str:
    required = {
        "contract_hash", "schema_version", "kind", "component_id", "observation_index",
        "nominal_date", "effective_date", "payment_date", "calendar_bundle_hash",
        "fixing_snapshot_hash",
    }
    if set(identity) != required:
        raise SchedulerError("INCOMPLETE_EVENT_IDENTITY", "Event identity must contain the complete canonical key")
    return hashlib.sha256(_canonical_json(dict(identity)).encode("utf-8")).hexdigest()


def order_events(events: Iterable[ScheduledEvent], same_date_priority: Sequence[str]) -> tuple[ScheduledEvent, ...]:
    if len(same_date_priority) != 3 or set(same_date_priority) != {"coupon", "autocall", "capital_redemption"}:
        raise SchedulerError("INVALID_SAME_DATE_PRIORITY", "Priority must contain coupon, autocall and capital_redemption exactly once")
    rank = {role: index for index, role in enumerate(same_date_priority)}
    materialized = tuple(events)
    for event in materialized:
        if event.schema_version != EVENT_SCHEMA_VERSION or event.kind not in EVENT_PHASE:
            raise SchedulerError("UNKNOWN_EVENT_KIND", f"Unsupported event schema or kind: {event.schema_version}/{event.kind}")
    def key(event: ScheduledEvent):
        component_rank = rank.get(event.component_role, -1)
        return (
            event.effective_date, event.phase,
            component_rank if event.phase == 1 else -1,
            event.observation_index if event.observation_index is not None else -1,
            event.component_id or "", event.event_id,
        )
    return tuple(sorted(materialized, key=key))


def _component_role(component) -> str:
    component_id = component.id
    kind = component.kind
    if component_id == "coupon" or kind == "memory_coupon":
        return "coupon"
    if component_id == "autocall" or kind == "autocall":
        return "autocall"
    if component_id == "capital_redemption" or kind == "conditional_capital_protection":
        return "capital_redemption"
    raise SchedulerError("UNSUPPORTED_COMPONENT_KIND", f"PSL 1.0 runtime event mapping is undefined for component {component_id!r}/{kind!r}")


class EventScheduler:
    """Production scheduler over FIR 1.0; no payoff evaluation or cashflow reduction."""

    def __init__(
        self,
        calendars: CalendarBundle | CalendarRegistry,
        expected_bundle_hash: str | None = None,
        bundle_id: str | None = None,
        bundle_version: str | None = None,
    ):
        if isinstance(calendars, CalendarRegistry):
            if not bundle_id or not bundle_version:
                raise SchedulerError(
                    "CALENDAR_BUNDLE_VERSION_REQUIRED",
                    "Registry access requires an explicit bundle ID and version; no latest-version fallback is allowed",
                )
            selected = calendars.get_bundle(bundle_id, bundle_version, expected_bundle_hash)
        else:
            if bundle_id is not None or bundle_version is not None:
                raise SchedulerError("INVALID_CALENDAR_REGISTRY_SELECTION", "Bundle selectors apply only to a registry")
            selected = calendars
        if expected_bundle_hash is not None and expected_bundle_hash != selected.content_hash:
            raise SchedulerError("CALENDAR_HASH_MISMATCH", "Calendar bundle hash mismatch")
        self.calendars = selected

    def build_schedule(self, contract) -> tuple[ScheduleDate, ...]:
        if contract.fir_version != "1.0":
            raise SchedulerError("UNSUPPORTED_FIR_VERSION", f"Expected FIR 1.0, received {contract.fir_version!r}")
        schedule = contract.observation_schedule
        calendar = self.calendars.resolve(schedule.calendar)
        return build_observation_schedule(
            schedule.first_observation, contract.terms.maturity_date,
            schedule.frequency, schedule.business_day_convention, calendar,
        )

    def settlement_date(self, contract, event_date: date | str) -> SettlementDateResult:
        terms = contract.terms.settlement
        execution = contract.execution_terms
        calendar = self.calendars.resolve(execution.settlement_calendar)
        return resolve_settlement_date(
            event_date, terms.payment_lag, terms.payment_lag_unit,
            execution.settlement_business_day_convention, calendar,
        )

    def build_events(
        self,
        contract,
        contract_hash: str,
        fixing_snapshot_hash: str | None = None,
    ) -> tuple[ScheduledEvent, ...]:
        """Build initial/observation fixing and component evaluation events."""
        if contract.fir_version != "1.0" or not contract_hash:
            raise SchedulerError("UNSUPPORTED_CONTRACT", "A non-empty hash for FIR 1.0 is required")
        schedule = self.build_schedule(contract)
        observation_calendar = self.calendars.resolve(contract.observation_schedule.calendar)
        settlement_calendar = self.calendars.resolve(contract.execution_terms.settlement_calendar)
        priority = contract.execution_terms.same_date_priority
        if len(priority) != 3 or set(priority) != {"coupon", "autocall", "capital_redemption"}:
            raise SchedulerError("INVALID_SAME_DATE_PRIORITY", "FIR priority must contain all three component roles exactly once")
        priority_rank = {role: index for index, role in enumerate(priority)}
        bundle_hash = self.calendars.content_hash
        result: list[ScheduledEvent] = []

        def add(kind: str, component_id: str | None, role: str | None,
                index: int | None, nominal: date | None, effective: date,
                payment: date | None, payload: dict) -> None:
            identity = {
                "contract_hash": contract_hash,
                "schema_version": EVENT_SCHEMA_VERSION,
                "kind": kind,
                "component_id": component_id,
                "observation_index": index,
                "nominal_date": nominal.isoformat() if nominal else None,
                "effective_date": effective.isoformat(),
                "payment_date": payment.isoformat() if payment else None,
                "calendar_bundle_hash": bundle_hash,
                "fixing_snapshot_hash": fixing_snapshot_hash,
            }
            event_id = deterministic_event_id(identity)
            event_payload = {
                **payload,
                "calendar_bundle_id": self.calendars.bundle_id,
                "calendar_bundle_version": self.calendars.version,
                "observation_calendar_id": contract.observation_schedule.calendar,
                "settlement_calendar_id": contract.execution_terms.settlement_calendar,
            }
            result.append(ScheduledEvent(
                EVENT_SCHEMA_VERSION, kind, event_id, contract_hash, component_id, role,
                index, nominal, effective, payment,
                priority_rank.get(role) if role else None,
                bundle_hash, fixing_snapshot_hash, _canonical_json(event_payload),
            ))

        performance = contract.execution_terms.performance
        initial_date = date.fromisoformat(_iso(performance.initial_fixing_date))
        add("INITIAL_FIXING", None, None, None, initial_date, initial_date, None,
            {"fixing_source": performance.initial_fixing_source, "price_field": performance.price_field})

        roles = [(_component_role(component), component) for component in contract.components]
        for item in schedule:
            add("OBSERVATION_FIXING", None, None, item.observation_index,
                item.nominal_date, item.adjusted_date, None, {})
            for role, component in roles:
                if role == "capital_redemption":
                    continue
                kind = "COUPON_EVALUATION" if role == "coupon" else "AUTOCALL_EVALUATION"
                payment = resolve_settlement_date(
                    item.adjusted_date, contract.terms.settlement.payment_lag,
                    contract.terms.settlement.payment_lag_unit,
                    contract.execution_terms.settlement_business_day_convention,
                    settlement_calendar,
                ).adjusted_payment_date
                add(kind, component.id, role, item.observation_index,
                    item.nominal_date, item.adjusted_date, payment, {"component_kind": component.kind})

        maturity_nominal = date.fromisoformat(_iso(contract.terms.maturity_date))
        maturity_effective = adjust_business_day(
            maturity_nominal, contract.observation_schedule.business_day_convention, observation_calendar
        )
        for role, component in roles:
            if role == "capital_redemption":
                payment = resolve_settlement_date(
                    maturity_effective, contract.terms.settlement.payment_lag,
                    contract.terms.settlement.payment_lag_unit,
                    contract.execution_terms.settlement_business_day_convention,
                    settlement_calendar,
                ).adjusted_payment_date
                add("MATURITY_EVALUATION", component.id, role, None,
                    maturity_nominal, maturity_effective, payment, {"component_kind": component.kind})
        return order_events(result, priority)
