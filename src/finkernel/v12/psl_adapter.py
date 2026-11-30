"""PSL/1.1 -> CCA/1.2 adapter.

The adapter is deliberately fail-closed. It compiles only the PSL 1.1 subset
whose exact financial inputs and lifecycle semantics are represented by the
FIR/1.2 runtime. It does not infer pricing, FX conversion or coupon-memory rules.
"""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Mapping

from finkernel.psl.v1_1 import (
    AutocallAST, CapitalProtectionAST, MemoryCouponAST, PSL11Compiler,
    PSL11CompilationResult,
)
from .core import (
    SET, CompiledContractArtifact, ExactRatio, RationalAmount,
    canonical_bytes, domain_hash, fail,
)

CCA_SCHEMA_VERSION = "1.2"
CCA_HASH_DOMAIN = "FK-CCA/1.2"


class PSL11AdapterError(ValueError):
    """Compilation or unsupported-subset error with stable diagnostics."""


@dataclass(frozen=True)
class PSL11CCAResult:
    compilation: PSL11CompilationResult
    cca: Mapping[str, Any] | None

    @property
    def success(self) -> bool:
        return self.compilation.success and self.cca is not None


def _decimal_text(value: Decimal) -> str:
    if not value.is_finite():
        raise PSL11AdapterError("PSL11-E-CCA-NUMBER: non-finite decimal")
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in {"-0", ""}:
        text = "0"
    return text


def _condition(value: Any) -> dict[str, str]:
    return {
        "reference": value.reference,
        "operator": value.operator,
        "threshold": _decimal_text(value.threshold),
    }


def _feature(prefix: str, component_id: str) -> str:
    return f"PSL11/1.1/{prefix}/{component_id}"


