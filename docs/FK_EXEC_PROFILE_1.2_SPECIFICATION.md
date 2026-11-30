# FK-EXEC-PROFILE/1.2 — Execution Profile Specification

**Status:** Documentary companion; revised under FIR-1.2-ICR/1.0; separate Project Owner validation pending.  
**Version:** FK-EXEC-PROFILE/1.2 v1.0

This is a documentary companion contract to the Project Owner-accepted FIR/1.2 v1.0 specification. It is submitted for separate formal review and is not yet independently validated. The Semantic Execution Tuple (SET) is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. FK-CONFORMANCE/1.2 and FK-CONFORMANCE-CORPUS/1.2 belong only to the Conformance Evidence Tuple (CET); they are not runtime dependencies. Each invocation separately pins an immutable profile ID/hash. Initial language binding is PSL/1.1 through an explicit FK-EXEC-PROFILE/1.2. Unknown or mixed versions MUST fail closed. FIR/1.0 and FIR/1.1 remain frozen. This document authorizes no implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition. Normative keywords MUST, MUST NOT, SHOULD and MAY have their usual specification meaning.


## 1. Purpose
The execution profile is an immutable, content-addressed declaration of rules and registries required to interpret a contract and execute its deterministic lifecycle. It binds PSL/1.1 explicitly to FIR/runtime/event 1.2 and prevents environment-dependent defaults.

## 2. Required fields
A profile MUST declare profile_id, schema version and content hash; SET; supported product-language version (initially PSL/1.1); supported day-count conventions (ACT/360 and/or ACT/365F); calendar ID and immutable version; currency-registry ID, version and snapshot hash; settlement precision policy and named exceptions; permitted rounding modes; arithmetic resource limits; canonicalization/hash algorithms; event-order policy ID/version; effective period; and issuer/approval provenance.

A profile is immutable after publication. Any change creates a new ID and hash. Historical records retain the profile used at creation.

## 3. Currency and precision
The profile pins an ISO 4217 registry snapshot by version and content hash. Unknown currency fails. Each permitted currency's settlement precision is explicit and defaults to the registry minor-unit precision. An exception requires a named versioned settlement profile, rationale, scope, effective period and authority; provider defaults MUST NOT be inferred. Precision is an integer 0 through 9. Unsupported combinations fail before an obligation is emitted.

## 4. Calendar and day count
Only ACT/360 and ACT/365F are permitted. Calendar implementation and immutable version are identified. Date intervals use start-inclusive/end-exclusive semantics. 30/360 variants are unsupported and MUST NOT be substituted or approximated.

## 5. Rounding
Profile enumerates allowed modes from half_even, half_up and toward_zero. Each obligation still records the actual mode. The profile cannot alter FIR/1.2 rounding algorithms. Quantization occurs once at obligation creation; residuals are recorded and never implicitly carried.

## 6. Version dispatch
Profile binds one exact complete tuple. Runtime compares every component. Profile cannot authorize fallback to FIR/1.1, implicit migration, mixed-version interpretation or rehashing historical records. Future PSL versions require a separately versioned profile and compatibility assessment.

## 7. Resource policy
Effective arithmetic and payload limits MUST be declared and MUST NOT exceed FIR/1.2 hard limits. Stricter local limits are permitted and disclosed. Exceeding limits fails before partial state mutation. Approximate arithmetic fallback is prohibited.

## 8. Validation and provenance
A profile is valid only when referenced calendar, currency registry, event-order policy and tuple are available and hash-verified. Every runtime result and obligation carries profile ID/hash. Missing, expired, unknown or mismatched profile fails closed.

## 9. Governance boundary
A profile is a technical declaration, not Project Owner authorization to implement, deploy, persist externally or execute settlement. Creation, approval, effective dating, revocation and replacement remain governed operations.

**Disposition:** Companion contract prepared; separate Project Owner validation required. No implementation or runtime activation authorized.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
