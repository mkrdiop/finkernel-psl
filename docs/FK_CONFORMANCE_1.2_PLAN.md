# FK-CONFORMANCE/1.2 — Conformance Requirements and Test Plan

**Status:** Documentary companion; revised under FIR-1.2-ICR/1.0; separate Project Owner validation pending.  
**Version:** FK-CONFORMANCE/1.2 v1.0

This is a documentary companion contract to the Project Owner-accepted FIR/1.2 v1.0 specification. It is submitted for separate formal review and is not yet independently validated. The Semantic Execution Tuple (SET) is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. FK-CONFORMANCE/1.2 and FK-CONFORMANCE-CORPUS/1.2 belong only to the Conformance Evidence Tuple (CET); they are not runtime dependencies. Each invocation separately pins an immutable profile ID/hash. Initial language binding is PSL/1.1 through an explicit FK-EXEC-PROFILE/1.2. Unknown or mixed versions MUST fail closed. FIR/1.0 and FIR/1.1 remain frozen. This document authorizes no implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition. Normative keywords MUST, MUST NOT, SHOULD and MAY have their usual specification meaning.


## 1. Purpose
Defines evidence required to demonstrate conformance to FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. This is a test specification, not authorization to implement or execute tests.

## 2. Separate conformance dimensions
Reports MUST assess separately: schema conformance; exact arithmetic; canonicalization; event identity/order/idempotence; lifecycle behavior; profile enforcement; and compatibility/version isolation. Passing one dimension does not prove another. Overall conformance requires every mandatory dimension and vector.

## 3. Rational arithmetic
Vectors cover grammar/normalization, positive/negative/zero, gcd reduction, arithmetic identities, sign normalization, currency mismatch, division by zero and resource boundaries. Include recurring fractions 1/360 and 1/365 and repeated accumulation proving exactness independent of Decimal context.

## 4. Accrual
Vectors cover ACT/360 and ACT/365F across month/year boundaries and leap years, start-inclusive/end-exclusive intervals, exact parsing of finite decimal inputs, multi-period coupon memory and exact totals independent of operation grouping. Every 30/360 variant is rejected. Tests prove no quantization before obligation creation.

## 5. Obligations and rounding
For each mode and precision, cover below-half, exact-half and above-half; half-even parity; half-up signed semantics; toward-zero; positive/negative rounding differences; precision 0 and 9; exact amount versus settlement projection. Include payment, refund and principal obligations. Zero exact amount and positive amount rounded to zero are rejected. No residual carry.

## 6. Canonicalization
Every vector contains source record, canonical bytes (hex), domain prefix and expected SHA-256. Cover Unicode, control escapes, duplicate keys, null/absent, array and set ordering, rational normalization, numeric bounds, every obligation type and invalid float/exponent input. Cross-language implementations MUST match byte-for-byte.

## 7. Events and lifecycle
Cover unique event identity, duplicate same-content delivery, conflicting same-ID content, sequence gaps/reuse, ambiguous cross-stream order, late events, correction/reversal, replay determinism and atomic failure. Lifecycle vectors include coupon accrual/memory/payment, autocall, principal repayment and maturity disposition without altering bound contract economics.

## 8. Profile and version isolation
Reject missing/unknown/mixed tuples, unknown calendar/registry hashes, unsupported currencies/precision, rounding/day-count policies and invalid/expired profiles. Regression vectors prove FIR/1.0 and FIR/1.1 schemas, canonicalization and hashes unchanged. FIR-C14N/1.2 is never applied to historical 1.1 records.

## 9. Property and differential testing
Property tests SHOULD exercise rational identities, normalization idempotence, applicable arithmetic laws and replay invariants. At least two independent implementations or language runtimes SHOULD be compared against the same golden corpus before claiming cross-platform determinism. Compare canonical bytes, not only parsed object equality.

## 10. Evidence report
A report MUST identify source commit, implementation version, full tuple, environment, corpus version/hash, commands, test counts, failures, skipped tests and artifact links. Distinguish unit, property, integration, regression and cross-implementation results. NOT RUN is never PASS. Any waiver requires rationale, scope, owner and Project Owner approval.

## 11. Acceptance criteria
Conformance requires all mandatory schema, arithmetic, canonicalization, event, lifecycle, profile and compatibility suites passing on the same immutable source commit and tuple; no mandatory skips; byte-identical golden vectors; and independently reviewable evidence. This does not certify production readiness.

## 12. Exclusions
Production deployment qualification, durable persistence, payment-network integration, actual settlement, SLOs, disaster recovery and incident response require separate contracts and gates. This plan authorizes neither test implementation nor execution.

**Disposition:** Companion contract prepared; separate Project Owner validation required. No implementation or tests authorized.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
