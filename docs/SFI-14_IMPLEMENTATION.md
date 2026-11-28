# SFI-14 — Executable Reference Fixture Implementation

**Status:** Implementation artifacts committed on `sfi-14/executable-reference-fixture`; compiler, SFI-14 conformance tests and the in-scope regression suite executed successfully on Python 3.12.7. Full-suite collection remains blocked by two pre-existing environment/legacy-runtime issues documented below.
**Scope:** SFI-14 only. No runtime source, PSL/FIR schema, frozen contract, Phoenix fixture, or legacy runtime changes.

## 1. Fixture identity and PSL 1.0 compatibility

The executable reference is a distinct contract fixture:

- PSL source: `examples/sfi14_executable_reference/sfi14_executable_reference.yaml`
- FIR canonical golden: `tests/golden/sfi14_executable_reference_contract.canonical.json` (compiler output confirmed byte-for-byte after canonical JSON normalization by the SFI-14 conformance test)
- Synthetic fixing snapshot: `tests/fixtures/sfi14_synthetic_fixings_v1.json`
- TARGET calendar manifest: `tests/fixtures/sfi14_target_calendar_2027_2028.json`
- Conformance tests: `tests/conformance/test_sfi14_executable_reference.py`

The PSL 1.0 compiler registers the three-component `phoenix_autocallable` contract archetype as its supported combination of memory coupon, autocall and conditional capital protection. The new fixture therefore uses that existing PSL 1.0 subtype while retaining its own product ID, name, dates, synthetic underlyings, fixing source and economics. It is not a modification or replacement of the Phoenix economic-reference fixture. The runtime path remains generic; no product-specific runtime branch is introduced.

## 2. Accepted exact-coupon economics

- EUR 100,000 notional; 10.95% annual coupon; ACT/365F.
- Exact daily accrual: EUR 30.00.
- Inception 2027-01-14; maturity 2028-01-14.
- Quarterly observations: 2027-04-14, 2027-07-14, 2027-10-14, 2028-01-14.
- Accrual periods: 90, 91, 92 and 92 days (365 days total).
- Worst-of basket of three synthetic EUR underlyings.
- Coupon barrier 50%; coupon memory accumulates and releases exactly.
- Autocall from observation 2 at 100%; terminal; `pay_all`.
- Maturity capital barrier 60%; equality protected; below-barrier principal equals notional multiplied by final worst-of performance.
- Three TARGET business-day payment lag.
- Coupon precision two decimals; no rounding is introduced.

The arithmetic identity is:

`100000 × 0.1095 ÷ 365 = 30`

Thus each accrued day is exactly EUR 30.00 and every period/memory amount is exactly representable to cents.

## 3. TARGET calendar provenance

The pinned calendar manifest covers 2027-01-01 through 2028-12-31 and includes weekends plus the TARGET closing days (1 January, Good Friday, Easter Monday, 1 May, 25 December and 26 December). Dates are aligned with the European Central Bank's published calendar:
https://www.ecb.europa.eu/ecb/contacts/working-hours/html/index.en.html

The ECB marks TARGET closing days with an asterisk. The runtime calendar is an immutable test bundle with explicit identity, version, provenance text, supported range and content hash calculated by the existing `CalendarBundle` implementation.

## 4. Implemented conformance coverage

The SFI-14 test module covers:
- Compiler/FIR golden conformance and distinct fixture identity.
- Exact 365-day schedule and daily accrual.
- Pinned calendar and settlement-date resolution.
- Baseline coupon cashflows, maturity principal and reconciliation.
- Coupon failure, exact memory accumulation and release.
- Autocall at observation 2, `pay_all`, terminal state and principal.
- Maturity above, at and below the 60% barrier.
- Unresolved coupon memory at maturity failing closed.
- Missing and duplicate fixings failing closed.
- Deterministic run, trace and ledger outputs.
- All six same-date priority permutations.
- Due-date obligations remaining `UNSETTLED`.

Test module: `tests/conformance/test_sfi14_executable_reference.py`.

## 5. Requirement mapping

