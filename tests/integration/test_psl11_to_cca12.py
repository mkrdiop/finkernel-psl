"""Integration coverage for PSL/1.1 compiler -> FIR/1.1 -> FIR/1.2 CCA."""
from dataclasses import replace
from pathlib import Path

import pytest

from finkernel.fir.v1_2.cca import CompiledContractArtifact
from finkernel.fir.v1_2.errors import FIR12Error
from finkernel.fir.v1_1.hashing import compute_contract_hash
from finkernel.psl.v1_1.compiler import PSL11Compiler
from finkernel.psl.v1_1.fir_emitter import emit_fir11_contract

FIXTURE = Path(__file__).parents[1] / "fixtures" / "psl_1_1_phoenix.yaml"


def compile_phoenix():
    result = PSL11Compiler().compile(FIXTURE.read_text(encoding="utf-8"))
    assert result.success, result.diagnostics
    assert result.document is not None
    assert result.document.psl_version == "1.1"
    return result.document


def emit_phoenix():
    ast = compile_phoenix()
    contract = emit_fir11_contract(ast)
    assert contract.fir_version == "1.1"
    return contract


def adapt(contract):
    return CompiledContractArtifact.from_psl11_contract(
        contract,
        calendar_id="TARGET",
        calendar_version="2026.1",
        compiler_name="FinKernel PSL11Compiler + FIR11 emitter",
        compiler_version=PSL11Compiler.COMPILER_VERSION,
        compiler_build="integration-test",
    )


def test_psl11_compiler_emits_fir11_and_verified_cca12():
    contract = emit_phoenix()
    cca = adapt(contract)
    cca.verify()

    assert cca.schema_version == "FK-CCA/1.2"
    assert cca.source_language_version == "1.1"
    assert cca.source_contract_hash == compute_contract_hash(contract)
    assert cca.compiled_contract_hash == compute_contract_hash(contract)
    assert cca.calendar_id == "TARGET"
    assert cca.calendar_version == "2026.1"
    assert cca.set_versions == {
        "FIR": "1.2",
        "FIR-C14N": "1.2",
        "FK-RUNTIME": "1.2",
        "FK-EVENT": "1.2",
        "FK-EXEC-PROFILE": "1.2",
    }


def test_cca_content_hash_detects_rule_section_tampering():
    cca = adapt(emit_phoenix())
    altered_rules = dict(cca.rule_sections)
    altered_rules["barriers"] = {**altered_rules["barriers"], "barrier_level": "0.01"}
    tampered = replace(cca, rule_sections=altered_rules)

    with pytest.raises(FIR12Error, match="CCA content hash mismatch"):
        tampered.verify()


def test_cca_rejects_incomplete_semantic_execution_tuple():
    cca = adapt(emit_phoenix())
    incomplete = dict(cca.set_versions)
    incomplete.pop("FK-EVENT")
    tampered = replace(cca, set_versions=incomplete)

    with pytest.raises(FIR12Error, match="complete FIR/1.2 SET"):
        tampered.verify()


def test_cca_rejects_non_psl11_compiler_artifact():
    cca = adapt(emit_phoenix())
    tampered = replace(cca, source_language_version="1.2")

    with pytest.raises(FIR12Error, match="complete FIR/1.2 SET"):
        tampered.verify()


def test_cca_requires_all_normalized_rule_sections():
    cca = adapt(emit_phoenix())
    rules = dict(cca.rule_sections)
    rules.pop("maturity_disposition")
    tampered = replace(cca, rule_sections=rules)

    with pytest.raises(FIR12Error, match="all normalized rule sections"):
        tampered.verify()


def test_fir11_emitter_rejects_non_psl11_ast():
    from finkernel.psl.v1_1.compiler import PSL11Compiler

    result = PSL11Compiler().compile('psl_version: "1.0"')
    assert not result.success
    assert result.document is None
