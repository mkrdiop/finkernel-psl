"""Content-addressed provenance graph for FIR/1.2 lifecycle evidence."""
from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any
from .errors import FIR12Error
from .hashing import domain_hash
NODE_TYPES={"SOURCE_CONTRACT","CCA","SOURCE_OBSERVATION","FK_EVENT","EXECUTION_PROFILE","CALENDAR_SNAPSHOT",
 "CURRENCY_REGISTRY","ACCRUAL_COMPONENT","COUPON_MEMORY_BALANCE","LIFECYCLE_TRANSITION","OBLIGATION",
 "MATURITY_DISPOSITION","ADJUSTMENT","CORRECTION"}
EDGE_TYPES={"COMPILED_FROM","OBSERVED_BY","EMITTED_AS","USES_PROFILE","USES_CALENDAR","USES_REGISTRY","ACCRUED_FROM",
 "AGGREGATES","TRIGGERS","ROUNDED_FROM","SUPERSEDES","REVERSES","USES_CCA","DISPOSES"}

def provenance_root(*,contract_id:str,contract_hash:str,cca_id:str,cca_hash:str,profile_id:str,profile_hash:str,
                    calendar_id:str,calendar_hash:str,currency_registry_id:str,currency_registry_hash:str,
                    source_event_refs:tuple[dict[str,str],...],record_context:dict[str,Any],
                    source_balance_ref:dict[str,str]|None=None,source_principal_ref:dict[str,str]|None=None)->str:
    body={"contract_id":contract_id,"contract_hash":contract_hash,"cca_id":cca_id,"cca_hash":cca_hash,
      "profile_id":profile_id,"profile_hash":profile_hash,"calendar_id":calendar_id,"calendar_hash":calendar_hash,
      "currency_registry_id":currency_registry_id,"currency_registry_hash":currency_registry_hash,
      "source_event_refs":list(source_event_refs),"record_context":record_context,
      "source_balance_ref":source_balance_ref,"source_principal_ref":source_principal_ref}
    return domain_hash("FK-PROVENANCE-ROOT/1.2",body)
@dataclass(frozen=True)
class ProvenanceNode:
    node_id:str; node_type:str; schema_version:str; content_hash:str; attributes:dict[str,Any]
@dataclass(frozen=True)
class ProvenanceEdge:
    edge_id:str; edge_type:str; from_node_id:str; to_node_id:str
@dataclass
class ProvenanceGraph:
    nodes:dict[str,ProvenanceNode]=field(default_factory=dict)
    edges:dict[str,ProvenanceEdge]=field(default_factory=dict)
    def add_node(self,node_id:str,node_type:str,attributes:dict[str,Any],schema_version:str="FK-PROVENANCE/1.2")->ProvenanceNode:
        if node_type not in NODE_TYPES:raise FIR12Error("PROVENANCE_NODE_TYPE_INVALID","PROVENANCE","unknown provenance node type")
        body={"node_id":node_id,"node_type":node_type,"schema_version":schema_version,"attributes":attributes}
        node=ProvenanceNode(node_id,node_type,schema_version,domain_hash("FK-PROVENANCE-NODE/1.2",body),attributes)
        prior=self.nodes.get(node_id)
        if prior and prior!=node:raise FIR12Error("PROVENANCE_ID_CONFLICT","PROVENANCE","immutable provenance node ID reused with changed content")
        self.nodes[node_id]=node;return node
    def add_edge(self,edge_type:str,from_node_id:str,to_node_id:str)->ProvenanceEdge:
        if edge_type not in EDGE_TYPES:raise FIR12Error("PROVENANCE_EDGE_TYPE_INVALID","PROVENANCE","unknown provenance edge type")
        if from_node_id not in self.nodes or to_node_id not in self.nodes:raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","edge endpoint does not exist")
        edge_id=domain_hash("FK-PROVENANCE-EDGE/1.2",{"edge_type":edge_type,"from":from_node_id,"to":to_node_id})
        edge=ProvenanceEdge(edge_id,edge_type,from_node_id,to_node_id);self.edges[edge_id]=edge;return edge
    def validate_lifecycle_record(self,record_node_id:str)->set[str]:
        record=self.nodes.get(record_node_id)
        if record is None or record.node_type not in {"OBLIGATION","MATURITY_DISPOSITION","ADJUSTMENT"}:
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","lifecycle record provenance node is missing")
        incoming=[e for e in self.edges.values() if e.to_node_id==record_node_id]
        present={self.nodes[e.from_node_id].node_type for e in incoming}
        required={"SOURCE_CONTRACT","CCA","FK_EVENT","EXECUTION_PROFILE","CALENDAR_SNAPSHOT","CURRENCY_REGISTRY","LIFECYCLE_TRANSITION"}
        if not required.issubset(present):
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","lifecycle record provenance graph lacks required source edges",{"missing":sorted(required-present)})
        return present
    def validate_obligation(self,obligation_node_id:str)->None:
        obligation=self.nodes.get(obligation_node_id)
        if obligation is None or obligation.node_type!="OBLIGATION":
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","obligation provenance node is missing")
        present=self.validate_lifecycle_record(obligation_node_id)
        if obligation.attributes.get("reason") in {"COUPON","COUPON_MEMORY_DISPOSITION"} and "COUPON_MEMORY_BALANCE" not in present:
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","coupon payment lacks its accrual/memory balance source edge")
    def validate_maturity_disposition(self,node_id:str)->None:
        disposition=self.nodes.get(node_id)
        if disposition is None or disposition.node_type!="MATURITY_DISPOSITION":
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","maturity disposition provenance node is missing")
        present=self.validate_lifecycle_record(node_id)
        if "COUPON_MEMORY_BALANCE" not in present:
            raise FIR12Error("PROVENANCE_INCOMPLETE","PROVENANCE","maturity disposition lacks source coupon-memory balance")
    def to_dict(self)->dict[str,Any]:
        return {"nodes":[{"node_id":n.node_id,"node_type":n.node_type,"schema_version":n.schema_version,"content_hash":n.content_hash,"attributes":n.attributes}
                         for n in sorted(self.nodes.values(),key=lambda x:x.node_id)],
                "edges":[{"edge_id":e.edge_id,"edge_type":e.edge_type,"from_node_id":e.from_node_id,"to_node_id":e.to_node_id}
                         for e in sorted(self.edges.values(),key=lambda x:x.edge_id)]}
    @property
    def content_hash(self)->str:return domain_hash("FK-PROVENANCE-GRAPH/1.2",self.to_dict())
