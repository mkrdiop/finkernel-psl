# IP-01 — PSL 1.1 Schema & Compiler Path

**Status:** Implementation increment 2 — typed AST and Phoenix source fixture added  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## Implemented

- Isolated PSL 1.1 JSON Schema with version-specific schema URI and mandatory coupon settlement currency, precision and rounding mode.
- Typed maturity coupon-memory disposition in the existing maturity-redemption payload.
- Version-isolated strict compiler entry point with explicit PSL 1.1 version guard and stable diagnostics.
- Immutable PSL 1.1 AST with explicit types for coupon settlement terms, maturity redemption and coupon-memory disposition; retained source sections are recursively frozen.
- Positive Phoenix PSL 1.1 source fixture derived from the frozen Phoenix product terms, with only the new 1.1 contractual terms added.
- Positive, negative, immutability and fail-closed compiler tests.

## Compatibility protections

- No PSL 1.0 schema, parser, AST, compiler, runtime, fixture, golden file or conformance vector is modified.
- The PSL 1.1 compiler rejects PSL 1.0 documents; no fallback or implicit conversion exists.
- No FIR generation, runtime behavior, migration, merge or deployment is introduced in IP-01.

## Verification still required

- Execute the focused PSL 1.1 compiler tests and frozen PSL 1.0 regression suite in the repository environment.
- Review CI evidence and confirm the 1.0 conformance corpus and golden outputs remain unchanged.
- Resolve any failures before IP-01 acceptance.

IP-01 remains open until test and regression evidence is available. IP-02 is not started.
