"""In-memory deterministic FIR/1.2 logical lifecycle reducer; no external side effects."""
from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import date
from fractions import Fraction
import hashlib
from typing import Any, Iterable
from finkernel.fir.v1_2.cca import CompiledContractArtifact
from finkernel.fir.v1_2.errors import FIR12Error
from finkernel.fir.v1_2.profile import CalendarSnapshot, CurrencyRegistrySnapshot, ExecutionProfile, ProfileRevocation, SET_12
from finkernel.fir.v1_2.rational import RationalAmount
from finkernel.fir.v1_2.records import CouponMemoryBalance, FIR12Record, create_obligation, create_maturity_disposition
from finkernel.fir.v1_2.hashing import domain_hash
from finkernel.fir.v1_2.provenance import ProvenanceGraph, provenance_root
from .events import EventEnvelope, validate_and_order_events
RUNTIME_VERSION="FK-RUNTIME/1.2"

def _record_node(record:FIR12Record)->tuple[str,str]:
    if record.record_type in {"PaymentObligation","RefundObligation","PrincipalPaymentObligation"}:
        return "obligation:"+record.record_id,"OBLIGATION"
    if record.record_type=="MaturityDisposition":
        return "maturity-disposition:"+record.record_id,"MATURITY_DISPOSITION"
    if record.record_type=="MonetaryAdjustment":
        return "adjustment:"+record.record_id,"ADJUSTMENT"
    raise FIR12Error("INVALID_LIFECYCLE_RECORD","RUNTIME","unsupported FIR/1.2 lifecycle record type")
@dataclass
class LifecycleState:
    status:str="ACTIVE"
    coupon_memory:RationalAmount|None=None
    coupon_memory_record:CouponMemoryBalance|None=None
    accruals:dict[str,RationalAmount]=field(default_factory=dict)
    completed_coupon_periods:set[str]=field(default_factory=set)
    records:list[FIR12Record]=field(default_factory=list)
    memory_balances:list[CouponMemoryBalance]=field(default_factory=list)
    processed_event_hashes:dict[str,str]=field(default_factory=dict)
    producer_sequences:dict[tuple[str,str,str,str],int]=field(default_factory=dict)
    transition_trace:list[dict[str,Any]]=field(default_factory=list)
    superseded_event_ids:set[str]=field(default_factory=set)
    superseded_record_ids:set[str]=field(default_factory=set)
    superseded_records:list[FIR12Record]=field(default_factory=list)
    superseded_memory_balances:list[CouponMemoryBalance]=field(default_factory=list)
    provenance_graph:ProvenanceGraph=field(default_factory=ProvenanceGraph)
    def snapshot(self)->dict[str,Any]:
        return {"status":self.status,"coupon_memory":self.coupon_memory.to_dict() if self.coupon_memory else None,
          "coupon_memory_record_hash":self.coupon_memory_record.record_hash if self.coupon_memory_record else None,
          "accruals":{k:v.to_dict() for k,v in sorted(self.accruals.items())},
          "completed_coupon_periods":sorted(self.completed_coupon_periods),
          "record_hashes":[r.record_hash for r in self.records],"memory_balance_hashes":[r.record_hash for r in self.memory_balances],
          "processed_event_hashes":dict(sorted(self.processed_event_hashes.items())),
          "producer_sequences":{"|".join(k):v for k,v in sorted(self.producer_sequences.items())},
          "transition_trace":self.transition_trace,"superseded_event_ids":sorted(self.superseded_event_ids),
          "superseded_record_ids":sorted(self.superseded_record_ids),
          "superseded_record_hashes":[r.record_hash for r in self.superseded_records],
          "superseded_memory_hashes":[r.record_hash for r in self.superseded_memory_balances],
          "provenance_graph_hash":self.provenance_graph.content_hash,"provenance_graph":self.provenance_graph.to_dict()}
@dataclass(frozen=True)
class RuntimeResult:
    state:LifecycleState
    ordered_event_ids:tuple[str,...]
    state_hash:str
    set_versions:dict[str,str]
    profile_id:str
    profile_hash:str
    cca_id:str
    cca_hash:str
