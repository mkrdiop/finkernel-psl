"""Fail-closed version compatibility dispatch; no implicit fallback."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Literal

@dataclass(frozen=True)
class RuntimeVersionTuple:
    psl_version: str
    fir_version: str
    runtime_version: str
    event_schema_version: str

@dataclass(frozen=True)
class RuntimeDispatch:
    family: Literal["psl_1_0", "psl_1_1"]
    versions: RuntimeVersionTuple

class UnsupportedRuntimeVersion(ValueError):
    code = "FK-RUNTIME-E-VERSION-001"

    def __init__(self, versions: RuntimeVersionTuple):
        super().__init__(
            "Unsupported or mixed runtime version tuple: "
            f"PSL={versions.psl_version}, FIR={versions.fir_version}, "
            f"runtime={versions.runtime_version}, event={versions.event_schema_version}"
        )

_SUPPORTED = {
    ("1.0", "1.0", "1.0.0", "1.0"): "psl_1_0",
    ("1.1", "1.1", "FK-RUNTIME/1.1", "FK-EVENT/1.1"): "psl_1_1",
}

def dispatch_runtime(*, psl_version: str, fir_version: str,
                     runtime_version: str, event_schema_version: str) -> RuntimeDispatch:
    versions = RuntimeVersionTuple(psl_version, fir_version, runtime_version, event_schema_version)
    family = _SUPPORTED.get((psl_version, fir_version, runtime_version, event_schema_version))
    if family is None:
        raise UnsupportedRuntimeVersion(versions)
    return RuntimeDispatch(family=family, versions=versions)
