# FK-RUNTIME/1.2 — Exact Financial Lifecycle Runtime Contract

**Status:** Documentary companion; revised under FIR-1.2-ICR/1.0; separate Project Owner validation pending.  
**Version:** FK-RUNTIME/1.2 v1.0

This is a documentary companion contract to the Project Owner-accepted FIR/1.2 v1.0 specification. It is submitted for separate formal review and is not yet independently validated. The Semantic Execution Tuple (SET) is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. FK-CONFORMANCE/1.2 and FK-CONFORMANCE-CORPUS/1.2 belong only to the Conformance Evidence Tuple (CET); they are not runtime dependencies. Each invocation separately pins an immutable profile ID/hash. Initial language binding is PSL/1.1 through an explicit FK-EXEC-PROFILE/1.2. Unknown or mixed versions MUST fail closed. FIR/1.0 and FIR/1.1 remain frozen. This document authorizes no implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition. Normative keywords MUST, MUST NOT, SHOULD and MAY have their usual specification meaning.


## 1. Responsibility
Defines deterministic lifecycle reduction over validated contract inputs and ordered FK-EVENT/1.2 events, emitting immutable FIR/1.2 records. It does not provide external durable persistence, payment rails, bank connectivity, settlement execution or production operations.

## 2. Inputs and outputs
Inputs MUST include the SET, compiled contract identity/hash, execution-profile identity/hash, calendar identity/version, currency-registry snapshot and ordered event sequence. Events MUST be schema-valid and uniquely identified. Outputs are typed FIR records, transition evidence and deterministic provenance traces.

The runtime MUST reject incomplete, unknown, mixed or unsupported versions and unsupported contract features before applying events. No economic or version parameter may be supplied by implicit default.

## 3. Exact state
All monetary state MUST be RationalAmount. Accrual, coupon-memory accumulation, principal accounting, adjustment and maturity calculations MUST use arbitrary-precision integer rational arithmetic. Binary floats and finite-precision Decimal arithmetic are prohibited in the exact path. Intermediate values remain exact. Only ACT/360 and ACT/365F are supported. Calendar identity/version is explicit; host locale and timezone MUST NOT affect dates.

## 4. Event reduction
For each event the reducer MUST validate identity, version, contract binding, sequence and ordering; validate event payload and effective date; compute exact accrual and coupon/memory state; apply contractual eligibility, barrier, autocall and maturity rules without changing their economics; create typed obligations only at the quantization boundary; emit immutable records with provenance; and commit the logical state transition atomically.

A failed event MUST NOT leave partially applied financial state. This is logical reducer atomicity and does not imply external durable transactions.

## 5. Obligations
PaymentObligation, RefundObligation and PrincipalPaymentObligation MUST be typed FIR/1.2 records. Each includes exact_amount, settlement_amount, rounding_difference, currency, precision, rounding mode, profile/registry references and source provenance. Quantization occurs once at obligation creation. A zero settlement projection MUST fail. Residuals MUST NOT be carried implicitly.

## 6. Determinism, idempotence and replay
Identical validated inputs, ordered events and complete tuple MUST produce byte-identical records and hashes. Re-delivery of the same event MUST NOT duplicate financial effects. Same event ID with different content MUST fail. Replay from identical initial state and event stream MUST reproduce state and output hashes and MUST NOT perform external side effects.

## 7. Failure behavior
Typed deterministic errors MUST distinguish unsupported tuple/profile, invalid event, sequence violation, ambiguous order, missing observation, calendar mismatch, arithmetic/resource limit, currency mismatch, invalid lifecycle transition, conflicting duplicate identity and settlement-rounds-to-zero. Runtime MUST fail closed, never substitute a convention or approximate.

## 8. Provenance
Each output references contract hash, profile hash, source event IDs/hashes, calendar and registry versions, runtime/event/FIR/canonicalization versions and predecessor records. An independent reviewer must be able to trace source observation through accrual and balance to obligation.

## 9. Exclusions
External persistence, settlement execution, reconciliation, production scheduling guarantees, observability/SLOs, disaster recovery, incident response, deployed access control and cutover require separate contracts and Project Owner gates.

**Disposition:** Companion contract prepared; separate Project Owner validation required. No implementation or runtime transition authorized.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
