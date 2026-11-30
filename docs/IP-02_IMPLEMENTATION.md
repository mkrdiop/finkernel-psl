# IP-02 — FIR 1.1 Data Model, Document Envelope & Canonicalization

**Status:** COMPLETE — final verification passed  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen base:** `4137f31f13655d89a722c2213227daae44f2a42b`  
**Final implementation commit:** `b3415ec7c1d170221a8ece54e43801842344f5f9`  
**Documentation record commit:** `d47950fb6173be10de2a5a9ba16e4008867e9915` (documentation-only, after final implementation verification)  
**Final verification:** [GitHub Actions #261](https://github.com/mkrdiop/finkernel-psl/actions/runs/46444876958) — all jobs passed on Python 3.10, 3.11 and 3.12.

## Completed implementation scope

### FIR 1.1 contract and lifecycle records
- Separate FIR 1.1 contract schema under `schemas/fir/v1_1/`, with its own schema ID and `fir_version: "1.1"`.
- Separate typed lifecycle-record schema for coupon-memory balance, payment obligation, settlement evidence and maturity-disposition evidence.
- Immutable, version-isolated Pydantic models under `src/finkernel/fir/v1_1/`.
- Exact amount, settlement amount, explicit settlement currency/precision/rounding mode, rounding difference and obligation timing are represented independently.
- Lifecycle records bind their typed record identity and contract hash to provenance, with independent source-event hash and version-profile identifiers.

### FIR 1.1 document envelope and hash boundaries
- New schema: `schemas/fir/v1_1/fir-document.schema.json`; embeds the complete FIR 1.1 contract schema.
- New immutable model: `FIR11DocumentEnvelope`.
- The envelope carries document identity/type/version, creation timestamp, PSL/FIR/runtime/event/canonicalization/conformance identifiers, the typed FIR 1.1 contract, configuration, and source-document provenance.
- Contract and configuration are separate hash subjects:
  - contract hash domain: `FINKERNEL\0FIR/1.1\0CONTRACT\0`;
  - configuration hash domain: `FINKERNEL\0FIR/1.1\0CONFIGURATION\0`.
- Envelope validation recomputes both hashes and fails closed on mismatch. Configuration changes do not alter the contract hash; configuration hash is never substituted for contract hash.
- Lifecycle records retain their own four independent type-specific hash domains.

### Canonicalization and immutable golden vectors
- `FIR-C14N/1.1`: recursively sorted object keys, compact UTF-8 JSON, exact decimal strings, explicit null distinct from omission, deterministic ordering only for designated unordered identifier collections, and rejection of binary floating-point values.
- Added `tests/fixtures/fir_1_1_canonical_vectors.json` with canonical JSON and SHA-256 golden values for:
  1. Phoenix FIR 1.1 contract;
  2. configuration object;
  3. coupon-memory balance;
  4. payment obligation;
  5. settlement evidence;
  6. maturity-disposition evidence.
- Golden cases pin decimal normalization, negative zero, null/omission distinction and unordered source-event identifier ordering.

### Tests and final verification
- Envelope schema validation and typed-model validation.
- Embedded contract validation against the complete FIR 1.1 schema.
- Independent contract/configuration hash-boundary checks and tamper rejection.
- Cross-version metadata and missing-provenance rejection.
- Golden canonical JSON and hash equality for the contract and all four lifecycle record domains, plus the configuration domain.
- Negative lifecycle provenance tests for missing provenance, malformed source hash and contract-hash mismatch.
- Final CI run [#261](https://github.com/mkrdiop/finkernel-psl/actions/runs/46444876958) passed all jobs on Python 3.10, 3.11 and 3.12, including schema validation, FIR 1.1 tests, frozen PSL 1.0 conformance, scheduler tests, and lifecycle/trace/ledger regression suites.

## Baseline integrity and governance
- Comparison against frozen baseline `4137f31f13655d89a722c2213227daae44f2a42b`: 48 commits ahead, 0 behind.
- No PSL 1.0 or FIR 1.0 schema, model, canonicalization, hashing, golden or conformance artifact was modified.
- IP-02 is complete. IP-03 runtime work has not started and remains subject to the validated sequence and its own authorization gate.
- No runtime transitions, settlement execution, maturity processing, migration or implicit conversion were implemented in IP-02.
- No pull request, merge or deployment.
- M2 remains open under PO-DEC-FK-M2-001. M3 remains inactive.
