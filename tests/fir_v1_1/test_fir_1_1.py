import copy, json, hashlib
from pathlib import Path
import pytest
from jsonschema import Draft202012Validator
from pydantic import TypeAdapter, ValidationError
from finkernel.fir.v1_1 import FIR11Contract, FIR11LifecycleRecord, PROFILE_ID, canonical_contract_json, canonical_decimal, canonical_json, compute_contract_hash, compute_record_hash

ROOT=Path(__file__).parents[2]
FIXTURE=ROOT/"tests/fixtures/fir_1_1_phoenix.json"
SCHEMA=ROOT/"schemas/fir/v1_1/fir.schema.json"
RECORDS_SCHEMA=ROOT/"schemas/fir/v1_1/lifecycle-records.schema.json"
H="a"*64

def provenance(record_id):
 return {"record_id":record_id,"recorded_at":"2027-04-15T12:00:00Z","source_event_id":"evt-001","source_event_hash":H,"contract_hash":H,"psl_version":"1.1","fir_version":"1.1","runtime_contract_version":"FK-RUNTIME/1.1","event_schema_version":"FK-EVENT/1.1","canonicalization_profile":"FIR-C14N/1.1","conformance_profile":"FK-CONFORMANCE/1.1"}

def test_fir_11_phoenix_schema_and_typed_contract():
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); schema=json.loads(SCHEMA.read_text(encoding="utf-8"))
 Draft202012Validator.check_schema(schema); Draft202012Validator(schema).validate(raw)
 contract=FIR11Contract.model_validate_json(json.dumps(raw))
 assert contract.fir_version=="1.1" and contract.execution_terms.coupon.settlement_currency=="EUR"
 assert contract.execution_terms.coupon.settlement_precision==2
 assert contract.execution_terms.coupon.rounding_mode=="half_even"
 assert contract.execution_terms.maturity_redemption.coupon_memory_disposition.action=="pay_all"
 with pytest.raises((TypeError, ValidationError)): contract.fir_version="1.0"

def test_fir_11_rejects_fir_10_shape_and_legacy_rounding_field():
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); raw["fir_version"]="1.0"
 schema=json.loads(SCHEMA.read_text(encoding="utf-8")); assert list(Draft202012Validator(schema).iter_errors(raw))
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); raw["execution_terms"]["coupon"]["rounding_decimals"]=2
 assert list(Draft202012Validator(schema).iter_errors(raw))
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); raw["execution_terms"]["coupon"]["rounding_mode"]="down"
 assert list(Draft202012Validator(schema).iter_errors(raw))

def test_contract_hash_is_version_domain_separated_and_deterministic():
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); a=compute_contract_hash(raw)
 assert a==compute_contract_hash(dict(reversed(list(raw.items())))) and len(a)==64
 assert a!=hashlib.sha256(canonical_contract_json(raw).encode()).hexdigest()
 bad=copy.deepcopy(raw); bad["fir_version"]="1.0"
 with pytest.raises(ValueError): compute_contract_hash(bad)

def test_contract_normalization_sorts_only_unordered_collections():
 raw=json.loads(FIXTURE.read_text(encoding="utf-8")); changed=copy.deepcopy(raw)
 changed["underlyings"].reverse(); changed["reference"]["underlyings"].reverse()
 assert compute_contract_hash(raw)==compute_contract_hash(changed)
 changed["components"].reverse()
 assert compute_contract_hash(raw)!=compute_contract_hash(changed)

def test_explicit_null_is_distinct_from_omission_and_float_is_rejected():
 assert canonical_json({"optional":None})=='{"optional":null}'
 assert canonical_json({"optional":None})!=canonical_json({})
 with pytest.raises(TypeError): canonical_json({"amount":0.1})

@pytest.mark.parametrize(("raw","expected"),[("100000.00","100000"),("0.10","0.1"),("-0.0","0"),("12.500","12.5")])
def test_exact_decimal_canonicalization(raw,expected): assert canonical_decimal(raw)==expected

def test_decimal_exponent_notation_is_rejected():
 with pytest.raises(ValueError): canonical_decimal("1.0e5")

def _records():
 balance_id="00000000-0000-4000-8000-000000000010"
 obligation_id="00000000-0000-4000-8000-000000000011"
 settlement_id="00000000-0000-4000-8000-000000000012"
 disposition_id="00000000-0000-4000-8000-000000000013"
 return [
  {"record_type":"coupon_memory_balance","balance_id":balance_id,"product_id":"FK-PHOENIX-001","contract_hash":H,"currency":"EUR","exact_amount":"100.125","as_of":"2027-04-15T12:00:00Z","source_event_ids":["evt-002","evt-001"],"provenance":provenance(balance_id)},
  {"record_type":"payment_obligation","obligation_id":obligation_id,"product_id":"FK-PHOENIX-001","contract_hash":H,"source_memory_balance_ids":[balance_id],"exact_amount":"100.125","settlement_amount":"100.12","settlement_currency":"EUR","settlement_precision":2,"rounding_mode":"toward_zero","rounding_difference":"-0.005","created_at":"2027-04-15T12:00:00Z","due_date":"2027-04-20","provenance":provenance(obligation_id)},
  {"record_type":"settlement_evidence","settlement_id":settlement_id,"obligation_id":obligation_id,"product_id":"FK-PHOENIX-001","contract_hash":H,"settled_amount":"100.12","currency":"EUR","settlement_date":"2027-04-20","settlement_reference":"BANK-REF-1","provenance":provenance(settlement_id)},
  {"record_type":"maturity_disposition_evidence","disposition_id":disposition_id,"product_id":"FK-PHOENIX-001","contract_hash":H,"action":"pay_all","maturity_date":"2032-01-15","eligible_coupon_memory_amount":"100.125","currency":"EUR","payment_obligation_ids":[obligation_id],"forfeited_amount":"0","provenance":provenance(disposition_id)},
 ]

def test_all_four_lifecycle_records_validate_against_schema_and_typed_models():
 schema=json.loads(RECORDS_SCHEMA.read_text(encoding="utf-8")); Draft202012Validator.check_schema(schema)
 adapter=TypeAdapter(FIR11LifecycleRecord)
 for record in _records():
  Draft202012Validator(schema).validate(record)
  typed=adapter.validate_json(json.dumps(record))
  assert typed.record_type==record["record_type"]
  with pytest.raises((TypeError, ValidationError)):
   setattr(typed, next(k for k in record if k not in {"record_type","provenance"}), "mutated")

def test_record_hashes_use_their_own_domains_and_are_order_deterministic():
 records=_records(); h1=compute_record_hash(records[0],"COUPON_MEMORY_BALANCE")
 swapped=copy.deepcopy(records[0]); swapped["source_event_ids"].reverse()
 assert h1==compute_record_hash(swapped,"COUPON_MEMORY_BALANCE")
 assert h1!=compute_record_hash(records[1],"PAYMENT_OBLIGATION")
 with pytest.raises(ValueError): compute_record_hash(records[0],"PAYMENT_OBLIGATION")
 with pytest.raises(ValueError): compute_record_hash(records[0],"FIR_1_0")
 assert PROFILE_ID=="FIR-C14N/1.1"

def test_lifecycle_identity_must_match_its_provenance_record_id():
 record=copy.deepcopy(_records()[0])
 record["provenance"]["record_id"]="00000000-0000-4000-8000-000000000099"
 with pytest.raises(ValidationError):
  TypeAdapter(FIR11LifecycleRecord).validate_json(json.dumps(record))
