from datetime import date
from pathlib import Path

import pytest

from finkernel.psl.compiler.compiler import PSLCompiler
from finkernel.psl.v1_1 import PSL11Compiler
from finkernel.psl.v1_1.ast import (
    AutocallAST,
    CapitalProtectionAST,
    MemoryCouponAST,
    PSL11DocumentAST,
)


REPO_ROOT = Path(__file__).parents[2]
FIXTURE = Path(__file__).parents[1] / "fixtures" / "psl_1_1_phoenix.yaml"
PSL10_FIXTURE = REPO_ROOT / "examples" / "phoenix_autocall_worst_of" / "phoenix_autocall.yaml"


def _source() -> str:
    return FIXTURE.read_text(encoding="utf-8")


def test_phoenix_psl_11_compiles_to_fully_typed_immutable_ast():
    result = PSL11Compiler().compile(_source())
    assert result.success, result.diagnostics
    ast = result.document
    assert isinstance(ast, PSL11DocumentAST)
    assert ast.psl_version == "1.1"
    assert ast.product.name == "Phoenix Autocallable Worst-of"
    assert ast.contract.maturity_date == date(2032, 1, 15)
    assert ast.underlyings[0].market_identifier.value == "EU0009658145"
    assert ast.schedule.observation_schedule.first_observation == date(2027, 4, 15)
    assert isinstance(ast.payoff_components[0], MemoryCouponAST)
    assert isinstance(ast.payoff_components[1], AutocallAST)
    assert isinstance(ast.payoff_components[2], CapitalProtectionAST)
    assert ast.execution.coupon.settlement_currency == "EUR"
    assert ast.execution.coupon.settlement_precision == 2
    assert ast.execution.coupon.rounding_mode == "half_even"
    assert ast.execution.maturity_redemption.coupon_memory_disposition.action == "pay_all"
    assert ast.execution.same_date_priority == (
        "coupon", "autocall", "capital_redemption"
    )
    with pytest.raises((AttributeError, TypeError)):
        ast.product.name = "mutated"


def test_frozen_phoenix_psl_10_still_compiles_with_original_compiler():
    result = PSLCompiler().compile(PSL10_FIXTURE.read_text(encoding="utf-8"))
    assert result.success, result.diagnostics


def test_psl_11_compiler_rejects_psl_10_without_fallback():
    result = PSL11Compiler().compile('psl_version: "1.0"')
    assert not result.success
    assert result.document is None
    assert result.diagnostics[0].code == "PSL11-E-VERSION-001"


def test_psl_11_compiler_rejects_malformed_yaml():
    result = PSL11Compiler().compile("psl_version: [unterminated")
    assert not result.success
    assert result.document is None
    assert result.diagnostics[0].code == "PSL11-E-SYNTAX-001"


def test_psl_11_compiler_fails_closed_on_missing_contract_terms():
    result = PSL11Compiler().compile('psl_version: "1.1"')
    assert not result.success
    assert result.document is None
    assert result.diagnostics


@pytest.mark.parametrize(
    ("field", "value", "expected_code"),
    [
        ("settlement_precision", "9", "PSL11-E-PRECISION-001"),
        ("rounding_mode", "down", "PSL11-E-ROUNDING-001"),
        ("settlement_currency", "XXX", "PSL11-E-CURRENCY-001"),
    ],
)
def test_psl_11_rejects_invalid_coupon_settlement_terms(field, value, expected_code):
    source = _source().replace(
        f"    {field}: " + {
            "settlement_precision": "2",
            "rounding_mode": '"half_even"',
            "settlement_currency": '"EUR"',
        }[field],
        f"    {field}: {value}",
    )
    result = PSL11Compiler().compile(source)
    assert not result.success
    assert result.document is None
    assert expected_code in {item.code for item in result.diagnostics}


def test_psl_11_requires_explicit_maturity_memory_disposition():
    source = _source().replace(
        '    coupon_memory_disposition:\n      action: "pay_all"\n', ""
    )
    result = PSL11Compiler().compile(source)
    assert not result.success
    assert result.document is None
    assert "PSL11-E-MATURITY-001" in {item.code for item in result.diagnostics}
