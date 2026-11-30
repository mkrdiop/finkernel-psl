# PSL 1.1 / FIR 1.1 — Release Candidate Notes

**Classification:** internal technical release candidate; not published  
**Status:** prepared for Project Owner final review  
**Candidate branch:** `psl-1.1/ip-05-phoenix-fixture`  
**Frozen legacy baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

## Scope

This candidate packages the separately versioned PSL 1.1 / FIR 1.1 implementation and generic FK-RUNTIME 1.1 execution path. It includes version-isolated schemas, compiler and immutable models, canonicalization and hash domains, typed lifecycle evidence, calendar/event/reducer behavior, conformance tests, and the Phoenix reference lifecycle fixture.

## Version identifiers

- `PSL/1.1`
- `FIR/1.1`
- `FK-RUNTIME/1.1`
- `FK-EVENT/1.1`
- `FIR-C14N/1.1`
- `FK-CONFORMANCE/1.1`

## Verified behavior

- Explicit PSL 1.1 compilation and strict version dispatch; no implicit fallback.
- Exact accrual and aggregation; one rounding operation at payment-obligation creation, with explicit precision and rounding mode.
- Explicit maturity coupon-memory disposition (`pay_all` / `forfeit`).
- Deterministic canonicalization, versioned hash domains, immutable lifecycle evidence, and fail-closed validation.
- Phoenix integrated scenarios for full lifecycle, autocall, barrier equality, determinism and replay.

## Verification

The frozen candidate SHA and its exact hosted CI evidence are recorded in the associated Project Owner release decision record on Linear. The CI matrix covers Python 3.10, 3.11 and 3.12 and the complete repository workflow.

## Known limitations

- No external durable persistence adapter is established by IP-00 through IP-06.
- No external financial settlement execution or settlement confirmation is implemented or evidenced.
- Production operations, observability/SLOs, incident response, support, security operations and deployment readiness have not been assessed.
- This candidate is not certified production-ready.

## Compatibility and migration

PSL 1.0 / FIR 1.0 remain frozen. PSL 1.1 / FIR 1.1 are separately versioned and must be paired only with their explicitly supported runtime/conformance versions. Mixed-version combinations, implicit fallback and implicit migration are prohibited. See `PSL_1.1_COMPATIBILITY_AND_ROLLBACK.md`.

## Governance

This is a candidate evidence package only. It does not authorize PR creation, merge, baseline promotion, Git tag, GitHub Release publication, migration, deployment or runtime transition. Each remains a separate Project Owner decision. M2 remains open; M3 remains inactive.
