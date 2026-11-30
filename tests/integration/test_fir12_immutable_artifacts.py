"""Integrity tests for immutable FIR/1.2 registry and calendar artifacts.

Test definitions only; execution is separately gated.
"""
from dataclasses import replace

import pytest

from finkernel.fir.v1_2.errors import FIR12Error
from finkernel.fir.v1_2.profile import CalendarSnapshot, CurrencyRegistrySnapshot


def make_registry():
    return CurrencyRegistrySnapshot(
        registry_id="ISO4217",
        version="2026-01",
        source_authority="ISO",
        publication_date="2026-01-01",
        effective_date="2026-01-01",
        currencies={"EUR": 2, "JPY": 0, "KWD": 3},
    ).sealed()


def make_calendar():
    return CalendarSnapshot(
        calendar_id="TARGET",
        version="2026.1",
        timezone="Europe/Paris",
        weekend_days=(5, 6),
        holidays=("2026-01-01",),
        exceptional_working_days=("2026-01-03",),
        source_authority="TARGET",
        publication_date="2025-12-01",
    ).sealed()


def test_currency_registry_snapshot_round_trips_and_resolves_precision():
    registry = make_registry()

    registry.verify()

    assert registry.precision_for("EUR") == 2
    assert registry.precision_for("JPY") == 0
    assert registry.precision_for("KWD") == 3


def test_currency_registry_tampering_is_detected():
    registry = make_registry()
    tampered = replace(registry, currencies={"EUR": 3, "JPY": 0, "KWD": 3})

    with pytest.raises(FIR12Error, match="currency registry snapshot hash mismatch"):
        tampered.verify()


def test_withdrawn_currency_is_not_loadable_for_execution():
    registry = replace(make_registry(), withdrawn=("EUR",)).sealed()

    with pytest.raises(FIR12Error, match="currency absent or withdrawn"):
        registry.precision_for("EUR")


def test_calendar_snapshot_is_content_addressed_and_immutable():
    calendar = make_calendar()

    calendar.verify()

    assert calendar.is_business_day(__import__("datetime").date(2026, 1, 3))
    assert not calendar.is_business_day(__import__("datetime").date(2026, 1, 1))


def test_calendar_tampering_is_detected():
    calendar = make_calendar()
    tampered = replace(calendar, holidays=("2026-01-02",))

    with pytest.raises(FIR12Error, match="calendar snapshot hash mismatch"):
        tampered.verify()
