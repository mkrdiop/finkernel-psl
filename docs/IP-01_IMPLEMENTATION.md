# IP-01 — PSL 1.1 Schema & Compiler Path

**Status:** Implementation in progress — initial isolated path committed to transition branch  
**Branch:** `psl-1.1/ip-00-baseline-freeze`  
**Baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## Implemented in this increment

- New machine-readable schema at `schemas/psl/v1_1/psl.schema.json`, with a distinct schema URI and `psl_version: "1.1"`.
- PSL 1.1 coupon settlement terms now require explicit `settlement_currency`, `settlement_precision` and `rounding_mode`; the PSL 1.1 rounding vocabulary is `half_even`, `half_up`, `toward_zero`.
- PSL 1.1 maturity-redemption terms require the typed `coupon_memory_disposition.action` with the closed initial vocabulary `pay_all` / `forfeit`.
- New package entry point `finkernel.psl.v1_1.PSL11Compiler`, isolated from the PSL 1.0 compiler modules. It uses the existing strict YAML loader, requires the exact PSL 1.1 version, validates against the new schema and returns stable initial PSL 1.1 diagnostics.
- FIR generation is deliberately not performed by this IP-01 source-validation layer; it is assigned to IP-02/IP-03.
- `jsonschema` is declared as a runtime dependency because the new compiler validates the published JSON Schema directly.

## Compatibility protections

- No existing PSL 1.0 source file, schema, AST builder, compiler module, FIR schema, runtime module, fixture or conformance vector was edited.
- The PSL 1.0 compiler retains its existing version guard and implementation.
- The PSL 1.1 compiler rejects PSL 1.0 documents explicitly; there is no fallback, reinterpretation or cross-version compilation.
- The PSL 1.1 schema is separately located under `schemas/psl/v1_1/`; it does not overwrite `schemas/psl/v1/`.

## Remaining IP-01 work / review points

- Expand the PSL 1.1 compiler from schema-validated source intake to a fully typed PSL 1.1 AST, preserving the approved field semantics and stable diagnostic mapping.
- Add comprehensive positive/negative compiler vectors, including a Phoenix PSL 1.1 source fixture.
- Run focused PSL 1.1 tests and the frozen PSL 1.0 compiler regression suite in the repository CI environment.
- Review whether the schema's exact field names and nesting match the complete approved normative text before marking IP-01 complete.

## Current status

This is a first implementation increment, not IP-01 acceptance. No runtime behavior, FIR 1.1 generation, migration, merge or deployment has been introduced. IP-01 remains open pending typed AST, conformance tests and regression evidence.
