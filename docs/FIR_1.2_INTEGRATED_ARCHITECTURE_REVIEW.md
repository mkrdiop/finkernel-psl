# FIR/1.2 — Integrated Architecture Review of Companion Contracts

**Review status:** Documentary architecture review completed; validation recommendation: **NOT READY for formal validation as a coherent contract set**.  
**Review scope:** FIR/1.2 normative specification and five companion documents on `fir-1.2/documentary-design`.  
**Review date:** 2026-11-30.  
**Authorization boundary:** Documentary review only. No source code or tests were changed or executed. This report does not authorize implementation, test implementation/execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition.

## 1. Executive conclusion

The five companion documents are directionally consistent with the accepted FIR/1.2 design: exact rational monetary state, one explicit quantization boundary, immutable typed obligations, fail-closed version dispatch, deterministic replay, and separation from external persistence/settlement.

However, the set is not yet sufficiently closed to support implementation without material design choices being made by implementers. There are **four blocking architecture issues** and several high-priority interface/specification gaps. The recommendation is to defer formal validation of the companion set until these are resolved in documentary revisions and the normative FIR/1.2 document is reconciled.

No implementation work is recommended at this stage.

## 2. Blocking findings

### B-01 — Runtime version tuple includes a non-runtime conformance-plan version

**Documents:** FIR/1.2 §§3.1, FK-RUNTIME §§2/6, FK-EXEC-PROFILE §§2/6, FK-CONFORMANCE §1.

The complete tuple currently includes FK-CONFORMANCE/1.2 and the runtime/profile documents require that complete tuple for execution. Conformance is a verification specification, not a semantic runtime dependency. Requiring a conformance-plan version to execute a financial contract couples production behavior to test-governance documentation and creates unnecessary compatibility churn.

**Required resolution:** Define two explicit tuples:
- a **semantic execution tuple** containing FIR, canonicalization, runtime, event, and execution-profile versions;
- a **conformance evidence tuple** that adds the conformance specification and corpus versions to a test report only.

Clarify whether FK-EXEC-PROFILE is itself part of the runtime tuple or the profile is an external pinned input; avoid self-referential or duplicate profile version declarations. Reconcile the parent FIR specification and all companions consistently.

### B-02 — Event ordering is required but no executable ordering contract is defined

**Documents:** FK-EVENT §§4–5, FK-RUNTIME §§2/4/6, FK-EXEC-PROFILE §§2/6.

The event contract requires a deterministic total order across producer streams, but leaves ordering keys and tie-break rules to future event-family/profile declarations. The runtime requires an ordered sequence but does not define how it is constructed. The profile requires an ordering-policy identifier/version but does not define that policy's data model, canonical form, or resolution algorithm.

This leaves a core lifecycle semantic underdetermined: two conforming implementations could order the same events differently or disagree on whether a sequence gap blocks processing.

**Required resolution:** Specify a versioned ordering policy contract: event-time/effective-date precedence, producer sequence scope, contract observation sequence, event-family priority, deterministic tie-break key, late-arrival behavior, gap handling, duplicate handling, and the exact conditions for EVENT_ORDER_AMBIGUOUS versus a pending/incomplete stream. Provide vectors for cross-producer ties and out-of-order arrival.

### B-03 — Event canonicalization and event hash construction are incomplete

**Documents:** FIR/1.2 §9.3, FIR-C14N §§5–7, FK-EVENT §§2–3/8.

FIR-C14N defines the FIR record hash domain and states that event hashes use a separate domain. FK-EVENT requires an event hash with a dedicated domain but does not specify the exact prefix bytes, byte concatenation, canonical event representation, hash-field exclusion, or golden vectors. The canonicalization contract's vectors are primarily described as FIR records, not event envelopes.

**Required resolution:** Define event canonicalization and hash construction normatively, including exact domain string and delimiter, canonical event envelope bytes, self-hash exclusion, referenced payload handling, event schema version binding, and golden vectors. Clarify whether event payloads use FIR-C14N/1.2's JSON rules or a separately named event canonicalization profile.

