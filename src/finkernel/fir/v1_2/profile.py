"""Immutable FK-EXEC-PROFILE/1.2 and content-addressed registry/calendar artifacts."""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timezone
import re
from typing import Any
from .errors import FIR12Error
from .hashing import PROFILE_DOMAIN, domain_hash
SET_12={"FIR":"1.2","FIR-C14N":"1.2","FK-RUNTIME":"1.2","FK-EVENT":"1.2","FK-EXEC-PROFILE":"1.2"}
HARD_LIMITS={"numerator_input_digits":4096,"denominator_input_digits":4096,"intermediate_digits":8192,
 "canonical_record_bytes":1048576,"event_envelope_bytes":1048576,"event_payload_bytes":786432,"batch_events":10000,
 "producer_sequence_window":100000,"ordering_buffer":10000,"replay_suffix":100000}
@dataclass(frozen=True)
class CurrencyRegistrySnapshot:
    registry_id:str;version:str;source_authority:str;publication_date:str;effective_date:str
    currencies:dict[str,int];withdrawn:tuple[str,...]=();content_hash:str=""
    def body(self)->dict[str,Any]:
        return {"registry_id":self.registry_id,"version":self.version,"source_authority":self.source_authority,
          "publication_date":self.publication_date,"effective_date":self.effective_date,"currencies":self.currencies,"withdrawn":list(self.withdrawn)}
    def computed_hash(self)->str:return domain_hash("FK-CURRENCY-REGISTRY/1.2",self.body())
    def sealed(self)->"CurrencyRegistrySnapshot":return replace(self,content_hash=self.computed_hash())
    def verify(self)->None:
        if not self.registry_id or not self.version or not self.source_authority:
            raise FIR12Error("INVALID_CURRENCY_REGISTRY","PROFILE","registry identity and source authority are required")
        date.fromisoformat(self.publication_date);date.fromisoformat(self.effective_date)
        if not self.currencies or any(not re.fullmatch(r"[A-Z]{3}",ccy) or not isinstance(p,int) or isinstance(p,bool) or not 0<=p<=9 for ccy,p in self.currencies.items()):
            raise FIR12Error("INVALID_CURRENCY_REGISTRY","PROFILE","currency codes must be ISO alpha-3 and precision an integer from 0 through 9")
        if not self.content_hash or self.computed_hash()!=self.content_hash:raise FIR12Error("CURRENCY_REGISTRY_HASH_MISMATCH","PROFILE","currency registry snapshot hash mismatch")
    def precision_for(self,currency:str)->int:
        self.verify()
        if currency in self.withdrawn or currency not in self.currencies:raise FIR12Error("UNSUPPORTED_CURRENCY","PROFILE","currency absent or withdrawn from pinned registry")
        return self.currencies[currency]
@dataclass(frozen=True)
class CalendarSnapshot:
    calendar_id:str;version:str;timezone:str;weekend_days:tuple[int,...];holidays:tuple[str,...]
    exceptional_working_days:tuple[str,...];source_authority:str;publication_date:str;content_hash:str=""
    def body(self)->dict[str,Any]:
        return {"calendar_id":self.calendar_id,"version":self.version,"timezone":self.timezone,"weekend_days":list(self.weekend_days),
          "holidays":list(self.holidays),"exceptional_working_days":list(self.exceptional_working_days),
          "source_authority":self.source_authority,"publication_date":self.publication_date}
    def computed_hash(self)->str:return domain_hash("FK-CALENDAR/1.2",self.body())
    def sealed(self)->"CalendarSnapshot":return replace(self,content_hash=self.computed_hash())
    def verify(self)->None:
        if not self.calendar_id or not self.version or not self.timezone or not self.source_authority:
            raise FIR12Error("INVALID_CALENDAR_SNAPSHOT","PROFILE","calendar identity, timezone and source authority are required")
        date.fromisoformat(self.publication_date)
        if len(set(self.weekend_days))!=len(self.weekend_days) or any(day not in range(7) for day in self.weekend_days):
            raise FIR12Error("INVALID_CALENDAR_SNAPSHOT","PROFILE","weekend days must be unique weekday indices 0..6")
        for item in (*self.holidays,*self.exceptional_working_days):date.fromisoformat(item)
        if not self.content_hash or self.computed_hash()!=self.content_hash:raise FIR12Error("CALENDAR_HASH_MISMATCH","PROFILE","calendar snapshot hash mismatch")
    def is_business_day(self,day:date)->bool:
        self.verify();text=day.isoformat()
        if text in self.exceptional_working_days:return True
        return day.weekday() not in self.weekend_days and text not in self.holidays
