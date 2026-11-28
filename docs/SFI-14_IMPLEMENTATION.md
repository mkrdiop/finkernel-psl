# SFI-14 — Executable Reference Fixture Implementation

**Status:** Implementation artifacts committed on `sfi-14/executable-reference-fixture`. Tests and CI have not been executed; separate Project Owner authorization is required.
**Scope:** SFI-14 only. No runtime source, PSL/FIR schema, frozen contract, Phoenix fixture, or legacy runtime changes.

## 1. Fixture identity and PSL 1.0 compatibility

The executable reference is a distinct contract fixture:

- PSL source: `examples/sfi14_executable_reference/sfi14_executable_reference.yaml`
- FIR canonical golden candidate: `tests/golden/sfi14_executable_reference_contract.canonical.json` (prepared from the existing canonical FIR 1.0 shape; compiler confirmation remains pending)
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
| REQ-20 provenance | Compiler/FIR and runtime trace are produced by existing interfaces; further evidence review remains |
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

## 7. Verification and remaining authorization gate

Implementation artifacts have been committed to the dedicated branch. The FIR golden is a candidate prepared by applying the accepted fixture terms to the existing canonical FIR 1.0 contract shape; it has not yet been confirmed by the compiler. **No tests, compiler execution, CI workflow, or runtime execution have been performed** because execution remains a separate authorization gate.

After explicit test-execution authorization, run the existing compiler/golden suite, focused SFI-14 conformance tests, existing SFI-11/SFI-12/SFI-13 regression suite, lint/static checks and supported Python CI matrix. Capture commit SHA, workflow run, job results, environment, trace/ledger evidence and deterministic hashes.

A passing test suite is not itself Project Owner acceptance. PR review, merge authorization and deployment remain separate gates.
