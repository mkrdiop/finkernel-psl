import json
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from finkernel.fir.v1_1 import (
    FIR11Contract, PROFILE_ID, canonical_contract_json, canonical_decimal,
    canonical_json, canonicalize_contract, compute_contract_hash, compute_record_hash,
)

ROOT=Path(__file__).parents[2]
FIXTURE=ROOT/"tests/fixtures/fir_1_1_phoenix.json"
SCHEMA=ROOT/"schemas/fir/v1_1/fir.schema.json"
RECORDS_SCHEMA=ROOT/"schemas/fir/v1_1/lifecycle-records.schema.json"

def test_fir_11_phoenix_schema_and_typed_contract():
    raw=json.loads(FIXTURE.read_text(encoding="utf-8"))
    schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(raw)
    contract=FIR11Contract.model_validate(raw)
    assert contract.fir_version=="1.1"
    assert contract.execution_terms.coupon.settlement_currency=="EUR"
    assert contract.execution_terms.coupon.settlement_precision==2
    assert contract.execution_terms.coupon.rounding_mode=="half_even"
    assert contract.execution_terms.maturity_redemption.coupon_memory_disposition.action=="pay_all"
    with pytest.raises((TypeError, ValidationError)):
        contract.fir_version="1.0"

def test_fir_11_rejects_fir_10_shape_and_legacy_rounding_field():
    raw=json.loads(FIXTURE.read_text(encoding="utf-8"))
    raw["fir_version"]="1.0"
    schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
    assert list(Draft202012Validator(schema).iter_errors(raw))
    raw=json.loads(FIXTURE.read_text(encoding="utf-8"))
    raw["execution_terms"]["coupon"]["rounding_decimals"]=2
    assert list(Draft202012Validator(schema).iter_errors(raw))

def test_contract_hash_is_version_domain_separated_and_deterministic():
    raw=json.loads(FIXTURE.read_text(encoding="utf-8"))
    a=compute_contract_hash(raw)
    b=compute_contract_hash(dict(reversed(list(raw.items()))))
    assert a==b and len(a)==64
    assert a!=__import__("hashlib").sha256(canonical_contract_json(raw).encode()).hexdigest()

def test_contract_normalization_sorts_only_unordered_collections():
    raw=json.loads(FIXTURE.read_text(encoding="utf-8"))
    changed=json.loads(json.dumps(raw))
    changed["underlyings"].reverse()
    changed["reference"]["underlyings"].reverse()
    assert compute_contract_hash(raw)==compute_contract_hash(changed)
    changed["components"].reverse()
    assert compute_contract_hash(raw)!=compute_contract_hash(changed)

def test_explicit_null_is_distinct_from_omission_and_float_is_rejected():
    assert canonical_json({"optional":None})!="{ }"
    assert canonical_json({"optional":None})!=canonical_json({})
    with pytest.raises(TypeError):
        canonical_json({"amount":0.1})

@pytest.mark.parametrize(("raw","expected"),[
    ("100000.00","100000"),("1.0e5","100000"),("0.10","0.1"),("-0.0","0"),("12.500","12.5")
])
def test_exact_decimal_canonicalization(raw,expected):
    assert canonical_decimal(raw)==expected

def test_record_hash_domains_are_separated():
    record={"record_type":"coupon_memory_balance","balance_id":"00000000-0000-4000-8000-000000000001","exact_amount":"10"}
    a=compute_record_hash(record,"COUPON_MEMORY_BALANCE")
    b=compute_record_hash(record,"PAYMENT_OBLIGATION")
    assert a!=b and len(a)==64 and len(b)==64
    with pytest.raises(ValueError):
        compute_record_hash(record,"FIR_1_0")

def test_lifecycle_record_schema_defines_four_typed_record_kinds():
    schema=json.loads(RECORDS_SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    assert set(schema["$defs"]) >= {"coupon_memory_balance","payment_obligation","settlement_evidence","maturity_disposition_evidence","provenance"}
    assert PROFILE_ID=="FIR-C14N/1.1"
