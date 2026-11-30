# FIR/1.2 — Integrated Contract Resolution Addendum

**Document:** FIR-1.2-ICR/1.0  
**Status:** Formally validated by the Project Owner on 2026-11-30 as an integrated documentary contract resolution.  
**Scope:** Cross-document clarifications for FIR/1.2 and its five companion contracts.  
**Implementation and test execution:** NOT AUTHORIZED.

This addendum preserves the accepted economic semantics of FIR/1.2. It resolves ambiguities in version binding, event ordering and hashing, runtime interfaces, profiles, schemas, provenance, errors and conformance. Where a prior companion clause conflicts with this addendum, this addendum is the proposed controlling clarification, pending validation.

## 1. Execution and evidence version tuples

### 1.1 Semantic Execution Tuple (SET)

The runtime dispatch tuple contains exactly these semantic specification versions:

- FIR/1.2
- FIR-C14N/1.2
- FK-RUNTIME/1.2
- FK-EVENT/1.2
- FK-EXEC-PROFILE/1.2

SET identifies specification versions, not a particular profile instance. Every invocation MUST additionally pin exactly one immutable profile_id and profile_hash. The profile instance MUST declare the same SET and bind the CCA, calendar, currency registry, ordering policy and settlement policy hashes. The profile schema version is in SET; the profile instance ID/hash is a separate immutable input. Missing, mixed, unknown or mismatched values fail closed.

### 1.2 Conformance Evidence Tuple (CET)

A conformance report MUST declare SET plus FK-CONFORMANCE/1.2, FK-CONFORMANCE-CORPUS/1.2, corpus manifest hash and immutable implementation build/source identifier. FK-CONFORMANCE and the corpus are evidence artifacts, not runtime dependencies. They MUST NOT affect dispatch, event ordering, financial state, canonical record bytes or hashes. The phrase complete tuple means SET in runtime contexts and CET only in conformance evidence.

## 2. PSL/1.1 to runtime interface

The compiler MUST produce an immutable content-addressed Compiled Contract Artifact (CCA) with: CCA schema version; source language version; source contract ID/hash; compiler name/version/build; compiled contract ID/hash; stable feature IDs; calendar ID/version; currency; exact notional and rate source strings plus parsed RationalAmount values; day-count convention; contractual dates; and normalized rule sections for coupon eligibility, observation schedule, barriers, autocall priority and maturity disposition.

The runtime MUST verify source and compiled hashes and PSL version before reduction. Every supported feature ID MUST have defined CCA semantics. Unknown, missing-required, ambiguous or unsupported features fail with INVALID_COMPILED_CONTRACT or UNSUPPORTED_CONTRACT_FEATURE. Runtime MUST NOT infer payoff economics. This does not change PSL/1.1.

## 3. FK-EVENT/1.2 identity, envelope and ordering

### 3.1 Identity and producer sequence

Producer stream key: producer_namespace + producer_id + contract_id + stream_id. Event identity namespace: producer_namespace + event_id. Producer sequence is a positive integer starting at 1 and increasing by exactly one per stream. Reuse with different content fails. A gap places the stream in PENDING_GAP; no later event in that stream is reduced until the missing sequence arrives or an explicit STREAM_RESET closes the old stream and starts a new stream_id. Silent reset is prohibited.

Same identity and same digest is an idempotent duplicate/no-op. Same identity and different digest fails EVENT_ID_CONTENT_CONFLICT. This is a logical idempotency rule only; durable cross-process deduplication is not implied.

### 3.2 Envelope and event families

Required envelope fields: event_id, event_type, event_schema_version, producer_namespace, producer_id, stream_id, producer_sequence, contract_id, contract_content_hash, event_time, effective_date, correlation_id, causation_id (nullable only when no causal predecessor exists), payload, SET, profile_id/hash, provenance references and event_hash. Financially relevant events additionally require a positive contract_observation_sequence assigned by the contract-observation authority. event_time is UTC RFC 3339 at schema-fixed precision; effective_date is ISO date. Neither is inferred from transport arrival or host timezone.

