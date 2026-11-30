# IP-02 — FIR 1.1 Data Model, Lifecycle Evidence & Canonicalization

**Status:** Initial implementation increment — review and verification pending  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**IP-01 verified baseline:** `72487a378f44b1b8f3b1119855a81299926b55b4`

## Version isolation
- FIR 1.1 has a distinct schema identifier under `schemas/fir/v1_1/` and `fir_version: "1.1"`.
- Python models, canonicalization and hashing are isolated under `src/finkernel/fir/v1_1/`.
- FIR 1.0 schema, models, canonicalizer, hashing, golden fixture and tests are not modified.
- FIR 1.1 expresses explicit coupon settlement currency/precision/rounding mode and typed maturity coupon-memory disposition.

## Typed lifecycle data contracts
The separate lifecycle-record schema and immutable typed models define coupon-memory balance, payment obligation, settlement evidence and maturity-disposition evidence. Each record has stable identity and provenance linking source event identity/hash, contract hash, PSL/FIR version, runtime/event schema version, canonicalization profile and conformance profile. Payment obligation data preserves exact amount, settlement amount, precision, rounding mode, rounding difference, creation timestamp and due date; settlement evidence records the separate settlement date.

These are data contracts only. Runtime transitions, settlement execution, maturity processing and migration are not implemented in IP-02.

## FIR-C14N/1.1
- Compact UTF-8 JSON, sorted object keys, deterministic scalar encoding.
- Decimal values are finite base-10 strings without exponent notation; insignificant trailing zeroes normalize.
- Explicit null is preserved; omitted optional fields remain omitted.
- Floating-point values and non-string mapping keys are rejected.
- Unordered underlying collections are sorted by stable identifier; payoff component order and same-date priority remain unchanged.
- SHA-256 prefixes use the distinct `FINKERNEL\0FIR/1.1\0` domain and separate contract and lifecycle-record domains.

## Remaining gate
Review schema/model parity, canonicalization semantics, provenance and identity, then run dedicated FIR 1.1 tests and the frozen FIR 1.0/PSL 1.0 regression suites. IP-02 remains open until verification passes; IP-03 must not start before IP-02 acceptance.

**M2 remains open. M3 remains inactive. No PR, merge or deployment.**
