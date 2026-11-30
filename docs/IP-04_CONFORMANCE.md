# IP-04 — PSL 1.1 / FIR 1.1 Conformance & Non-Regression Dossier

**Status:** ACCEPTED by the Project Owner on 2026-11-30. IP-04 technical conformance and non-regression evidence is complete; acceptance is recorded below.
**Branch:** `psl-1.1/ip-04-conformance`
**Parent runtime baseline:** `psl-1.1/ip-03-runtime` at `0fd948c465f97f75b08dc82d6aa9af98ecf4510c`
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`
**Scope:** conformance tests, CI verification controls and evidence documentation only; no contractual/runtime implementation changes.

## 1. Objective and acceptance standard

IP-04 verifies that the separately versioned PSL 1.1 / FIR 1.1 implementation conforms to its versioned schemas and executable contracts, while the frozen PSL 1.0 / FIR 1.0 implementation and its conformance assets remain unchanged.

IP-04's technical CI acceptance condition was satisfied when the full hosted CI matrix on this branch passed on Python 3.10, 3.11 and 3.12, including the repository-level frozen-baseline integrity test in each job. The definitive branch-specific run and job evidence are recorded in Section 4.

**Formal Project Owner decision:** On 2026-11-30, the Project Owner explicitly stated: **“j'accepte IP-04”**. IP-04 is therefore formally accepted and closed at the IP-04 scope.

This acceptance confirms the conformance/non-regression work package and its documented evidence. It does **not** authorize PR creation, merge, deployment, migration, runtime transition, M2 closure or M3 activation. Those remain separate decisions/gates.

## 2. Requirement-to-evidence matrix

| Area | Verification evidence | Test / artifact |
|---|---|---|
| PSL 1.1 schema | Draft 2020-12 schema validity; Phoenix source validates and compiles | `schemas/psl/v1_1/psl.schema.json`; `tests/compiler/test_psl_1_1_compiler.py`; cross-layer test |
| PSL 1.1 compiler and AST | Strict version gate, syntax/schema rejection, typed AST construction | `src/finkernel/psl/v1_1/compiler.py`; `src/finkernel/psl/v1_1/ast.py`; compiler tests |
| FIR 1.1 contract | Contract schema and immutable typed model validate Phoenix fixture | `schemas/fir/v1_1/fir.schema.json`; `src/finkernel/fir/v1_1/models.py`; FIR 1.1 tests |
| FIR 1.1 document envelope | Envelope, contract/configuration hash boundaries and provenance | `fir-document.schema.json`; `test_fir_1_1_envelope_vectors.py` |
| FIR lifecycle records | Typed lifecycle records and schema | `lifecycle-records.schema.json`; FIR 1.1 tests |
| FIR-C14N/1.1 | Canonical JSON and SHA-256 vectors; decimals; null/omission; float rejection; deterministic ordering | `tests/fixtures/fir_1_1_canonical_vectors.json`; envelope/vector tests |
| FK-RUNTIME/1.1 | Calendar, event identity, schedule, reducer, replay, rounding, autocall, principal and maturity behavior | `tests/runtime/test_runtime_1_1_*.py` |
| Explicit version compatibility | Exact 1.0 and 1.1 profiles accepted; mixed/unknown tuples fail closed | `tests/conformance/test_psl_fir_1_1_conformance.py` |
| PSL/FIR 1.0 regression | Existing compiler, schema, golden, property, runtime-vector, scheduler, lifecycle, trace and ledger suites | Existing CI stages |
| Frozen 1.0 artifact isolation | Executable diff against frozen baseline rejects modifications/deletions to protected 1.0 schema, source, conformance, fixture and golden paths | `test_frozen_1_0_artifacts_have_no_modifications_since_baseline` |

## 3. IP-04 conformance controls

### 3.1 Cross-layer conformance gate

Added `tests/conformance/test_psl_fir_1_1_conformance.py`, which:
- validates all four versioned 1.1 JSON Schemas with Draft 2020-12;
- validates and compiles the Phoenix PSL 1.1 fixture;
- validates the Phoenix FIR 1.1 fixture against JSON Schema and the immutable typed model;
- accepts only exact supported PSL/FIR/runtime/event version tuples for 1.0 and 1.1;
- rejects mixed, unsupported and unknown version tuples.

### 3.2 Executable frozen-baseline integrity gate

The same module compares the checked-out commit with frozen baseline `4137f31f13655d89a722c2213227daae44f2a42b`. Existing 1.0 schemas, source, conformance tests, fixtures and golden artifacts must not be modified or deleted. New versioned 1.1 artifacts are permitted.

The CI checkout uses `fetch-depth: 0`, ensuring the baseline assertion evaluates against the actual frozen commit.

### 3.3 Full regression matrix

The workflow runs, on each supported Python version:
1. JSON Schema and immutable vector syntax validation.
2. Python source compilation.
3. Existing M1 compiler, schema, golden and property suites.
4. FIR 1.1 schema/model/envelope/canonicalization tests.
5. PSL 1.0 and PSL/FIR 1.1 cross-layer conformance plus baseline-isolation tests.
6. Existing SFI-12 scheduler regression.
7. Existing SFI-13 lifecycle, trace and ledger regression.
8. FK-RUNTIME 1.1 calendar, event, lifecycle and replay tests.

## 4. Definitive IP-04 branch-specific GitHub Actions evidence

The definitive IP-04 hosted CI run completed successfully on the IP-04 branch itself.

| Evidence field | Recorded value |
|---|---|
| Workflow | Finkernel CI |
| GitHub Actions run | [Run #310](https://github.com/mkrdiop/finkernel-psl/actions/runs/46464490790) |
| Run ID | `46464490790` |
| Branch | `psl-1.1/ip-04-conformance` |
| Event | `push` |
| Tested commit | `769e82e0b4b2db8e753a4ba88dcec7200b7cb548` |
| Display title | Fix FIR 1.1 conformance validation for JSON array inputs |
| Run conclusion | **SUCCESS** |
| Completed at | `2026-11-30T16:40:27Z` |

### 4.1 Python matrix — definitive job results

| Python | Job ID | Conclusion |
|---|---:|---|
| 3.10 | `142009336006` | **SUCCESS** |
| 3.11 | `142009335180` | **SUCCESS** |
| 3.12 | `142009334555` | **SUCCESS** |

All three jobs completed successfully. No job failed.

### 4.2 Verification steps executed in each job

Each of the three Python jobs reports successful completion of the following workflow steps:

1. Set up job; checkout; set up the requested Python version.
2. Install compiler and test dependencies.
3. Validate versioned JSON Schemas.
4. Compile Python sources.
5. Run M1 compiler, schema, golden-vector and property tests.
6. Run FIR 1.1 data-model and canonicalization tests.
7. Run PSL 1.0 and PSL/FIR 1.1 conformance and frozen-baseline-isolation gates.
8. Run production SFI-12 scheduler tests.
9. Run production SFI-13 lifecycle, trace and ledger tests.
10. Run FK-RUNTIME 1.1 calendar, event, lifecycle and replay tests.
11. Complete post-job cleanup steps.

The branch-specific conformance/isolation gate is therefore included in the green matrix, rather than inferred from the parent IP-03 run.

### 4.3 Corrective change included in the tested commit

The successful run tested commit `769e82e0b4b2db8e753a4ba88dcec7200b7cb548`. This commit fixes FIR 1.1 cross-layer conformance validation to validate the fixture using JSON input semantics (`model_validate_json(json.dumps(fir))`), preserving strict model validation while correctly accepting JSON array representations. This resolves the earlier strict-Pydantic tuple/list mismatch; the definitive CI run then passed all three matrix jobs.

**Evidence:** [GitHub Actions — Finkernel CI, Run #310](https://github.com/mkrdiop/finkernel-psl/actions/runs/46464490790).

**Conclusion:** the IP-04 branch-specific hosted CI matrix is green on Python 3.10, 3.11 and 3.12, including the PSL/FIR 1.1 conformance and frozen 1.0 baseline-isolation checks.

## 5. Retrieved parent-branch CI evidence

The latest previously retrieved complete matrix, GitHub Actions run **#46455337362**, completed successfully:
- Python 3.10: success; all listed steps completed.
- Python 3.11: success; all listed steps completed.
- Python 3.12: success; all listed steps completed.

The run executed schema validation, Python compilation, M1 compiler/schema/golden/property tests, FIR 1.1 model/canonicalization tests, PSL 1.0 conformance vectors, SFI-12 scheduler tests, SFI-13 lifecycle/trace/ledger tests and FK-RUNTIME 1.1 calendar/event/lifecycle/replay tests.

Evidence: https://github.com/mkrdiop/finkernel-psl/actions/runs/46455337362

**Qualification:** this is the verified parent-IP-03 matrix. It does not contain the IP-04 cross-layer conformance test or executable frozen-baseline gate, so it is supporting evidence only, not final IP-04 acceptance evidence.

## 6. Frozen baseline compare

A fresh GitHub compare of the current IP-04 branch `psl-1.1/ip-04-conformance` against frozen baseline `4137f31f13655d89a722c2213227daae44f2a42b` reported:
- **96 commits ahead**;
- **0 commits behind**;
- all changed PSL/FIR/runtime implementation files are versioned 1.1 additions;
- the only modified existing paths are `.github/workflows/ci.yml` and `pyproject.toml`;
- no existing PSL 1.0 / FIR 1.0 schema, source, conformance, fixture or golden-vector file is modified or deleted in the compare inventory.

Compare endpoint evidence: https://github.com/mkrdiop/finkernel-psl/compare/4137f31f13655d89a722c2213227daae44f2a42b...psl-1.1/ip-04-conformance

The branch is 0 commits behind the frozen baseline. The executable CI assertion independently enforces the same protected-path invariant.

## 7. Coverage limits, preserved boundaries and exclusions

- The dossier records executed tests and CI results; it does not claim a measured line/branch coverage percentage or a coverage threshold.
- The executable baseline test protects the defined PSL/FIR 1.0 path families. The current full Git comparison provides the broader inventory check for this branch.
- The CI workflow step named “Validate versioned JSON Schemas” checks JSON syntax; Draft 2020-12 meta-schema validation is performed by the Python conformance tests.
- PSL 1.0 / FIR 1.0 remain frozen and unchanged.
- IP-04 does not change financial semantics, schemas, models, canonicalization or runtime behavior.
- FIR 1.1's typed payment-obligation record remains coupon-memory-specific; principal obligations remain immutable runtime-level records as documented in IP-03. No FIR taxonomy extension is introduced.
- No durable external persistence adapter or actual settlement execution is introduced.
- No PR, merge, deployment, migration or runtime transition is performed or authorized by this acceptance.
- M2 remains open; M3 remains inactive.

## 8. Acceptance record and completion checklist

**Project Owner decision — 2026-11-30:** **ACCEPTED.** The Project Owner explicitly approved IP-04 after reviewing the acceptance dossier, including the requirement-to-evidence mapping, coverage limits, three-version CI evidence and frozen-baseline comparison.

- [x] Cross-layer PSL/FIR 1.1 schema, fixture and dispatch tests added.
- [x] Baseline immutability assertion added.
- [x] CI checkout configured with full history.
- [x] Parent IP-03 Python 3.10/3.11/3.12 matrix retrieved and green (supporting evidence only).
- [x] IP-04 Python 3.10 hosted CI green — job `142009336006`.
- [x] IP-04 Python 3.11 hosted CI green — job `142009335180`.
- [x] IP-04 Python 3.12 hosted CI green — job `142009334555`.
- [x] IP-04 baseline-isolation and PSL/FIR 1.1 conformance gates pass in all three jobs.
- [x] Final IP-04 branch compare: 96 commits ahead, 0 behind; no existing PSL/FIR 1.0 artifact modified/deleted.
- [x] IP-04 hosted run #310 URL, tested commit and all three job conclusions recorded.
- [x] Formal Project Owner review and acceptance of IP-04 recorded on 2026-11-30.
