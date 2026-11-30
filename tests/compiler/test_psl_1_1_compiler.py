from finkernel.psl.v1_1 import PSL11Compiler


def test_psl_11_compiler_rejects_psl_10_without_fallback():
    result = PSL11Compiler().compile("psl_version: '1.0'\n")
    assert not result.success
    assert result.document is None
    assert result.diagnostics[0].code == "PSL11-E-VERSION-001"


def test_psl_11_compiler_rejects_malformed_yaml():
    result = PSL11Compiler().compile("psl_version: [unterminated")
    assert not result.success
    assert result.document is None
    assert result.diagnostics[0].code == "PSL11-E-SYNTAX-001"


def test_psl_11_compiler_fails_closed_on_missing_contract_terms():
    result = PSL11Compiler().compile("psl_version: '1.1'\n")
    assert not result.success
    assert result.document is None
    assert result.diagnostics
