import copy
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from pydantic import TypeAdapter, ValidationError

from finkernel.fir.v1_1 import (
    FIR11DocumentEnvelope, FIR11LifecycleRecord, canonical_contract_json,
    canonical_json, compute_configuration_hash, compute_contract_hash,
    compute_record_hash,
)

ROOT = Path(__file__).parents[2]
FIXTURE = ROOT / "tests/fixtures/fir_1_1_phoenix.json"
VECTORS = ROOT / "tests/fixtures/fir_1_1_canonical_vectors.json"
ENVELOPE_SCHEMA = ROOT / "schemas/fir/v1_1/fir-document.schema.json"
CONTRACT_SCHEMA = ROOT / "schemas/fir/v1_1/fir.schema.json"
RECORDS_SCHEMA = ROOT / "schemas/fir/v1_1/lifecycle-records.schema.json"
HASH = "a" * 64
IDS = [
    "00000000-0000-4000-8000-000000000010",
    "00000000-0000-4000-8000-000000000011",
    "00000000-0000-4000-8000-000000000012",
    "00000000-0000-4000-8000-000000000013",
]

def provenance(record_id):
    return {
        "record_id": record_id,
        "recorded_at": "2027-04-15T12:00:00Z",
        "source_event_id": "evt-001",
        "source_event_hash": HASH,
        "contract_hash": HASH,
        "psl_version": "1.1",
        "fir_version": "1.1",
        "runtime_contract_version": "FK-RUNTIME/1.1",
        "event_schema_version": "FK-EVENT/1.1",
        "canonicalization_profile": "FIR-C14N/1.1",
        "conformance_profile": "FK-CONFORMANCE/1.1",
    }

def lifecycle_records():
    balance_id, obligation_id, settlement_id, disposition_id = IDS
    return [
        {
            "record_type": "coupon_memory_balance",
            "balance_id": balance_id, "product_id": "FK-PHOENIX-001",
            "contract_hash": HASH, "currency": "EUR", "exact_amount": "100.125",
            "as_of": "2027-04-15T12:00:00Z", "source_event_ids": ["evt-002", "evt-001"],
            "provenance": provenance(balance_id),
        },
        {
            "record_type": "payment_obligation",
            "obligation_id": obligation_id, "product_id": "FK-PHOENIX-001",
            "contract_hash": HASH, "source_memory_balance_ids": [balance_id],
            "exact_amount": "100.125", "settlement_amount": "100.12",
            "settlement_currency": "EUR", "settlement_precision": 2,
            "rounding_mode": "toward_zero", "rounding_difference": "-0.005",
            "created_at": "2027-04-15T12:00:00Z", "due_date": "2027-04-20",
            "provenance": provenance(obligation_id),
        },
        {
            "record_type": "settlement_evidence",
            "settlement_id": settlement_id, "obligation_id": obligation_id,
            "product_id": "FK-PHOENIX-001", "contract_hash": HASH,
            "settled_amount": "100.12", "currency": "EUR",
            "settlement_date": "2027-04-20", "settlement_reference": "BANK-REF-1",
            "provenance": provenance(settlement_id),
        },
        {
            "record_type": "maturity_disposition_evidence",
            "disposition_id": disposition_id, "product_id": "FK-PHOENIX-001",
            "contract_hash": HASH, "action": "pay_all", "maturity_date": "2032-01-15",
            "eligible_coupon_memory_amount": "100.125", "currency": "EUR",
            "payment_obligation_ids": [obligation_id], "forfeited_amount": "0",
            "provenance": provenance(disposition_id),
        },
    ]

def document_envelope(contract, configuration):
    return {
        "document_id": "00000000-0000-4000-8000-000000000020",
        "document_type": "FIR_CONTRACT",
        "document_version": "1.1",
        "created_at": "2027-01-15T09:00:00Z",
        "psl_version": "1.1",
        "fir_version": "1.1",
        "runtime_contract_version": "FK-RUNTIME/1.1",
        "event_schema_version": "FK-EVENT/1.1",
        "canonicalization_profile": "FIR-C14N/1.1",
        "conformance_profile": "FK-CONFORMANCE/1.1",
        "contract": contract,
        "contract_hash": compute_contract_hash(contract),
        "configuration": configuration,
        "configuration_hash": compute_configuration_hash(configuration),
        "provenance": {
            "source_document_id": "phoenix-source-spec-v1",
            "source_document_hash": "b" * 64,
        },
    }