def compile_psl11_to_cca(
    source: str,
    *,
    source_contract_id: str,
    compiler_build: str,
    calendar_version: str,
    compiler: PSL11Compiler | None = None,
) -> PSL11CCAResult:
    """Compile PSL/1.1 source into a content-addressed CCA/1.2 mapping.

    The caller must supply the governed contract identity, immutable calendar
    version and exact compiler build identifier. No values are defaulted.
    """
    if not isinstance(source_contract_id, str) or not source_contract_id.strip():
        raise PSL11AdapterError("PSL11-E-CCA-ID: source_contract_id is required")
    if not isinstance(compiler_build, str) or not compiler_build.strip():
        raise PSL11AdapterError("PSL11-E-CCA-BUILD: compiler_build is required")
    if not isinstance(calendar_version, str) or not calendar_version.strip():
        raise PSL11AdapterError("PSL11-E-CCA-CALENDAR: calendar_version is required")

    compilation = (compiler or PSL11Compiler()).compile(source)
    if not compilation.success or compilation.document is None:
        return PSL11CCAResult(compilation, None)
    ast = compilation.document

    coupon_components = [item for item in ast.payoff_components if isinstance(item, MemoryCouponAST)]
    autocall_components = [item for item in ast.payoff_components if isinstance(item, AutocallAST)]
    capital_components = [item for item in ast.payoff_components if isinstance(item, CapitalProtectionAST)]
    if len(coupon_components) != 1:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: exactly one memory_coupon component is currently supported")
    if len(autocall_components) > 1 or len(capital_components) != 1:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: exactly one capital-protection component and at most one autocall component are required")
    if ast.reference.aggregation.lower() != "worst_of":
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: only worst_of reference aggregation is supported")
    if tuple(ast.execution.same_date_priority) != ("coupon", "autocall", "capital_redemption"):
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: same-date priority must match FK-EVENT/1.2 family order")
    coupon = coupon_components[0]
    if coupon.memory.enabled:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: coupon memory accumulation is not implemented in FK-RUNTIME/1.2")
    if ast.execution.coupon.day_count not in {"ACT_360", "ACT_365F"}:
        raise PSL11AdapterError("UNSUPPORTED_DAY_COUNT_CONVENTION: PSL day count must be ACT_360 or ACT_365F")
    if ast.execution.performance.fx_treatment != "local_currency":
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: FX conversion and quanto are not implemented in this runtime slice")
    if ast.execution.autocall_redemption.unpaid_coupon_policy != "forfeit":
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: autocall pay_all requires coupon-memory balance support")
    if ast.execution.maturity_redemption.coupon_memory_disposition.action != "forfeit":
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: maturity pay_all requires coupon-memory balance support")
    if len(ast.underlyings) == 0:
        raise PSL11AdapterError("INVALID_COMPILED_CONTRACT: at least one underlying is required")

    currency = ast.contract.notional.currency
    if ast.product.currency != currency or ast.contract.settlement.currency != currency:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: product, notional and settlement currencies must match")
    if ast.execution.coupon.settlement_currency != currency:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: coupon settlement currency must equal notional currency")
    if any(item.currency != currency for item in ast.underlyings):
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: cross-currency underlyings are not supported")
    schedule_calendar = ast.schedule.observation_schedule.calendar
    settlement_calendar = ast.execution.settlement_calendar
    if schedule_calendar != settlement_calendar:
        raise PSL11AdapterError("UNSUPPORTED_CONTRACT_FEATURE: observation and settlement calendars must be identical for CCA/1.2")

    day_count = {"ACT_360": "ACT/360", "ACT_365F": "ACT/365F"}[ast.execution.coupon.day_count]
    exact_notional_source = _decimal_text(ast.contract.notional.amount)
    exact_rate_source = _decimal_text(coupon.annual_rate)
    notional = RationalAmount.from_decimal(exact_notional_source, currency)
    ExactRatio.from_decimal(exact_rate_source)

    coupon_id = _feature("COUPON", coupon.id)
    autocall_id = _feature("AUTOCALL", autocall_components[0].id) if autocall_components else None
    capital_id = _feature("CAPITAL_PROTECTION", capital_components[0].id) if capital_components else None
    maturity_id = _feature("MATURITY", source_contract_id)
    observation_ids = [_feature("OBSERVATION", item.id) for item in ast.underlyings]
    stable_features = [coupon_id, maturity_id, *observation_ids]
    if autocall_id:
        stable_features.append(autocall_id)
    if capital_id:
        stable_features.append(capital_id)

    normalized_rules = {
        "product": {
            "product_id": ast.product.id,
            "category": ast.product.category,
            "subtype": ast.product.subtype,
            "name": ast.product.name,
        },
        "reference": {
            "aggregation": ast.reference.aggregation,
            "underlyings": list(ast.reference.underlyings),
        },
        "underlyings": [
            {
                "id": item.id,
                "type": item.type,
                "currency": item.currency,
                "market_identifier": (
                    {"scheme": item.market_identifier.scheme, "value": item.market_identifier.value}
                    if item.market_identifier else None
                ),
                "observation_feature_id": _feature("OBSERVATION", item.id),
            }
            for item in ast.underlyings
        ],
        "observation_schedule": {
            "frequency": ast.schedule.observation_schedule.frequency,
            "first_observation": ast.schedule.observation_schedule.first_observation.isoformat(),
            "calendar_id": schedule_calendar,
            "business_day_convention": ast.schedule.observation_schedule.business_day_convention,
        },
        "performance": {
            "initial_fixing_date": ast.execution.performance.initial_fixing_date.isoformat(),
            "initial_fixing_source": ast.execution.performance.initial_fixing_source,
            "price_field": ast.execution.performance.price_field,
            "formula": ast.execution.performance.formula,
            "fx_treatment": ast.execution.performance.fx_treatment,
        },
        "coupon": {
            "feature_id": coupon_id,
            "component_id": coupon.id,
            "annual_rate": exact_rate_source,
            "condition": _condition(coupon.condition),
            "memory_enabled": False,
            "accrual_start_rule": ast.execution.coupon.accrual_start_rule,
            "accrual_end_rule": ast.execution.coupon.accrual_end_rule,
            "payment_date_rule": ast.execution.coupon.payment_date_rule,
            "stub_rule": ast.execution.coupon.stub_rule,
            "settlement_precision": ast.execution.coupon.settlement_precision,
            "rounding_mode": ast.execution.coupon.rounding_mode,
        },
        "autocall": ({
            "feature_id": autocall_id,
            "trigger_feature_id": autocall_id,
            "redemption_feature_id": autocall_id,
            "component_id": autocall_components[0].id,
            "start_observation": autocall_components[0].start_observation,
            "condition": _condition(autocall_components[0].trigger),
            "terminate_product": autocall_components[0].terminate_product,
            "principal_fraction": _decimal_text(ast.execution.autocall_redemption.principal_fraction),
            "unpaid_coupon_policy": ast.execution.autocall_redemption.unpaid_coupon_policy,
        } if autocall_components else None),
        "capital_protection": ({
            "feature_id": capital_id,
            "component_id": capital_components[0].id,
            "barrier_level": _decimal_text(capital_components[0].barrier_level),
            "observation": capital_components[0].observation,
        } if capital_components else None),
        "maturity": {
            "feature_id": maturity_id,
            "maturity_date": ast.contract.maturity_date.isoformat(),
            "above_barrier_principal_fraction": _decimal_text(
                ast.execution.maturity_redemption.above_barrier_principal_fraction
            ),
            "below_barrier_formula": ast.execution.maturity_redemption.below_barrier_formula,
            "equality_treatment": ast.execution.maturity_redemption.equality_treatment,
            "coupon_memory_disposition": ast.execution.maturity_redemption.coupon_memory_disposition.action,
        },
        "same_date_priority": list(ast.execution.same_date_priority),
        "same_observation_groups": [],
        "principal_reference": maturity_id,
    }

    source_contract_hash = hashlib.sha256(source.replace("\r\n", "\n").encode("utf-8")).hexdigest()
    compiled_contract_id = f"{source_contract_id}:CCA/1.2:{source_contract_hash[:16]}"
    body: dict[str, Any] = {
        "cca_schema_version": CCA_SCHEMA_VERSION,
        "source_language_version": "PSL/1.1",
        "source_contract_id": source_contract_id,
        "source_contract_hash": source_contract_hash,
        "compiler_name": "FinKernel.PSL11Compiler",
        "compiler_version": PSL11Compiler.COMPILER_VERSION,
        "compiler_build": compiler_build,
        "compiled_contract_id": compiled_contract_id,
        "stable_feature_ids": stable_features,
        "calendar_id": schedule_calendar,
        "calendar_version": calendar_version,
        "currency": currency,
        "exact_notional": notional.to_dict(),
        "exact_notional_source": exact_notional_source,
        "exact_rate": exact_rate_source,
        "exact_rate_source": exact_rate_source,
        "day_count_convention": day_count,
        "contractual_dates": {
            "inception_date": ast.contract.inception_date.isoformat(),
            "maturity_date": ast.contract.maturity_date.isoformat(),
            "initial_fixing_date": ast.execution.performance.initial_fixing_date.isoformat(),
        },
        "normalized_rules": normalized_rules,
        "SET": list(SET),
    }
    body["compiled_contract_hash"] = domain_hash(CCA_HASH_DOMAIN, body)
    return PSL11CCAResult(compilation, body)


def verify_cca_hash(cca: Mapping[str, Any], source: str | None = None) -> bool:
    """Verify the CCA content hash and, when supplied, its original PSL source hash."""
    claimed = cca.get("compiled_contract_hash")
    actual = domain_hash(CCA_HASH_DOMAIN, cca, "compiled_contract_hash")
    if claimed != actual:
        return False
    if source is not None:
        source_hash = hashlib.sha256(source.replace("\r\n", "\n").encode("utf-8")).hexdigest()
        if cca.get("source_contract_hash") != source_hash:
            return False
    return True


def compiled_artifact(cca: Mapping[str, Any]) -> CompiledContractArtifact:
    return CompiledContractArtifact(dict(cca))