The v1.2 event family registry is closed:
- CONTRACT_OBSERVATION: observation ID, underlying/instrument, source, observed_at, value_kind (PRICE, LEVEL, RATIO or MONETARY), exact value, currency iff MONETARY, quality and source hash.
- COUPON_EVALUATION_INPUT: coupon period, observation reference, eligibility inputs, accrual start/end and day-count convention.
- COUPON_EVALUATION_RESULT: coupon period, eligibility, exact coupon amount iff eligible, currency, source observations and rule feature ID.
- AUTOCALL_EVALUATION_RESULT: observation, triggered flag, trigger/redemption feature IDs and exact redemption amount iff triggered.
- PRINCIPAL_MATURITY_TRIGGER: MATURITY or AUTOCALL, lifecycle feature ID, source observations and exact principal amount.
- CORRECTION: target event, SUPERSEDE or REVERSE, reason and replacement/reversal reference.
- STREAM_RESET: prior stream, final sequence, reason and authorized control reference.
- REPLAY_CONTROL: replay ID, checkpoint, target sequence and reason; no direct monetary effect.

Unknown event types fail. Payload schemas define exact required fields, units, ranges and nullability. Decimal market values are source decimal strings parsed exactly; ratios are explicit dimensionless rational pairs. A market level is never inferred to be money. Monetary values carry currency and registry binding. Event schema changes that alter meaning require a new schema version.

### 3.3 Total ordering policy FK-EVENT-ORDER/1.2

The immutable ordering policy is pinned by policy ID, version and hash in the profile. Financially relevant events MUST have a unique contract_observation_sequence per contract. Runtime MUST NOT manufacture this sequence from arrival time, timestamps, producer ID or sequence.

Ordering key:
1. contract_observation_sequence ascending (authoritative financial order);
2. effective_date ascending (consistency check and deterministic secondary key);
3. event-family priority ascending;
4. producer_namespace bytewise UTF-8 ascending;
5. producer_id bytewise UTF-8 ascending;
6. stream_id bytewise UTF-8 ascending;
7. producer_sequence ascending;
8. event_id bytewise UTF-8 ascending.

Fixed family priorities: CONTRACT_OBSERVATION 10; COUPON_EVALUATION_INPUT 20; COUPON_EVALUATION_RESULT 30; AUTOCALL_EVALUATION_RESULT 40; PRINCIPAL_MATURITY_TRIGGER 50; CORRECTION 60; STREAM_RESET 90; REPLAY_CONTROL 100. Priority is a deterministic tie-break, never a substitute for contractual dependency. If two financially relevant events share an observation sequence without an explicitly declared same-observation group in the CCA, status is PENDING_ORDER and reduction stops with EVENT_ORDER_AMBIGUOUS. A producer sequence gap yields PRODUCER_SEQUENCE_GAP and no partial reduction.

Late events retain original timestamps and effective date. The affected suffix is replayed from the last valid checkpoint under identical SET, profile and CCA. New outputs reference superseded outputs; originals are never overwritten. If the checkpoint or pinned artifacts are unavailable, fail closed. Transport arrival order is never a financial ordering key.

## 4. Event canonicalization and hash

Event schema validation precedes encoding. Event envelope bytes use FIR-C14N/1.2 JSON rules exactly: UTF-8 without BOM; no insignificant whitespace or trailing newline; keys sorted by Unicode scalar sequence; duplicate keys rejected; no Unicode normalization; shortest permitted JSON escapes; no floats; bounded integer tokens only; absent differs from null; arrays retain schema-defined order. The hashed object includes the full payload, event schema version, producer identity/sequence, contract binding, event/effective times, SET, profile ID/hash, correlation/causation and provenance. It excludes event_hash and transport-only headers, broker offsets, delivery counters and arrival timestamps.

Event digest:
SHA-256(UTF8("FK-EVENT/1.2") || 0x00 || canonical_event_bytes)

