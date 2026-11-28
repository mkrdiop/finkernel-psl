# SFI-13 — Cashflow Ledger and Lifecycle Trace

**Implementation scope:** WP-01 through WP-05
**Authorization:** PO-DEC-FK-SFI13-001 — APPROVE
**Normative baseline:** PSL 1.0 / FIR 1.0 and docs/PSL_1.0_RUNTIME_CONTRACT.md
**Dependencies:** SFI-11 runtime contract and SFI-12 deterministic scheduler

## 1. Purpose and boundary

SFI-13 adds the deterministic contractual reducer, immutable lifecycle trace and immutable cashflow ledger. It consumes a validated FIR 1.0 document, the SFI-12 calendar-backed scheduler and an immutable fixing snapshot.

The implementation is contractual execution only. It does not price, simulate, calibrate, interpolate market data or infer missing contractual terms. It does not change PSL 1.0, FIR 1.0, their schemas, canonicalization or contract hash.

The pre-existing legacy runtime prototype remains untouched and is not a production baseline.

## 2. Runtime inputs

### 2.1 FIR document

The reducer requires a typed FIR 1.0 document with:
- matching canonical contract hash;
- PSL and FIR provenance versions equal to 1.0;
- explicit fixing, performance, coupon, event-priority, redemption and settlement terms.

### 2.2 Calendar scheduler

The reducer uses an EventScheduler backed by an immutable SFI-12 CalendarBundle. The exact bundle content hash is included in event IDs and run identity. Observation and settlement calendars remain separate.

### 2.3 Fixing snapshot

FixingSnapshot is an immutable tuple of FixingRecord values. Each record carries a stable source-record ID, underlying ID, fixing date, source, exact decimal value and either:
- a price field and underlying currency (PRICE); or
- an explicit base/quote currency pair (FX).

The snapshot content hash is canonical and order-independent. Duplicate record IDs, duplicate fixing keys, missing values, conflicting currencies and incomplete baskets fail closed. Binary floating-point fixing values are rejected.

For convert_to_product_currency, FX fixings are keyed by underlying, fixing date, source and the exact currency pair implied by the FIR quote convention. product_per_underlying means quote currency per unit of base underlying currency; underlying_per_product uses the inverse pair. For quanto, the single explicit FIR rate is applied at both endpoints and therefore cancels in normalized price-over-initial performance; the runtime validates the one-foreign-currency PSL 1.0 restriction.

## 3. Lifecycle reducer

The reducer processes the SFI-12 event stream in deterministic date/phase/component-priority order.

Supported lifecycle states:
- PENDING
- ACTIVE
- TERMINATED_AUTOCALL
- MATURED
- FAILED

The reducer records each event's previous and resulting state, condition operands/results, fixing record references, coupon-memory balance, emitted ledger IDs and termination/suppression reason.

Autocall and maturity are contractual terminal states. A failed run is a technical/input failure, never a contractual termination. Events after a terminal state are suppressed, while the trace retains the suppression reason.

The SFI-12 event stream does not currently include a maturity fixing when maturity is not itself an observation date. SFI-13 therefore adds a deterministic phase-0 observation-fixing event for that maturity date when needed. It uses the same event identity contract and fixing snapshot hash; no scheduler or FIR schema change is made.

## 4. Cashflow ledger

Each immutable CashflowEntry includes:
- deterministic entry ID and one source event ID;
- cashflow type and component ID;
- exact positive Decimal amount and currency;
- explicit ISSUER_TO_HOLDER direction;
- contractual event date and contractual payment date;
- accrual start/end dates where applicable;
- exact calculation inputs and rounding evidence;
- UNSETTLED status.

The ledger rejects duplicate entry IDs and duplicate contractual actions. Its reconciliation method verifies that every ledger entry is emitted by exactly one trace event and returns event-level totals.

For each ledger entry, the reducer emits a deterministic phase-2 CASHFLOW_SETTLEMENT due-date event. It records the contractual payment date and ledger reference only; it does not update the ledger to settled. A payment date earlier than the event creating the obligation is rejected to preserve chronological event order. The payment date is a contractual due date, not evidence that an external payment has occurred. SFI-13 does not connect to payment rails, custody systems or settlement confirmations; no entry is marked settled.

## 5. Exact arithmetic and fail-closed restrictions

Contractual amounts, fixing values, thresholds, coupon memory and normalized performance use exact decimal/rational arithmetic. Binary floating-point is prohibited.

PSL 1.0 runtime restrictions are enforced:
- 30_360 is execution-ineligible because its precise variant is undefined.
- Contracts requiring unresolved first or last stub construction are rejected.
- Coupon/memory amounts must be exactly representable at the declared coupon precision; PSL 1.0 defines no rounding stage, so no rounding is invented. Unpaid memory remains exact.
- Principal amounts must have an exact finite Decimal representation; FIR 1.0 has no principal rounding contract.
- Unpaid coupon memory at maturity is rejected because FIR 1.0 defines no maturity disposition for it.
- Missing or duplicate fixings, incomplete baskets, unsupported FX inputs, unknown events, invalid transitions and trace/ledger inconsistencies fail closed.

No contractual cashflow is emitted when preflight fails. If an invariant fails during reduction, the run transitions to FAILED and no later contractual event is processed.

## 6. Determinism and replay boundary

Run IDs and cashflow entry IDs are deterministic hashes of canonical input/event identity. Identical FIR, calendar and fixing snapshot inputs produce identical run, trace and ledger values.

This does not implement the durable replay/idempotency subsystem assigned to SFI-15. SFI-13 provides deterministic in-memory results and duplicate-action checks within a run; it does not provide persistent execution storage, cross-run replay orchestration or external settlement evidence.

## 7. Work-package mapping

| Work package | Implementation |
|---|---|
| WP-01 Lifecycle reducer | src/finkernel/runtime/lifecycle.py |
| WP-02 Lifecycle trace | src/finkernel/runtime/trace.py |
| WP-03 Cashflow ledger | src/finkernel/runtime/ledger.py |
| WP-04 Reconciliation and integrity | Ledger/trace linkage, deterministic identities and fail-closed checks |
| WP-05 Conformance tests | tests/runtime/test_lifecycle.py |

## 8. Explicit exclusions

- No PSL 1.0 or FIR 1.0 schema changes.
- No Phoenix-specific scheduler or payoff assumptions.
- No valuation, pricing, Monte Carlo or quantitative simulation engine.
- No SFI-14 Phoenix reference product.
- No SFI-15 durable replay/idempotency architecture.
- No payment execution or external settlement confirmation.
- No changes to the legacy runtime prototype.