class FIR12Runtime:
    def __init__(self,*,cca:CompiledContractArtifact,profile:ExecutionProfile,calendar:CalendarSnapshot,
                 currency_registry:CurrencyRegistrySnapshot,revocation:ProfileRevocation|None=None):
        cca.verify();profile.verify(calendar,currency_registry)
        if cca.calendar_id!=calendar.calendar_id or cca.calendar_version!=calendar.version:raise FIR12Error("CALENDAR_VERSION_MISMATCH","RUNTIME","CCA calendar differs from profile calendar")
        if cca.currency not in profile.settlement_precision:raise FIR12Error("UNSUPPORTED_CURRENCY","RUNTIME","profile has no settlement precision for CCA currency")
        if cca.rule_sections["coupon_eligibility"].get("settlement_precision")!=profile.settlement_precision[cca.currency]:
            raise FIR12Error("INVALID_PROFILE","RUNTIME","PSL/1.1 settlement precision differs from pinned currency registry/profile")
        if revocation:revocation.verify(profile)
        self.cca,self.profile,self.calendar,self.currency_registry,self.revocation=cca,profile,calendar,currency_registry,revocation
        self._check_amount_limits(RationalAmount.parse(cca.notional),input_value=True)
        self._check_amount_limits(RationalAmount.parse(cca.annual_rate),input_value=True)
    def calculate_accrual(self,start:str,end:str,convention:str|None=None)->RationalAmount:
        start_date,end_date=date.fromisoformat(start),date.fromisoformat(end)
        if start_date>=end_date:raise FIR12Error("INVALID_ACCRUAL_PERIOD","RUNTIME","accrual interval must be positive and [start,end)")
        convention=convention or self.cca.day_count_convention
        if convention!=self.cca.day_count_convention:raise FIR12Error("UNSUPPORTED_DAY_COUNT_CONVENTION","RUNTIME","event day-count differs from immutable CCA")
        if convention not in self.profile.day_count_conventions or convention not in {"ACT/360","ACT/365F"}:
            raise FIR12Error("UNSUPPORTED_DAY_COUNT_CONVENTION","RUNTIME","day-count convention is not enabled by pinned profile")
        notional,rate=RationalAmount.parse(self.cca.notional),RationalAmount.parse(self.cca.annual_rate)
        if notional.currency!=self.cca.currency or rate.currency!=self.cca.currency:raise FIR12Error("CURRENCY_MISMATCH","RUNTIME","CCA rational inputs must carry product currency")
        basis=360 if convention=="ACT/360" else 365
        result=RationalAmount.from_fraction(notional.as_fraction()*rate.as_fraction()*Fraction((end_date-start_date).days,basis),self.cca.currency)
        self._check_amount_limits(result,input_value=False)
        return result
    def reduce(self,events:Iterable[EventEnvelope],initial_state:LifecycleState|None=None)->RuntimeResult:
        state=deepcopy(initial_state) if initial_state is not None else LifecycleState()
        incoming=list(events);batch_limit=self.profile.resource_limits.get("batch_events",10000)
        if len(incoming)>batch_limit or len(incoming)>self.profile.resource_limits.get("ordering_buffer",10000):
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","EVENT","batch exceeds profile batch or ordering-buffer limit")
        for event in incoming:
            key=(event.producer_namespace,event.producer_id,event.contract_id,event.stream_id)
            delta=event.producer_sequence-state.producer_sequences.get(key,0)
            if delta>self.profile.resource_limits.get("producer_sequence_window",100000):
                raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","EVENT","producer sequence window exceeds profile limit")
        from finkernel.fir.v1_2.canonicalizer import canonical_bytes
        for event in incoming:
            if len(canonical_bytes(event.payload))>self.profile.resource_limits.get("event_payload_bytes",786432):
                raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","EVENT","event payload exceeds profile byte limit")
            if len(canonical_bytes(event.to_dict()))>self.profile.resource_limits.get("event_envelope_bytes",1048576):
                raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","EVENT","event envelope exceeds profile byte limit")
        group_policy=self.cca.rule_sections["observation_schedule"].get("same_observation_group_policy")
        ordered,next_sequences,_seen=validate_and_order_events(incoming,state.producer_sequences,state.processed_event_hashes,group_policy)
        for event in ordered:self._validate_binding(event)
        ordered_ids={event.event_id for event in ordered}
        superseded_targets=set()
        for correction in (event for event in ordered if event.event_type=="CORRECTION"):
            target=correction.payload["target_event_id"]
            if target in state.processed_event_hashes and target not in ordered_ids:
                raise FIR12Error("REPLAY_REQUIRED","RUNTIME","correction targets previously reduced history; replay the complete event history")
            if target not in ordered_ids and target not in state.processed_event_hashes:
                raise FIR12Error("CORRECTION_TARGET_NOT_FOUND","RUNTIME","correction target is absent from batch and processed history")
            if correction.payload["action"]=="SUPERSEDE":
                replacement=correction.payload["replacement_event_id"]
                if replacement not in ordered_ids and replacement not in state.processed_event_hashes:
                    raise FIR12Error("CORRECTION_REPLACEMENT_NOT_FOUND","RUNTIME","replacement event is absent from batch and processed history")
                superseded_targets.add(target)
        working=deepcopy(state);self._seed_provenance(working)
        try:
            for event in ordered:
                record_count=len(working.records);memory_count=len(working.memory_balances)
                if event.event_id in superseded_targets:
                    working.transition_trace.append({"event_id":event.event_id,"transition":"SUPERSEDED_EVENT_IGNORED"})
                else:self._apply(working,event)
                self._add_event_provenance(working,event,record_count,memory_count)
                working.processed_event_hashes[event.event_id]=event.event_hash
            working.producer_sequences=next_sequences
        except FIR12Error:raise
        except Exception as exc:raise FIR12Error("INVALID_LIFECYCLE_TRANSITION","RUNTIME","event reduction failed atomically",{"reason":str(exc)}) from exc
        state_hash=domain_hash("FK-RUNTIME-STATE/1.2",working.snapshot())
        return RuntimeResult(working,tuple(e.event_id for e in ordered),state_hash,SET_12,
          self.profile.profile_id,self.profile.profile_hash,self.cca.cca_id,self.cca.content_hash)
    def assert_segment_profile(self,start:str,end:str)->None:
        self.profile.assert_effective_range(start,end,self.revocation)
    def replay(self,events:Iterable[EventEnvelope],previous_result:RuntimeResult|None=None)->RuntimeResult:
        """Rebuild a complete logical history; prior immutable outputs are retained as superseded evidence."""
        values=list(events)
        if len(values)>self.profile.resource_limits.get("replay_suffix",100000):
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","RUNTIME","replay suffix exceeds profile limit")
        result=self.reduce(values,LifecycleState())
        if previous_result is None:return result
        state=result.state
        new_hashes={record.record_hash for record in state.records}
        for old in previous_result.state.records:
            if old.record_hash in new_hashes:continue
            state.superseded_record_ids.add(old.record_id);state.superseded_records.append(old)
            old_node,old_type=_record_node(old)
            if old_node not in state.provenance_graph.nodes:
                state.provenance_graph.add_node(old_node,old_type,{"record_hash":old.record_hash,"record_type":old.record_type,"superseded":True})
            candidates=[new for new in state.records if new.record_type==old.record_type
                and new.fields.get("reason")==old.fields.get("reason")
                and new.fields.get("coupon_period_id")==old.fields.get("coupon_period_id")
                and new.fields.get("lifecycle_cause")==old.fields.get("lifecycle_cause")
                and new.fields.get("disposition_action")==old.fields.get("disposition_action")]
            for new in candidates:
                new_node,_=_record_node(new)
                state.provenance_graph.add_edge("SUPERSEDES",new_node,old_node)
            state.transition_trace.append({"transition":"OUTPUT_SUPERSEDED","original_record_id":old.record_id,
                "replacement_record_ids":[item.record_id for item in candidates]})
        new_memory_hashes={record.record_hash for record in state.memory_balances}
        for old in previous_result.state.memory_balances:
            if old.record_hash not in new_memory_hashes:
                state.superseded_memory_balances.append(old)
                state.superseded_record_ids.add(old.balance_id)
                old_node="memory-balance:"+old.balance_id
                if old_node not in state.provenance_graph.nodes:
                    state.provenance_graph.add_node(old_node,"COUPON_MEMORY_BALANCE",{"record_hash":old.record_hash,"superseded":True})
                for new in state.memory_balances:
                    if new.currency==old.currency:
                        state.provenance_graph.add_edge("SUPERSEDES","memory-balance:"+new.balance_id,old_node)
        state_hash=domain_hash("FK-RUNTIME-STATE/1.2",state.snapshot())
        return RuntimeResult(state,result.ordered_event_ids,state_hash,result.set_versions,result.profile_id,
            result.profile_hash,result.cca_id,result.cca_hash)
    def _seed_provenance(self,state:LifecycleState)->None:
        graph=state.provenance_graph
        source="contract:"+self.cca.source_contract_id;cca="cca:"+self.cca.cca_id
        profile="profile:"+self.profile.profile_id;calendar="calendar:"+self.calendar.calendar_id+"@"+self.calendar.version
        registry="currency-registry:"+self.currency_registry.registry_id+"@"+self.currency_registry.version
        graph.add_node(source,"SOURCE_CONTRACT",{"contract_hash":self.cca.source_contract_hash})
        graph.add_node(cca,"CCA",{"cca_hash":self.cca.content_hash})
        graph.add_node(profile,"EXECUTION_PROFILE",{"profile_hash":self.profile.profile_hash})
        graph.add_node(calendar,"CALENDAR_SNAPSHOT",{"calendar_hash":self.calendar.content_hash})
        graph.add_node(registry,"CURRENCY_REGISTRY",{"registry_hash":self.currency_registry.content_hash})
        graph.add_edge("COMPILED_FROM",source,cca)
    def _add_event_provenance(self,state:LifecycleState,event:EventEnvelope,record_count:int,memory_count:int)->None:
        graph=state.provenance_graph;event_node="event:"+event.event_id
        graph.add_node(event_node,"FK_EVENT",{"event_hash":event.event_hash,"event_type":event.event_type,"effective_date":event.effective_date})
        graph.add_edge("USES_PROFILE","profile:"+self.profile.profile_id,event_node)
        transition=state.transition_trace[-1].get("transition",event.event_type) if state.transition_trace else event.event_type
        transition_node="transition:"+event.event_id
        graph.add_node(transition_node,"LIFECYCLE_TRANSITION",{"event_id":event.event_id,"transition":transition})
        graph.add_edge("TRIGGERS",event_node,transition_node)
        if event.event_type=="CONTRACT_OBSERVATION":
            obs="observation:"+str(event.payload["observation_id"])
            graph.add_node(obs,"SOURCE_OBSERVATION",{"source_hash":event.payload["source_hash"],"event_id":event.event_id})
            graph.add_edge("OBSERVED_BY",obs,event_node)
        if event.event_type=="COUPON_EVALUATION_INPUT":
            period=event.payload["coupon_period_id"];accrual="accrual:"+period;amount=state.accruals[period]
            graph.add_node(accrual,"ACCRUAL_COMPONENT",{"exact_amount":amount.to_dict(),"start":event.payload["accrual_start"],
              "end":event.payload["accrual_end"],"day_count":event.payload["day_count_convention"],
              "notional":self.cca.notional,"annual_rate":self.cca.annual_rate})
            graph.add_edge("ACCRUED_FROM","event:"+event.payload["observation_event_id"],accrual)
            graph.add_edge("USES_PROFILE","profile:"+self.profile.profile_id,accrual)
        for balance in state.memory_balances[memory_count:]:
            node="memory-balance:"+balance.balance_id
            graph.add_node(node,"COUPON_MEMORY_BALANCE",{"record_hash":balance.record_hash,"exact_amount":balance.exact_amount.to_dict()})
            graph.add_edge("AGGREGATES",event_node,node)
            for ref in balance.source_event_refs:
                source_event="event:"+ref["event_id"]
                if source_event in graph.nodes:graph.add_edge("AGGREGATES",source_event,node)
            period=event.payload.get("coupon_period_id") if isinstance(event.payload,dict) else None
            if period and "accrual:"+period in graph.nodes:graph.add_edge("ACCRUED_FROM","accrual:"+period,node)
            if memory_count:
                previous=state.memory_balances[memory_count-1]
                graph.add_edge("AGGREGATES","memory-balance:"+previous.balance_id,node)
        for record in state.records[record_count:]:
            node,node_type=_record_node(record)
            graph.add_node(node,node_type,{"record_hash":record.record_hash,"record_type":record.record_type,
                "reason":record.fields.get("reason"),"coupon_period_id":record.fields.get("coupon_period_id"),
                "lifecycle_cause":record.fields.get("lifecycle_cause"),
                "disposition_action":record.fields.get("disposition_action")})
            graph.add_edge("COMPILED_FROM","contract:"+self.cca.source_contract_id,node)
            graph.add_edge("USES_CCA","cca:"+self.cca.cca_id,node)
            graph.add_edge("USES_PROFILE","profile:"+self.profile.profile_id,node)
            graph.add_edge("USES_CALENDAR","calendar:"+self.calendar.calendar_id+"@"+self.calendar.version,node)
            graph.add_edge("USES_REGISTRY","currency-registry:"+self.currency_registry.registry_id+"@"+self.currency_registry.version,node)
            graph.add_edge("EMITTED_AS",event_node,node);graph.add_edge("TRIGGERS",transition_node,node)
            for ref in record.source_event_refs:
                source_event="event:"+ref["event_id"]
                if source_event in graph.nodes:graph.add_edge("ACCRUED_FROM",source_event,node)
            balance_ref=record.fields.get("source_balance_ref")
            if balance_ref:
                balance_node="memory-balance:"+balance_ref["balance_id"]
                if balance_node in graph.nodes:
                    graph.add_edge("DISPOSES" if node_type=="MATURITY_DISPOSITION" else "ROUNDED_FROM",balance_node,node)
            original_ref=record.fields.get("original_obligation_ref")
            if original_ref:
                original_node="obligation:"+original_ref["record_id"]
                if original_node not in graph.nodes:
                    original=next((item for item in state.records if item.record_id==original_ref["record_id"]),None)
                    if original:
                        original_node,original_type=_record_node(original)
                        graph.add_node(original_node,original_type,{"record_hash":original.record_hash,
                            "record_type":original.record_type,"reason":original.fields.get("reason")})
                if original_node in graph.nodes:graph.add_edge("REVERSES",node,original_node)
            if node_type=="OBLIGATION":graph.validate_obligation(node)
            elif node_type=="MATURITY_DISPOSITION":graph.validate_maturity_disposition(node)
            else:graph.validate_lifecycle_record(node)
    def _check_amount_limits(self,amount:RationalAmount,*,input_value:bool)->None:
        limit_key="numerator_input_digits" if input_value else "intermediate_digits"
        limit=self.profile.resource_limits[limit_key]
        numerator=len(amount.numerator.lstrip("-"));denominator=len(amount.denominator)
        if numerator>limit or denominator>limit:
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","FIR","rational amount exceeds profile digit limit",{"limit":limit_key,"maximum":limit})
        if input_value and denominator>self.profile.resource_limits["denominator_input_digits"]:
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","FIR","rational denominator exceeds profile digit limit")
    def _parse_amount(self,value:dict[str,str])->RationalAmount:
        amount=RationalAmount.parse(value);self._check_amount_limits(amount,input_value=True);return amount
    def _validate_binding(self,event:EventEnvelope)->None:
        if event.contract_id!=self.cca.source_contract_id or event.contract_content_hash!=self.cca.compiled_contract_hash:
            raise FIR12Error("CONTRACT_HASH_MISMATCH","RUNTIME","event contract binding differs from CCA")
        if event.profile_id!=self.profile.profile_id or event.profile_hash!=self.profile.profile_hash:
            raise FIR12Error("PROFILE_HASH_MISMATCH","RUNTIME","event profile differs from invocation")
        if event.set_versions!=SET_12:raise FIR12Error("UNSUPPORTED_VERSION_TUPLE","RUNTIME","event SET differs from runtime SET")
        self.profile.assert_effective(event.event_time,self.revocation)
    def _source_refs(self,state:LifecycleState,ids:Iterable[str],current:EventEnvelope|None=None)->tuple[dict[str,str],...]:
        refs=[]
        for event_id in ids:
            digest=state.processed_event_hashes.get(event_id)
            if current and current.event_id==event_id:digest=current.event_hash
            if not digest:raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","source event reference missing or not yet reduced",{"event_id":event_id})
            refs.append({"event_id":event_id,"event_hash":digest})
        return tuple(refs)
    def _new_memory_balance(self,state:LifecycleState,event:EventEnvelope,amount:RationalAmount,refs:tuple[dict[str,str],...])->CouponMemoryBalance:
        self._check_amount_limits(amount,input_value=False)
        prior_refs=state.coupon_memory_record.source_event_refs if state.coupon_memory_record else ()
        event_ref=({"event_id":event.event_id,"event_hash":event.event_hash},)
        combined={item["event_id"]:item for item in (*prior_refs,*refs,*event_ref)}
        source_refs=tuple(combined[key] for key in sorted(combined))
        balance_id=hashlib.sha256((event.event_hash+"|coupon-memory|"+amount.numerator+"/"+amount.denominator).encode()).hexdigest()[:32]
        root=provenance_root(contract_id=self.cca.source_contract_id,contract_hash=self.cca.compiled_contract_hash,
          cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,profile_id=self.profile.profile_id,
          profile_hash=self.profile.profile_hash,calendar_id=self.calendar.calendar_id,calendar_hash=self.calendar.content_hash,
          currency_registry_id=self.currency_registry.registry_id,currency_registry_hash=self.currency_registry.content_hash,
          source_event_refs=source_refs,record_context={"record_type":"CouponMemoryBalance","balance_id":balance_id,
            "exact_amount":amount.to_dict(),"as_of":event.effective_date})
        record=CouponMemoryBalance.create(balance_id=balance_id,contract_id=self.cca.source_contract_id,
          contract_hash=self.cca.compiled_contract_hash,cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,
          profile_id=self.profile.profile_id,profile_hash=self.profile.profile_hash,set_versions=SET_12,
          exact_amount=amount,as_of=event.effective_date,created_at=event.event_time,source_event_refs=source_refs,
          provenance_root=root)
        state.memory_balances.append(record);state.coupon_memory=amount;state.coupon_memory_record=record
        from finkernel.fir.v1_2.canonicalizer import canonical_bytes
        if len(canonical_bytes(record.to_dict()))>self.profile.resource_limits["canonical_record_bytes"]:
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","FIR","coupon memory record exceeds profile byte limit")
        return record
    def _apply(self,state:LifecycleState,event:EventEnvelope)->None:
        p=event.payload
        if state.status!="ACTIVE" and event.event_type in {"COUPON_EVALUATION_INPUT","COUPON_EVALUATION_RESULT","AUTOCALL_EVALUATION_RESULT","PRINCIPAL_MATURITY_TRIGGER"}:
            raise FIR12Error("INVALID_LIFECYCLE_TRANSITION","RUNTIME","financial event received after terminal state")
        if event.event_type=="CONTRACT_OBSERVATION":
            state.transition_trace.append({"event_id":event.event_id,"transition":"OBSERVATION_ACCEPTED"})
        elif event.event_type=="COUPON_EVALUATION_INPUT":
            if p["coupon_period_id"] in state.accruals or p["coupon_period_id"] in state.completed_coupon_periods:
                raise FIR12Error("DUPLICATE_COUPON_PERIOD","RUNTIME","coupon period already has an accrual input or result")
            self.assert_segment_profile(p["accrual_start"]+"T00:00:00Z",p["accrual_end"]+"T00:00:00Z")
            refs=self._source_refs(state,[p["observation_event_id"]],event)
            amount=self.calculate_accrual(p["accrual_start"],p["accrual_end"],p["day_count_convention"])
            state.accruals[p["coupon_period_id"]]=amount
            state.transition_trace.append({"event_id":event.event_id,"transition":"ACCRUAL_COMPUTED","exact_amount":amount.to_dict(),"source_refs":list(refs)})
        elif event.event_type=="COUPON_EVALUATION_RESULT":
            if p["rule_feature_id"] not in self.cca.feature_ids:raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","coupon result references unknown CCA feature")
            rules=self.cca.rule_sections["coupon_eligibility"];memory_enabled=rules.get("memory_enabled");memory_policy=rules.get("unpaid_coupon_policy")
            if not isinstance(memory_enabled,bool) or (memory_enabled and memory_policy!="accumulate") or (not memory_enabled and memory_policy not in {None,"forfeit"}):
                raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA coupon memory policy missing or unsupported")
            if p["coupon_period_id"] in state.completed_coupon_periods:
                raise FIR12Error("DUPLICATE_COUPON_RESULT","RUNTIME","coupon period already has a result")
            accrued=state.accruals.get(p["coupon_period_id"])
            if accrued is None:raise FIR12Error("PROVENANCE_INCOMPLETE","RUNTIME","coupon result has no preceding exact accrual input")
            refs=self._source_refs(state,p["source_observation_event_ids"],event)
            if p["eligible"]:
                amount=self._parse_amount(p["exact_coupon_amount"])
                if p["currency"]!=self.cca.currency or amount.currency!=self.cca.currency or amount.as_fraction()!=accrued.as_fraction():
                    raise FIR12Error("COUPON_AMOUNT_MISMATCH","RUNTIME","coupon result must equal exact CCA accrual")
                payable=amount.add(state.coupon_memory) if state.coupon_memory else amount
                balance=self._new_memory_balance(state,event,payable,refs)
                obligation=self._obligation("PaymentObligation",event,payable,self._rounding_mode("coupon_eligibility"),refs,
                  reason="COUPON",coupon_period_id=p["coupon_period_id"],source_balance_ref={"balance_id":balance.balance_id,"balance_hash":balance.record_hash})
                state.records.append(obligation);state.coupon_memory=None;state.coupon_memory_record=None
                state.transition_trace.append({"event_id":event.event_id,"transition":"COUPON_PAID","record_id":obligation.record_id})
            elif memory_enabled:
                pending=accrued.add(state.coupon_memory) if state.coupon_memory else accrued
                balance=self._new_memory_balance(state,event,pending,refs)
                state.transition_trace.append({"event_id":event.event_id,"transition":"COUPON_MEMORY_ACCUMULATED","balance_hash":balance.record_hash})
            else:state.transition_trace.append({"event_id":event.event_id,"transition":"COUPON_NOT_ELIGIBLE"})
            state.accruals.pop(p["coupon_period_id"],None)
            state.completed_coupon_periods.add(p["coupon_period_id"])
        elif event.event_type=="AUTOCALL_EVALUATION_RESULT":
            for feature in (p["trigger_feature_id"],p["redemption_feature_id"]):
                if feature not in self.cca.feature_ids:raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","autocall result references unknown CCA feature")
            if p["triggered"]:
                refs=self._source_refs(state,[p["observation_event_id"]],event);amount=self._parse_amount(p["exact_redemption_amount"])
                if amount.currency!=self.cca.currency:raise FIR12Error("CURRENCY_MISMATCH","RUNTIME","autocall redemption currency differs from CCA")
                principal=self._obligation("PrincipalPaymentObligation",event,amount,self._rounding_mode("autocall_priority"),refs,
                  lifecycle_cause="AUTOCALL",source_principal_ref={"contract_id":self.cca.source_contract_id,"contract_hash":self.cca.compiled_contract_hash})
                state.records.append(principal)
                self._dispose_memory(state,event,refs,self.cca.rule_sections["autocall_priority"].get("unpaid_coupon_policy"),"AUTOCALL")
                state.status="TERMINATED_AUTOCALL";state.transition_trace.append({"event_id":event.event_id,"transition":"TERMINATED_AUTOCALL","record_id":principal.record_id})
            else:state.transition_trace.append({"event_id":event.event_id,"transition":"AUTOCALL_NOT_TRIGGERED"})
        elif event.event_type=="PRINCIPAL_MATURITY_TRIGGER":
            if p["lifecycle_feature_id"] not in self.cca.feature_ids:raise FIR12Error("UNSUPPORTED_CONTRACT_FEATURE","RUNTIME","maturity trigger references unknown CCA feature")
            refs=self._source_refs(state,p["source_observation_event_ids"],event);amount=self._parse_amount(p["exact_principal_amount"])
            if amount.currency!=self.cca.currency:raise FIR12Error("CURRENCY_MISMATCH","RUNTIME","principal payment currency differs from CCA")
            principal=self._obligation("PrincipalPaymentObligation",event,amount,self._rounding_mode("maturity_disposition"),refs,
              lifecycle_cause=p["trigger_kind"],source_principal_ref={"contract_id":self.cca.source_contract_id,"contract_hash":self.cca.compiled_contract_hash})
            state.records.append(principal);self._dispose_memory(state,event,refs,self.cca.rule_sections["maturity_disposition"].get("coupon_memory_action"),"MATURITY")
            state.status="MATURED";state.transition_trace.append({"event_id":event.event_id,"transition":"MATURED","record_id":principal.record_id})
        elif event.event_type=="CORRECTION":
            if p["target_event_id"] not in state.processed_event_hashes:raise FIR12Error("CORRECTION_TARGET_NOT_FOUND","RUNTIME","correction target not in reduced history")
            if p["action"]=="SUPERSEDE":
                if p["replacement_event_id"] not in state.processed_event_hashes:raise FIR12Error("CORRECTION_REPLACEMENT_NOT_FOUND","RUNTIME","replacement event was not reduced")
                state.superseded_event_ids.add(p["target_event_id"])
            elif p["action"]=="REVERSE":
                reference=p["reversal_reference"]
                original=next((r for r in state.records if r.record_id==reference and r.record_type in {"PaymentObligation","PrincipalPaymentObligation"}),None)
                if original is None:raise FIR12Error("REVERSAL_REFERENCE_NOT_OBLIGATION","RUNTIME","REVERSE must reference an existing payment or principal obligation")
                if p["target_event_id"] not in {item["event_id"] for item in original.source_event_refs}:
                    raise FIR12Error("CORRECTION_TARGET_NOT_FOUND","RUNTIME","correction target is not part of the referenced obligation provenance")
                if any(r.record_type=="RefundObligation" and r.fields.get("original_obligation_ref",{}).get("record_id")==reference for r in state.records):
                    raise FIR12Error("DUPLICATE_REVERSAL","RUNTIME","obligation already has a refund reversal")
                original_amount=RationalAmount.parse(original.fields["exact_amount"])
                original_refs={item["event_id"]:item for item in (*original.source_event_refs,{"event_id":event.event_id,"event_hash":event.event_hash})}
                refund=self._obligation("RefundObligation",event,original_amount,original.fields["rounding_mode"],
                    tuple(original_refs[key] for key in sorted(original_refs)),reason=p["reason"],
                    original_obligation_ref={"record_id":original.record_id,"record_hash":original.record_hash})
                state.records.append(refund)
            state.transition_trace.append({"event_id":event.event_id,"transition":"CORRECTION_RECORDED","action":p["action"],"target_event_id":p["target_event_id"]})
        elif event.event_type in {"STREAM_RESET","REPLAY_CONTROL"}:
            state.transition_trace.append({"event_id":event.event_id,"transition":event.event_type})
        else:raise FIR12Error("UNKNOWN_EVENT_TYPE","RUNTIME","event family is not handled by this runtime build")
    def _dispose_memory(self,state:LifecycleState,event:EventEnvelope,refs:tuple[dict[str,str],...],
                        action:str|None,lifecycle_cause:str)->None:
        if state.coupon_memory is None:return
        if action not in {"pay_all","forfeit"}:
            raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","terminal memory disposition must be pay_all or forfeit")
        balance=state.coupon_memory_record
        if balance is None:raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","coupon memory has no immutable balance record")
        combined={item["event_id"]:item for item in (*balance.source_event_refs,*refs,{"event_id":event.event_id,"event_hash":event.event_hash})}
        memory_refs=tuple(combined[key] for key in sorted(combined))
        balance_ref={"balance_id":balance.balance_id,"balance_hash":balance.record_hash}
        amount=state.coupon_memory
        disposition_action=action.upper()
        seed="|".join((event.event_hash,"MaturityDisposition",disposition_action,lifecycle_cause,
                       amount.numerator,amount.denominator,amount.currency))
        record_id=hashlib.sha256(seed.encode()).hexdigest()[:32]
        root=provenance_root(contract_id=self.cca.source_contract_id,contract_hash=self.cca.compiled_contract_hash,
          cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,profile_id=self.profile.profile_id,
          profile_hash=self.profile.profile_hash,calendar_id=self.calendar.calendar_id,calendar_hash=self.calendar.content_hash,
          currency_registry_id=self.currency_registry.registry_id,currency_registry_hash=self.currency_registry.content_hash,
          source_event_refs=memory_refs,record_context={"record_type":"MaturityDisposition","record_id":record_id,
            "exact_amount":amount.to_dict(),"disposition_action":disposition_action,"lifecycle_cause":lifecycle_cause},
          source_balance_ref=balance_ref)
        disposition=create_maturity_disposition(record_id=record_id,contract_id=self.cca.source_contract_id,
          contract_hash=self.cca.compiled_contract_hash,cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,
          profile_id=self.profile.profile_id,profile_hash=self.profile.profile_hash,set_versions=SET_12,
          created_at=event.event_time,exact_amount=amount,disposition_action=disposition_action,
          lifecycle_cause=lifecycle_cause,source_event_refs=memory_refs,source_balance_ref=balance_ref,
          provenance_root=root)
        state.records.append(disposition)
        if action=="pay_all":
            obligation=self._obligation("PaymentObligation",event,amount,self._rounding_mode("coupon_eligibility"),memory_refs,
              reason="COUPON_MEMORY_DISPOSITION",lifecycle_cause=lifecycle_cause,source_balance_ref=balance_ref)
            state.records.append(obligation)
            state.transition_trace.append({"event_id":event.event_id,"transition":"COUPON_MEMORY_PAID",
                "disposition_record_id":disposition.record_id,"obligation_record_id":obligation.record_id})
        else:
            state.transition_trace.append({"event_id":event.event_id,"transition":"COUPON_MEMORY_FORFEITED",
                "disposition_record_id":disposition.record_id,"balance_id":balance.balance_id,
                "exact_amount":amount.to_dict()})
        state.coupon_memory=None;state.coupon_memory_record=None
    def _rounding_mode(self,section:str)->str:
        value=self.cca.rule_sections.get(section,{});mode=value.get("rounding_mode") if isinstance(value,dict) else None
        if mode not in self.profile.rounding_modes:raise FIR12Error("INVALID_COMPILED_CONTRACT","RUNTIME","CCA must select a rounding mode allowed by profile",{"section":section})
        return mode
    def _obligation(self,record_type:str,event:EventEnvelope,amount:RationalAmount,mode:str,refs:tuple[dict[str,str],...],
                    *,reason:str="",coupon_period_id:str|None=None,lifecycle_cause:str="",
                    source_principal_ref:dict[str,str]|None=None,source_balance_ref:dict[str,str]|None=None,
                    original_obligation_ref:dict[str,str]|None=None)->FIR12Record:
        if amount.currency!=self.cca.currency:raise FIR12Error("CURRENCY_MISMATCH","RUNTIME","obligation currency differs from CCA")
        self._check_amount_limits(amount,input_value=False)
        event_ref={"event_id":event.event_id,"event_hash":event.event_hash}
        combined={item["event_id"]:item for item in (*refs,event_ref)}
        source_refs=tuple(combined[key] for key in sorted(combined))
        record_seed="|".join((event.event_hash,record_type,reason,lifecycle_cause,amount.numerator,amount.denominator,amount.currency))
        record_id=hashlib.sha256(record_seed.encode()).hexdigest()[:32]
        record=create_obligation(record_type=record_type,record_id=record_id,contract_id=self.cca.source_contract_id,
          contract_hash=self.cca.compiled_contract_hash,cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,
          profile_id=self.profile.profile_id,profile_hash=self.profile.profile_hash,set_versions=SET_12,created_at=event.event_time,
          exact_amount=amount,precision=self.profile.settlement_precision[amount.currency],rounding_mode=mode,
          currency_registry_id=self.currency_registry.registry_id,currency_registry_hash=self.currency_registry.content_hash,
          source_event_refs=source_refs,source_principal_ref=source_principal_ref,source_balance_ref=source_balance_ref,
          original_obligation_ref=original_obligation_ref,lifecycle_cause=lifecycle_cause,reason=reason,coupon_period_id=coupon_period_id,
          provenance_root=provenance_root(contract_id=self.cca.source_contract_id,contract_hash=self.cca.compiled_contract_hash,
            cca_id=self.cca.cca_id,cca_hash=self.cca.content_hash,profile_id=self.profile.profile_id,
            profile_hash=self.profile.profile_hash,calendar_id=self.calendar.calendar_id,calendar_hash=self.calendar.content_hash,
            currency_registry_id=self.currency_registry.registry_id,currency_registry_hash=self.currency_registry.content_hash,
            source_event_refs=source_refs,record_context={"record_type":record_type,"record_id":record_id,
              "exact_amount":amount.to_dict(),"rounding_mode":mode,"lifecycle_cause":lifecycle_cause,"reason":reason,
              "coupon_period_id":coupon_period_id,"original_obligation_ref":original_obligation_ref},
            source_balance_ref=source_balance_ref,source_principal_ref=source_principal_ref))
        from finkernel.fir.v1_2.canonicalizer import canonical_bytes
        if len(canonical_bytes(record.to_dict()))>self.profile.resource_limits["canonical_record_bytes"]:
            raise FIR12Error("RESOURCE_LIMIT_EXCEEDED","FIR","obligation record exceeds profile byte limit")
        return record
