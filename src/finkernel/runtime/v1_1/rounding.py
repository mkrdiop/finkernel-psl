"""Exact settlement rounding primitives for the isolated FK-RUNTIME/1.1.

No rounding is applied during accrual or coupon-memory accumulation. This
module is called only when an immutable payment obligation is created.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import (
    Decimal,
    ROUND_DOWN,
    ROUND_HALF_EVEN,
    ROUND_HALF_UP,
    localcontext,
)

from finkernel.fir.v1_1.models import RoundingMode

ROUNDING_MAP = {
    "half_even": ROUND_HALF_EVEN,
    "half_up": ROUND_HALF_UP,
    "toward_zero": ROUND_DOWN,
}


def exact_decimal(value: Decimal | str | int) -> Decimal:
    """Parse a finite exact decimal; binary floats and booleans are forbidden."""
    if isinstance(value, (bool, float)):
        raise TypeError("Binary floating-point values are forbidden in FK-RUNTIME/1.1")
    if not isinstance(value, (Decimal, str, int)):
        raise TypeError(f"Unsupported exact decimal input: {type(value).__name__}")
    try:
        result = value if isinstance(value, Decimal) else Decimal(str(value))
    except Exception as exc:
        raise ValueError("Invalid exact decimal input") from exc
    if not result.is_finite():
        raise ValueError("Non-finite decimal values are forbidden")
    return result


def decimal_text(value: Decimal) -> str:
    """Canonical finite base-10 text with insignificant trailing zeroes removed."""
    if not value.is_finite():
        raise ValueError("Non-finite decimal values cannot be serialized")
    if value == 0:
        return "0"
    text = format(value, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


@dataclass(frozen=True)
class SettlementRoundingResult:
    exact_amount: str
    settlement_amount: str
    rounding_difference: str
    currency: str
    precision: int
    rounding_mode: RoundingMode


def round_for_payment_obligation(
    exact_amount: Decimal | str | int,
    *,
    currency: str,
    precision: int,
    rounding_mode: RoundingMode,
) -> SettlementRoundingResult:
    """Round exactly once at payment-obligation creation and retain the delta."""
    exact = exact_decimal(exact_amount)
    if exact <= 0:
        raise ValueError("Payment obligation exact amount must be positive")
    if not currency:
        raise ValueError("Settlement currency must be explicit")
    if type(precision) is not int or not 0 <= precision <= 8:
        raise ValueError("Settlement precision must be an integer between 0 and 8")
    if rounding_mode not in ROUNDING_MAP:
        raise ValueError(f"Unsupported FK-RUNTIME/1.1 rounding mode: {rounding_mode!r}")

    quantum = Decimal(1).scaleb(-precision)
    with localcontext() as context:
        context.prec = max(28, len(exact.as_tuple().digits) + abs(exact.as_tuple().exponent) + precision + 4)
        settlement = exact.quantize(quantum, rounding=ROUNDING_MAP[rounding_mode])
        difference = settlement - exact

    if settlement <= 0:
        raise ValueError("Rounded payment obligation amount must remain positive")
    return SettlementRoundingResult(
        exact_amount=decimal_text(exact),
        settlement_amount=decimal_text(settlement),
        rounding_difference=decimal_text(difference),
        currency=currency,
        precision=precision,
        rounding_mode=rounding_mode,
    )