def test_document_envelope_schema_and_typed_model_validate():
    contract = json.loads(FIXTURE.read_text(encoding="utf-8"))
    configuration = {"calendar_data_version": "2027a", "valuation_profile": "official-close"}
    envelope = document_envelope(contract, configuration)
    schema = json.loads(ENVELOPE_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(envelope)
    Draft202012Validator(json.loads(CONTRACT_SCHEMA.read_text(encoding="utf-8"))).validate(envelope["contract"])
    typed = FIR11DocumentEnvelope.model_validate_json(json.dumps(envelope))
    assert typed.contract_hash == compute_contract_hash(contract)
    assert typed.configuration_hash == compute_configuration_hash(configuration)

def test_document_contract_and_configuration_hash_domains_are_independent():
    contract = json.loads(FIXTURE.read_text(encoding="utf-8"))
    vectors = json.loads(VECTORS.read_text(encoding="utf-8"))
    config_a = {"calendar_data_version": "2027a", "valuation_profile": "official-close"}
    config_b = {"calendar_data_version": "2027b", "valuation_profile": "official-close"}
    contract_hash = compute_contract_hash(contract)
    assert contract_hash == vectors["contract"]["sha256"]
    assert compute_configuration_hash(config_a) == vectors["configuration"]["sha256"]
    assert compute_configuration_hash(config_a) != compute_configuration_hash(config_b)
    envelope = document_envelope(contract, config_a)
    envelope["configuration"] = config_b
    with pytest.raises(ValidationError):
        FIR11DocumentEnvelope.model_validate_json(json.dumps(envelope))
    envelope = document_envelope(contract, config_a)
    envelope["contract_hash"] = "c" * 64
    with pytest.raises(ValidationError):
        FIR11DocumentEnvelope.model_validate_json(json.dumps(envelope))

def test_document_envelope_rejects_missing_or_cross_version_provenance():
    contract = json.loads(FIXTURE.read_text(encoding="utf-8"))
    envelope = document_envelope(contract, {})
    del envelope["provenance"]["source_document_hash"]
    schema = json.loads(ENVELOPE_SCHEMA.read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(envelope))
    envelope = document_envelope(contract, {})
    envelope["event_schema_version"] = "FK-EVENT/1.0"
    with pytest.raises(ValidationError):
        FIR11DocumentEnvelope.model_validate_json(json.dumps(envelope))

def test_contract_and_all_lifecycle_hashes_match_immutable_golden_vectors():
    vectors = json.loads(VECTORS.read_text(encoding="utf-8"))
    contract = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert canonical_contract_json(contract) == vectors["contract"]["canonical_json"]
    assert compute_contract_hash(contract) == vectors["contract"]["sha256"]
    records = lifecycle_records()
    adapter = TypeAdapter(FIR11LifecycleRecord)
    schema = json.loads(RECORDS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert len(vectors["lifecycle_records"]) == 4
    for record, vector in zip(records, vectors["lifecycle_records"], strict=True):
        Draft202012Validator(schema).validate(record)
        adapter.validate_json(json.dumps(record))
        assert canonical_json(record) == vector["canonical_json"]
        domain = vector["hash_domain"].split("\\0")[-2]
        assert compute_record_hash(record, domain) == vector["sha256"]

def test_lifecycle_provenance_hash_and_identity_mismatches_fail_closed():
    adapter = TypeAdapter(FIR11LifecycleRecord)
    record = copy.deepcopy(lifecycle_records()[0])
    record["provenance"]["contract_hash"] = "c" * 64
    with pytest.raises(ValidationError):
        adapter.validate_json(json.dumps(record))
    record = copy.deepcopy(lifecycle_records()[0])
    record["provenance"]["source_event_hash"] = "not-a-hash"
    with pytest.raises(ValidationError):
        adapter.validate_json(json.dumps(record))
    record = copy.deepcopy(lifecycle_records()[0])
    del record["provenance"]
    with pytest.raises(ValidationError):
        adapter.validate_json(json.dumps(record))
