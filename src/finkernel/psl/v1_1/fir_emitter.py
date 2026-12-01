"""Deterministic PSL/1.1 AST -> FIR/1.1 contract emission.

This is a versioned normalization boundary. It does not emit FIR/1.0 and does
not alter the legacy PSL compiler.
"""
from __future__ import annotations

from decimal import Decimal
from typing import Any

from finkernel.fir.v1_1.canonicalizer import canonical_decimal
from finkernel.fir.v1_1.models import FIR11Contract
from .ast import (
    AutocallAST,
    CapitalProtectionAST,
    MemoryCouponAST,
    PSL11DocumentAST,
)


def _decimal(value: Decimal) -> str:
    return canonical_decimal(value)


def _condition(value: Any) -> dict[str, str]:
    return {
        "reference": value.reference,
        "operator": value.operator,
        "threshold": _decimal(value.threshold),
    }


def emit_fir11_contract(document: PSL11DocumentAST) -> FIR11Contract:
    """Normalize a validated PSL/1.1 AST into the typed FIR/1.1 contract."""
    if not isinstance(document, PSL11DocumentAST) or document.psl_version != "1.1":
        raise TypeError("FIR/1.1 emission requires a validated PSL/1.1 AST.")

    contract = document.contract
    execution = document.execution
    components: list[dict[str, Any]] = []

    for component in document.payoff_components:
        if isinstance(component, MemoryCouponAST):
            components.append({
                "id": component.id,
                "kind": "MEMORY_COUPON",
                "params": {
                    "annual_rate": _decimal(component.annual_rate),
                    "condition": _condition(component.condition),
                    "memory": {
                        "enabled": component.memory.enabled,
                        **({"unpaid_coupon": component.memory.unpaid_coupon}
                           if component.memory.unpaid_coupon is not None else {}),
                    },
                },
            })
        elif isinstance(component, AutocallAST):
            components.append({
                "id": component.id,
                "kind": "AUTOCALL",
                "params": {
                    "start_observation": component.start_observation,
                    "trigger": _condition(component.trigger),
                    "terminate_product": component.terminate_product,
                },
            })
        elif isinstance(component, CapitalProtectionAST):
            components.append({
                "id": component.id,
                "kind": "CONDITIONAL_CAPITAL_PROTECTION",
                "params": {
                    "barrier_level": _decimal(component.barrier_level),
                    "observation": component.observation,
                },
            })
        else:
            raise ValueError(f"Unsupported PSL/1.1 payoff AST node: {type(component).__name__}")

    p = execution.performance
    c = execution.coupon
    a = execution.autocall_redemption
    m = execution.maturity_redemption

    payload = {
        "fir_version": "1.1",
        "product": {
            "id": document.product.id,
            "name": document.product.name,
            "category": document.product.category,
            "subtype": document.product.subtype,
            "currency": document.product.currency,
        },
        "terms": {
            "notional": {
                "amount": _decimal(contract.notional.amount),
                "currency": contract.notional.currency,
            },
            "inception_date": contract.inception_date.isoformat(),
            "maturity_date": contract.maturity_date.isoformat(),
            "settlement": {
                "currency": contract.settlement.currency,
                "payment_lag": contract.settlement.payment_lag,
                "payment_lag_unit": contract.settlement.payment_lag_unit,
            },
        },
        "underlyings": tuple(
            {
                "id": item.id,
                "type": item.type,
                "name": item.name,
                "currency": item.currency,
                "market_identifier": (
                    {"scheme": item.market_identifier.scheme, "value": item.market_identifier.value}
                    if item.market_identifier is not None else None
                ),
            }
            for item in document.underlyings
        ),
        "reference": {
            "aggregation": document.reference.aggregation,
            "underlyings": tuple(document.reference.underlyings),
        },
        "observation_schedule": {
            "frequency": document.schedule.observation_schedule.frequency,
            "first_observation": document.schedule.observation_schedule.first_observation.isoformat(),
            "calendar": document.schedule.observation_schedule.calendar,
            "business_day_convention": document.schedule.observation_schedule.business_day_convention,
        },
        "components": tuple(components),
        "execution_terms": {
            "performance": {
                "initial_fixing_date": p.initial_fixing_date.isoformat(),
                "initial_fixing_source": p.initial_fixing_source,
                "price_field": p.price_field,
                "formula": p.formula,
                "fx_treatment": p.fx_treatment,
                "fx_fixing_date_rule": p.fx_fixing_date_rule,
                "fx_fixing_source": p.fx_fixing_source,
                "fx_quote_convention": p.fx_quote_convention,
                "quanto_rate": _decimal(p.quanto_rate) if p.quanto_rate is not None else None,
                "quanto_quote_convention": p.quanto_quote_convention,
            },
            "coupon": {
                "day_count": c.day_count,
                "accrual_start_rule": c.accrual_start_rule,
                "accrual_end_rule": c.accrual_end_rule,
                "payment_date_rule": c.payment_date_rule,
                "stub_rule": c.stub_rule,
                "settlement_currency": c.settlement_currency,
                "settlement_precision": c.settlement_precision,
                "rounding_mode": c.rounding_mode,
            },
            "same_date_priority": tuple(execution.same_date_priority),
            "autocall_redemption": {
                "principal_fraction": _decimal(a.principal_fraction),
                "unpaid_coupon_policy": a.unpaid_coupon_policy,
            },
            "maturity_redemption": {
                "above_barrier_principal_fraction": _decimal(m.above_barrier_principal_fraction),
                "below_barrier_formula": m.below_barrier_formula,
                "equality_treatment": m.equality_treatment,
                "coupon_memory_disposition": {"action": m.coupon_memory_disposition.action},
            },
            "settlement_calendar": execution.settlement_calendar,
            "settlement_business_day_convention": execution.settlement_business_day_convention,
        },
    }
    return FIR11Contract.model_validate(payload)



