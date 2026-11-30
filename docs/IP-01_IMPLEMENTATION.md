# IP-01 — PSL 1.1 Schema & Compiler Path

**Status:** Implementation and test harness prepared; CI verification pending  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## Implemented

- Isolated PSL 1.1 JSON Schema with version-specific schema URI and mandatory coupon settlement currency, precision and rounding mode.
- Typed maturity coupon-memory disposition in the existing maturity-redemption payload.
- Version-isolated strict compiler entry point with explicit PSL 1.1 version guard and stable diagnostics.
- Immutable PSL 1.1 AST with explicit types for coupon settlement terms, maturity redemption and coupon-memory disposition; retained source sections are recursively frozen.
- Positive Phoenix PSL 1.1 source fixture derived from the frozen Phoenix product terms, with the new 1.1 contractual terms added.
- Positive and negative compiler tests, AST immutability checks, diagnostic-code checks and an explicit PSL 1.0 compiler regression check.
- CI workflow now includes `psl-1.1/**` transition branches and validates the PSL 1.1 JSON Schema. This allows the isolated branch to receive the same compiler, schema, golden, property and PSL 1.0 conformance checks without creating a pull request.

## Compatibility protections

- No PSL 1.0 schema, parser, AST, compiler, runtime, fixture, golden file or conformance vector is modified.
- The PSL 1.1 compiler rejects PSL 1.0 documents; no fallback or implicit conversion exists.
- No FIR generation, runtime behavior, migration, merge or deployment is introduced in IP-01.
- PSL 1.0 remains the default compiler path and retains its existing schema and runtime behavior.

## Verification gate

The CI workflow has been extended for this transition branch. IP-01 remains open until the resulting GitHub Actions runs are inspected and all relevant checks pass on the supported Python matrix, including the frozen PSL 1.0 regression suite and conformance corpus. Any failures must be resolved before IP-01 acceptance.

**IP-02 is not started. M2 remains open. M3 remains inactive.**
