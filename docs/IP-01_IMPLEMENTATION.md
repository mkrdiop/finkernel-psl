# IP-01 — PSL 1.1 Schema & Compiler Path

**Status:** Implementation complete; final CI verification in progress  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## Implemented

- Separate PSL 1.1 JSON Schema and compiler entry point, with strict YAML parsing, explicit version dispatch, stable diagnostic codes and fail-closed validation.
- Fully typed immutable PSL 1.1 AST for product, contract/notional/settlement, underlyings and identifiers, reference aggregation, observation schedule, payoff components, performance terms, coupon settlement, autocall redemption, maturity redemption and typed coupon-memory disposition.
- Exact decimal parsing is retained by the existing strict YAML loader; the PSL 1.1 AST materializes numeric contractual values as `Decimal`.
- Optional valuation and metadata extension payloads are recursively frozen; risk measures are exposed as a typed tuple.
- Positive Phoenix PSL 1.1 source fixture, plus positive, negative, AST immutability, stable diagnostic and explicit PSL 1.0 compiler regression tests.
- CI now runs on `psl-1.1/**` branches and validates both PSL 1.0 and PSL 1.1 schemas before running the existing compiler, golden, property, PSL 1.0 conformance and runtime suites across Python 3.10, 3.11 and 3.12.

## Compatibility protections

- No PSL 1.0 schema, parser, AST, compiler, runtime, fixture, golden file or conformance vector is modified.
- PSL 1.1 has its own AST and compiler; PSL 1.0 documents are rejected by the 1.1 compiler, with no fallback or implicit conversion.
- The original PSL 1.0 compiler path remains available and is explicitly exercised against the frozen Phoenix PSL 1.0 fixture.
- IP-01 introduces no FIR 1.1 generation, runtime behavior, migration, merge or deployment.

## Verification

GitHub Actions run [#225](https://github.com/mkrdiop/finkernel-psl/actions/runs/46425706990) completed successfully for Python 3.10, 3.11 and 3.12, including schema validation, source compilation, compiler/schema/golden/property tests, PSL 1.0 runtime conformance vectors, scheduler tests and lifecycle/trace/ledger tests. A second CI run on the final fully typed AST revision is required before IP-01 acceptance.

**IP-02 is not started. M2 remains open. M3 remains inactive.**