The exact ASCII prefix bytes are 46 4b 2d 45 56 45 4e 54 2f 31 2e 32 followed by one zero byte. Digest is 32 bytes, displayed as 64 lowercase hexadecimal characters. Payload is embedded in the event envelope; referenced source artifacts retain their own hashes. Event hash is not interchangeable with FIR record, contract, CCA, profile or corpus hash. The event hash field is excluded from its own preimage.

Required byte-level event vectors: minimal control event; observation with exact decimal source and parsed rational; changed producer sequence; absent versus null; Unicode/control escaping; duplicate-key rejection; self-hash exclusion; event schema version change. Each contains source, canonical bytes in lowercase hex, prefix bytes, expected digest and SET.

## 5. Profile artifacts and lifecycle

A profile instance is immutable and content-addressed. It declares profile ID/schema, SET, supported PSL and CCA schema, day-count conventions, currency registry snapshot, calendar snapshot, settlement precision and exceptions, permitted rounding modes, ordering policy, resource limits, effective interval, approval provenance and revocation metadata. Its hash uses domain FK-EXEC-PROFILE/1.2 over canonical profile bytes, excluding its own hash.

Currency registry snapshot fields: registry ID/version, source authority, publication/effective date, ISO alpha code, minor-unit precision and active/withdrawn status. Calendar snapshot fields: calendar ID/version, timezone, weekend definition, holiday dates, exceptional working days, source authority and publication date. Both are immutable and content-addressed. Business calendars govern only contractual business-day scheduling. ACT/360 and ACT/365F count actual Gregorian calendar days over [start,end), not business days, unless CCA explicitly applies an observation-date adjustment before accrual.

Profile effective interval is half-open [effective_from,effective_until), with UTC timestamps for activation and explicit contract-local date applicability where needed. One profile covers an execution segment. A segment crossing a profile boundary fails PROFILE_BOUNDARY_CROSSED unless a contractual lifecycle boundary explicitly splits it. Revocation is prospective by default and records effective time, reason, authority and replacement profile. Historical events remain bound and replayable with their original profile. Retroactive profile revocation MUST NOT silently reinterpret historical financial records; correction requires a separate governed decision.

Hard limits: FIR rational digits 4,096 input and 8,192 intermediate; canonical FIR record 1 MiB; event envelope 1 MiB; event payload 768 KiB; batch 10,000 events; producer sequence window 100,000; unresolved ordering buffer 10,000; replay suffix 100,000. Profiles may set stricter limits, never higher. Exceeding any limit fails before state mutation with RESOURCE_LIMIT_EXCEEDED.

## 6. Obligation schemas, provenance and errors

All PaymentObligation, RefundObligation and PrincipalPaymentObligation share: record ID/type/schema; contract ID/hash; CCA ID/hash; positive exact_amount; settlement_amount; signed rounding_difference; currency; settlement precision/mode; registry ID/hash; optional settlement exception profile; execution profile ID/hash; SET; source event refs; source balance ref where applicable; source principal ref (required for principal); lifecycle cause; created_at; predecessor refs; provenance root; record hash. Principal adds exact principal basis, source principal reference, MATURITY/AUTOCALL trigger kind and lifecycle rule feature ID. Payment adds payment reason/coupon period; refund adds refund reason/original obligation reference. The exact/settlement/difference triad is mandatory for all three. Signed corrections remain MonetaryAdjustment, not obligations.

Provenance graph node types: SOURCE_CONTRACT, CCA, SOURCE_OBSERVATION, FK_EVENT, EXECUTION_PROFILE, CALENDAR_SNAPSHOT, CURRENCY_REGISTRY, ACCRUAL_COMPONENT, COUPON_MEMORY_BALANCE, LIFECYCLE_TRANSITION, OBLIGATION, ADJUSTMENT, CORRECTION. Edge types: COMPILED_FROM, OBSERVED_BY, EMITTED_AS, USES_PROFILE, USES_CALENDAR, USES_REGISTRY, ACCRUED_FROM, AGGREGATES, TRIGGERS, ROUNDED_FROM, SUPERSEDES, REVERSES, REPLAYED_FROM. Nodes and edges have immutable IDs, schema versions and hashes. Accrual component records exact notional, rate, day count, convention, interval, exact result and source events. Every obligation must trace to source contract, CCA, profile, registries, events, observations, accrual components and lifecycle trigger. Missing edge fails PROVENANCE_INCOMPLETE.

