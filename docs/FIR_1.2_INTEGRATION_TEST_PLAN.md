# FIR/1.2 — PSL-to-CCA Integration Test Plan

**Status:** Test design prepared; test implementation and execution are NOT authorized by this plan.
**Scope:** PSL/1.1 compiler adapter, CCA integrity, immutable profile/artifact loading, and supported FIR/1.2 runtime handlers.
**Baseline boundary:** PSL/FIR 1.0 and 1.1 remain unchanged.

## 1. Test layers and gates

| Layer | Planned evidence | Separate authorization |
|---|---|---|
| Adapter unit tests | PSL/1.1 AST → deterministic CCA/1.2 mapping | Required before test files are written |
| Artifact-loader unit tests | Hash, schema, version, effective-date and cross-reference validation | Required before test files are written |
| Runtime handler tests | Observation, coupon, autocall and maturity transitions | Required before test files are written |
| Conformance-vector binding | Map the 23 corpus vectors to runtime/adapter test cases | Required before test files are written |
| Test execution | Unit, integration, regression and conformance commands | Explicit authorization after test implementation |
| Historical compatibility | Verify unchanged PSL/FIR 1.0 and 1.1 baselines | Explicit authorization before execution |

No test modules, test fixtures beyond the already materialized normative corpus, CI workflows or test commands are created or run as part of the implementation lot.

## 2. PSL/1.1 → CCA/1.2 adapter matrix

### Positive cases
- One non-memory memory-coupon component, one capital-protection component, optional one autocall component.
- worst_of reference aggregation and price_over_initial performance formula.
- ACT_360 and ACT_365F mapped exactly to ACT/360 and ACT/365F.
- Local-currency underlyings, product, notional and settlement currency aligned.
- Observation and settlement calendars identical and explicitly versioned.
- Same-date priority matches the event family order; settlement precision equals the pinned registry minor-unit precision.
- Stable feature IDs, source hash and CCA content hash are deterministic for identical source/build inputs.

### Negative cases
- Missing source contract ID, compiler build or calendar version.
- Zero or multiple coupon components; multiple autocall or capital-protection components.
- Coupon memory enabled; 30_360; FX conversion or quanto.
- Missing capital-protection component; non-worst_of aggregation.
- Currency or calendar mismatch; unsupported same-date priority; custom settlement precision without a separately versioned exception artifact.
- Tampered source, compiler identity or normalized CCA content.

## 3. CCA integrity tests

- Recompute FK-CCA/1.2 digest from canonical CCA content excluding compiled_contract_hash.
- Verify source digest against the exact PSL source with CRLF normalized to LF.
- Reject malformed/uppercase/non-hex digests and content mutation.
- Reject mismatched source language, CCA schema, SET, calendar, profile CCA ID/hash and unsupported stable feature IDs.
- Confirm deterministic compiled_contract_id and compiled_contract_hash.

## 4. Immutable artifact-loader matrix

### Positive cases
- Load one profile with pinned CCA, ISO currency registry, calendar snapshot, event-order policy and settlement policy.
- Verify all domain-separated hashes and every ID/version/hash cross-reference.
- Return read-only in-memory mappings.
- Accept only an explicit execution timestamp within the half-open profile interval and before prospective revocation.

### Negative cases
- Missing/unreadable/oversized/malformed artifact.
- Wrong registry, calendar, ordering-policy, settlement-policy or CCA ID/version/hash.
- Registry currency absent, withdrawn or with invalid precision.
- Invalid calendar dates, duplicate date entries or malformed timezone metadata.
- Ordering family priorities or ordering-key sequence differ from the runtime contract.
- Profile hash mismatch, unsupported SET, unsupported day count, boundary crossing or effective revocation.
- Attempted mutation of any loaded artifact mapping.

## 5. Runtime feature-handler matrix

### Observation
- Validate and retain immutable source event reference, effective date, underlying identity, value kind and contract observation sequence.
- Reject duplicate observation identity, missing provenance and invalid price values.

### Coupon accrual and payment
- Require the one CCA-bound coupon feature and memory_enabled=false.
- Compute exact ACT/360 or ACT/365F accrual over [start,end).
- Require accrual end to match the event effective date.
- Require result feature ID to match CCA; exact coupon amount must equal the exact accrual amount.
- Require source observation and accrual-input event references; reject duplicate coupon-period resolution.

### Autocall
- Require CCA-bound trigger and redemption feature IDs.
- Enforce start-observation eligibility.
- If triggered, exact redemption must equal notional × the CCA principal fraction.
- Reject amount supplied for an untriggered event and reject a principal trigger without a matching triggered autocall result.

### Maturity principal
- Require maturity-date trigger and the CCA maturity feature ID.
- Require unique initial and maturity price observations for every referenced underlying.
- Compute each exact final/initial performance and the worst-of ratio.
- Apply the CCA barrier and equality treatment; compare exact principal with the CCA maturity formula.
- Require all observation, trigger and contract provenance references.

### Cross-cutting negative cases
- Event hash/profile/contract/SET mismatch; producer sequence gap; ambiguous observation ordering.
- Unknown event or feature; missing source observation; duplicate lifecycle result.
- Currency mismatch; invalid amount; settlement projection zero; profile boundary crossing.
- Any failure must leave caller-visible input state unchanged and report state_committed=false.

## 6. Corpus mapping

The 23 existing vectors will be mapped as follows:
- RAT-001..003, ACC-001..003: rational and accrual unit tests.
- ORD-001..004, EVT-001..002, EVT-HASH-001: ordering, identity, deduplication, replay and event-hash tests.
- OBL-001..002: obligation triad and settlement projection tests.
- CCA-001: adapter/runtime feature allowlist.
- PROF-001..002: profile hash and effective-boundary tests.
- CAN-001..003: strict canonical JSON tests.
- PROV-001: missing provenance rejection.
- VER-001: historical byte/hash compatibility regression.

The corpus currently provides expected fixtures and digests; it does not claim these tests have passed. Any vector whose current schema is only a generic input fixture must be enriched by a separately reviewed test adapter without changing the normative fixture bytes or digest.

## 7. Execution sequence after authorization

1. Implement adapter and loader unit tests.
2. Implement handler tests and map each corpus vector to a test case.
3. Review test code and expected outputs independently.
4. Obtain explicit Project Owner authorization to execute the test suite.
5. Run focused unit tests, full integration tests, corpus conformance and historical compatibility tests.
6. Record environment, command, commit, artifact digests, results and failures. No baseline promotion follows automatically.

**Explicit exclusion:** This plan authorizes no test implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution, M2 closure or M3 activation.