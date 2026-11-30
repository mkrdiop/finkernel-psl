"""Compiled Contract Artifact (CCA) boundary for PSL/1.1 -> FK-RUNTIME/1.2."""
from __future__ import annotations
from dataclasses import dataclass, replace
from typing import Any
from finkernel.fir.v1_1.hashing import compute_contract_hash
from .errors import FIR12Error
from .hashing import CCA_DOMAIN, domain_hash
from .profile import SET_12
from .rational import RationalAmount
REQUIRED_RULE_SECTIONS={"coupon_eligibility","observation_schedule","barriers","autocall_priority","maturity_disposition"}
@dataclass(frozen=True)
class CompiledContractArtifact:
    cca_id:str; schema_version:str; source_language_version:str; source_contract_id:str; source_contract_hash:str
    compiler_name:str; compiler_version:str; compiler_build:str; compiled_contract_id:str; compiled_contract_hash:str
    feature_ids:tuple[str,...]; calendar_id:str; calendar_version:str; currency:str; notional_source:str; notional:dict[str,str]
    annual_rate_source:str; annual_rate:dict[str,str]; day_count_convention:str; inception_date:str; maturity_date:str
    rule_sections:dict[str,Any]; set_versions:dict[str,str]; content_hash:str=""
    def body(self)->dict[str,Any]:
        return {"cca_id":self.cca_id,"schema_version":self.schema_version,"source_language_version":self.source_language_version,
          "source_contract_id":self.source_contract_id,"source_contract_hash":self.source_contract_hash,"compiler_name":self.compiler_name,
          "compiler_version":self.compiler_version,"compiler_build":self.compiler_build,"compiled_contract_id":self.compiled_contract_id,
          "compiled_contract_hash":self.compiled_contract_hash,"feature_ids":list(self.feature_ids),"calendar_id":self.calendar_id,
          "calendar_version":self.calendar_version,"currency":self.currency,"notional_source":self.notional_source,"notional":self.notional,
          "annual_rate_source":self.annual_rate_source,"annual_rate":self.annual_rate,"day_count_convention":self.day_count_convention,
          "inception_date":self.inception_date,"maturity_date":self.maturity_date,"rule_sections":self.rule_sections,"set":self.set_versions}
    def computed_hash(self)->str:return domain_hash(CCA_DOMAIN,self.body())
    def verify(self)->None:
        if self.set_versions!=SET_12 or self.source_language_version!="1.1":raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA must bind PSL/1.1 and complete FIR/1.2 SET")
        if self.schema_version!="FK-CCA/1.2":raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","unsupported CCA schema version")
        if not all((self.cca_id,self.source_contract_id,self.source_contract_hash,self.compiled_contract_id,
                    self.compiled_contract_hash,self.compiler_name,self.compiler_version,self.compiler_build,
                    self.calendar_id,self.calendar_version)):
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA identity, compiler metadata, calendar and hashes are required")
        if any(len(value)!=64 or any(ch not in "0123456789abcdef" for ch in value)
               for value in (self.source_contract_hash,self.compiled_contract_hash)):
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA contract hashes must be lowercase SHA-256")
        if not self.feature_ids or len(set(self.feature_ids))!=len(self.feature_ids):
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA feature IDs must be non-empty and unique")
        if set(self.rule_sections)!=REQUIRED_RULE_SECTIONS:raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA must provide all normalized rule sections")
        if self.day_count_convention not in {"ACT/360","ACT/365F"}:raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","CCA day-count convention is unsupported")
        from datetime import date
        if date.fromisoformat(self.inception_date)>=date.fromisoformat(self.maturity_date):
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA inception date must precede maturity date")
        if self.computed_hash()!=self.content_hash:raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA content hash mismatch")
        notional=RationalAmount.parse(self.notional);rate=RationalAmount.parse(self.annual_rate)
        if notional.currency!=self.currency or rate.currency!=self.currency:
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA exact monetary/rate inputs must carry declared product currency")
        if notional.as_fraction()<=0 or rate.as_fraction()<0:
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA notional must be positive and annual rate non-negative")
    @classmethod
    def from_psl11_contract(cls,contract:Any,*,calendar_id:str,calendar_version:str,
                            compiler_name:str,compiler_version:str,compiler_build:str)->"CompiledContractArtifact":
        if contract.fir_version!="1.1":raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA adapter accepts only FIR/1.1 contract input")
        digest=compute_contract_hash(contract)
        coupon=next((c for c in contract.components if c.kind=="MEMORY_COUPON"),None)
        autocall=next((c for c in contract.components if c.kind=="AUTOCALL"),None)
        protection=next((c for c in contract.components if c.kind=="CONDITIONAL_CAPITAL_PROTECTION"),None)
        if coupon is None or protection is None or sum(c.kind=="MEMORY_COUPON" for c in contract.components)!=1:
            raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","PSL/1.1 requires exactly one memory coupon and one capital protection component")
        if sum(c.kind=="AUTOCALL" for c in contract.components)>1:raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","at most one autocall component is supported")
        terms=contract.execution_terms
        dc={"ACT_360":"ACT/360","ACT_365F":"ACT/365F"}.get(terms.coupon.day_count)
        if dc is None:raise FIR12Error("UNSUPPORTED_DAY_COUNT_CONVENTION","RUNTIME","PSL/1.1 30/360 cannot bind to FIR/1.2")
        ccy=contract.product.currency
        notional=RationalAmount.from_decimal(contract.terms.notional.amount,ccy).to_dict()
        annual_rate=RationalAmount.from_decimal(coupon.params.annual_rate,ccy).to_dict()
        rules={
          "coupon_eligibility":{"feature_id":coupon.id,"condition":coupon.params.condition.model_dump(mode="python"),
            "memory_enabled":coupon.params.memory.enabled,"unpaid_coupon_policy":coupon.params.memory.unpaid_coupon,
            "settlement_precision":terms.coupon.settlement_precision,"rounding_mode":terms.coupon.rounding_mode},
          "observation_schedule":{"frequency":contract.observation_schedule.frequency,
            "first_observation":contract.observation_schedule.first_observation,"calendar":contract.observation_schedule.calendar,
            "business_day_convention":contract.observation_schedule.business_day_convention,
            "same_observation_group_policy":"correlation_id"},
          "barriers":{"feature_id":protection.id,"barrier_level":protection.params.barrier_level,"observation":protection.params.observation},
          "autocall_priority":{"feature_id":autocall.id if autocall else None,
            "trigger":autocall.params.trigger.model_dump(mode="python") if autocall else None,
            "start_observation":autocall.params.start_observation if autocall else None,
            "same_date_priority":list(terms.same_date_priority),"principal_fraction":terms.autocall_redemption.principal_fraction,
            "unpaid_coupon_policy":terms.autocall_redemption.unpaid_coupon_policy,"rounding_mode":terms.coupon.rounding_mode},
          "maturity_disposition":{"feature_id":protection.id,
            "above_barrier_principal_fraction":terms.maturity_redemption.above_barrier_principal_fraction,
            "below_barrier_formula":terms.maturity_redemption.below_barrier_formula,
            "equality_treatment":terms.maturity_redemption.equality_treatment,
            "coupon_memory_action":terms.maturity_redemption.coupon_memory_disposition.action,
            "rounding_mode":terms.coupon.rounding_mode}}
        provisional=cls("cca-"+digest[:20],"FK-CCA/1.2","1.1",contract.product.id,digest,compiler_name,compiler_version,
          compiler_build,contract.product.id,digest,tuple(c.id for c in contract.components),calendar_id,calendar_version,ccy,
          contract.terms.notional.amount,notional,coupon.params.annual_rate,annual_rate,dc,contract.terms.inception_date,
          contract.terms.maturity_date,rules,SET_12,"")
        return replace(provisional,content_hash=provisional.computed_hash())