@dataclass(frozen=True)
class ExecutionProfile:
    profile_id:str;schema_version:str;set_versions:dict[str,str];psl_version:str;day_count_conventions:tuple[str,...]
    calendar_id:str;calendar_version:str;calendar_hash:str;currency_registry_id:str;currency_registry_version:str
    currency_registry_hash:str;settlement_precision:dict[str,int];rounding_modes:tuple[str,...]
    ordering_policy_id:str;ordering_policy_version:str;ordering_policy_hash:str;effective_from:str;effective_until:str
    resource_limits:dict[str,int];issuer:str;approval_reference:str
    settlement_exceptions:dict[str,dict[str,Any]]=field(default_factory=dict)
    profile_hash:str=""
    def body(self)->dict[str,Any]:
        return {"profile_id":self.profile_id,"schema_version":self.schema_version,"set":self.set_versions,"psl_version":self.psl_version,
          "day_count_conventions":list(self.day_count_conventions),"calendar_id":self.calendar_id,"calendar_version":self.calendar_version,
          "calendar_hash":self.calendar_hash,"currency_registry_id":self.currency_registry_id,"currency_registry_version":self.currency_registry_version,
          "currency_registry_hash":self.currency_registry_hash,"settlement_precision":self.settlement_precision,"rounding_modes":list(self.rounding_modes),
          "ordering_policy_id":self.ordering_policy_id,"ordering_policy_version":self.ordering_policy_version,"ordering_policy_hash":self.ordering_policy_hash,
          "effective_from":self.effective_from,"effective_until":self.effective_until,"resource_limits":self.resource_limits,
          "issuer":self.issuer,"approval_reference":self.approval_reference,"settlement_exceptions":self.settlement_exceptions}
    def computed_hash(self)->str:return domain_hash(PROFILE_DOMAIN,self.body())
    def sealed(self)->"ExecutionProfile":return replace(self,profile_hash=self.computed_hash())
    def verify(self,calendar:CalendarSnapshot,registry:CurrencyRegistrySnapshot)->None:
        if self.schema_version!="FK-EXEC-PROFILE/1.2":raise FIR12Error("INVALID_PROFILE","PROFILE","unsupported execution profile schema version")
        if not self.ordering_policy_id or not self.ordering_policy_version or not self.ordering_policy_hash:
            raise FIR12Error("INVALID_PROFILE","PROFILE","ordering policy identity and hash are required")
        if set(self.resource_limits)!=set(HARD_LIMITS):raise FIR12Error("INVALID_PROFILE","PROFILE","all normative resource limits must be declared")
        if self.set_versions!=SET_12:raise FIR12Error("UNSUPPORTED_VERSION_TUPLE","PROFILE","profile SET is incomplete, mixed or unsupported")
        if self.psl_version!="1.1":raise FIR12Error("UNSUPPORTED_PSL_VERSION","PROFILE","initial profile binding requires PSL/1.1")
        if self.computed_hash()!=self.profile_hash:raise FIR12Error("PROFILE_HASH_MISMATCH","PROFILE","profile content hash mismatch")
        calendar.verify();registry.verify()
        if (calendar.calendar_id,calendar.version,calendar.content_hash)!=(self.calendar_id,self.calendar_version,self.calendar_hash):
            raise FIR12Error("PROFILE_ARTIFACT_UNAVAILABLE","PROFILE","calendar artifact does not match profile binding")
        if (registry.registry_id,registry.version,registry.content_hash)!=(self.currency_registry_id,self.currency_registry_version,self.currency_registry_hash):
            raise FIR12Error("PROFILE_ARTIFACT_UNAVAILABLE","PROFILE","currency registry does not match profile binding")
        for key,value in self.resource_limits.items():
            if not isinstance(value,int) or isinstance(value,bool) or value<=0 or value>HARD_LIMITS[key]:
                raise FIR12Error("INVALID_PROFILE","PROFILE","profile resource limit exceeds normative hard limit",{"limit":key})
        if not self.day_count_conventions or not set(self.day_count_conventions).issubset({"ACT/360","ACT/365F"}):
            raise FIR12Error("INVALID_PROFILE","PROFILE","profile must enable at least one supported day-count convention")
        if not self.rounding_modes or not set(self.rounding_modes).issubset({"half_even","half_up","toward_zero"}):
            raise FIR12Error("INVALID_PROFILE","PROFILE","profile must enable at least one supported rounding mode")
        if not self.profile_id or not self.issuer or not self.approval_reference or not self.settlement_precision:
            raise FIR12Error("INVALID_PROFILE","PROFILE","profile identity, issuer, approval reference and precision map are required")
        if _utc(self.effective_from)>=_utc(self.effective_until):raise FIR12Error("INVALID_PROFILE","PROFILE","profile interval must be non-empty and half-open")
        for ccy,precision in self.settlement_precision.items():
            registry_precision=registry.precision_for(ccy)
            if not isinstance(precision,int) or isinstance(precision,bool) or not 0<=precision<=9:
                raise FIR12Error("INVALID_PROFILE","PROFILE","settlement precision must be between 0 and 9")
            if precision!=registry_precision:
                exception=self.settlement_exceptions.get(ccy)
                required={"exception_profile_id","version","precision","reason","approval_reference","effective_from","effective_until"}
                if not isinstance(exception,dict) or not required.issubset(exception) or exception["precision"]!=precision:
                    raise FIR12Error("INVALID_PROFILE","PROFILE","non-registry settlement precision requires a named versioned exception profile",{"currency":ccy})
                if not exception["exception_profile_id"] or not exception["version"] or not exception["reason"] or not exception["approval_reference"]:
                    raise FIR12Error("INVALID_PROFILE","PROFILE","settlement exception metadata is incomplete")
                exception_from,exception_until=_utc(exception["effective_from"]),_utc(exception["effective_until"])
                if exception_from>=exception_until or exception_from<_utc(self.effective_from) or exception_until>_utc(self.effective_until):
                    raise FIR12Error("INVALID_PROFILE","PROFILE","settlement exception interval must be contained in profile interval")
        for ccy,exception in self.settlement_exceptions.items():
            if ccy not in self.settlement_precision or not isinstance(exception,dict):
                raise FIR12Error("INVALID_PROFILE","PROFILE","settlement exception must target a declared profile currency")
            if exception.get("precision")==registry.precision_for(ccy):
                raise FIR12Error("INVALID_PROFILE","PROFILE","redundant settlement exception is not permitted")
    def assert_effective(self,instant:str,revocation:"ProfileRevocation|None"=None)->None:
        point=_utc(instant)
        if not (_utc(self.effective_from)<=point<_utc(self.effective_until)):raise FIR12Error("PROFILE_EXPIRED","PROFILE","profile is not effective at requested instant")
        if revocation:
            revocation.verify(self)
            if point>=_utc(revocation.revoked_at):raise FIR12Error("PROFILE_REVOKED","PROFILE","profile was prospectively revoked at this instant")
    def assert_effective_range(self,start:str,end:str,revocation:"ProfileRevocation|None"=None)->None:
        left,right=_utc(start),_utc(end)
        if left>=right or left<_utc(self.effective_from) or right>_utc(self.effective_until):
            raise FIR12Error("PROFILE_BOUNDARY_CROSSED","PROFILE","execution segment crosses profile effective interval")
        if revocation:
            revocation.verify(self)
            if right>_utc(revocation.revoked_at):raise FIR12Error("PROFILE_BOUNDARY_CROSSED","PROFILE","execution segment crosses profile revocation boundary")
