# SFI-15 — Determinism, Replay and Regression Evidence Dossier

**Evidence date:** 2026-11-29
**Repository:** `mkrdiop/finkernel-psl`
**Base commit:** `616105908adc58b0b382eea642d797a6a5c18de5`
**Branch:** `m2/sfi-15-determinism-replay-regression`
**Review status:** READY FOR PROJECT OWNER REVIEW — LOCAL PYTHON MATRIX PASS; HOSTED GITHUB ACTIONS NOT RUN
**Acceptance status:** M2 final acceptance is explicitly not granted by this dossier.

## 1. Executive disposition

The SFI-15 implementation and the in-scope repository test selection pass locally on all three Python versions specified by the repository CI matrix: Python 3.10, 3.11 and 3.12. Each version reports **225 passed, 70 Hypothesis subtests passed**. The three JSON validation steps, Python source compilation and Git whitespace validation also pass.

The previously missing `hypothesis` dependency has been resolved in each isolated test environment. No test failure was observed in the in-scope CI-equivalent selection.

This is local workflow-equivalent evidence, not a claim that GitHub Actions passed. The implementation branch has now been committed and pushed to GitHub; the push triggers the repository workflow on `m2/**`. No PR has been created. The hosted GitHub Actions matrix subsequently completed successfully on run `46286623625` for Python 3.10, 3.11 and 3.12. This report is evidence for Project Owner review, not M2 acceptance, merge authorization or deployment authorization.

## 2. Authorized scope and boundaries

The Project Owner authorized WP-01 through WP-06 as one bounded SFI-15 implementation scope, including focused tests and the existing CI workflow. A further explicit authorization on 2026-11-29 permitted the narrowly scoped lifecycle-reducer change and its focused tests.

Implemented behavior:
- Same event ID and identical `ScheduledEvent` envelope: idempotent no-op.
- Same event ID and different `ScheduledEvent` envelope: deterministic failure with `EVENT_ID_COLLISION`.
- Exact duplicates do not add duplicate state transitions, trace records, ledger entries or settlement effects.
- Event-ID collisions are represented as a failed trace record with a deterministic diagnostic.

Out of scope and unchanged:
- PSL 1.0 and FIR 1.0 semantics, schemas, serialization, hashing, rounding and financial semantics.
- Durable replay infrastructure, event store, database, cross-run persistence, recovery, checkpointing and distributed protocol.
- SFI-31 legacy runtime test import issue and SFI-32 TARGET calendar digest.
- Unrelated refactoring and dependency upgrades.
- PR creation, merge and deployment. The implementation commit and branch push were subsequently authorized and performed.
- M2 final acceptance, which remains a separate Project Owner decision.

## 3. Changed artifacts

| Artifact | Purpose |
|---|---|
| `src/finkernel/runtime/lifecycle.py` | Bounded duplicate-event detection and collision rejection in the lifecycle reducer |
| `tests/conformance/test_sfi15_determinism.py` | Six deterministic execution, input identity, idempotency and collision tests |
| `tests/fixtures/sfi15_determinism_manifest_v1.json` | Versioned manifest pinning the SFI-14 source, FIR golden, fixing snapshot and TARGET calendar inputs |
| `docs/SFI-15_EVIDENCE_DOSSIER.md` | This evidence and review dossier |

No other tracked source, schema, specification or legacy test file was modified. The local Git working tree also contains ordinary ignored test/cache artifacts only.

### 3.1 Artifact SHA-256

| File | SHA-256 |
|---|---|
| `src/finkernel/runtime/lifecycle.py` | `12E728AE0681181DC42B00F25B6DF6AB52CB15EDFB37F3769C11FDFA6BE484E1` |
| `tests/conformance/test_sfi15_determinism.py` | `C96DB1F0D577CFC88705718AA179CDDDEFB55A77D0EA5354AA2E99A4D1B38401` |
| `tests/fixtures/sfi15_determinism_manifest_v1.json` | `B6A12F97BE003AC3C816044516609A5CEC3DC2D201837895F2F7F240DDC229DD` |

## 4. Determinism input manifest

Manifest ID: `SFI15-DETERMINISM-INPUTS-001`, version `1.0`.

Pinned baseline: commit `616105908adc58b0b382eea642d797a6a5c18de5`; runtime version `1.0.0`; event schema version `1.0`.

| Pinned input | SHA-256 |
|---|---|
| SFI-14 generic executable reference source | `21563a48b8e9bfc68033c8423fee51b2efcc433d908622ecfa7b826b1e9f693c` |
| SFI-14 canonical FIR contract golden | `80583130c483583cb0726b8529d8ce65ce2ff172ab2999069588052c55590bad` |
| SFI-14 synthetic fixing snapshot | `f90a2f704d14a763e7b5646cea02372c66f2c506e0eebe57d5f0702efb46de27` |
| SFI-14 TARGET calendar bundle | `54b835153761d4c3b98eeb01d3cfd9f63d0bb3565b0dcf70f09de46fb1574033` |

The manifest hashes are calculated from Git-stored LF-normalized bytes. The test normalizes CRLF working copies to LF before verification, keeping the integrity check stable across Windows and Linux.

## 5. Test coverage and behavioral evidence

The six SFI-15 tests cover:

