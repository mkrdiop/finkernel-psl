# IP-02 — FIR 1.1 Data Model, Document Envelope & Canonicalization

**Status:** Implementation extended; final verification pending — IP-02 remains IN PROGRESS  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Frozen base:** `4137f31f13655d89a722c2213227daae44f2a42b`  
**Previous verified IP-02 code commit:** `668469d74af5e902550377a069349027568cd8d1`

## Completed implementation scope

### FIR 1.1 contract and lifecycle records
- Separate FIR 1.1 contract schema under `schemas/fir/v1_1/`, with its own schema ID and `fir_version: "1.1"`.
- Separate typed lifecycle-record schema for coupon-memory balance, payment obligation, settlement evidence and maturity-disposition evidence.
- Immutable, version-isolated Pydantic models under `src/finkernel/fir/v1_1/`.
- Exact amount, settlement amount, explicit settlement currency/precision/rounding mode, rounding difference and obligation timing are represented independently.
- Lifecycle records bind their typed record identity and contract hash to provenance, with independent source-event hash and version-profile identifiers.

### FIR 1.1 document envelope and hash boundaries
- New schema: `schemas/fir/v1_1/fir-document.schema.json`; embeds the complete FIR 1.1 contract schema, rather than validating only a version marker.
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
- Golden cases also pin decimal normalization, negative zero, null/omission distinction and unordered source-event identifier ordering.

### Tests added
- Envelope schema validation and typed-model validation.
- Embedded contract validation against the full FIR 1.1 schema.
- Independent contract/configuration hash-boundary checks and tamper rejection.
- Cross-version metadata and missing-provenance rejection.
- Golden canonical JSON and hash equality for the contract and all four lifecycle record domains.
- Negative lifecycle provenance tests for missing provenance, malformed source hash and contract-hash mismatch.
- Existing FIR 1.1 and frozen PSL 1.0/FIR 1.0 regression suites remain in the CI matrix.

## Final verification gate — pending
The latest implementation increment has been committed to the isolated transition branch. The complete GitHub Actions matrix must pass on Python 3.10, 3.11 and 3.12 before IP-02 can be marked complete. Any failures must be resolved and the final commit re-verified.

## Compatibility and governance boundaries
- PSL 1.0 and FIR 1.0 schemas, models, canonicalization, hashing and golden/conformance artifacts remain frozen and unchanged.
- No runtime transitions, settlement execution, maturity processing, migration or implicit conversion are implemented in IP-02.
- IP-03 runtime work has not started and remains blocked on IP-02 acceptance.
- No pull request, merge or deployment is authorized or implied.
- M2 remains open under PO-DEC-FK-M2-001. M3 remains inactive.
