# FK-CONFORMANCE-CORPUS/1.2 — Normative Corpus Manifest

**Manifest schema:** FK-CONFORMANCE-CORPUS-MANIFEST/1.0  
**Status:** Documentary inventory; exact fixtures and verified digests are not yet materialized.  
**Execution authorization:** None.

## Binding
The Semantic Execution Tuple is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. The Conformance Evidence Tuple additionally binds FK-CONFORMANCE/1.2, this corpus version and manifest hash, and the immutable implementation build. Conformance artifacts are not runtime dependencies.

## Manifest schema requirements
The canonical manifest declares corpus ID/version, SET, schema versions, hash domains, immutable vector IDs, class (GOLDEN, NEGATIVE, LIFECYCLE or PROPERTY_SEED), fixture path/hash, expected outcome and provenance. Byte-level vectors include source value, canonical UTF-8 bytes as lowercase hex, exact domain prefix bytes and expected SHA-256. Rational vectors include exact normalized numerator/denominator/currency. Event vectors include full envelopes, canonical order, hashes and replay disposition. Lifecycle vectors include initial state, CCA/profile hashes, ordered event IDs, exact state transitions and output records. Negative vectors include exact invalid input and stable error envelope. Regression vectors preserve historical bytes and digests.

Manifest digest is SHA-256(UTF8("FK-CONFORMANCE-CORPUS/1.2") || 0x00 || canonical_manifest_bytes), excluding its own hash field. Vector IDs are immutable; corrections create a new corpus version.

## Required vector inventory

| ID | Class | Scenario | Expected outcome |
|---|---|---|---|
| RAT-001 | GOLDEN | 1/360 + 1/365 | 29/5256 |
| RAT-002 | NEGATIVE | serialized 2/4 | NON_NORMALIZED_RATIONAL |
| RAT-003 | GOLDEN | zero | 0/1 |
| ACC-001 | GOLDEN | ACT/360, 2024-02-28 to 2024-03-01 | 1/180 |
| ACC-002 | GOLDEN | ACT/365F, same interval | 2/365 |
| ACC-003 | NEGATIVE | 30/360 | UNSUPPORTED_DAY_COUNT_CONVENTION |
| ORD-001 | GOLDEN | two producers, distinct observation sequence, permuted arrival | identical sequence-based order |
| ORD-002 | NEGATIVE | duplicate observation sequence without declared group | EVENT_ORDER_AMBIGUOUS |
| ORD-003 | NEGATIVE | producer sequence 1 then 3 | PRODUCER_SEQUENCE_GAP; state_committed=false |
| ORD-004 | LIFECYCLE | late event before processed suffix | deterministic replay; superseding outputs; originals immutable |
| EVT-001 | GOLDEN | same event delivered twice | one logical effect |
| EVT-002 | NEGATIVE | same event ID, changed payload | EVENT_ID_CONTENT_CONFLICT |
| EVT-HASH-001 | GOLDEN | canonical event envelope | event bytes and FK-EVENT digest match manifest |
| OBL-001 | GOLDEN | payment/refund/principal obligations | common envelope and exact/settlement/difference triad |
| OBL-002 | NEGATIVE | positive exact amount rounds to zero | SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO |
| CCA-001 | NEGATIVE | unknown PSL feature | UNSUPPORTED_CONTRACT_FEATURE |
| PROF-001 | NEGATIVE | pinned profile hash mismatch | PROFILE_HASH_MISMATCH |
| PROF-002 | NEGATIVE | segment crosses profile boundary | PROFILE_BOUNDARY_CROSSED |
| CAN-001 | GOLDEN | Unicode, controls, null/absent, arrays | exact canonical bytes |
| CAN-002 | NEGATIVE | duplicate JSON key | DUPLICATE_OBJECT_KEY |
| CAN-003 | NEGATIVE | floating-point/exponent token | INVALID_JSON_NUMBER |
| PROV-001 | NEGATIVE | obligation lacks accrual-source edge | PROVENANCE_INCOMPLETE |
| VER-001 | GOLDEN | frozen FIR/1.0 and FIR/1.1 fixtures | original bytes and hashes unchanged |

## Materialization status
The inventory is normative as required scope, but exact fixtures, canonical bytes and verified digests are not yet present for every vector. Such vectors are SPECIFIED_NOT_MATERIALIZED and MUST NOT be reported as passing. A corpus used for a conformance claim must have zero unmaterialized mandatory vectors. No expected digest is fabricated in this document.

## Non-authorization
This manifest does not authorize implementation, test coding/execution, PR, merge, release, migration, deployment, external persistence or settlement execution.


## Project Owner validation

The Project Owner validated the corpus manifest contract and required vector inventory on 2026-11-30. This is documentary validation only; it does not mean the fixtures/digests have been materialized or passed, and does not authorize test implementation or execution.