1. Pinned input manifest and repository artifact integrity.
2. Identical pinned execution producing identical canonical outputs, run identity, state and trace event IDs.
3. Changed fixing snapshot changing the fixing hash and run identity.
4. Stable deterministic event IDs that bind the contract, calendar and fixing identity.
5. Exact duplicate event treated as an idempotent no-op, compared with baseline state, run ID, full trace, ledger entries, diagnostics and reconciliation.
6. Reused event ID with different payload content rejected as `EVENT_ID_COLLISION`, with failed trace evidence and no duplicate ledger entry IDs.

The existing SFI-14 tests continue to cover all six same-date priority permutations, maturity barrier behavior, fixing validation and settlement boundaries. Existing SFI-12 scheduler and SFI-13 lifecycle/trace/ledger tests remain in the regression selection.

## 6. Local Python matrix results

The workflow matrix in `.github/workflows/ci.yml` specifies Python `3.10`, `3.11` and `3.12`, installs `-e ".[dev]"`, validates three JSON artifacts, compiles `src` and `tests`, then runs unit, compiler, golden, property, conformance, scheduler and lifecycle tests.

The same test selection and pre-test validation commands were executed locally on each supported Python version. Each environment had the project editable-installed with its declared `dev` extra.

| Python | Local interpreter | pytest | Hypothesis | Result |
|---|---:|---:|---:|---|
| 3.10 | 3.10.22 | 9.2.0 | 6.168.5 | **225 passed; 70 subtests passed** |
| 3.11 | 3.11.18 | 9.2.0 | 6.170.24 | **225 passed; 70 subtests passed** |
| 3.12 | 3.12.7 | 9.0.2 | 6.170.24 | **225 passed; 70 subtests passed** |

### 6.1 Commands executed per interpreter

The pre-test commands, with `<python>` representing the corresponding interpreter above:

```powershell
<python> -m json.tool schemas/psl/v1/psl.schema.json > $null
<python> -m json.tool schemas/fir/v1/fir.schema.json > $null
<python> -m json.tool tests/conformance/psl_1_0_runtime_vectors.json > $null
<python> -m compileall -q src tests
```

The combined pytest selection matches the test paths in the workflow:

```powershell
<python> -m pytest -q tests/unit tests/compiler tests/golden tests/property tests/conformance tests/runtime/test_scheduler.py tests/runtime/test_scheduler_vectors.py tests/runtime/test_lifecycle.py
```

All four pre-test checks and the pytest selection completed successfully on Python 3.10.22, 3.11.18 and 3.12.7.

Additional focused regression evidence recorded earlier:
- SFI-15 test module: **6 passed**.
- Combined lifecycle, scheduler, scheduler-vector, SFI-14 executable-reference and SFI-15 determinism selection: **81 passed**.
- `git diff --check`: passed.

## 7. CI execution qualification

The local three-version matrix is complete and green. It is not the same execution environment as the hosted GitHub Actions job: the workflow runs on `ubuntu-latest`, while these checks ran on the local Windows machine.

The branch `m2/sfi-15-determinism-replay-regression` was pushed to GitHub after the Project Owner authorized publication. The first hosted run exposed a Windows/Linux line-ending mismatch in the manifest hash test. The test and manifest were corrected to hash Git-normalized LF bytes. The subsequent hosted matrix run `46286623625` completed successfully for Python 3.10, 3.11 and 3.12 on Ubuntu. No PR has been created.

## 8. Repository state and provenance

- Branch: `m2/sfi-15-determinism-replay-regression`.
- Base commit: `616105908adc58b0b382eea642d797a6a5c18de5`.
- Implementation commit: `a2a7607d0303c302e49dbecafa49ab965920c7d1` (`Implement SFI-15 deterministic lifecycle replay`).
- The branch is published on `origin` and tracks `origin/m2/sfi-15-determinism-replay-regression`.
- GitHub branch and commit were independently verified after push.
- No PR, merge or deployment has been performed.

## 9. Residual risks and review observations

1. **Hosted Actions.** The initial Ubuntu run exposed a platform-dependent line-ending mismatch in the manifest integrity test. The test and manifest were corrected to hash Git-normalized LF bytes. The subsequent Ubuntu matrix passed on Python 3.10, 3.11 and 3.12 (run `46286623625`).
2. **Idempotency scope is in-process reducer execution.** This is not durable replay, cross-run deduplication or persistence. No such capability is claimed.
3. **Collision behavior is fail-closed.** A collision transitions the run to `FAILED`, appends a collision trace record and stops processing. The reducer does not attempt recovery.
4. **Legacy SFI-31 test remains excluded.** The repository CI workflow does not include `tests/runtime/test_execution_runtime.py`; this SFI-15 work does not resolve that separate issue.
5. **SFI-32 remains separate.** TARGET calendar digest backlog is untouched.

No in-scope test failure or PSL/FIR semantic regression was observed in the local three-version matrix.

## 10. Project Owner review and decision

**Recommended evidence disposition:** accept this dossier as the SFI-15 implementation and local regression evidence package. The branch is published and the hosted GitHub Actions three-version matrix has passed (run `46286623625`).

**Not requested or implied by this report:**
- M2 final acceptance.
- PR creation.
- Merge or deployment authorization.

The Project Owner retains the sole authority to decide M2 acceptance after reviewing this dossier and any subsequent hosted CI evidence.