### B-04 — Normative status metadata inside FIR/1.2 is contradictory

**Document:** FIR/1.2 normative specification header and §§1/13.

The header says **ACCEPTED — Project Owner formal documentary validation**, but the specification version line says “proposed normative baseline; not yet approved”; §1 says it becomes authoritative only after explicit validation; later disposition language also retains proposal wording.

**Required resolution:** Reconcile the document's status and authority language to state one consistent position: formally accepted as the documentary normative baseline, while implementation remains unauthorized. This is a governance/document-integrity correction, not a change to the accepted economic semantics.

## 3. High-priority interface and completeness findings

### H-01 — Runtime-to-PSL interface is not specified

FK-RUNTIME says it applies PSL contractual eligibility, barrier, autocall priority and maturity rules without changing economics, but does not define the exact input interface from the PSL/1.1 compiler or the semantic artifact passed into the reducer. Define the compiled-contract representation, required fields, version/hash binding, supported feature declaration, and behavior for unsupported or ambiguous features. Otherwise the runtime implementer must infer the contract/runtime boundary.

### H-02 — Event payload schemas and numeric semantics are deferred

FK-EVENT lists broad event families but does not define concrete payload schemas, required/optional fields, units, numeric encodings, validation ranges, or event-family-specific state transitions. In particular, market observations may be prices, levels, ratios or monetary values; the rule “monetary inputs are parsed exactly” does not define representation for all numeric inputs. Provide normative event-family schemas and exact numeric semantics.

### H-03 — Event identity and sequence scope need precision

“Globally unique event_id” and producer_sequence are not scoped to a producer identity, tenant, contract or stream. Define the uniqueness namespace, producer stream key, sequence initialization/reset policy, gap semantics, and retention/deduplication scope. Clarify how a logical idempotency guarantee is maintained when external durable storage is explicitly out of scope.

### H-04 — Execution profile contains unresolved registry/calendar interfaces

The profile pins ISO 4217 registry snapshots and calendars by IDs/versions/hashes, but no registry manifest format, calendar interface, business-day semantics, or source-of-truth rules are specified. Clarify the difference between a calendar used for business-day scheduling and the actual calendar-day count used by ACT/360 and ACT/365F. Define immutable snapshot artifacts and their canonical hashes.

### H-05 — Resource limits are not fully composable

FIR/1.2 defines rational digit and canonical-record-size limits. The profile refers to payload limits and event-order policy limits that are not defined in the parent specification. Define event payload maximum, event batch/stream bounds, event count/order buffer limits, replay limits and deterministic typed failures, or remove references to undefined hard limits.

### H-06 — Obligation record field schemas are not fully aligned

FIR/1.2 specifies detailed fields for PaymentObligation and RefundObligation, but PrincipalPaymentObligation has a shorter description. FK-RUNTIME says all three have the same field set, while the canonicalization and conformance contracts require each obligation family to have vectors. Define a common obligation envelope plus type-specific required fields, including principal source balance/notional, maturity/autocall cause, settlement profile, precision, rounding mode, and rounding difference. Explicitly state whether every principal obligation has the exact/settlement/difference triad.

### H-07 — Profile effective dating and revocation semantics are incomplete

FK-EXEC-PROFILE requires effective period, approval provenance, revocation and replacement, but does not specify selection rules for a contract spanning profile boundaries, revocation's prospective/retroactive effect, or whether a historical profile remains valid for replay. Define immutable profile lifecycle semantics and fail-closed behavior.

### H-08 — Provenance requirements are not yet a complete trace graph

The documents name contract/event/profile/calendar/registry hashes and predecessor references, but do not define stable identifiers, edge types, required parent-child relations, source observation provenance, or how exact accrual components are represented in the trace. Define a minimum provenance graph schema and conformance vectors so that the “claim/result to source input” path is mechanically reconstructible.

