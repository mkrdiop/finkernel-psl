"""Versioned FIR 1.1 document envelope and hash-boundary validation."""
from __future__ import annotations
from typing import Any, Literal
from pydantic import ConfigDict, Field, model_validator
from .hashing import compute_configuration_hash, compute_contract_hash
from .models import FIR11Contract, FIR11Node, Sha256, UUIDString

class FIR11DocumentProvenance(FIR11Node):
    source_document_id: str = Field(min_length=1)
    source_document_hash: Sha256

class FIR11DocumentEnvelope(FIR11Node):
    document_id: UUIDString
    document_type: Literal["FIR_CONTRACT"]
    document_version: Literal["1.1"]
    created_at: str
    psl_version: Literal["1.1"]
    fir_version: Literal["1.1"]
    runtime_contract_version: Literal["FK-RUNTIME/1.1"]
    event_schema_version: Literal["FK-EVENT/1.1"]
    canonicalization_profile: Literal["FIR-C14N/1.1"]
    conformance_profile: Literal["FK-CONFORMANCE/1.1"]
    contract: FIR11Contract
    contract_hash: Sha256
    configuration: dict[str, Any]
    configuration_hash: Sha256
    provenance: FIR11DocumentProvenance

    @model_validator(mode="after")
    def validate_hash_boundaries(self):
        if compute_contract_hash(self.contract) != self.contract_hash:
            raise ValueError("contract_hash must hash only the embedded FIR 1.1 contract")
        if compute_configuration_hash(self.configuration) != self.configuration_hash:
            raise ValueError("configuration_hash must hash only the configuration object")
        return self
