"""Integration coverage for the PSL/1.1 compiler -> FIR/1.2 CCA boundary.

These tests are authored but intentionally not executed in this change set.
"""
from dataclasses import replace

import pytest

from finkernel.fir.v1_2.cca import CompiledContractArtifact
from finkernel.fir.v1_2.errors import FIR12Error


def compile_phoenix(compiler, phoenix_yaml):
    result = compiler.compile(phoenix_yaml)
    assert result.success, [diagnostic.format() for diagnostic in result.diagnostics]
    assert result.fir is not None
    assert result.fir.provenance.psl_version == "1.1"
    assert result.fir.provenance.fir_version == "1.1"
    return result.fir


def adapt(fir):
    return CompiledContractArtifact.from_psl11_contract(
        fir.contract,
        calendar_id="TARGET",
        calendar_version="2026.1",
        compiler_name="FinKernel PSLCompiler",
        compiler_version=fir.provenance.compiler_version,
        compiler_build=fir.provenance.compilation_id,
    )


def test_psl11_compiler_output_adapts_to_verified_cca12(compiler, phoenix_yaml):
    fir = compile_phoenix(compiler, phoenix_yaml)

    cca = adapt(fir)
    cca.verify()

    assert cca.schema_version == "FK-CCA/1.2"
    assert cca.source_language_version == "1.1"
    assert cca.source_contract_hash == fir.contract_hash
    assert cca.compiled_contract_hash == fir.contract_hash
    assert cca.calendar_id == "TARGET"
    assert cca.calendar_version == "2026.1"
    assert cca.set_versions == {
        "FIR": "1.2",
        "FIR-C14N": "1.2",
        "FK-RUNTIME": "1.2",
        "FK-EVENT": "1.2",
        "FK-EXEC-PROFILE": "1.2",
    }


def test_cca_content_hash_detects_rule_section_tampering(compiler, phoenix_yaml):
    cca = adapt(compile_phoenix(compiler, phoenix_yaml))
    altered_rules = dict(cca.rule_sections)
    altered_rules["barriers"] = {**altered_rules["barriers"], "barrier_level": "0.01"}
    tampered = replace(cca, rule_sections=altered_rules)

    with pytest.raises(FIR12Error, match="CCA content hash mismatch"):
        tampered.verify()


def test_cca_rejects_incomplete_semantic_execution_tuple(compiler, phoenix_yaml):
    cca = adapt(compile_phoenix(compiler, phoenix_yaml))
    incomplete = dict(cca.set_versions)
    incomplete.pop("FK-EVENT")
    tampered = replace(cca, set_versions=incomplete)

    with pytest.raises(FIR12Error, match="complete FIR/1.2 SET"):
        tampered.verify()


def test_cca_rejects_non_psl11_compiler_artifact(compiler, phoenix_yaml):
    cca = adapt(compile_phoenix(compiler, phoenix_yaml))
    tampered = replace(cca, source_language_version="1.2")

    with pytest.raises(FIR12Error, match="complete FIR/1.2 SET"):
        tampered.verify()


def test_cca_requires_all_normalized_rule_sections(compiler, phoenix_yaml):
    cca = adapt(compile_phoenix(compiler, phoenix_yaml))
    rules = dict(cca.rule_sections)
    rules.pop("maturity_disposition")
    tampered = replace(cca, rule_sections=rules)

    with pytest.raises(FIR12Error, match="all normalized rule sections"):
        tampered.verify()