| Specification requirement | Implementation artifact / test |
|---|---|
| REQ-01/02 canonical source and FIR 1.0 | PSL source, FIR golden; `test_fixture_compiles_to_fir_1_0_golden` |
| REQ-03 Phoenix separation | Separate product ID/source/golden; `test_fixture_is_distinct_from_phoenix_and_preserves_frozen_contract` |
| REQ-04 exact accrual | `test_exact_coupon_arithmetic_and_one_year_schedule` |
| REQ-05/06/07 coupon pass, fail and memory | Baseline and memory-release lifecycle tests |
| REQ-08/09/10 autocall and pay_all | Autocall lifecycle test |
| REQ-11/12/13 maturity barrier | Parameterized above/equal/below maturity test |
| REQ-14 unresolved memory | Fail-closed maturity-memory test |
| REQ-15 terminal suppression | Autocall lifecycle test; suppression trace assertion |
| REQ-16 same-date priority | All-six-permutations test |
| REQ-17 fixing integrity | Missing/duplicate fixing test |
| REQ-18 calendar integrity | Pinned TARGET calendar and settlement-date test |
| REQ-19 ledger reconciliation | Baseline lifecycle and reconciliation test |
| REQ-20 provenance | Trace records carry contract/calendar/fixing hashes; `CashflowLedger.reconcile` verifies one-to-one trace-to-ledger entry linkage; see `docs/SFI-14_EVIDENCE_REVIEW.md` |
| REQ-21 determinism | Identical-input run/trace/ledger test |
| REQ-22 settlement boundary | UNSETTLED ledger and settlement-event test |
| REQ-23 Phoenix limitations | Existing Phoenix source and golden are untouched; original PSL 1.0 limitation assessment remains in SFI-14 Notion design |
| REQ-24 scope isolation | Change set contains only SFI-14 fixture, manifest, test and documentation additions |

## 6. Protected boundaries

No edits were made to:
- `examples/phoenix_autocall_worst_of/phoenix_autocall.yaml`
- `tests/golden/phoenix_fir_v1.json`
- `tests/golden/phoenix_contract.canonical.json`
- PSL 1.0 or FIR 1.0 schemas/specifications/canonicalizer.
- SFI-11, SFI-12 or SFI-13 runtime implementation.
- Legacy runtime prototype.

No SFI-15, SFI-20, valuation, Monte Carlo, external market data, payment execution, settlement confirmation or deployment work is included.

## 7. Verification evidence and remaining gates

Execution was authorized by the Project Owner on 2026-11-28. The following commands were run locally on Windows using Python 3.12.7 and the repository's configured pytest environment:

| Verification | Result |
|---|---|
| PSL 1.0 compile + canonical FIR 1.0 golden comparison + repeat-compile hash determinism (`test_fixture_compiles_to_fir_1_0_golden`) | Passed |
| Focused SFI-14 conformance (`pytest tests/conformance/test_sfi14_executable_reference.py -q`) | **19 passed** |
| In-scope compiler, conformance, lifecycle/scheduler, unit and golden regression suite | **215 passed; 70 subtests passed** |
| `git diff --check` | Passed |

The first focused run exposed two test defects, not runtime/compiler defects: the module-scoped compiled fixture depended on the function-scoped compiler fixture, and the same-date priority permutations generated an invalid barrier ordering. The compiled fixture now uses function scope. The priority test now uses valid ordering (coupon barrier 0.70, autocall threshold 0.80, capital barrier 0.60) and maturity performance 0.85 so coupon, autocall and capital redemption are all eligible on the same date. The PSL 1.0 compiler's validation rules were not changed. The corrected SFI-14 module then passed all 19 tests.

A full `pytest -q` collection was also attempted but did not complete. Two residual blockers are retained explicitly: (1) the local Python environment lacks `hypothesis`, which is declared in `pyproject.toml` under the `dev` optional dependency set and imported by `tests/property/test_hash_properties.py`; this is an incomplete local environment, while CI installs `.[dev]`; and (2) the legacy `tests/runtime/test_execution_runtime.py` imports `FinancialExecutionRuntime` from `finkernel.runtime.engine`, whose import chain attempts to import `FIRModel` from `finkernel.fir.models`, where no `FIRModel` is defined. This is a pre-existing legacy-runtime compatibility issue outside SFI-14 and is not in the current CI workflow's targeted test commands. Neither residual was changed or represented as passing. The in-scope regression command excluded the blocked property and legacy-runtime modules and completed with 215 passing tests and 70 passing subtests.

No GitHub Actions workflow/CI was triggered. The configured workflow targets pull requests to `main`, installs `.[dev]`, and includes `tests/conformance` (therefore SFI-14) plus compiler/property, scheduler and lifecycle suites on Python 3.10/3.11/3.12. No PR was created, merged or deployed. See `docs/SFI-14_EVIDENCE_REVIEW.md` for the formal review and residual limitations. No SFI-15 work, PSL/FIR schema change, rounding semantic change, Phoenix fixture modification, payment execution or settlement confirmation was performed. A passing test suite is not itself Project Owner acceptance; PR review, merge authorization and deployment remain separate gates.
