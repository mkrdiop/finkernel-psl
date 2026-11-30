# IP-03 — FK-RUNTIME/1.1 Implementation Record

**Status:** IN PROGRESS — initial runtime increment implemented; CI verification pending  
**Branch:** `psl-1.1/ip-03-runtime`  
**Starting commit:** `4edbfb82b203bf4f1df2f3b793b45e78c3622dcb` (verified IP-02 branch head)  
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## 1. Runtime architecture audit

The existing production lifecycle reducer is PSL 1.0-specific:
- it accepts only `psl_version=1.0` and `fir_version=1.0`;
- it consumes the FIR 1.0 contract/provenance model;
- it applies PSL 1.0 coupon exact-representability eligibility rules;
- it rejects unresolved maturity coupon memory;
- its event schema and trace identify runtime/event version 1.0.

The PSL 1.1 compiler already emits a separate immutable PSL 1.1 AST. FIR 1.1 supplies an independent typed document envelope, configuration/contract hash boundaries and immutable lifecycle record types. The runtime must consume those versioned inputs directly and must not normalize them into FIR 1.0.

## 2. Binding IP-03 constraints

The runtime implementation must preserve the validated normative decisions:
- explicit runtime compatibility dispatch; no version inference or silent fallback;
- version identities remain independent: `PSL/1.1`, `FIR/1.1`, `FK-RUNTIME/1.1`, `FK-EVENT/1.1`, `FIR-C14N/1.1`, `FK-CONFORMANCE/1.1`;
- exact accrual and coupon-memory accumulation; no intermediate rounding;
- one explicit rounding operation only when a payment obligation is created, using the contract's currency, precision and rounding mode;
- retain exact amount, rounded settlement amount, precision/mode and signed rounding difference;
- explicit maturity disposition `pay_all` or `forfeit`, processed in the maturity-redemption slot;
- eligible maturity memory excludes amounts already converted into payment obligations;
- existing payment obligations survive maturity and are never recomputed;
- immutable lifecycle evidence and provenance; fail closed on missing/invalid policy or version/hash mismatch;
- PSL 1.0 / FIR 1.0 execution and outputs remain unchanged.

## 3. Initial implementation increment

New isolated package: `src/finkernel/runtime/v1_1/`.

Implemented:
- exact finite-decimal input validation; binary floats and booleans rejected;
- deterministic settlement rounding for `half_even`, `half_up` and `toward_zero`;
- immutable rounding result preserving exact amount, settlement amount, currency, precision, mode and signed difference;
- rounding primitive named and documented for payment-obligation creation only;
- dedicated tests for rounding modes, half ties, exact difference, invalid precision/currency, non-finite values and binary-float rejection.

Files:
- `src/finkernel/runtime/v1_1/rounding.py`
- `src/finkernel/runtime/v1_1/__init__.py`
- `tests/runtime/test_runtime_1_1_rounding.py`

## 4. Remaining IP-03 work

1. Define versioned runtime/event value objects and immutable execution input/result contracts.
2. Implement explicit compatibility dispatch for supported PSL/FIR/runtime/event tuples, preserving the PSL 1.0 reducer unchanged.
3. Implement the PSL 1.1 deterministic lifecycle reducer: observation scheduling/ordering, exact accrual and memory, payment-obligation creation, autocall interaction and maturity disposition.
4. Persist typed FIR 1.1 coupon-memory, payment-obligation, settlement and maturity-disposition evidence with contract/source provenance.
5. Implement deterministic event identity, replay/idempotency and terminal-state invariants for `FK-EVENT/1.1`.
6. Add negative tests for cross-version inputs, mismatched hashes, missing policy, duplicate actions, replay collisions, and existing-obligation survival.
7. Run the complete three-version CI matrix and prove the frozen PSL 1.0 regression suite remains unchanged.

## 5. Scope and release guardrails

- IP-03 only; IP-04 conformance expansion, IP-05 Phoenix fixture integration and IP-06 release review remain separate lots.
- No migration or implicit FIR conversion.
- No PR, merge or deployment.
- M2 remains open; M3 remains inactive.
