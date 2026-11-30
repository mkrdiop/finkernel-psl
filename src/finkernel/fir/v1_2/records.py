"""Immutable FIR/1.2 lifecycle records and obligation construction."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Any
from .rational import RationalAmount, quantize
from .hashing import record_hash

@dataclass(frozen=True)
class FIR12Record:
    record_type:str
    record_id:str
    record_schema_version:str
    contract_id:str
    contract_content_hash:str
    cca_id:str
    cca_hash:str
    profile_id:str
    profile_hash:str
    set_versions:dict[str,str]
    created_at:str
    source_event_refs:tuple[dict[str,str],...]
    provenance_root:str
    fields:dict[str,Any]
    record_hash:str
    def to_dict(self)->dict[str,Any]:
        return {"record_type":self.record_type,"record_id":self.record_id,"record_schema_version":self.record_schema_version,
          "contract_id":self.contract_id,"contract_content_hash":self.contract_content_hash,"cca_id":self.cca_id,"cca_hash":self.cca_hash,
          "profile_id":self.profile_id,"profile_hash":self.profile_hash,"set":self.set_versions,"created_at":self.created_at,
          "source_event_refs":list(self.source_event_refs),"provenance_root":self.provenance_root,**self.fields,"record_hash":self.record_hash}

def _build_record(record_type:str,record_id:str,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,
                  profile_id:str,profile_hash:str,set_versions:dict[str,str],created_at:str,
                  source_event_refs:tuple[dict[str,str],...],provenance_root:str,fields:dict[str,Any])->FIR12Record:
    body={"record_type":record_type,"record_id":record_id,"record_schema_version":"FIR-RECORD/1.2",
      "contract_id":contract_id,"contract_content_hash":contract_hash,"cca_id":cca_id,"cca_hash":cca_hash,
      "profile_id":profile_id,"profile_hash":profile_hash,"set":set_versions,"created_at":created_at,
      "source_event_refs":list(source_event_refs),"provenance_root":provenance_root,**fields}
    return FIR12Record(record_type,record_id,"FIR-RECORD/1.2",contract_id,contract_hash,cca_id,cca_hash,
      profile_id,profile_hash,set_versions,created_at,source_event_refs,provenance_root,fields,record_hash(body))

def create_obligation(*,record_type:str,record_id:str,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,
                      profile_id:str,profile_hash:str,set_versions:dict[str,str],created_at:str,exact_amount:RationalAmount,
                      precision:int,rounding_mode:str,currency_registry_id:str,currency_registry_hash:str,
                      source_event_refs:tuple[dict[str,str],...],source_principal_ref:dict[str,str]|None=None,
                      source_balance_ref:dict[str,str]|None=None,lifecycle_cause:str="",reason:str="",
                      coupon_period_id:str|None=None,original_obligation_ref:dict[str,str]|None=None,
                      provenance_root:str="")->FIR12Record:
    if record_type not in {"PaymentObligation","RefundObligation","PrincipalPaymentObligation"}:raise ValueError("Unsupported obligation record type")
    if not source_event_refs:raise ValueError("Every financial obligation requires at least one source event reference")
    if record_type in {"PaymentObligation","RefundObligation"} and not reason:raise ValueError("Payment and refund obligations require a reason")
    if record_type=="RefundObligation" and not original_obligation_ref:raise ValueError("RefundObligation requires original_obligation_ref")
    if record_type=="PrincipalPaymentObligation" and not source_principal_ref:raise ValueError("PrincipalPaymentObligation requires source_principal_ref")
    projection=quantize(exact_amount,precision,rounding_mode)
    fields:dict[str,Any]={"exact_amount":exact_amount.to_dict(),"settlement_amount":projection.settlement_amount,
      "rounding_difference":projection.rounding_difference.to_dict(),"currency":exact_amount.currency,
      "settlement_precision":precision,"rounding_mode":rounding_mode,"currency_registry_id":currency_registry_id,
      "currency_registry_hash":currency_registry_hash,"lifecycle_cause":lifecycle_cause}
    if source_principal_ref:fields["source_principal_ref"]=source_principal_ref
    if source_balance_ref:fields["source_balance_ref"]=source_balance_ref
    if reason:fields["reason"]=reason
    if coupon_period_id:fields["coupon_period_id"]=coupon_period_id
    if original_obligation_ref:fields["original_obligation_ref"]=original_obligation_ref
    if record_type=="PrincipalPaymentObligation":fields["principal_trigger_kind"]=lifecycle_cause
    return _build_record(record_type,record_id,contract_id,contract_hash,cca_id,cca_hash,profile_id,profile_hash,
      set_versions,created_at,source_event_refs,provenance_root,fields)

def create_maturity_disposition(*,record_id:str,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,
                                  profile_id:str,profile_hash:str,set_versions:dict[str,str],created_at:str,
                                  exact_amount:RationalAmount,disposition_action:str,lifecycle_cause:str,
                                  source_event_refs:tuple[dict[str,str],...],source_balance_ref:dict[str,str],
                                  provenance_root:str)->FIR12Record:
    if exact_amount.as_fraction()<=0:raise ValueError("MaturityDisposition exact amount must be positive")
    if disposition_action not in {"PAY_ALL","FORFEIT"}:raise ValueError("Unsupported terminal maturity disposition action")
    if lifecycle_cause not in {"MATURITY","AUTOCALL"}:raise ValueError("MaturityDisposition requires MATURITY or AUTOCALL cause")
    if not source_event_refs or not source_balance_ref:raise ValueError("MaturityDisposition requires source events and memory-balance reference")
    fields={"exact_amount":exact_amount.to_dict(),"currency":exact_amount.currency,
      "disposition_action":disposition_action,"lifecycle_cause":lifecycle_cause,"source_balance_ref":source_balance_ref}
    return _build_record("MaturityDisposition",record_id,contract_id,contract_hash,cca_id,cca_hash,
      profile_id,profile_hash,set_versions,created_at,source_event_refs,provenance_root,fields)

def create_monetary_adjustment(*,record_id:str,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,
                               profile_id:str,profile_hash:str,set_versions:dict[str,str],created_at:str,
                               exact_amount:RationalAmount,adjustment_type:str,reason:str,
                               source_event_refs:tuple[dict[str,str],...],provenance_root:str,
                               source_balance_ref:dict[str,str]|None=None,
                               source_principal_ref:dict[str,str]|None=None)->FIR12Record:
    if exact_amount.as_fraction()==0:raise ValueError("MonetaryAdjustment exact amount must be non-zero")
    if not adjustment_type or not reason or not source_event_refs:
        raise ValueError("MonetaryAdjustment requires type, reason and source event references")
    fields={"exact_amount":exact_amount.to_dict(),"currency":exact_amount.currency,
      "adjustment_type":adjustment_type,"reason":reason}
    if source_balance_ref:fields["source_balance_ref"]=source_balance_ref
    if source_principal_ref:fields["source_principal_ref"]=source_principal_ref
    return _build_record("MonetaryAdjustment",record_id,contract_id,contract_hash,cca_id,cca_hash,
      profile_id,profile_hash,set_versions,created_at,source_event_refs,provenance_root,fields)

@dataclass(frozen=True)
class CouponMemoryBalance:
    balance_id:str
    contract_id:str
    contract_hash:str
    cca_id:str
    cca_hash:str
    profile_id:str
    profile_hash:str
    set_versions:dict[str,str]
    currency:str
    exact_amount:RationalAmount
    as_of:str
    created_at:str
    source_event_refs:tuple[dict[str,str],...]
    provenance_root:str
    record_hash:str
    def to_dict(self)->dict[str,Any]:
        return {"record_type":"CouponMemoryBalance","record_id":self.balance_id,"record_schema_version":"FIR-RECORD/1.2",
          "contract_id":self.contract_id,"contract_content_hash":self.contract_hash,"cca_id":self.cca_id,"cca_hash":self.cca_hash,
          "profile_id":self.profile_id,"profile_hash":self.profile_hash,"set":self.set_versions,"currency":self.currency,
          "exact_amount":self.exact_amount.to_dict(),"as_of":self.as_of,"created_at":self.created_at,
          "source_event_refs":list(self.source_event_refs),"provenance_root":self.provenance_root,"record_hash":self.record_hash}
    @classmethod
    def create(cls,*,balance_id:str,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,profile_id:str,
               profile_hash:str,set_versions:dict[str,str],exact_amount:RationalAmount,as_of:str,created_at:str,
               source_event_refs:tuple[dict[str,str],...],provenance_root:str)->"CouponMemoryBalance":
        body={"record_type":"CouponMemoryBalance","record_id":balance_id,"record_schema_version":"FIR-RECORD/1.2",
          "contract_id":contract_id,"contract_content_hash":contract_hash,"cca_id":cca_id,"cca_hash":cca_hash,
          "profile_id":profile_id,"profile_hash":profile_hash,"set":set_versions,"currency":exact_amount.currency,
          "exact_amount":exact_amount.to_dict(),"as_of":as_of,"created_at":created_at,
          "source_event_refs":list(source_event_refs),"provenance_root":provenance_root}
        return cls(balance_id,contract_id,contract_hash,cca_id,cca_hash,profile_id,profile_hash,set_versions,
          exact_amount.currency,exact_amount,as_of,created_at,source_event_refs,provenance_root,record_hash(body))
