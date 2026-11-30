"""Cross-layer PSL/FIR 1.1 conformance and frozen 1.0 isolation gates."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from finkernel.fir.v1_1 import FIR11Contract
from finkernel.psl.v1_1 import PSL11Compiler
from finkernel.runtime.v1_1.dispatch import (
    UnsupportedRuntimeVersion,
    dispatch_runtime,
)

ROOT = Path(__file__).resolve().parents[2]
BASELINE = "4137f31f13655d89a722c2213227daae44f2a42b"
PSL_FIXTURE = ROOT / "tests/fixtures/psl_1_1_phoenix.yaml"
FIR_FIXTURE = ROOT / "tests/fixtures/fir_1_1_phoenix.json"
SCHEMA_PATHS = (
    ROOT / "schemas/psl/v1_1/psl.schema.json",
    ROOT / "schemas/fir/v1_1/fir.schema.json",
    ROOT / "schemas/fir/v1_1/fir-document.schema.json",
    ROOT / "schemas/fir/v1_1/lifecycle-records.schema.json",
)


def test_all_versioned_1_1_schemas_are_valid_and_fixtures_conform():
    for path in SCHEMA_PATHS:
        schema = json.loads(path.read_text(encoding="utf-8"))
        Draft202012Validator.check_schema(schema)

    psl_result = PSL11Compiler().compile(PSL_FIXTURE.read_text(encoding="utf-8"))
    assert psl_result.success, psl_result.diagnostics
    assert psl_result.document.psl_version == "1.1"

    fir = json.loads(FIR_FIXTURE.read_text(encoding="utf-8"))
    fir_schema = json.loads(SCHEMA_PATHS[1].read_text(encoding="utf-8"))
    Draft202012Validator(fir_schema).validate(fir)
    typed = FIR11Contract.model_validate_json(json.dumps(fir))
    assert typed.fir_version == "1.1"


def test_runtime_dispatch_accepts_only_the_two_explicit_version_profiles():
    legacy = dispatch_runtime(
        psl_version="1.0",
        fir_version="1.0",
        runtime_version="1.0.0",
        event_schema_version="1.0",
    )
    current = dispatch_runtime(
        psl_version="1.1",
        fir_version="1.1",
        runtime_version="FK-RUNTIME/1.1",
        event_schema_version="FK-EVENT/1.1",
    )
    assert legacy.family == "psl_1_0"
    assert current.family == "psl_1_1"


@pytest.mark.parametrize(
    "versions",
    [
        ("1.1", "1.0", "FK-RUNTIME/1.1", "FK-EVENT/1.1"),
        ("1.0", "1.1", "1.0.0", "1.0"),
        ("1.1", "1.1", "1.0.0", "FK-EVENT/1.1"),
        ("1.1", "1.1", "FK-RUNTIME/1.1", "1.0"),
        ("1.0", "1.0", "FK-RUNTIME/1.1", "FK-EVENT/1.1"),
        ("2.0", "2.0", "FK-RUNTIME/2.0", "FK-EVENT/2.0"),
    ],
)
def test_mixed_or_unknown_version_tuples_fail_closed(versions):
    with pytest.raises(UnsupportedRuntimeVersion):
        dispatch_runtime(
            psl_version=versions[0],
            fir_version=versions[1],
            runtime_version=versions[2],
            event_schema_version=versions[3],
        )


def test_frozen_1_0_artifacts_have_no_modifications_since_baseline():
    # The CI checkout must fetch full history so this is an executable,
    # repository-level immutability assertion rather than a local heuristic.
    subprocess.run(
        ["git", "cat-file", "-e", f"{BASELINE}^{{commit}}"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    changed = subprocess.run(
        ["git", "diff", "--name-status", "--find-renames", f"{BASELINE}...HEAD"],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()

    protected_roots = (
        "schemas/psl/v1/",
        "schemas/fir/v1/",
        "tests/conformance/",
        "tests/golden/",
        "tests/fixtures/",
    )
    protected_source_roots = (
        "src/finkernel/psl/",
        "src/finkernel/fir/",
        "src/finkernel/runtime/",
    )
    violations = []
    for line in changed:
        status, path = line.split("\t", 1)
        # New 1.1 files are expected. Existing files changed or deleted from
        # the frozen baseline are not; 1.1-specific source paths are excluded.
        if status.startswith("A"):
            continue
        if path.startswith(protected_roots):
            if path == "tests/conformance/test_psl_fir_1_1_conformance.py":
                continue
            violations.append(line)
            continue
        if path.startswith(protected_source_roots):
            if any(f"/{version}/" in path for version in ("v1_1",)):
                continue
            violations.append(line)

    assert not violations, (
        "Frozen PSL 1.0 / FIR 1.0 artifacts changed relative to baseline "
        f"{BASELINE}: {violations}"
    )