### H-09 — Conformance plan lacks a versioned corpus contract and concrete vector inventory

FK-CONFORMANCE lists categories but not a normative corpus manifest, vector naming/versioning, expected outputs for lifecycle scenarios, or how a vector binds to the full source tuple. Define a corpus manifest with immutable IDs/hashes, expected canonical bytes/digests, exact rational state snapshots, event order, expected emitted records and typed errors. Distinguish normative golden vectors from illustrative examples.

### H-10 — Error taxonomy is not unified across layers

The documents use overlapping but non-identical error names (for example, generic unsupported tuple/profile, event order ambiguity, resource-limit and canonicalization failures). Define a shared error envelope: stable code, layer, field/path, retryability, deterministic context, and whether state transition was committed. Provide one registry of codes and map each layer's conditions to it.

## 4. Responsibility separation assessment

The conceptual separation is sound but needs stronger interface definitions:

| Concern | Intended owner | Review |
|---|---|---|
| Rational monetary model and obligation semantics | FIR/1.2 | Good conceptual ownership; some field schemas incomplete |
| Canonical record bytes and record hashes | FIR-C14N/1.2 | Mostly aligned; event hashing not closed |
| Event identity, payload, order and replay identity | FK-EVENT/1.2 | Ownership is appropriate; ordering and payload schemas incomplete |
| Lifecycle calculation and reduction | FK-RUNTIME/1.2 | Appropriate; PSL compiled-input interface and ordering dependency incomplete |
| Immutable version/registry/calendar policy | FK-EXEC-PROFILE/1.2 | Appropriate; external artifacts and lifecycle semantics incomplete |
| Evidence and conformance acceptance | FK-CONFORMANCE/1.2 | Appropriate; tuple boundary and corpus definition need correction |

No single companion should own the same semantic rule independently. FIR owns monetary meaning; C14N owns byte encoding; EVENT owns event identity and event ordering; RUNTIME consumes the ordered events and applies lifecycle semantics; EXEC-PROFILE binds immutable configuration; CONFORMANCE verifies the contracts without becoming a runtime dependency.

## 5. Areas found coherent

The review found the following aligned across the documents:
- exact rational arithmetic and prohibition of float/finite-precision Decimal in the monetary path;
- ACT/360 and ACT/365F only, with [start_date, end_date) interval semantics;
- no implicit substitution for unsupported day-count conventions;
- one quantization boundary at obligation creation;
- explicit settlement precision and rounding mode;
- positive typed payment/refund/principal obligations and separate signed adjustments;
- no implicit residual carry;
- immutable records and correction by linked new records;
- fail-closed handling of unknown/mixed versions;
- FIR/1.0 and FIR/1.1 isolation;
- no claim of external persistence, actual settlement execution or production readiness;
- no implementation or test execution authorized by documentary preparation.

## 6. Recommended correction sequence

1. Correct FIR/1.2 status/authority metadata and decide the semantic execution tuple versus conformance evidence tuple.
2. Complete FK-EVENT ordering policy and event envelope/payload schemas.
3. Complete event canonicalization/hash construction and vectors.
4. Specify the PSL/1.1 compiled-contract-to-runtime interface.
5. Complete execution-profile registry/calendar artifacts, effective dating and resource bounds.
6. Align obligation record schemas, provenance graph and shared error registry.
7. Define the conformance corpus manifest and concrete golden/lifecycle vectors.
8. Perform a second integrated review against the revised documents before seeking formal validation.

## 7. Recommendation to the Project Owner

**Defer formal validation of the five companion contracts as a set.** The accepted FIR/1.2 economic and rational representation decisions remain the governing documentary baseline. The findings above call for clarification and completion of companion interfaces; they do not authorize changing accepted monetary semantics.

This review is complete as a documentary assessment only. No implementation, test implementation or test execution has been performed or authorized.
