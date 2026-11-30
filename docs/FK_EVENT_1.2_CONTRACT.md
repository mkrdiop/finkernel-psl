# FK-EVENT/1.2 — Financial Event Envelope and Ordering Contract

**Status:** Documentary companion; revised under FIR-1.2-ICR/1.0; separate Project Owner validation pending.  
**Version:** FK-EVENT/1.2 v1.0

This is a documentary companion contract to the Project Owner-accepted FIR/1.2 v1.0 specification. It is submitted for separate formal review and is not yet independently validated. The Semantic Execution Tuple (SET) is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. FK-CONFORMANCE/1.2 and FK-CONFORMANCE-CORPUS/1.2 belong only to the Conformance Evidence Tuple (CET); they are not runtime dependencies. Each invocation separately pins an immutable profile ID/hash. Initial language binding is PSL/1.1 through an explicit FK-EXEC-PROFILE/1.2. Unknown or mixed versions MUST fail closed. FIR/1.0 and FIR/1.1 remain frozen. This document authorizes no implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition. Normative keywords MUST, MUST NOT, SHOULD and MAY have their usual specification meaning.


## 1. Purpose
Defines immutable event envelope, identity, ordering, replay and provenance rules consumed by FK-RUNTIME/1.2. Events represent facts or explicitly typed instructions; an event MUST NOT be treated as authorization to execute an external transfer.

## 2. Required envelope
Each event MUST contain event_id, event_type, event_schema_version, contract_id, contract_content_hash, event_time, effective_date, producer_id, producer_sequence, correlation_id and causation_id where applicable, schema-valid payload, SET, execution_profile_id/hash, provenance and integrity hash.

event_time records when produced/observed and MUST be UTC RFC 3339. effective_date is a contract-calendar date and MUST be represented as an ISO 8601 date. Timestamp precision MUST be fixed by the event schema. Neither field may be inferred from transport arrival time or host timezone.

## 3. Identity and immutability
An event_id identifies one immutable content. Reuse with different canonical content MUST fail EVENT_ID_CONTENT_CONFLICT. Corrections use a new event with explicit supersedes/reverses references. Events MUST NOT be edited in place. Event hashes use a dedicated FK-EVENT/1.2 domain and MUST NOT be confused with FIR record or contract hashes.

## 4. Ordering
Within a producer stream, producer_sequence MUST increase strictly without silent reuse. Across streams, financially relevant events MUST have contract-defined ordering metadata sufficient to establish deterministic total order. Arrival order alone MUST NOT define financial order. Ordering keys and tie-break rules MUST be declared by event family/profile. Ambiguous order MUST fail EVENT_ORDER_AMBIGUOUS.

## 5. Late events and effective dates
Late events retain original event_time and effective_date. Runtime replay is permitted only under explicit replay semantics and MUST NOT silently rewrite previously emitted records. Superseding outputs are new traceable records. Calendar identity/version accompanies date-dependent events. Invalid dates or calendar mismatch fail.

## 6. Initial event families
The taxonomy MUST include versioned families for contractual observation received; coupon accrual/observation evaluation input; autocall evaluation input/result where modeled as event; principal/maturity lifecycle trigger; correction/reversal/supersession; and replay/control metadata without direct monetary effect.

Each family defines required payload, units, exact numeric representation, validation, ordering key and permitted transitions. Market observations preserve source, timestamp, instrument/underlying identity, value and quality metadata. Monetary inputs are parsed exactly.

A reported settlement status is evidence about an external process only. It MUST NOT trigger a transfer or prove settlement without a separately governed evidence-verification contract.

## 7. Idempotence
Reprocessing same event_id and same hash is a no-op for financial effects. Same ID with different hash fails. Deduplication occurs before lifecycle effects. This logical rule does not specify an external durable store or cross-instance durability.

## 8. Error taxonomy
At minimum: INVALID_EVENT_SCHEMA, UNKNOWN_EVENT_TYPE, EVENT_ID_CONTENT_CONFLICT, DUPLICATE_EVENT, PRODUCER_SEQUENCE_GAP, PRODUCER_SEQUENCE_REUSE, EVENT_ORDER_AMBIGUOUS, INVALID_EFFECTIVE_DATE, CALENDAR_VERSION_MISMATCH, CONTRACT_HASH_MISMATCH and UNSUPPORTED_VERSION_TUPLE.

**Disposition:** Companion contract prepared; separate Project Owner validation required. No implementation, external persistence or settlement execution authorized.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
