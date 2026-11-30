# IP-04 — PSL 1.1 / FIR 1.1 Conformance & Non-Regression Dossier

**Status:** IMPLEMENTED — hosted three-version CI evidence pending final review  
**Branch:** `psl-1.1/ip-04-conformance`  
**Parent implementation:** `psl-1.1/ip-03-runtime` at `0fd948c465f97f75b08dc82d6aa9af98ecf4510c`  
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`  
**Scope:** conformance tests, CI verification controls and evidence documentation only; no contractual/runtime implementation changes.

## 1. Objective and acceptance standard

IP-04 verifies that the separately versioned PSL 1.1 / FIR 1.1 implementation conforms to its versioned schemas and executable contracts, while the frozen PSL 1.0 / FIR 1.0 implementation and its conformance assets remain unchanged.

A green result requires all configured CI jobs to pass on Python 3.10, 3.11 and 3.12. Passing tests establish implementation conformance to the checked artifacts; they do not by themselves approve a production release, migration, merge or runtime transition.

## 2. Requirement-to-evidence matrix

| Area | Verification evidence | Test / artifact |
|---|---|---|
| PSL 1.1 schema | Draft 2020-12 schema validity; Phoenix source validates and compiles | `schemas/psl/v1_1/psl.schema.json`; `tests/compiler/test_psl_1_1_compiler.py` |
| PSL 1.1 compiler and AST | Strict version gate, syntax/schema rejection, typed AST construction and immutability | `src/finkernel/psl/v1_1/compiler.py`; `src/finkernel/psl/v1_1/ast.py`; compiler tests |
| FIR 1.1 contract | Contract schema and immutable typed model validate the Phoenix fixture; legacy version/field rejection | `schemas/fir/v1_1/fir.schema.json`; `src/finkernel/fir/v1_1/models.py`; `tests/fir_v1_1/test_fir_1_1.py` |
| FIR 1.1 document envelope | Embedded contract, independent contract/configuration hash boundaries, cross-version provenance rejection | `fir-document.schema.json`; `test_fir_1_1_envelope_vectors.py` |
| FIR lifecycle records | All four typed record kinds validate against schema/model; identity and provenance mismatch rejection | `lifecycle-records.schema.json`; FIR 1.1 model tests |
| FIR-C14N/1.1 | Immutable canonical JSON and SHA-256 vectors; decimal normalization; null/omission distinction; float and exponent rejection; deterministic unordered collections | `tests/fixtures/fir_1_1_canonical_vectors.json`; envelope/vector tests |
| FK-RUNTIME/1.1 | Calendar, event identity, schedule, reducer, replay, rounding, autocall, principal and maturity behavior | `tests/runtime/test_runtime_1_1_*.py` |
| Explicit version compatibility | Exact PSL/FIR/runtime/event tuples accepted; mixed and unknown tuples fail closed | `tests/conformance/test_psl_fir_1_1_conformance.py` |
| PSL/FIR 1.0 regression | Existing compiler, schema, golden, property, runtime-vector, scheduler, lifecycle, trace and ledger suites remain in the matrix | Existing CI test stages |
| Frozen 1.0 artifact isolation | Repository diff against the frozen baseline rejects modifications/deletions to protected 1.0 schema, source, conformance, fixture and golden paths | `test_frozen_1_0_artifacts_have_no_modifications_since_baseline` |

## 3. IP-04 additions

### 3.1 Cross-layer conformance gate

Added `tests/conformance/test_psl_fir_1_1_conformance.py`, which:
- validates all four PSL/FIR 1.1 JSON Schemas with Draft 2020-12;
- validates and compiles the Phoenix PSL 1.1 fixture;
- validates the Phoenix FIR 1.1 fixture against both its JSON Schema and immutable typed model;
- accepts only the exact supported PSL/FIR/runtime/event version tuples for 1.0 and 1.1;
- rejects mixed, unsupported and unknown version tuples.

### 3.2 Executable frozen-baseline integrity gate

The same module compares the checked-out commit with frozen baseline `4137f31f13655d89a722c2213227daae44f2a42b`. Existing 1.0 schemas, source, conformance tests, fixtures and golden artifacts must not be modified or deleted. New versioned 1.1 artifacts are permitted.

The CI checkout now fetches full Git history so the baseline assertion is evaluated against the actual frozen commit rather than silently skipped or approximated.

### 3.3 Existing suite reuse

IP-04 deliberately reuses the already implemented PSL 1.1 compiler tests, FIR 1.1 model/envelope/golden-vector tests, FK-RUNTIME 1.1 tests and all existing 1.0 regression suites. It adds cross-layer assertions rather than duplicating every unit-level test.

## 4. CI matrix and results

The repository workflow runs the following stages on each supported Python version:
1. JSON Schema and immutable vector syntax validation.
2. Python source compilation.
3. Existing M1 compiler, schema, golden and property suites.
4. FIR 1.1 schema/model/envelope/canonicalization tests.
5. PSL 1.0 conformance and new PSL/FIR 1.1 cross-layer conformance plus baseline-isolation tests.
6. Existing SFI-12 scheduler regression.
7. Existing SFI-13 lifecycle, trace and ledger regression.
8. FK-RUNTIME 1.1 calendar, event, lifecycle and replay tests.

**Hosted CI status:** pending; record the final GitHub Actions run URL, commit SHA and per-version result here after the full matrix completes. Do not mark IP-04 complete until all three matrix jobs are green.

## 5. Frozen baseline isolation

The parent IP-03 compare against frozen commit `4137f31f13655d89a722c2213227daae44f2a42b` reported 89 commits ahead and 0 behind. Its changed-file inventory consisted of new versioned 1.1 schemas, models, compiler/runtime modules, fixtures, tests and implementation records, plus the CI workflow and project metadata. No existing PSL 1.0 / FIR 1.0 schema, model, canonicalization, hashing, golden-vector or conformance source was reported as modified.

IP-04 adds an executable guard for this property. Final status must be confirmed against the IP-04 head after CI.

## 6. Preserved boundaries and exclusions

- PSL 1.0 / FIR 1.0 remain frozen and unchanged.
- IP-04 does not change financial semantics, schemas, models, canonicalization or runtime behavior.
- The FIR 1.1 typed payment-obligation record remains coupon-memory-specific; principal obligations remain immutable runtime-level records as documented in IP-03. IP-04 does not expand the FIR record taxonomy.
- No durable external persistence adapter or actual settlement execution is introduced.
- No PR, merge, deployment, migration or runtime transition is performed.
- M2 remains open; M3 remains inactive.

## 7. Completion checklist

- [x] Cross-layer PSL/FIR 1.1 schema, fixture and dispatch tests added.
- [x] Baseline immutability assertion added.
- [x] CI checkout configured with full history.
- [ ] Python 3.10 hosted CI green.
- [ ] Python 3.11 hosted CI green.
- [ ] Python 3.12 hosted CI green.
- [ ] Final branch compare confirms no frozen 1.0 modifications.
- [ ] Final evidence and CI URL recorded.
