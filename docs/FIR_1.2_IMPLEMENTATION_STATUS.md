# FIR/1.2 — Implementation Status Record

**Date:** 2026-11-30  
**Branch:** `fir-1.2/documentary-design`  
**Authorization:** Project Owner instruction to implement both the FIR/1.2 corpus tooling and the FIR/1.2 runtime core.  
**Status:** Initial additive implementation committed; conformance tests NOT IMPLEMENTED OR RUN.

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

## 3. Materialized corpus identity

- Fixture bundle SHA-256: `086a2af7c89a51b441e73bbb19bf0c05253a6311e9fdb106e81bc4063304f2b8`
- Manifest domain-separated hash: `55b3015c2a7671641d295ea45ab113bcdc3d6a90a06844a6766a88d6d561f67a`
- Vector count: 23
- Materialization status: complete
- Conformance status: NOT RUN; no vector is reported as passing

## 4. Runtime capability and deliberate limits

The runtime is a side-effect-free logical reducer. It validates SET/profile bindings, requires an explicit CCA hash-verification callback, validates and orders events, computes exact accrual components, records observation/coupon/autocall/correction/control transitions, and creates typed payment or principal obligations only from eligible result/trigger events. Obligations are quantized once and checked against their exact/settlement/difference triad and source-event provenance.

The runtime deliberately does not invent product economics. Coupon eligibility, autocall decisions and principal trigger facts arrive as validated result/trigger events tied to CCA feature identifiers. The principal path requires an explicit `principal_reference` in CCA normalized rules. Unsupported features fail closed.

The following integration work remains before claiming a complete executable PSL 1.1 to FIR 1.2 product runtime:

1. A compiler-side CCA adapter that maps the existing PSL compiler output into the validated CCA schema.
2. A governed CCA hash-verification implementation and immutable profile/registry/calendar artifact loaders.
3. Product-specific, contractually approved feature handlers for any PSL features beyond the generic observation/accrual/result/obligation lifecycle included here.
4. Durable checkpoint/replay and provenance storage, which are explicitly outside the current runtime contract and require separate authorization.

No external persistence, payment rail, transfer or settlement execution is implemented.

## 5. Verification and authorization boundaries

No test module was added and no test, property, integration, regression or cross-version conformance command was executed. The materializer script was added but has not been run in the repository environment. Therefore syntax/runtime correctness and golden-vector agreement remain unverified; the recorded digests are materialized reference artifacts, not evidence that the implementation passes them.

No PR was created; no merge, baseline promotion, tag/release, migration, deployment, external persistence, settlement execution, M2 closure or M3 activation was performed or authorized. Test implementation and execution remain separate Project Owner gates.
