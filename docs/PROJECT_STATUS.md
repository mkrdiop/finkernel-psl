# FINKERNEL — Project Status

**Status date:** 2026-12-04  
**Repository:** `mkrdiop/finkernel-psl`  
**Default branch:** `main`  
**Latest verified project implementation commit:** `4137f31f13655d89a722c2213227daae44f2a42b` (merge of SFI-15 / PR #7)

## Executive status

FINKERNEL has moved beyond the PSL compiler milestone. The PSL 1.0 compiler and frozen PSL/FIR 1.0 contracts are in place, and five bounded runtime work packages (SFI-11 through SFI-15) have been merged into `main`.

**Important governance distinction:** implementation tasks being merged is not equivalent to formal M2 milestone acceptance, release approval, deployment authorization or production readiness. The SFI-15 evidence dossier explicitly leaves M2 final acceptance to the Project Owner.

## Milestone register

| Milestone / workstream | Current status | Evidence / qualification |
|---|---|---|
| M1 — PSL 1.0 compiler and language contract | Implemented; PSL/FIR 1.0 contracts frozen | Normative specification, schemas, compiler CI and golden/conformance tests are in the repository. |
| M2 — deterministic execution runtime | SFI-11 to SFI-15 merged; final milestone acceptance pending | Runtime contract, scheduler, lifecycle/ledger/trace, executable reference fixture and bounded deterministic replay are present. See the evidence dossiers below. |
| Quantitative engines | Not implemented in this milestone | The compiler/runtime work does not establish pricing, calibration, simulation or risk-engine readiness. |
| CCA 1.3 / subsequent architecture work | Follow-on workstream; not part of SFI-15 acceptance | Track separately from the completed SFI-15 merge. Do not infer implementation completion from an architectural decision. |

## Merged runtime work packages

| Work package | Capability | Mainline evidence |
|---|---|---|
| SFI-11 | PSL 1.0 runtime contract and conformance vectors | PR #3; merge commit `104ad13ae6a8b95a6cbb2841bef30b56b6727758` |
| SFI-12 | Deterministic chronological event scheduler | PR #4; merge commit `f03f3a9ce395e76d5c4bc597f7bbcbb9a66a1817` |
| SFI-13 | Cashflow ledger and lifecycle trace | PR #5; merge commit `68312aa156bcc08f522b3b21984b9ce53aa30862` |
| SFI-14 | Generic executable reference fixture and conformance evidence | PR #6; merge commit `616105908adc58b0b382eea642d797a6a5c18de5` |
| SFI-15 | Deterministic lifecycle replay, duplicate-event idempotency and collision rejection | PR #7; merge commit `4137f31f13655d89a722c2213227daae44f2a42b` |

### SFI-15 evidence

The SFI-15 dossier records:
- Hosted GitHub Actions matrix run `46286623625` passed on Python 3.10, 3.11 and 3.12.
- The corresponding local matrix reported 225 passed and 70 Hypothesis subtests per Python version.
- Duplicate identical event envelopes are idempotent no-ops; reuse of an event ID with a different envelope fails closed as `EVENT_ID_COLLISION`.
- Replay/idempotency scope is the in-process lifecycle reducer. It is **not** durable replay, cross-run deduplication, persistence, checkpoint/recovery or a distributed protocol.
- The legacy `tests/runtime/test_execution_runtime.py` import issue (SFI-31) and TARGET calendar digest backlog (SFI-32) remain separate residuals.
- The dossier is evidence for owner review; it does not grant M2 final acceptance.

See [SFI-15 Evidence Dossier](SFI-15_EVIDENCE_DOSSIER.md), [SFI-14 Evidence Review](SFI-14_EVIDENCE_REVIEW.md), [SFI-14 Implementation](SFI-14_IMPLEMENTATION.md) and [SFI-13 Implementation](SFI-13_IMPLEMENTATION.md).

## Remaining gates and known limitations

1. **M2 Project Owner acceptance:** record an explicit acceptance decision against the complete M2 evidence set. Do not mark M2 accepted solely because SFI-11..15 are merged.
2. **SFI-31 legacy runtime test import issue:** the SFI-14 evidence review records that the legacy test imports `FinancialExecutionRuntime` from `finkernel.runtime.engine`, which attempts to import the removed `FIRModel` symbol. The SFI-15 dossier confirms this remains outside its scope and excluded from the current CI selection.
3. **SFI-32 TARGET calendar digest:** separately tracked; not resolved by SFI-15.
4. **Replay durability boundary:** current duplicate detection is in-process only. Durable event storage, cross-run replay, recovery/checkpointing and distributed guarantees are not implemented or claimed.
5. **Settlement boundary:** ledger obligations are contractual records with `UNSETTLED` status; the runtime does not execute or confirm external payment/settlement.
6. **Quantitative engines:** pricing, calibration, simulation and risk calculations are not established by the SFI-11..15 work.
7. **Production readiness:** requires an explicit end-to-end acceptance and release assessment beyond the individual merged work packages.

## Recommended next sequence

1. Resolve or explicitly disposition SFI-31 and SFI-32.
2. Assemble a consolidated M2 acceptance package mapping every normative runtime requirement to implementation and executable evidence.
3. Run the agreed complete regression/CI gate, including any previously excluded tests after remediation.
4. Conduct the Project Owner's M2 acceptance review and record the decision.
5. Continue the CCA 1.3 architecture work as a separately scoped workstream; authorize implementation only against its accepted boundary and contracts.

## Provenance and interpretation

This status summarizes repository artifacts and commit history visible on `main` as of 2026-12-04, together with the SFI-15 evidence dossier dated 2026-11-29. Where a dossier reports a local or hosted test result, the result is attributed to that dossier rather than presented as a new test run performed by this status update.

This document is a project-status record, not a release note, certification, independent review, M2 acceptance or production-readiness declaration.
