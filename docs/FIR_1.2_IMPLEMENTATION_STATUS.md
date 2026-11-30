# FIR/1.2 — Implementation Status Record

**Date:** 2026-11-30  
**Branch:** `fir-1.2/documentary-design`  
**Authorization:** Project Owner instruction to implement both the FIR/1.2 corpus tooling and the FIR/1.2 runtime core.  
**Status:** PSL/1.1-to-CCA integration, artifact verification/loading and the supported event-driven feature handlers have been implemented additively. Test design is documented; conformance tests NOT IMPLEMENTED OR RUN.

## 1. Compatibility boundary

FIR/1.2 is implemented in the new `finkernel.v12` package. The existing PSL/FIR 1.0 and 1.1 paths were not edited. No historical schema, canonicalizer, digest, fixture or runtime behavior was intentionally changed.

## 2. Implemented artifacts

| Artifact | Responsibility |
|---|---|
| `src/finkernel/v12/core.py` | Exact rational amounts and ratios, ACT/360 and ACT/365F accrual, integer-only settlement projection, strict JSON parsing, FIR-C14N/1.2 and FK-EVENT/1.2 hashing, event schema checks, stream identity/idempotence, ordering, profile/CCA checks, typed obligations and deterministic logical reduction |
| `src/finkernel/v12/__init__.py` | Public versioned API |
| `tests/fixtures/fir12/vectors_v1.json` | Materialized fixture bundle containing 23 immutable vector IDs |
| `tests/fixtures/fir12/manifest_v1.json` | Vector selectors, expected outcomes, canonical byte strings, reference digests and manifest hash |
| `scripts/materialize_fir12_corpus.py` | Reproducible manifest generator and byte-for-byte `--check` mode |
| `docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md` | Updated materialization record |

## 3. PSL/1.1 compiler integration

- `src/finkernel/v12/psl_adapter.py` compiles the existing version-isolated `PSL11Compiler` output into a deterministic, content-addressed CCA/1.2.
- CCA binds the original PSL source digest, compiler name/version/build, source contract ID, CCA ID/hash, SET, stable feature IDs, exact notional/rate representations, contractual dates, calendar version and normalized product rules.
- `verify_cca_hash` verifies the CCA domain hash and can additionally verify the original source bytes.
- `src/finkernel/v12/artifacts.py` reads JSON artifacts without writing them, verifies the profile and domain-separated currency-registry/calendar/event-order/settlement-policy hashes, checks all ID/version/hash cross-pins and returns read-only in-memory mappings. The original PSL source text is required at load time to verify source_contract_hash.
- Runtime handlers now validate CCA-bound coupon feature identity and exact accrual equality, autocall feature identity and redemption fraction, and maturity principal using exact worst-of performance, barrier and equality semantics.

**Supported PSL/1.1 subset is deliberately constrained:** exactly one coupon component with coupon memory disabled; exactly one capital-protection component; at most one autocall; worst-of reference aggregation; price-over-initial performance; local-currency only; aligned product/notional/settlement/underlying currencies; identical observation and settlement calendars; same-date priority matching FK-EVENT/1.2; ACT/360 or ACT/365F; registry minor-unit settlement precision only; autocall and maturity coupon-memory dispositions set to forfeit. Coupon-memory accumulation, FX conversion/quanto, cross-currency contracts, multiple coupon/autocall/capital components and other aggregations fail closed. Coupon eligibility and autocall trigger evaluation remain upstream event facts; runtime validates their CCA feature bindings and the resulting exact amounts but does not pretend to be a market-data/pricing engine.

## 4. Materialized corpus identity

- Fixture bundle SHA-256: `086a2af7c89a51b441e73bbb19bf0c05253a6311e9fdb106e81bc4063304f2b8`
- Manifest domain-separated hash: `55b3015c2a7671641d295ea45ab113bcdc3d6a90a06844a6766a88d6d561f67a`
- Vector count: 23
- Materialization status: complete
- Conformance status: NOT RUN; no vector is reported as passing

## 5. Runtime capability and deliberate limits

The runtime is a side-effect-free logical reducer. It validates SET/profile/CCA bindings, validates and orders events, computes exact accrual components, records observation/coupon/autocall/correction/control transitions, verifies coupon amounts against exact accrual, verifies autocall redemption against its explicit principal fraction, and verifies maturity principal against exact worst-of performance and barrier rules. Obligations are quantized once and checked against their exact/settlement/difference triad and source-event provenance.

The runtime deliberately does not invent product economics. Coupon eligibility and autocall trigger decisions arrive as result events tied to CCA feature identifiers; their upstream decision authority is not cryptographically authenticated by this adapter. The runtime verifies coupon accrual amounts, autocall redemption fractions and the maturity worst-of/barrier formula. The calendar snapshot is hash-verified and loaded, but business-day date adjustment is not yet performed by this reducer. Custom settlement-precision exceptions are not yet supported. Unsupported features fail closed.

The following work remains before claiming a complete executable PSL 1.1 to FIR 1.2 product runtime:

1. Add and review adapter, artifact-loader, event-handler and corpus-binding tests.
2. Execute those tests only after separate Project Owner authorization.
3. Add further product-specific handlers only for explicitly supported and contractually specified PSL features.
4. Durable checkpoint/replay and provenance storage remain outside the current runtime contract and require separate authorization.

No external persistence, payment rail, transfer or settlement execution is implemented.

## 6. Verification and authorization boundaries

No test module was added and no test, property, integration, regression or cross-version conformance command was executed. The separate test design is recorded in `docs/FIR_1.2_INTEGRATION_TEST_PLAN.md`. The materializer script was added but has not been run in the repository environment. The adapter, artifact loader and runtime integration have not been executed. Therefore syntax/runtime correctness and golden-vector agreement remain unverified; the recorded digests are materialized reference artifacts, not evidence that the implementation passes them.

No PR was created; no merge, baseline promotion, tag/release, migration, deployment, external persistence, settlement execution, M2 closure or M3 activation was performed or authorized. Test implementation and execution remain separate Project Owner gates.
