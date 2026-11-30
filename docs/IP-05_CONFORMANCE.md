# IP-05 — Phoenix PSL/FIR 1.1 Integrated Conformance Evidence

**Status:** ACCEPTED by the Project Owner (2026-11-30); implementation and hosted CI evidence complete  
**Branch:** `psl-1.1/ip-05-phoenix-fixture`  
**Baseline:** IP-04 accepted at `3dc7bb34a0ac0592b82717436a7f708845f18bb4`; tested implementation commit `7b317c2f0540c54e92666691efd19040c457b87c`; pre-acceptance evidence dossier commit `89c0e276cb2a7d136c806aeabae89c4dbb3cc588`; formal acceptance record commit `ef475499db6fa1b1c8f3db9bec301b965cd585bb`. The branch comparison against the IP-04 acceptance commit reports **8 commits ahead, 0 behind**; the IP-05 delta contains only this dossier and the integrated Phoenix reference test file.  
**Scope:** integrated Phoenix reference scenarios for PSL 1.1 / FIR 1.1 / FK-RUNTIME 1.1

## 1. Scope and boundaries

This dossier records the integrated Phoenix reference conformance suite. It does not qualify a new release baseline and does not authorize a pull request, merge, deployment, migration, runtime transition, or promotion of PSL/FIR 1.1.

PSL 1.0 and FIR 1.0 remain frozen. Their schemas, models, canonicalization, hashing, golden vectors, and conformance artifacts are outside the change scope. M2 remains open; M3 remains inactive.

## 2. Integrated scenario coverage

Source: `tests/runtime/test_runtime_1_1_phoenix_reference.py`.

| Scenario | Evidence asserted |
|---|---|
| Full Phoenix lifecycle | 20 quarterly observations; deterministic initial/observation/maturity event stream; maturity below barrier; coupon memory and payment obligations; principal redemption |
| Autocall | Early termination at the second observation; coupon and principal obligations; no subsequent lifecycle processing |
| Barrier equality | Exactly 60% final worst-of level is treated as protected; full nominal redemption |
| Determinism and replay | Independently rebuilt event stream equality; replay produces identical state and records all event IDs as replayed |

The suite also checks provenance links from generated financial records to source events and contract hash, explicit PSL/FIR/runtime/event/canonicalization/conformance versions, settlement currency and precision, and maturity disposition.

## 3. Repository and branch evidence

- Branch exists: `psl-1.1/ip-05-phoenix-fixture`.
- Compared against IP-04 acceptance commit `3dc7bb34a0ac0592b82717436a7f708845f18bb4`: **8 commits ahead, 0 behind**.
- The current compare reports two changed paths in the IP-05 delta: `tests/runtime/test_runtime_1_1_phoenix_reference.py` (224 additions, no deletions) and this dossier. No baseline files are changed in this IP-05 delta.
- CI workflow: `.github/workflows/ci.yml`.
- The workflow runs the FK-RUNTIME 1.1 suite using `pytest -q tests/runtime/test_runtime_1_1_*.py` on Python 3.10, 3.11, and 3.12.

## 4. Hosted CI evidence — definitive

### Initial run and diagnosis

- Initial IP-05 run: [GitHub Actions #317](https://github.com/mkrdiop/finkernel-psl/actions/runs/46478249037).
- Commit: `d260a7f95ea1893ed6e8bcf49850a325abd2222c`.
- All three Python jobs failed in the integrated runtime test step, with 39 tests passed and 2 failed per matrix.
- Both failures were representation assertions: expected `55000.00` / `100000.00`, actual canonical decimal strings `55000` / `100000`.
- The FIR 1.1 decimal-string profile canonicalizes insignificant trailing zeroes; settlement precision is carried separately. The implementation's amounts and precision metadata were consistent with that contract. The incorrect expectations were corrected in the test; no runtime calculation, rounding rule, or FIR schema was changed.

### Corrective commit and successful rerun

- Corrective commit: `7b317c2f0540c54e92666691efd19040c457b87c`.
- Change: assert canonical settlement amount strings (`55000`, `100000`) and independently assert `precision == 2`.
- Definitive run: [GitHub Actions #318](https://github.com/mkrdiop/finkernel-psl/actions/runs/46482624861).
- Workflow: `Finkernel CI`; event: `push`; branch: `psl-1.1/ip-05-phoenix-fixture`.
- Run ID: `46482624861`; final conclusion: `success`.
- Verified head SHA equals the corrective commit above.

| Python | Job ID | Conclusion | FK-RUNTIME 1.1 integrated suite |
|---|---:|---|---:|
| 3.10 | `142073702883` | **success** | 41 passed |
| 3.11 | `142073702227` | **success** | 41 passed |
| 3.12 | `142073702698` | **success** | 41 passed |

All three jobs also passed schema validation, Python compilation, M1 compiler/schema/golden/property tests, FIR 1.1 model/canonicalization tests, PSL 1.0 and PSL/FIR 1.1 conformance plus baseline-isolation gates, production SFI-12 scheduler tests, and production SFI-13 lifecycle/trace/ledger tests.

Additional per-job test summaries from the hosted logs:
- M1 compiler/schema/golden/property: 139 passed.
- FIR 1.1 data model/canonicalization: 18 passed.
- PSL 1.0 and PSL/FIR 1.1 conformance/baseline isolation: 48 passed, 70 subtests passed.
- SFI-12 scheduler: 33 passed.
- SFI-13 lifecycle/trace/ledger: 23 passed.
- FK-RUNTIME 1.1 calendar/event/lifecycle/replay: 41 passed.

The evidence dossier was verified by [GitHub Actions #320](https://github.com/mkrdiop/finkernel-psl/actions/runs/46482996786), with all three Python matrix jobs successful. The formal Project Owner acceptance was recorded in commit `ef475499db6fa1b1c8f3db9bec301b965cd585bb`; that acceptance-only documentation commit did not change executable code.

## 5. Verification conclusion and remaining boundary

The IP-05 integrated Phoenix suite and full CI matrix are verified against implementation commit `7b317c2f0540c54e92666691efd19040c457b87c`. The subsequent dossier-only commits do not change source or test files. The earlier #317 failure is closed by the test-only correction and successful #318 rerun. The Project Owner formally accepted IP-05 on 2026-11-30 after review of the integrated scenario evidence and successful hosted CI matrix.

Evidence checklist:
1. Exact workflow run URL, run ID, branch and tested implementation SHA recorded.
2. Python 3.10, 3.11 and 3.12 jobs all successful.
3. Full Phoenix lifecycle, autocall, barrier equality, determinism and replay scenarios included.
4. Frozen PSL 1.0 / FIR 1.0 non-regression gate retained.
5. IP-05 acceptance decision recorded in this dossier and in the acceptance commit.

## 6. Acceptance boundary

**Formal Project Owner decision — ACCEPTED (2026-11-30).** IP-05 is accepted and closed. IP-04 remains accepted. M2 remains open; M3 remains inactive. This acceptance closes IP-05 only and does not authorize a PR, merge, deployment, migration, runtime transition, M2 closure, M3 activation, or PSL/FIR 1.1 baseline promotion.
