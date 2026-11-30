# IP-03 — FK-RUNTIME/1.1 Implementation Record

**Status:** IMPLEMENTATION INCREMENT VERIFIED — calendar-backed schedule, event dispatch, lifecycle reduction and focused tests pass; formal IP-03 closure still subject to remaining release/conformance review  
**Branch:** `psl-1.1/ip-03-runtime`  
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## 1. Calendar and observation schedule

- Reuses the immutable calendar primitives (`CalendarDefinition`, `CalendarBundle`, `CalendarRegistry`) without invoking the PSL 1.0 event scheduler.
- Requires explicit bundle ID/version for registry resolution and checks the content hash.
- Enforces supported calendar date ranges, weekend/holiday rules, business-day conventions and calendar/business-day payment lags.
- `build_observation_plan` generates anchored nominal dates, adjusted effective dates, observation indices and accrual-start dates from FIR 1.1.
- `build_lifecycle_event_stream` creates the initial-fixing, observation-fixing and maturity-redemption stream from the contractual schedule and exact fixing snapshots.
- The reducer validates every event's calendar hash, fixing date, observation index/effective date/accrual start, and maturity date against the contract-derived schedule.

## 2. Event identity, provenance and replay

- FK-EVENT/1.1 uses canonical JSON, rejects binary floats, and uses SHA-256 with NUL-byte domain separation for identity and event hash.
- RuntimeEvent verifies that the supplied event ID matches its canonical identity.
- Event streams reject duplicate IDs, mixed contract hashes and non-deterministic ordering.
- Runtime state retains both processed event IDs and their original hashes.
- Same-ID/same-hash replay is a no-op; same-ID/different-hash replay fails closed.
- Initial fixing snapshots are checked against the declared source and exact underlying set.

## 3. Lifecycle, coupons and payment obligations

- PSL 1.1 reducer remains isolated under `src/finkernel/runtime/v1_1/`; no PSL 1.0 reducer changes.
- Exact ACT/360, ACT/365F and 30/360 accrual; no intermediate rounding.
- Coupon obligations preserve exact amount, rounded amount, currency, precision, rounding mode, signed difference, due date and FIR provenance.
- Principal obligations are distinct immutable runtime records, with exact/rounded amounts, settlement terms, source event/hash and provenance. They do not alter the frozen FIR 1.1 coupon-memory payment-obligation schema.
- Autocall principal redemption and maturity principal redemption are created as separate principal obligations.
- Contractual same-date priority is applied: when autocall precedes coupon, current-period coupon evaluation is suppressed; only previously accumulated memory is disposed. When coupon precedes autocall, coupon is evaluated first.
- Autocall unpaid memory follows `pay_all` / `forfeit`.
- Maturity coupon memory follows the explicit `pay_all` / `forfeit` action and creates typed FIR 1.1 disposition evidence.
- Previously created coupon and principal obligations remain in runtime state after maturity; maturity does not erase or recompute them.

## 4. Tests and non-regression

New FK-RUNTIME 1.1 tests cover:
- versioned calendar schedule generation and hash mismatch;
- calendar-day and business-day settlement lags, holidays and out-of-range dates;
- event generation from the contractual schedule and fixing snapshots;
- strict schedule/fixing validation;
- event identity, canonical hash, duplicate and replay-collision behavior;
- coupon/autocall same-date priority and autocall unpaid-coupon policy;
- maturity `pay_all` / `forfeit`, principal obligations and survival of previously issued obligations.

CI now runs `tests/runtime/test_runtime_1_1_*.py` in the Python 3.10, 3.11 and 3.12 matrix, in addition to the existing PSL 1.0 runtime conformance, scheduler, lifecycle, trace and ledger suites.

A GitHub compare against frozen baseline commit `4137f31f13655d89a722c2213227daae44f2a42b` showed 88 commits ahead, 0 behind. No existing PSL 1.0 runtime, scheduler, schema, model, canonicalization, hash, golden-vector or conformance source file appears as modified in the comparison; PSL 1.1 artifacts are separate additions. The workflow and project configuration changes belong to the previously approved versioned implementation work.

## 5. Remaining verification / boundaries

- Final CI passed on the documented branch head `b1133dd5195c30e916f3fa0db90e9b039672cac7` across Python 3.10, 3.11 and 3.12: [GitHub Actions run #46455172592](https://github.com/mkrdiop/finkernel-psl/actions/runs/46455172592). Earlier failed runs were diagnostic iterations; they are superseded by this green matrix.
- Review the complete three-version matrix after the latest test additions and resolve any further failures before declaring IP-03 complete.
- Principal obligations are immutable runtime-level records with provenance; FIR 1.1's frozen typed payment-obligation record remains specifically coupon-memory sourced. Extending FIR's typed record taxonomy would require a separately governed FIR version change and is not silently introduced here.
- No durable external persistence adapter or actual settlement execution is introduced; callers must persist returned immutable runtime state and obligations in their authorized storage layer.
- No PR, merge, deployment or migration.
- IP-04 conformance expansion, IP-05 Phoenix fixture integration and IP-06 release review remain separate lots.
- M2 remains open; M3 remains inactive.
