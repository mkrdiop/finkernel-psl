# SFI-14 — Formal Evidence Review

**Review date:** 2026-11-28  
**Review basis:** Project Owner-authorized implementation and test execution  
**Repository:** `mkrdiop/finkernel-psl`  
**Base:** `main` at `68312aa156bcc08f522b3b21984b9ce53aa30862`  
**Reviewed branch:** `sfi-14/executable-reference-fixture`  
**Reviewed code/test commit:** `8ce42ea98d14a0421963eae501aebe2781fa2e7e`  
**Evidence-review documentation commit / current branch head:** `316a46499982a5ba7f5eaa5e73f531c52a5358ab`

## 1. Review disposition

**PASS WITH RESIDUAL LIMITATIONS — suitable to request a draft PR, subject to the residual issues and review note below being visible to reviewers.**

The available local compiler, focused conformance and in-scope regression evidence is positive. The six-file implementation change set is isolated to new SFI-14 fixture, test, input and implementation-documentation artifacts; this formal review report is a separate seventh, documentation-only addition. No SFI-14 implementation defect was identified in the reviewed source and tests. This is not CI acceptance, Project Owner acceptance of the delivered implementation, merge authorization or deployment authorization.

## 2. Repository and scope inspection

The implementation comparison at code-review time reported **12 commits ahead and 0 behind** `main`, with six implementation artifacts added and no existing files modified or deleted. The formal review report was then added as a seventh, documentation-only file. At the current evidence-review head, GitHub reports **13 commits ahead and 0 behind**, seven added files total (the six implementation artifacts plus this report), and no modified or deleted existing files:

- `docs/SFI-14_EVIDENCE_REVIEW.md` (documentation-only review artifact)
- `docs/SFI-14_IMPLEMENTATION.md`
- `examples/sfi14_executable_reference/sfi14_executable_reference.yaml`
- `tests/conformance/test_sfi14_executable_reference.py`
- `tests/fixtures/sfi14_synthetic_fixings_v1.json`
- `tests/fixtures/sfi14_target_calendar_2027_2028.json`
- `tests/golden/sfi14_executable_reference_contract.canonical.json`

The reviewed source preserves the original Phoenix source/goldens, PSL 1.0/FIR 1.0 schemas and specifications, and SFI-11/SFI-12/SFI-13 runtime implementation. No PR exists for this branch at review time.

## 3. Evidence assessment

| Area | Evidence reviewed | Assessment |
|---|---|---|
| PSL 1.0 compilation | Compiler output canonicalized and compared with FIR 1.0 golden; compiler and source provenance versions asserted | Pass |
| Golden determinism | Repeated compile checks contract hash and source hash equality | Pass |
| Fixture/economic separation | Distinct product identity; original Phoenix artifacts unchanged; same registered generic archetype is explicitly documented | Pass |
| Exact coupon economics | EUR 100,000 × 10.95% / 365 = EUR 30.00 per day; periods 90/91/92/92 days; coupon ledger totals EUR 10,950 | Pass |
| Coupon memory | Failed observation accumulates exact memory; later passing observation releases memory once | Pass |
| Autocall | Starts at observation 2; `pay_all`; terminal state and later-event suppression asserted | Pass |
| Maturity payoff | Above, equal and below 60% barrier cases; equality protected; below-barrier principal formula exercised | Pass |
| Fail-closed behavior | Unresolved maturity coupon memory, missing fixings, duplicate record IDs and duplicate fixing keys rejected | Pass |
| Same-date priority | All six priority permutations compiled and executed; terminal outcome and ledger reconciliation asserted | Pass |
| Calendar/settlement | TARGET bundle identity/version, supported range, three-business-day settlement lag and out-of-range rejection tested | Pass with note R-01 |
| Trace/ledger provenance | Trace carries contract, calendar and fixing hashes; ledger reconciliation verifies each ledger entry is emitted once by its source trace event | Pass |
| Settlement boundary | Ledger entries remain `UNSETTLED`; due-date trace events do not assert external settlement | Pass |
| Determinism | Identical inputs produce identical run ID, trace, ledger, fixing hash and calendar hash | Pass |
| Scope isolation | Six new files only; no runtime/schema/Phoenix changes | Pass |

