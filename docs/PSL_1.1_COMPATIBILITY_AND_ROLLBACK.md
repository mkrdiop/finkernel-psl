# PSL 1.1 / FIR 1.1 — Compatibility, Migration and Rollback Notes

## Version pairing

| Contract / IR | Supported execution pairing |
|---|---|
| PSL/1.0 | FIR/1.0 and the frozen 1.0 runtime contract |
| PSL/1.1 | FIR/1.1 with FK-RUNTIME/1.1, FK-EVENT/1.1 and FIR-C14N/1.1 |

The implementation must dispatch explicitly by version. Unknown, mixed or unsupported version tuples fail closed. There is no implicit fallback to another compiler, schema, canonicalizer or runtime.

## Legacy preservation

- PSL 1.0 and FIR 1.0 remain immutable and frozen at baseline `4137f31f13655d89a722c2213227daae44f2a42b`.
- The branch comparison for the candidate confirms no PSL 1.0 / FIR 1.0 protected artifact was modified or deleted.
- The 1.1 implementation is additive and separately versioned.

## Migration policy

No migration is part of this candidate. No existing contract, persisted record, consumer or runtime state is transformed. Any future migration must have its own explicit, versioned, deterministic and provenance-preserving design, including reconciliation and rollback. Migration analysis and migration execution are separate authorization gates.

## Rollback considerations (design only)

Because no baseline promotion, migration, deployment or runtime cutover is authorized or performed, there is no live 1.1 production state to roll back.

For any future separately authorized adoption:
1. Preserve the prior 1.0 baseline and its immutable artifacts.
2. Pin the exact pre-change and post-change commit identities and all generated artifacts.
3. Route consumers by explicit version tuple; never silently reinterpret 1.1 artifacts as 1.0 or vice versa.
4. If a future deployment fails, stop 1.1 admission/cutover and restore the previously approved 1.0 consumer route using the separately reviewed operational rollback procedure.
5. Do not reverse or rewrite historical contractual evidence; create compensating/versioned records where required.
6. Reconcile all affected obligations, events and state before any retry or reactivation.

These are planning considerations, not an executable rollback procedure or deployment authorization. Concrete migration, deployment, recovery ownership, persistence restoration and runtime cutover plans remain unprepared and require separate Project Owner review and approval.

## Operational readiness gaps

- No external durable persistence adapter is evidenced.
- No actual external settlement execution or settlement confirmation is evidenced.
- Production monitoring, alerting, SLOs, backup/restore, incident response, support, security operations and deployment ownership have not been assessed.

Accordingly, the candidate is not production-deployment-ready.
