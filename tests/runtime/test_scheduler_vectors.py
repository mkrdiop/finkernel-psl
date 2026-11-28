"""Production scheduler checks against the accepted PSL 1.0 runtime vectors."""
import json
from datetime import date
from pathlib import Path

import pytest

from finkernel.runtime.scheduler import (
    CalendarBundle,
    CalendarDefinition,
    SchedulerError,
    adjust_business_day,
    adjust_nominal_schedule,
    generate_nominal_dates,
    resolve_settlement_date,
)


VECTORS = json.loads(
    (Path(__file__).parents[1] / "conformance" / "psl_1_0_runtime_vectors.json").read_text(encoding="utf-8")
)


@pytest.fixture
def vector_calendar():
    item = VECTORS["calendar"]
    return CalendarDefinition(
        calendar_id=item["id"],
        version=item["version"],
        source="accepted PSL 1.0 conformance vector fixture",
        supported_from=item["range"][0],
        supported_through=item["range"][1],
        weekend_days=tuple(item["weekend"]),
        holidays=frozenset(item["holidays"]),
    )


def test_production_schedule_generator_against_normative_vectors(vector_calendar):
    for vector in VECTORS["schedule_vectors"]:
        if "frequency_months" in vector:
            frequency = {1: "monthly", 3: "quarterly", 6: "semi_annual", 12: "annual"}[
                vector["frequency_months"]
            ]
            actual = generate_nominal_dates(vector["anchor"], vector["expected"][-1], frequency)
            assert [item.isoformat() for item in actual] == vector["expected"], vector["id"]
        elif vector["id"] == "SCH-COLLISION-001":
            with pytest.raises(SchedulerError, match="SCHEDULE_COLLISION"):
                adjust_nominal_schedule(vector["nominal"], vector["convention"], vector_calendar)
        elif vector["id"] == "SCH-RANGE-001":
            with pytest.raises(SchedulerError, match="CALENDAR_OUT_OF_RANGE"):
                adjust_business_day(date.fromisoformat(vector["date"]), "following", vector_calendar)


def test_production_calendar_adjustments_against_normative_vectors(vector_calendar):
    for vector in VECTORS["adjustment_vectors"]:
        if vector["id"] in {"CAL-HASH-MISMATCH-001", "CAL-MISSING-001"}:
            bundle = CalendarBundle("VECTOR-BUNDLE", "1.0", (vector_calendar,))
            expected_hash = vector.get("provided_hash", "0" * 64)
            if vector["id"] == "CAL-MISSING-001":
                with pytest.raises(SchedulerError, match="CALENDAR_MISSING"):
                    bundle.resolve("MISSING")
            else:
                with pytest.raises(SchedulerError, match="CALENDAR_HASH_MISMATCH"):
                    bundle.resolve(vector_calendar.calendar_id, expected_hash)
            continue
        actual = adjust_business_day(
            date.fromisoformat(vector["date"]), vector["convention"], vector_calendar
        )
        assert actual.isoformat() == vector["expected"], vector["id"]


def test_production_settlement_resolver_against_normative_vectors(vector_calendar):
    for vector in VECTORS["settlement_vectors"]:
        actual = resolve_settlement_date(
            vector["anchor"], vector["lag"], vector["unit"],
            vector["convention"], vector_calendar,
        )
        assert actual.adjusted_payment_date.isoformat() == vector["expected"], vector["id"]
        assert actual.anchor_date.isoformat() == vector["anchor"], vector["id"]
