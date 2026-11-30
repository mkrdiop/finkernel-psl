"""Exact arbitrary-precision rational money and settlement quantization."""
from __future__ import annotations
import re
from dataclasses import dataclass
from fractions import Fraction
from math import gcd
from .errors import FIR12Error
_INTEGER = re.compile(r"^(?:0|-?[1-9][0-9]*)$")
_POSITIVE = re.compile(r"^[1-9][0-9]*$")
_DECIMAL = re.compile(r"^(-?)(0|[1-9][0-9]*)(?:\.([0-9]+))?$")
MAX_INPUT_DIGITS = 4096
MAX_INTERMEDIATE_DIGITS = 8192
MAX_PRECISION = 9
def _check_digits(value: str, limit: int) -> None:
    digits = value[1:] if value.startswith("-") else value
    if len(digits) > limit: raise FIR12Error("RESOURCE_LIMIT_EXCEEDED", "FIR", "integer digit limit exceeded", {"limit": limit})
@dataclass(frozen=True, slots=True)
class RationalAmount:
    numerator: str
    denominator: str
    currency: str
    def __post_init__(self):
        if not isinstance(self.numerator, str) or not _INTEGER.fullmatch(self.numerator): raise FIR12Error("INVALID_RATIONAL_INTEGER", "FIR", "numerator grammar invalid")
        if not isinstance(self.denominator, str) or not _POSITIVE.fullmatch(self.denominator): raise FIR12Error("INVALID_RATIONAL_DENOMINATOR", "FIR", "denominator must be a positive integer string")
        _check_digits(self.numerator, MAX_INPUT_DIGITS); _check_digits(self.denominator, MAX_INPUT_DIGITS)
        if not self.currency or not re.fullmatch(r"[A-Z]{3}", self.currency): raise FIR12Error("INVALID_CURRENCY_CODE", "FIR", "currency must be an ISO alpha code")
        n, den = int(self.numerator), int(self.denominator)
        if gcd(abs(n), den) != 1 or (n == 0 and den != 1): raise FIR12Error("NON_NORMALIZED_RATIONAL", "FIR", "serialized rational must be reduced and zero must be 0/1")
    @classmethod
    def from_fraction(cls, value: Fraction, currency: str) -> "RationalAmount":
        numerator, denominator = str(value.numerator), str(value.denominator)
        _check_digits(numerator, MAX_INTERMEDIATE_DIGITS); _check_digits(denominator, MAX_INTERMEDIATE_DIGITS)
        if not currency or not re.fullmatch(r"[A-Z]{3}", currency): raise FIR12Error("INVALID_CURRENCY_CODE", "FIR", "currency must be an ISO alpha code")
        instance = object.__new__(cls)
        object.__setattr__(instance, "numerator", numerator); object.__setattr__(instance, "denominator", denominator)
        object.__setattr__(instance, "currency", currency)
        return instance
    @classmethod
    def from_int(cls, value: int, currency: str) -> "RationalAmount":
        if isinstance(value, bool): raise FIR12Error("INVALID_RATIONAL_INTEGER", "FIR", "boolean is not an integer amount")
        return cls.from_fraction(Fraction(value), currency)
    @classmethod
    def from_decimal(cls, value: str, currency: str) -> "RationalAmount":
        match = _DECIMAL.fullmatch(value) if isinstance(value, str) else None
        if not match: raise FIR12Error("INVALID_DECIMAL_INPUT", "FIR", "finite decimal string required")
        sign, whole, fractional = match.groups(); fractional = fractional or ""
        _check_digits(whole + fractional, MAX_INPUT_DIGITS)
        numerator = int(whole + fractional) * (-1 if sign else 1)
        return cls.from_fraction(Fraction(numerator, 10 ** len(fractional)), currency)
    @classmethod
    def parse(cls, value: dict) -> "RationalAmount":
        if set(value) != {"numerator", "denominator", "currency"}: raise FIR12Error("INVALID_RATIONAL_AMOUNT", "FIR", "RationalAmount requires exactly numerator, denominator and currency")
        return cls(value["numerator"], value["denominator"], value["currency"])
    def as_fraction(self) -> Fraction: return Fraction(int(self.numerator), int(self.denominator))
    def to_dict(self) -> dict[str, str]: return {"numerator": self.numerator, "denominator": self.denominator, "currency": self.currency}
    def _same_currency(self, other: "RationalAmount") -> None:
        if self.currency != other.currency: raise FIR12Error("CURRENCY_MISMATCH", "FIR", "arithmetic requires identical currencies")
    def _bounded(self, value: Fraction) -> "RationalAmount": return RationalAmount.from_fraction(value, self.currency)
    def add(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other); return self._bounded(self.as_fraction() + other.as_fraction())
    def subtract(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other); return self._bounded(self.as_fraction() - other.as_fraction())
    def multiply_ratio(self, numerator: int, denominator: int = 1) -> "RationalAmount":
        if denominator == 0: raise FIR12Error("DIVISION_BY_ZERO", "FIR", "ratio denominator is zero")
        return self._bounded(self.as_fraction() * Fraction(numerator, denominator))
    def divide(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other)
        if other.as_fraction() == 0: raise FIR12Error("DIVISION_BY_ZERO", "FIR", "cannot divide by zero amount")
        return self._bounded(self.as_fraction() / other.as_fraction())
    def __add__(self, other: "RationalAmount") -> "RationalAmount": return self.add(other)
    def __sub__(self, other: "RationalAmount") -> "RationalAmount": return self.subtract(other)
@dataclass(frozen=True, slots=True)
class SettlementProjection:
    settlement_amount: str
    rounding_difference: RationalAmount
    precision: int
    rounding_mode: str
def quantize(amount: RationalAmount, precision: int, rounding_mode: str) -> SettlementProjection:
    if amount.as_fraction() <= 0: raise FIR12Error("INVALID_OBLIGATION_AMOUNT", "FIR", "obligation amount must be positive")
    if not isinstance(precision, int) or isinstance(precision, bool) or not 0 <= precision <= MAX_PRECISION: raise FIR12Error("INVALID_SETTLEMENT_PRECISION", "FIR", "precision must be between 0 and 9")
    if rounding_mode not in {"half_even", "half_up", "toward_zero"}: raise FIR12Error("UNSUPPORTED_ROUNDING_MODE", "FIR", "rounding mode is not supported")
    value = amount.as_fraction(); scale = 10 ** precision
    units, remainder = divmod(value.numerator * scale, value.denominator); twice = 2 * remainder
    if rounding_mode == "half_up" and twice >= value.denominator: units += 1
    elif rounding_mode == "half_even" and (twice > value.denominator or (twice == value.denominator and units % 2 == 1)): units += 1
    if units == 0: raise FIR12Error("SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO", "FIR", "positive exact amount projects to zero")
    if precision:
        whole, frac = divmod(units, scale); rendered = f"{whole}.{frac:0{precision}d}"
    else: rendered = str(units)
    projected = RationalAmount.from_fraction(Fraction(units, scale), amount.currency)
    return SettlementProjection(rendered, projected.subtract(amount), precision, rounding_mode)
