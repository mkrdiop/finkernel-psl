from datetime import date
from decimal import Decimal
import pytest

from finkernel.runtime.v1_1.reducer import LifecycleError, _day_fraction, _due_date


def test_exact_day_count_conventions():
    start, end = date(2025, 1, 1), date(2025, 2, 1)
    assert _day_fraction(start, end, "ACT_360") == Decimal(31) / Decimal(360)
    assert _day_fraction(start, end, "ACT_365F") == Decimal(31) / Decimal(365)
    assert _day_fraction(start, end, "30_360") == Decimal(30) / Decimal(360)


def test_accrual_period_must_be_positive():
    with pytest.raises(LifecycleError, match="Accrual end must be after accrual start"):
        _day_fraction(date(2025, 1, 1), date(2025, 1, 1), "ACT_365F")


def test_calendar_day_lag_is_deterministic():
    assert _due_date(date(2026, 1, 30), 3, "calendar_days") == "2026-02-02"


def test_business_day_lag_fails_closed_without_calendar_provider():
    with pytest.raises(LifecycleError, match="requires a bound calendar provider"):
        _due_date(date(2026, 1, 30), 2, "business_days")
