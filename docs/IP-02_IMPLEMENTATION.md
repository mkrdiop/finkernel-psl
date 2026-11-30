# IP-02 — FIR 1.1 Data Model, Lifecycle Evidence & Canonicalization

**Status:** Initial implementation increment verified; IP-02 remains in progress  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**IP-01 verified baseline:** `72487a378f44b1b8f3b1119855a81299926b55b4`  
**Current verified IP-02 code commit:** `668469d74af5e902550377a069349027568cd8d1`

## Implemented in this increment

- Separate FIR 1.1 contract schema under `schemas/fir/v1_1/`, with a distinct schema ID and `fir_version: "1.1"`.
- Separate lifecycle-record schema for coupon-memory balance, payment obligation, settlement evidence and maturity-disposition evidence.
- Version-isolated immutable Pydantic models under `src/finkernel/fir/v1_1/`.
- FIR 1.1 coupon settlement fields: explicit settlement currency, precision and rounding mode (`half_even`, `half_up`, `toward_zero`).
- Typed `maturity_redemption.coupon_memory_disposition.action` (`pay_all` or `forfeit`).
- Lifecycle evidence with stable typed record IDs, identity-to-provenance binding, source-event hash, contract hash and independent PSL/FIR/runtime/event/canonicalization/conformance version identifiers.
- Payment obligations retain exact amount, settlement amount, currency, precision, rounding mode, rounding difference, creation timestamp and due date. Settlement date is recorded separately in settlement evidence.
- FIR-C14N/1.1 canonicalizer: finite exact decimal strings, no exponent notation, explicit null distinct from omission, compact UTF-8 JSON, sorted object keys, stable ordering for unordered identifier sets, and rejection of floating-point values.
- SHA-256 hash domains are versioned and distinct for the FIR 1.1 contract and each of the four lifecycle record kinds.
- Phoenix FIR 1.1 fixture and positive/negative tests, including schema/model validation, immutable records, provenance identity binding, decimal canonicalization, null/omission distinction and hash-domain separation.
- CI validates FIR 1.1 schemas and runs the dedicated suite alongside existing PSL 1.0/FIR 1.0 regression and runtime suites.

## Verification — PASS for this increment

GitHub Actions run [#247](https://github.com/mkrdiop/finkernel-psl/actions/runs/46431663244) passed on Python 3.10, 3.11 and 3.12. Each matrix job passed:
- FIR 1.1 and PSL 1.1 schema JSON validation;
- Python source compilation;
- existing compiler/schema/golden/property tests;
- dedicated FIR 1.1 data model and canonicalization tests;
- frozen PSL 1.0 runtime conformance vectors;
- existing production scheduler and lifecycle/trace/ledger tests.

The branch is 34 commits ahead and 0 behind the frozen baseline. The comparison shows only versioned PSL 1.1/FIR 1.1 additions, test/fixture additions, CI changes and documentation/dependency updates; no FIR 1.0 schema, model, canonicalizer, hashing, golden fixture or test artifact was modified.

## Remaining IP-02 work

- Reconcile every FIR 1.1 field and lifecycle structure against the complete approved normative specification and accepted WP-05 decisions.
- Complete the FIR 1.1 document/provenance envelope and validate its contract/configuration hash boundaries.
- Add immutable golden canonical JSON and SHA-256 vectors for the contract and each lifecycle record domain.
- Expand negative tests for schema/model parity, missing/invalid provenance, and all canonicalization edge cases.
- Perform final review and run the full verification gate against the final IP-02 commit.

IP-02 remains open until these items and the final gate are complete. IP-03 runtime work must not start before IP-02 acceptance.

## Compatibility and governance boundary

- FIR 1.0 and PSL 1.0 artifacts remain frozen and unchanged.
- No runtime transitions, settlement execution, maturity processing, migration or implicit conversion are implemented here.
- No PR, merge or deployment.
- M2 remains open under PO-DEC-FK-M2-001. M3 remains inactive.
