"""Fully typed, immutable abstract syntax tree for PSL 1.1.

This package is version-isolated from PSL 1.0. Core contractual sections are
represented by immutable domain dataclasses; only optional extension payloads
(valuation and metadata) remain recursively frozen mappings.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from types import MappingProxyType
from typing import Any, Mapping, Tuple, Union


def _freeze(value: Any) -> Any:
    if isinstance(value, dict):
        return MappingProxyType({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _date(value: str) -> date:
    return date.fromisoformat(value)


def _decimal(value: Any) -> Decimal:
    return Decimal(str(value))


@dataclass(frozen=True)
class ProductAST:
    id: str
    name: str
    category: str
    subtype: str
    currency: str


@dataclass(frozen=True)
class NotionalAST:
    amount: Decimal
    currency: str


@dataclass(frozen=True)
class ContractSettlementAST:
    currency: str
    payment_lag: int
    payment_lag_unit: str


@dataclass(frozen=True)
class ContractAST:
    notional: NotionalAST
    inception_date: date
    maturity_date: date
    settlement: ContractSettlementAST


@dataclass(frozen=True)
class MarketIdentifierAST:
    scheme: str
    value: str


@dataclass(frozen=True)
class UnderlyingAST:
    id: str
    type: str
    name: str
    currency: str
    market_identifier: MarketIdentifierAST | None = None


@dataclass(frozen=True)
class ReferenceAST:
    aggregation: str
    underlyings: Tuple[str, ...]


@dataclass(frozen=True)
class ObservationScheduleAST:
    frequency: str
    first_observation: date
    calendar: str
    business_day_convention: str


@dataclass(frozen=True)
class ScheduleAST:
    observation_schedule: ObservationScheduleAST


@dataclass(frozen=True)
class ConditionAST:
    reference: str
    operator: str
    threshold: Decimal


@dataclass(frozen=True)
class CouponMemoryAST:
    enabled: bool
    unpaid_coupon: str | None = None


@dataclass(frozen=True)
class MemoryCouponAST:
    id: str
    type: str
    annual_rate: Decimal
    condition: ConditionAST
    memory: CouponMemoryAST


@dataclass(frozen=True)
class AutocallAST:
    id: str
    type: str
    start_observation: int
    trigger: ConditionAST
    terminate_product: bool


@dataclass(frozen=True)
class CapitalProtectionAST:
    id: str
    type: str
    barrier_level: Decimal
    observation: str


PayoffComponentAST = Union[MemoryCouponAST, AutocallAST, CapitalProtectionAST]


@dataclass(frozen=True)
class PerformanceAST:
    initial_fixing_date: date
    initial_fixing_source: str
    price_field: str
    formula: str
    fx_treatment: str
    fx_fixing_date_rule: str | None = None
    fx_fixing_source: str | None = None
    fx_quote_convention: str | None = None
    quanto_rate: Decimal | None = None
    quanto_quote_convention: str | None = None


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


@dataclass(frozen=True)
class AutocallRedemptionAST:
    principal_fraction: Decimal
    unpaid_coupon_policy: str


@dataclass(frozen=True)
class CouponMemoryDisposition:
    action: str


@dataclass(frozen=True)
class MaturityRedemptionTerms:
    above_barrier_principal_fraction: Decimal
    below_barrier_formula: str
    equality_treatment: str
    coupon_memory_disposition: CouponMemoryDisposition


@dataclass(frozen=True)
class ExecutionAST:
    performance: PerformanceAST
    coupon: CouponSettlementTerms
    same_date_priority: Tuple[str, ...]
    autocall_redemption: AutocallRedemptionAST
    maturity_redemption: MaturityRedemptionTerms
    settlement_calendar: str
    settlement_business_day_convention: str


@dataclass(frozen=True)
class PSL11DocumentAST:
    """Validated PSL 1.1 source AST; contractual fields have explicit domain types."""

    psl_version: str
    product: ProductAST
    contract: ContractAST
    underlyings: Tuple[UnderlyingAST, ...]
    reference: ReferenceAST
    schedule: ScheduleAST
    payoff_components: Tuple[PayoffComponentAST, ...]
    execution: ExecutionAST
    valuation: Mapping[str, Any] | None = None
    risk_measures: Tuple[str, ...] = ()
    metadata: Mapping[str, Any] | None = None


def _condition(value: Mapping[str, Any]) -> ConditionAST:
    return ConditionAST(
        reference=value["reference"],
        operator=value["operator"],
        threshold=_decimal(value["threshold"]),
    )


def _payoff_component(value: Mapping[str, Any]) -> PayoffComponentAST:
    component_type = value["type"]
    if component_type == "memory_coupon":
        memory = value["memory"]
        return MemoryCouponAST(
            id=value["id"],
            type=component_type,
            annual_rate=_decimal(value["annual_rate"]),
            condition=_condition(value["condition"]),
            memory=CouponMemoryAST(
                enabled=memory["enabled"],
                unpaid_coupon=memory.get("unpaid_coupon"),
            ),
        )
    if component_type == "autocall":
        return AutocallAST(
            id=value["id"],
            type=component_type,
            start_observation=value["eligibility"]["start_observation"],
            trigger=_condition(value["trigger"]),
            terminate_product=value["terminate_product"],
        )
    return CapitalProtectionAST(
        id=value["id"],
        type=component_type,
        barrier_level=_decimal(value["barrier"]["level"]),
        observation=value["observation"],
    )


def build_ast(document: Mapping[str, Any]) -> PSL11DocumentAST:
    """Build the fully typed immutable AST from a schema-valid PSL 1.1 mapping."""
    contract = document["contract"]
    settlement = contract["settlement"]
    schedule = document["schedule"]["observation_schedule"]
    execution = document["execution"]
    performance = execution["performance"]
    coupon = execution["coupon"]
    autocall = execution["autocall_redemption"]
    maturity = execution["maturity_redemption"]

    return PSL11DocumentAST(
        psl_version="1.1",
        product=ProductAST(**document["product"]),
        contract=ContractAST(
            notional=NotionalAST(
                amount=_decimal(contract["notional"]["amount"]),
                currency=contract["notional"]["currency"],
            ),
            inception_date=_date(contract["inception_date"]),
            maturity_date=_date(contract["maturity_date"]),
            settlement=ContractSettlementAST(**settlement),
        ),
        underlyings=tuple(
            UnderlyingAST(
                id=item["id"],
                type=item["type"],
                name=item["name"],
                currency=item["currency"],
                market_identifier=(
                    MarketIdentifierAST(**item["market_identifier"])
                    if "market_identifier" in item else None
                ),
            )
            for item in document["underlyings"]
        ),
        reference=ReferenceAST(
            aggregation=document["reference"]["aggregation"],
            underlyings=tuple(document["reference"]["underlyings"]),
        ),
        schedule=ScheduleAST(
            observation_schedule=ObservationScheduleAST(
                frequency=schedule["frequency"],
                first_observation=_date(schedule["first_observation"]),
                calendar=schedule["calendar"],
                business_day_convention=schedule["business_day_convention"],
            )
        ),
        payoff_components=tuple(
            _payoff_component(item) for item in document["payoff"]["components"]
        ),
        execution=ExecutionAST(
            performance=PerformanceAST(
                initial_fixing_date=_date(performance["initial_fixing_date"]),
                initial_fixing_source=performance["initial_fixing_source"],
                price_field=performance["price_field"],
                formula=performance["formula"],
                fx_treatment=performance["fx_treatment"],
                fx_fixing_date_rule=performance.get("fx_fixing_date_rule"),
                fx_fixing_source=performance.get("fx_fixing_source"),
                fx_quote_convention=performance.get("fx_quote_convention"),
                quanto_rate=(
                    _decimal(performance["quanto_rate"])
                    if performance.get("quanto_rate") is not None else None
                ),
                quanto_quote_convention=performance.get("quanto_quote_convention"),
            ),
            coupon=CouponSettlementTerms(
                day_count=coupon["day_count"],
                accrual_start_rule=coupon["accrual_start_rule"],
                accrual_end_rule=coupon["accrual_end_rule"],
                payment_date_rule=coupon["payment_date_rule"],
                stub_rule=coupon["stub_rule"],
                settlement_currency=coupon["settlement_currency"],
                settlement_precision=coupon["settlement_precision"],
                rounding_mode=coupon["rounding_mode"],
            ),
            same_date_priority=tuple(execution["same_date_priority"]),
            autocall_redemption=AutocallRedemptionAST(
                principal_fraction=_decimal(autocall["principal_fraction"]),
                unpaid_coupon_policy=autocall["unpaid_coupon_policy"],
            ),
            maturity_redemption=MaturityRedemptionTerms(
                above_barrier_principal_fraction=_decimal(
                    maturity["above_barrier_principal_fraction"]
                ),
                below_barrier_formula=maturity["below_barrier_formula"],
                equality_treatment=maturity["equality_treatment"],
                coupon_memory_disposition=CouponMemoryDisposition(
                    action=maturity["coupon_memory_disposition"]["action"]
                ),
            ),
            settlement_calendar=execution["settlement_calendar"],
            settlement_business_day_convention=execution[
                "settlement_business_day_convention"
            ],
        ),
        valuation=_freeze(document["valuation"]) if "valuation" in document else None,
        risk_measures=tuple(document.get("risk", {}).get("measures", ())),
        metadata=_freeze(document["metadata"]) if "metadata" in document else None,
    )
