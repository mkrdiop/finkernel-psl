

## 2026-12-04 — Mainline runtime status reconciliation

This entry supersedes the earlier M2-blocked statement above, which described the pre-authorization M1 gate and is no longer the current repository state.

- SFI-11 runtime contract/conformance, SFI-12 deterministic scheduler, SFI-13 cashflow ledger/lifecycle trace, SFI-14 executable reference fixture and SFI-15 deterministic lifecycle replay have all been merged into `main` (PRs #3 through #7).
- SFI-15 hosted GitHub Actions matrix run `46286623625` passed on Python 3.10, 3.11 and 3.12, as recorded in `docs/SFI-15_EVIDENCE_DOSSIER.md`.
- SFI-15 remains bounded in-process idempotency/collision handling; it does not implement durable replay, persistence, recovery or distributed deduplication.
- M2 final Project Owner acceptance has **not** been granted by the SFI-15 dossier and must remain a separate decision.
- Known separate residuals include SFI-31 (legacy runtime test import issue) and SFI-32 (TARGET calendar digest backlog). Quantitative engines are not delivered by SFI-11..15.

See `docs/PROJECT_STATUS.md` for the consolidated status, evidence links and recommended acceptance sequence.
