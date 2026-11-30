from decimal import Decimal

import pytest

from finkernel.runtime.v1_1 import round_for_payment_obligation


@pytest.mark.parametrize(
    ("mode", "expected"),
    [
        ("half_even", "100.12"),
        ("half_up", "100.13"),
        ("toward_zero", "100.12"),
    ],
)
def test_rounding_modes_apply_only_to_obligation_amount(mode, expected):
    result = round_for_payment_obligation(
        "100.125", currency="EUR", precision=2, rounding_mode=mode,
    )
    assert result.exact_amount == "100.125"
    assert result.settlement_amount == expected
    assert result.rounding_difference == (
        "-0.005" if expected == "100.12" else "0.005"
    )


def test_rounding_uses_exact_decimal_and_retains_exact_half_even_behavior():
    result = round_for_payment_obligation(
        Decimal("100.135"), currency="EUR", precision=2, rounding_mode="half_even",
    )
    assert result.settlement_amount == "100.14"
    assert result.rounding_difference == "0.005"


@pytest.mark.parametrize("value", [100.125, True, float("nan"), "NaN", "Infinity"])
def test_binary_float_and_non_finite_values_are_rejected(value):
    with pytest.raises((TypeError, ValueError)):
        round_for_payment_obligation(
            value, currency="EUR", precision=2, rounding_mode="half_up",
        )


@pytest.mark.parametrize(
    ("currency", "precision", "mode"),
    [
        ("", 2, "half_up"),
        ("EUR", -1, "half_up"),
        ("EUR", 9, "half_up"),
        ("EUR", True, "half_up"),
        ("EUR", 2, "down"),
    ],
)
def test_invalid_settlement_terms_fail_closed(currency, precision, mode):
    with pytest.raises(ValueError):
        round_for_payment_obligation(
            "100.125", currency=currency, precision=precision, rounding_mode=mode,
        )


def test_zero_or_negative_payment_obligation_is_rejected():
    for value in ("0", "-1"):
        with pytest.raises(ValueError):
            round_for_payment_obligation(
                value, currency="EUR", precision=2, rounding_mode="half_up",
            )


def test_rounding_difference_is_rounded_minus_exact_amount():
    result = round_for_payment_obligation(
        "100.129", currency="EUR", precision=2, rounding_mode="toward_zero",
    )
    assert result.settlement_amount == "100.12"
    assert result.rounding_difference == "-0.009"
