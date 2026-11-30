# IP-01 — PSL 1.1 Schema & Compiler Path

**Status:** Implementation and verification complete  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`  
**Verified code commit:** `72487a378f44b1b8f3b1119855a81299926b55b4`

## Implemented

- Separate PSL 1.1 JSON Schema and compiler entry point, with strict YAML parsing, explicit version dispatch, stable diagnostic codes and fail-closed validation.
- Fully typed immutable PSL 1.1 AST for product, contract/notional/settlement, underlyings and identifiers, reference aggregation, observation schedule, payoff components, performance terms, coupon settlement, autocall redemption, maturity redemption and typed coupon-memory disposition.
- Exact decimal parsing is retained by the strict YAML loader; numeric contractual values are materialized as `Decimal`.
- Optional valuation and metadata extension payloads are recursively frozen; risk measures are exposed as a typed tuple.
- Positive Phoenix PSL 1.1 source fixture, plus positive, negative, AST immutability, stable diagnostic and explicit PSL 1.0 compiler regression tests.
- CI runs on `psl-1.1/**` branches and validates both PSL 1.0 and PSL 1.1 schemas before running the existing compiler, golden, property, PSL 1.0 conformance and runtime suites.

## Verification — PASS

GitHub Actions run [#230](https://github.com/mkrdiop/finkernel-psl/actions/runs/46426004074) completed successfully on the verified code commit across Python 3.10, 3.11 and 3.12.

All three matrix jobs passed:
- PSL 1.0 and PSL 1.1 JSON Schema validation;
- Python source compilation;
- compiler, schema, golden and property tests, including PSL 1.1 Phoenix positive/negative tests and the explicit PSL 1.0 compiler regression test;
- PSL 1.0 runtime specification conformance vectors;
- production scheduler tests;
- production lifecycle, trace and ledger tests.

The baseline comparison confirms that the transition branch is 17 commits ahead and 0 behind the frozen baseline. The diff contains only the PSL 1.1 package/schema/fixture/tests, dependency declaration, CI branch/schema validation and IP-01 record; no PSL 1.0 source, schema, runtime, golden or conformance artifact was modified.

## Boundary

IP-01 is complete. IP-02 (FIR 1.1) has **not** been started. No PR, merge, deployment, migration or M2 acceptance has occurred. PSL 1.0/FIR 1.0 remain frozen; M2 remains open; M3 remains inactive.
