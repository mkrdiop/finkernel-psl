"""FK-EVENT/1.2 immutable envelope, family validation, hashing and deterministic ordering."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Any, Iterable
from finkernel.fir.v1_2.canonicalizer import canonical_bytes
from finkernel.fir.v1_2.errors import FIR12Error
from finkernel.fir.v1_2.hashing import EVENT_DOMAIN, hash_bytes
from finkernel.fir.v1_2.profile import SET_12
EVENT_SCHEMA_VERSION="FK-EVENT/1.2"
EVENT_PRIORITIES={"CONTRACT_OBSERVATION":10,"COUPON_EVALUATION_INPUT":20,"COUPON_EVALUATION_RESULT":30,
 "AUTOCALL_EVALUATION_RESULT":40,"PRINCIPAL_MATURITY_TRIGGER":50,"CORRECTION":60,"STREAM_RESET":90,"REPLAY_CONTROL":100}
PAYLOAD_FIELDS={
 "CONTRACT_OBSERVATION":({"observation_id","underlying_id","instrument_id","source","observed_at","value_kind","exact_value","quality","source_hash"},{"currency"}),
 "COUPON_EVALUATION_INPUT":({"coupon_period_id","observation_event_id","eligibility_inputs","accrual_start","accrual_end","day_count_convention"},set()),
 "COUPON_EVALUATION_RESULT":({"coupon_period_id","eligible","currency","source_observation_event_ids","rule_feature_id"},{"exact_coupon_amount"}),
 "AUTOCALL_EVALUATION_RESULT":({"observation_event_id","triggered","trigger_feature_id","redemption_feature_id"},{"exact_redemption_amount"}),
 "PRINCIPAL_MATURITY_TRIGGER":({"trigger_kind","lifecycle_feature_id","source_observation_event_ids","exact_principal_amount"},set()),
 "CORRECTION":({"target_event_id","action","reason"},{"replacement_event_id","reversal_reference"}),
 "STREAM_RESET":({"prior_stream_id","final_sequence","reason","authorized_control_reference"},set()),
 "REPLAY_CONTROL":({"replay_id","checkpoint_event_id","target_sequence","reason"},set)}
FINANCIAL_TYPES=frozenset({"CONTRACT_OBSERVATION","COUPON_EVALUATION_INPUT","COUPON_EVALUATION_RESULT","AUTOCALL_EVALUATION_RESULT","PRINCIPAL_MATURITY_TRIGGER"})
def _is_utc_timestamp(value:str)->bool:
    try:parsed=datetime.fromisoformat(value.replace("Z","+00:00"))
    except Exception:return False
    return parsed.tzinfo is not None and parsed.utcoffset()==timezone.utc.utcoffset(parsed) and value.endswith("Z")
def _validate_payload(kind:str,payload:dict[str,Any])->None:
    if kind not in PAYLOAD_FIELDS:raise FIR12Error("UNKNOWN_EVENT_TYPE","EVENT","event family is not registered")
    required,optional=PAYLOAD_FIELDS[kind]
    if not isinstance(payload,dict) or not required.issubset(payload) or set(payload)-required-optional:
        raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","payload fields do not match closed event-family schema",{"event_type":kind})
    if kind=="CONTRACT_OBSERVATION":
        if payload["value_kind"] not in {"PRICE","LEVEL","RATIO","MONETARY"}:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","unsupported observation value kind")
        if (payload["value_kind"]=="MONETARY")!=("currency" in payload):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","currency required iff observation is monetary")
        if not isinstance(payload["exact_value"],str):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","observation value must be an exact decimal or rational string")
        if not _is_utc_timestamp(payload["observed_at"]):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","observed_at must be UTC RFC3339")
        date.fromisoformat(payload["observed_at"][:10])
    if kind=="COUPON_EVALUATION_INPUT":
        if payload["day_count_convention"] not in {"ACT/360","ACT/365F"}:raise FIR12Error("UNSUPPORTED_DAY_COUNT_CONVENTION","EVENT","unsupported coupon day-count convention")
        if date.fromisoformat(payload["accrual_start"])>=date.fromisoformat(payload["accrual_end"]):raise FIR12Error("INVALID_ACCRUAL_PERIOD","EVENT","accrual interval must be positive and [start,end)")
    if kind=="COUPON_EVALUATION_RESULT":
        if not isinstance(payload["eligible"],bool):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","eligible must be boolean")
        if payload["eligible"]!=("exact_coupon_amount" in payload):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","exact coupon amount must be present iff eligible")
    if kind=="AUTOCALL_EVALUATION_RESULT":
        if not isinstance(payload["triggered"],bool):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","triggered must be boolean")
        if payload["triggered"]!=("exact_redemption_amount" in payload):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","redemption amount must be present iff triggered")
    if kind=="PRINCIPAL_MATURITY_TRIGGER" and payload["trigger_kind"] not in {"MATURITY","AUTOCALL"}:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","principal trigger kind must be MATURITY or AUTOCALL")
    if kind=="CORRECTION":
        if payload["action"] not in {"SUPERSEDE","REVERSE"}:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","correction action must be SUPERSEDE or REVERSE")
        if payload["action"]=="SUPERSEDE" and "replacement_event_id" not in payload:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","SUPERSEDE requires replacement_event_id")
        if payload["action"]=="REVERSE" and "reversal_reference" not in payload:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","REVERSE requires reversal_reference")
    if kind=="STREAM_RESET":
        if not isinstance(payload["final_sequence"],int) or isinstance(payload["final_sequence"],bool) or payload["final_sequence"]<0:
            raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","final_sequence must be a non-negative integer")

@dataclass(frozen=True)
class EventEnvelope:
    event_id:str; event_type:str; event_schema_version:str; producer_namespace:str; producer_id:str; stream_id:str
    producer_sequence:int; contract_id:str; contract_content_hash:str; event_time:str; effective_date:str
    correlation_id:str; causation_id:str|None; payload:dict[str,Any]; set_versions:dict[str,str]
    profile_id:str; profile_hash:str; provenance_refs:tuple[dict[str,str],...]
    contract_observation_sequence:int|None=None; event_hash:str=""
    def body(self)->dict[str,Any]:
        result={"event_id":self.event_id,"event_type":self.event_type,"event_schema_version":self.event_schema_version,
          "producer_namespace":self.producer_namespace,"producer_id":self.producer_id,"stream_id":self.stream_id,
          "producer_sequence":self.producer_sequence,"contract_id":self.contract_id,"contract_content_hash":self.contract_content_hash,
          "event_time":self.event_time,"effective_date":self.effective_date,"correlation_id":self.correlation_id,
          "causation_id":self.causation_id,"payload":self.payload,"set":self.set_versions,"profile_id":self.profile_id,
          "profile_hash":self.profile_hash,"provenance_refs":list(self.provenance_refs)}
        if self.contract_observation_sequence is not None:result["contract_observation_sequence"]=self.contract_observation_sequence
        return result
    def computed_hash(self)->str:return hash_bytes(EVENT_DOMAIN,canonical_bytes(self.body()))
    def verify(self)->None:
        if self.event_schema_version!=EVENT_SCHEMA_VERSION or self.set_versions!=SET_12:raise FIR12Error("UNSUPPORTED_VERSION_TUPLE","EVENT","event schema or SET is unsupported")
        if not all((self.event_id,self.producer_namespace,self.producer_id,self.stream_id,self.contract_id,self.contract_content_hash,self.profile_id,self.profile_hash)):
            raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","required event identity and binding fields are missing")
        if not isinstance(self.producer_sequence,int) or isinstance(self.producer_sequence,bool) or self.producer_sequence<1:
            raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","producer_sequence must be a positive integer")
        if not _is_utc_timestamp(self.event_time):raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","event_time must be UTC RFC3339 ending in Z")
        try:date.fromisoformat(self.effective_date)
        except Exception as exc:raise FIR12Error("INVALID_EFFECTIVE_DATE","EVENT","effective_date must be ISO calendar date") from exc
        if self.event_type in FINANCIAL_TYPES and (not isinstance(self.contract_observation_sequence,int) or isinstance(self.contract_observation_sequence,bool) or self.contract_observation_sequence<1):
            raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","financial events require positive contract_observation_sequence")
        _validate_payload(self.event_type,self.payload)
        if self.computed_hash()!=self.event_hash:raise FIR12Error("EVENT_HASH_MISMATCH","EVENT","event hash does not match canonical envelope")
    def to_dict(self)->dict[str,Any]:return {**self.body(),"event_hash":self.event_hash}
    @classmethod
    def create(cls,**values:Any)->"EventEnvelope":
        values.setdefault("event_schema_version",EVENT_SCHEMA_VERSION);values.setdefault("event_hash","")
        event=cls(**values);event=cls(**{**values,"event_hash":event.computed_hash()});event.verify();return event
    @classmethod
    def from_dict(cls,value:dict[str,Any])->"EventEnvelope":
        allowed={"event_id","event_type","event_schema_version","producer_namespace","producer_id","stream_id","producer_sequence",
          "contract_id","contract_content_hash","event_time","effective_date","correlation_id","causation_id","payload","set",
          "profile_id","profile_hash","provenance_refs","contract_observation_sequence","event_hash"}
        if set(value)-allowed:raise FIR12Error("INVALID_EVENT_SCHEMA","EVENT","unknown event envelope fields")
        data=dict(value);data["set_versions"]=data.pop("set")
        if "provenance_refs" in data:data["provenance_refs"]=tuple(data["provenance_refs"])
        event=cls(**data);event.verify();return event
def _stream_key(event:EventEnvelope)->tuple[str,str,str,str]:
    return (event.producer_namespace,event.producer_id,event.contract_id,event.stream_id)
def _utf8(value:str)->bytes:return value.encode("utf-8")
def validate_and_order_events(events:Iterable[EventEnvelope],previous_sequences:dict[tuple[str,str,str,str],int]|None=None,
                              previous_ids:dict[str,str]|None=None,same_observation_group_policy:str|None=None)->tuple[tuple[EventEnvelope,...],dict[tuple[str,str,str,str],int],dict[str,str]]:
    incoming=list(events);previous_sequences=dict(previous_sequences or {});seen=dict(previous_ids or {})
    if len(incoming)>10000:raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","EVENT","batch exceeds 10000 events")
    unique=[];sequence_groups:dict[tuple[str,str,str,str],list[EventEnvelope]]={}
    for event in incoming:
        event.verify();prior=seen.get(event.event_id)
        if prior is not None:
            if prior!=event.event_hash:raise FIR12Error("EVENT_ID_CONTENT_CONFLICT","EVENT","same event identity has different content")
            continue
        seen[event.event_id]=event.event_hash;sequence_groups.setdefault(_stream_key(event),[]).append(event);unique.append(event)
    for key,items in sequence_groups.items():
        items.sort(key=lambda e:e.producer_sequence);expected=previous_sequences.get(key,0)+1
        for event in items:
            if event.producer_sequence!=expected:
                code="PRODUCER_SEQUENCE_GAP" if event.producer_sequence>expected else "PRODUCER_SEQUENCE_REUSE"
                raise FIR12Error(code,"EVENT","producer sequence must be contiguous and start at one",{"expected":expected,"actual":event.producer_sequence})
            expected+=1
        previous_sequences[key]=expected-1
    for event in unique:
        if event.event_type=="STREAM_RESET":
            prior_stream=event.payload["prior_stream_id"]
            if prior_stream==event.stream_id or event.producer_sequence!=1:
                raise FIR12Error("INVALID_STREAM_RESET","EVENT","stream reset must start a distinct replacement stream at sequence one")
            old_key=(event.producer_namespace,event.producer_id,event.contract_id,prior_stream)
            final_sequence=previous_sequences.get(old_key,0)
            if final_sequence!=event.payload["final_sequence"]:
                raise FIR12Error("INVALID_STREAM_RESET","EVENT","declared final sequence does not match closed producer stream",
                    {"declared":event.payload["final_sequence"],"actual":final_sequence})
    observations:dict[tuple[str,int],list[EventEnvelope]]={}
    for event in unique:
        if event.event_type in FINANCIAL_TYPES:observations.setdefault((event.contract_id,event.contract_observation_sequence or 0),[]).append(event)
    for group in observations.values():
        if len(group)>1:
            correlations={item.correlation_id for item in group}
            if same_observation_group_policy!="correlation_id" or len(correlations)!=1 or len({item.effective_date for item in group})!=1:
                raise FIR12Error("EVENT_ORDER_AMBIGUOUS","EVENT","duplicate observation sequence without CCA-declared group and common effective date")
    ordered=sorted(unique,key=lambda e:(e.contract_observation_sequence if e.contract_observation_sequence is not None else 2**63-1,
      e.effective_date,EVENT_PRIORITIES[e.event_type],_utf8(e.producer_namespace),_utf8(e.producer_id),_utf8(e.stream_id),e.producer_sequence,_utf8(e.event_id)))
    prior_date:dict[str,str]={}
    for event in ordered:
        if event.event_type in FINANCIAL_TYPES:
            old=prior_date.get(event.contract_id)
            if old is not None and event.effective_date<old:raise FIR12Error("EVENT_ORDER_AMBIGUOUS","EVENT","effective dates must be non-decreasing in observation sequence")
            prior_date[event.contract_id]=event.effective_date
    return tuple(ordered),previous_sequences,seen
