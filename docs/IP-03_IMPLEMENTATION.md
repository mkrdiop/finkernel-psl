# IP-03 — FK-RUNTIME/1.1 Implementation Record

**Status:** IN PROGRESS — event contract, strict dispatcher and first lifecycle-reducer increment implemented; full lifecycle validation remains open  
**Branch:** `psl-1.1/ip-03-runtime`  
**Starting commit:** `4edbfb82b203bf4f1df2f3b793b45e78c3622dcb` (verified IP-02 branch head)  
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## 1. Runtime architecture and compatibility

The existing production lifecycle reducer remains PSL 1.0-specific and is not imported or modified by this package. The new package `src/finkernel/runtime/v1_1/` is isolated.

The explicit compatibility table accepts only:
- PSL 1.0 + FIR 1.0 + runtime 1.0.0 + event 1.0
- PSL 1.1 + FIR 1.1 + FK-RUNTIME/1.1 + FK-EVENT/1.1

Mixed, unknown, or partially specified tuples fail closed. Dispatch does not perform conversion or fallback.

## 2. Implemented increments

### FK-EVENT/1.1
- Frozen event value object with schema version, kind, contract hash, effective date, source reference, canonical payload and sequence.
- Canonical JSON rejects binary floats and unsupported values.
- Event identity and event hash use SHA-256 with NUL-byte domain separation.
- Event streams reject duplicate identities, mixed contract hashes and non-deterministic ordering.

### FK-RUNTIME/1.1
- Exact decimal parsing and settlement rounding for `half_even`, `half_up`, `toward_zero`.
- Explicit version dispatch.
- Immutable runtime state/result values.
- First deterministic lifecycle reducer increment:
  - exact ACT/360, ACT/365F and 30/360 accrual;
  - coupon-memory accumulation without intermediate rounding;
  - coupon payment obligation creation with retained exact/rounded amount, currency, precision, mode and signed difference;
  - typed FIR 1.1 coupon-memory and payment-obligation evidence;
  - explicit maturity `pay_all` / `forfeit` evidence;
  - deterministic record IDs and source-event provenance;
  - processed-event tracking and duplicate replay no-op semantics;
  - terminal-state rejection and contract-hash checks.
- Tests cover event identity/hash determinism, float rejection, duplicate event IDs, strict dispatch, exact day-count arithmetic and settlement-date rules.

## 3. Deliberate fail-closed boundaries still to complete

The reducer increment is not yet a production-complete Phoenix lifecycle implementation. In particular:
- Business-day payment lags require an authoritative, versioned calendar provider; the current reducer rejects them rather than approximating holidays.
- Full observation schedule generation and calendar-adjustment integration remain to be wired to the approved scheduler/calendar artifacts.
- Autocall principal redemption and maturity capital redemption still need typed payment-obligation/evidence treatment.
- The fixing snapshot's source/hash and initial-fixing linkage need a complete runtime input envelope; current event payloads carry exact performance values and source references.
- Replay handling needs collision detection across previously processed event IDs against their original event hashes, plus durable storage adapter semantics.
- End-to-end conformance scenarios and full PSL 1.0 non-regression evidence remain outstanding.

## 4. Binding normative constraints

- No intermediate rounding during accrual or coupon-memory accumulation.
- One explicit rounding operation only at payment-obligation creation.
- Existing obligations survive maturity and are never recomputed or removed.
- Maturity disposition is processed only in the maturity-redemption event slot.
- Eligible maturity memory excludes amounts already converted into obligations.
- Missing/invalid policy and all version/hash mismatches fail closed.
- PSL 1.0 / FIR 1.0 schemas, models, canonicalization, hashing, golden vectors, reducer and regression artifacts remain unchanged.

## 5. Remaining IP-03 acceptance work

1. Complete event/replay identity collision checks and durable provenance linkage.
2. Integrate authoritative schedule, calendar and fixing-snapshot inputs.
3. Complete coupon, autocall, principal-redemption and maturity-redemption ordering and obligations.
4. Prove `pay_all` and `forfeit` end-to-end, including already-issued obligations surviving maturity.
5. Add comprehensive negative and lifecycle tests, including cross-version inputs, mismatched hashes, missing policy, duplicate actions, replay collisions and maturity invariants.
6. Run the complete Python 3.10/3.11/3.12 CI matrix on the final branch head and prove the frozen PSL 1.0 regression suite remains unchanged.

## 6. Scope and release guardrails

- IP-03 only; IP-04 conformance expansion, IP-05 Phoenix fixture integration and IP-06 release review remain separate lots.
- No migration or implicit FIR conversion.
- No PR, merge or deployment.
- M2 remains open; M3 remains inactive.
