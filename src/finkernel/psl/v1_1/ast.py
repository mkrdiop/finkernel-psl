"""Immutable, typed abstract syntax tree for the PSL 1.1 source contract.

The AST is intentionally version-isolated from the PSL 1.0 Pydantic models.
Generic PSL sections are retained as recursively frozen mappings while the
newly normative 1.1 execution terms receive explicit domain types.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Mapping, Tuple


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


@dataclass(frozen=True)
class CouponSettlementTerms:
    day_count: str
    accrual_start_rule: str
    accrual_end_rule: str
    payment_date_rule: str
    stub_rule: str
    settlement_currency: str
    settlement_precision: int
    rounding_mode: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CouponSettlementTerms":
        return cls(
            day_count=value["day_count"],
            accrual_start_rule=value["accrual_start_rule"],
            accrual_end_rule=value["accrual_end_rule"],
            payment_date_rule=value["payment_date_rule"],
            stub_rule=value["stub_rule"],
            settlement_currency=value["settlement_currency"],
            settlement_precision=value["settlement_precision"],
            rounding_mode=value["rounding_mode"],
        )


@dataclass(frozen=True)
class CouponMemoryDisposition:
    action: str

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "CouponMemoryDisposition":
        return cls(action=value["action"])


@dataclass(frozen=True)
class MaturityRedemptionTerms:
    above_barrier_principal_fraction: Decimal
    below_barrier_formula: str
    equality_treatment: str
    coupon_memory_disposition: CouponMemoryDisposition

    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "MaturityRedemptionTerms":
        return cls(
            above_barrier_principal_fraction=Decimal(str(value["above_barrier_principal_fraction"])),
            below_barrier_formula=value["below_barrier_formula"],
            equality_treatment=value["equality_treatment"],
            coupon_memory_disposition=CouponMemoryDisposition.from_mapping(
                value["coupon_memory_disposition"]
            ),
        )


@dataclass(frozen=True)
class ExecutionAST:
    performance: Mapping[str, Any]
    coupon: CouponSettlementTerms
    same_date_priority: Tuple[str, ...]
    autocall_redemption: Mapping[str, Any]
    maturity_redemption: MaturityRedemptionTerms
    settlement_calendar: str
    settlement_business_day_convention: str


@dataclass(frozen=True)
class PSL11DocumentAST:
    """Validated PSL 1.1 contract AST; all retained source containers are immutable."""

    psl_version: str
    product: Mapping[str, Any]
    contract: Mapping[str, Any]
    underlyings: Tuple[Mapping[str, Any], ...]
    reference: Mapping[str, Any]
    schedule: Mapping[str, Any]
    payoff_components: Tuple[Mapping[str, Any], ...]
    execution: ExecutionAST
    valuation: Mapping[str, Any] | None = None
    risk: Mapping[str, Any] | None = None
    metadata: Mapping[str, Any] | None = None


def build_ast(document: Mapping[str, Any]) -> PSL11DocumentAST:
    """Build the immutable typed AST from a schema-valid PSL 1.1 mapping."""
    execution = document["execution"]
    return PSL11DocumentAST(
        psl_version="1.1",
        product=_freeze(document["product"]),
        contract=_freeze(document["contract"]),
        underlyings=tuple(_freeze(item) for item in document["underlyings"]),
        reference=_freeze(document["reference"]),
        schedule=_freeze(document["schedule"]),
        payoff_components=tuple(_freeze(item) for item in document["payoff"]["components"]),
        execution=ExecutionAST(
            performance=_freeze(execution["performance"]),
            coupon=CouponSettlementTerms.from_mapping(execution["coupon"]),
            same_date_priority=tuple(execution["same_date_priority"]),
            autocall_redemption=_freeze(execution["autocall_redemption"]),
            maturity_redemption=MaturityRedemptionTerms.from_mapping(
                execution["maturity_redemption"]
            ),
            settlement_calendar=execution["settlement_calendar"],
            settlement_business_day_convention=execution["settlement_business_day_convention"],
        ),
        valuation=_freeze(document["valuation"]) if "valuation" in document else None,
        risk=_freeze(document["risk"]) if "risk" in document else None,
        metadata=_freeze(document["metadata"]) if "metadata" in document else None,
    )