Shared error envelope: code, layer, message_key, optional field_path, retryability (NEVER, AFTER_INPUT_CHANGE, AFTER_ARTIFACT_AVAILABLE), canonical stable context and state_committed=false. Layers: FIR, C14N, EVENT, PROFILE, RUNTIME, PROVENANCE, CONFORMANCE. Codes are stable and map to one owning layer and deterministic condition. Registry includes all existing FIR errors plus PROFILE_HASH_MISMATCH, PROFILE_BOUNDARY_CROSSED, PROFILE_REVOKED, INVALID_PROFILE, PENDING_ORDER, INVALID_COMPILED_CONTRACT, UNSUPPORTED_CONTRACT_FEATURE, PROFILE_ARTIFACT_UNAVAILABLE, PROVENANCE_INCOMPLETE, INVALID_LIFECYCLE_TRANSITION and STREAM_RESET_INVALID. Every failure before logical commit has state_committed=false; partial financial commit on error is prohibited.

## 7. Corpus and evidence

FK-CONFORMANCE-CORPUS/1.2 is an immutable content-addressed manifest. It declares corpus ID/version, SET, schema versions, domain IDs, vector IDs/classes, fixture hashes, expected canonical bytes/digests, exact rational states, event order, expected records/errors and provenance. Manifest hash is SHA-256 over UTF8("FK-CONFORMANCE-CORPUS/1.2") || 0x00 || canonical manifest bytes, excluding its own hash. CET binds this manifest hash and implementation build.

Minimum vector inventory: RAT-001 exact 1/360 + 1/365 = 29/5256; RAT-002 reject 2/4; RAT-003 canonical zero 0/1; ACC-001 ACT/360 2024-02-28 to 2024-03-01 = 1/180; ACC-002 ACT/365F same interval = 2/365; ACC-003 reject 30/360; ORD-001 two producers sorted by contract observation sequence independent of arrival; ORD-002 duplicate observation sequence without group => EVENT_ORDER_AMBIGUOUS; ORD-003 sequence gap => PRODUCER_SEQUENCE_GAP/no commit; ORD-004 late arrival => deterministic superseding replay; EVT-001 duplicate same event => one logical effect; EVT-002 same ID changed payload => EVENT_ID_CONTENT_CONFLICT; EVT-HASH-001 exact canonical bytes/digest; OBL-001 all three obligation types contain common triad; OBL-002 rounds to zero => SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO; CCA-001 unsupported feature; PROF-001 profile hash mismatch; PROF-002 boundary crossing; CAN-001 Unicode/control/null/array bytes; CAN-002 duplicate key; CAN-003 float/exponent rejection; PROV-001 missing edge; VER-001 historical FIR/1.0 and FIR/1.1 bytes/hashes unchanged.

A vector is normative only when its exact fixture, expected outcome, canonical bytes and digest (where applicable) are materialized and hashed in the manifest. Until then it is SPECIFIED_NOT_MATERIALIZED and cannot count as passing. The manifest document defines the required inventory; it does not fabricate expected hashes.

## 8. Non-authorization

These documentary resolutions do not authorize code changes, implementation, test implementation or execution, PR, merge, baseline promotion, tagging/release, migration, deployment, external persistence, settlement execution, production qualification, M2 closure or M3 activation. Each remains a separate Project Owner gate.


## Formal validation record

The Project Owner formally validated this integrated documentary resolution on 2026-11-30. This validates the documentary contracts and design decisions only. It does not authorize implementation, test implementation or execution, PR, merge, baseline promotion, tag/release, migration, deployment, external persistence, settlement execution, runtime transition, M2 closure or M3 activation. The conformance corpus fixtures and verified digests remain to be materialized before any conformance claim.