## 4. Execution evidence

Environment: Windows, Python 3.12.7.

- PSL 1.0 compiler and canonical FIR 1.0 golden comparison: passed.
- Focused SFI-14 conformance: **19 passed**.
- In-scope compiler, conformance, lifecycle/scheduler, unit and golden regression: **215 passed; 70 subtests passed**.
- `git diff --check`: passed.

The initial focused run exposed two test-harness defects: a pytest fixture scope mismatch and an invalid barrier ordering in the same-date priority case. Both were corrected in the SFI-14 test module. The corrected module passed all 19 tests. Compiler validation rules and frozen runtime/language semantics were not changed.

The exact in-scope regression command was:

```powershell
python -m pytest tests/compiler tests/conformance tests/runtime/test_lifecycle.py tests/runtime/test_scheduler.py tests/runtime/test_scheduler_vectors.py tests/unit tests/golden -q
```

The focused command was:

```powershell
python -m pytest tests/conformance/test_sfi14_executable_reference.py -q
```

## 5. Residual full-suite collection blockers

A full repository `python -m pytest -q` collection was attempted but did not complete. Both residuals are retained explicitly; neither was hidden by excluding its module from the in-scope regression command.

### RES-01 — local environment missing the declared development dependency

The local Python environment did not have `hypothesis`, which is declared in `pyproject.toml` under the `dev` optional dependency set and is imported by `tests/property/test_hash_properties.py`. This is an incomplete local test environment, not a missing project declaration. The repository CI workflow installs `-e ".[dev]"`, which includes `hypothesis`.

### RES-02 — legacy runtime import failure

The legacy test `tests/runtime/test_execution_runtime.py` imports `FinancialExecutionRuntime` from `finkernel.runtime.engine`. Importing that module attempts to import `FIRModel` from `finkernel.fir.models`; the current FIR models module defines `FIRContract` and `FIRDocument`, not `FIRModel`. This is a pre-existing legacy-runtime compatibility issue outside SFI-14. The legacy test is not included in the current GitHub Actions workflow's targeted test commands.

These blockers remain repository-level residuals for any future full-suite run. They were not fixed as part of SFI-14 and must not be represented as passing tests.

## 6. CI status and expected PR gate

No GitHub Actions run was triggered for the reviewed branch. The current workflow triggers on pull requests targeting `main`; it installs the `dev` extra and runs the compiler/property tests, all `tests/conformance` (including SFI-14), scheduler tests and lifecycle tests across Python 3.10, 3.11 and 3.12. A draft PR targeting `main` is therefore the next appropriate mechanism to obtain the supported CI matrix evidence. CI has not yet passed and remains an outstanding gate.

## 7. Review note

**R-01 — strengthen the calendar content pin (non-blocking evidence hardening).** The current test checks the TARGET bundle ID/version, confirms a content hash exists, and checks that the hash is stable across identical executions and propagated into trace records. It does not compare the computed hash to a fixed, reviewed expected digest. The manifest is version-controlled and the content hash is included in run identity/provenance, so this is not a demonstrated runtime defect; however, a fixed expected digest would make the phrase “pinned calendar” a stronger executable assertion. Consider adding this before merge or explicitly accepting the current source-control pin as sufficient.

## 8. Governance boundary

This review does not authorize or perform PR creation, merge, deployment, PSL/FIR changes, SFI-15 work, valuation, external payment execution or settlement confirmation. The implementation and test evidence is reviewed only against the SFI-14 specification and the Project Owner's explicit authorizations.

**Next decision:** Project Owner authorization is required before creating the draft PR. Merge and deployment remain separate approval gates.
