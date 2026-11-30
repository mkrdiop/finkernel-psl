from datetime import date
from decimal import Decimal
import pytest

from finkernel.runtime.scheduler import CalendarDefinition, resolve_settlement_date
from finkernel.runtime.v1_1.reducer import LifecycleError, _day_fraction


CALENDAR = CalendarDefinition(
    calendar_id="TARGET", version="test-1", source="runtime test calendar",
    supported_from="2026-01-01", supported_through="2030-12-31",
    weekend_days=(5, 6), holidays=frozenset({"2026-02-02"}),
)


def test_exact_day_count_conventions():
    start, end = date(2025, 1, 1), date(2025, 2, 1)
    assert _day_fraction(start, end, "ACT_360") == Decimal(31) / Decimal(360)
    assert _day_fraction(start, end, "ACT_365F") == Decimal(31) / Decimal(365)
    assert _day_fraction(start, end, "30_360") == Decimal(30) / Decimal(360)


def test_accrual_period_must_be_positive():
    with pytest.raises(LifecycleError, match="Accrual end must be after accrual start"):
        _day_fraction(date(2025, 1, 1), date(2025, 1, 1), "ACT_365F")


def test_calendar_day_lag_is_deterministic_and_adjusted():
    result = resolve_settlement_date(date(2026, 1, 30), 3, "calendar_days", "following", CALENDAR)
    assert result.unadjusted_lag_date == date(2026, 2, 2)
    assert result.adjusted_payment_date == date(2026, 2, 3)


def test_business_day_lag_uses_versioned_holiday_calendar():
    result = resolve_settlement_date(date(2026, 1, 30), 2, "business_days", "following", CALENDAR)
    assert result.unadjusted_lag_date == date(2026, 2, 4)
    assert result.adjusted_payment_date == date(2026, 2, 4)


def test_calendar_out_of_range_fails_closed():
    with pytest.raises(Exception, match="outside TARGET supported range"):
        resolve_settlement_date(date(2031, 1, 1), 1, "business_days", "following", CALENDAR)