@dataclass(frozen=True)
class ProfileRevocation:
    profile_id:str;profile_hash:str;revoked_at:str;revocation_reference:str;issuer:str;revocation_hash:str=""
    def body(self)->dict[str,str]:
        return {"profile_id":self.profile_id,"profile_hash":self.profile_hash,"revoked_at":self.revoked_at,
          "revocation_reference":self.revocation_reference,"issuer":self.issuer}
    def computed_hash(self)->str:return domain_hash("FK-EXEC-PROFILE-REVOCATION/1.2",self.body())
    def sealed(self)->"ProfileRevocation":return replace(self,revocation_hash=self.computed_hash())
    def verify(self,profile:ExecutionProfile)->None:
        if self.profile_id!=profile.profile_id or self.profile_hash!=profile.profile_hash or not self.revocation_reference or not self.issuer:
            raise FIR12Error("INVALID_PROFILE_REVOCATION","PROFILE","revocation must bind the exact immutable profile and authority reference")
        instant=_utc(self.revoked_at)
        if instant<_utc(profile.effective_from) or instant>_utc(profile.effective_until):
            raise FIR12Error("INVALID_PROFILE_REVOCATION","PROFILE","revocation timestamp outside profile interval")
        if self.computed_hash()!=self.revocation_hash:raise FIR12Error("PROFILE_REVOCATION_HASH_MISMATCH","PROFILE","revocation hash mismatch")
def _utc(value:str)->datetime:
    try:parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except Exception as exc:raise FIR12Error("INVALID_PROFILE","PROFILE","invalid RFC3339 timestamp") from exc
    if parsed.tzinfo is None or parsed.utcoffset()!=timezone.utc.utcoffset(parsed):raise FIR12Error("INVALID_PROFILE","PROFILE","profile timestamps must be UTC")
    return parsed
