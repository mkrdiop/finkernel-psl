# Project Owner Decision Dossier — PSL 1.1 / FIR 1.1 Controlled Release

**Document status:** D-00 COMPLETED; D-01 CONDITIONALLY APPROVED AND IN EXECUTION  
**Prepared:** 2026-11-30  
**Project:** FinKernel  
**Repository:** `mkrdiop/finkernel-psl`  
**Candidate branch:** `psl-1.1/ip-05-phoenix-fixture`  
**Reviewed head (documentation):** `12345b1b0290b6bb1ef69ed4db24a96a7ebe64f9`  
**Latest executable implementation commit:** `7b317c2f0540c54e92666691efd19040c457b87c`  
**Frozen PSL 1.0 / FIR 1.0 baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`

> **Decision rule:** Every authorization below is independent. Approval of one item does not approve, imply, or authorize any later item. No action is taken merely by preparing or recording this dossier. All blank decisions remain pending.

## 1. Purpose and decision requested

This dossier presents the Project Owner with a controlled decision sequence for the PSL 1.1 / FIR 1.1 candidate following completion of IP-00 through IP-06.

The immediate decision is **whether to authorize preparation of a release candidate for final review**, not whether to deploy the implementation to production. The implementation has passed its documented conformance and integrated reference tests, but operational readiness for production has not been established.

The Project Owner may approve, reject, defer, or request changes to each decision independently.

## 2. Current factual baseline

### 2.1 Completed and accepted

- IP-04 — conformance and non-regression: accepted by the Project Owner on 2026-11-30.
- IP-05 — integrated Phoenix reference conformance: accepted by the Project Owner on 2026-11-30.
- IP-06 — final technical review and controlled release preparation: documentary review completed; no release promotion performed.
- IP-04 CI run #310: https://github.com/mkrdiop/finkernel-psl/actions/runs/46464490790 — Python 3.10, 3.11 and 3.12 jobs successful.
- IP-05 implementation CI run #318: https://github.com/mkrdiop/finkernel-psl/actions/runs/46482624861 — all three Python matrix jobs successful.
- IP-05 dossier verification run #320: https://github.com/mkrdiop/finkernel-psl/actions/runs/46482996786 — all three Python matrix jobs successful.
- IP-06 review dossier: https://github.com/mkrdiop/finkernel-psl/blob/psl-1.1/ip-05-phoenix-fixture/docs/IP-06_FINAL_REVIEW.md

### 2.2 Candidate identity

- Branch: `psl-1.1/ip-05-phoenix-fixture`
- Latest reviewed branch head: `12345b1b0290b6bb1ef69ed4db24a96a7ebe64f9` (IP-06 dossier commit; documentation-only)
- Latest executable implementation: `7b317c2f0540c54e92666691efd19040c457b87c`
- Frozen baseline: `4137f31f13655d89a722c2213227daae44f2a42b`
- Baseline comparison at reviewed head: 107 commits ahead / 0 behind.
- No open pull request was found in the repository at the time of the IP-06 review.

The 107-commit comparison includes the complete versioned 1.1 implementation, tests, CI/dependency metadata and IP evidence dossiers; it is not a claim that 107 commits are all new release features. PSL 1.0 / FIR 1.0 protected paths were not reported as modified or deleted.

### 2.3 Important limitations

1. No external durable persistence adapter has been established by the completed IP work.
2. No actual external financial settlement execution is implemented or evidenced.
3. Production operations, observability, SLOs, incident response, support and deployment readiness have not been assessed or accepted.
4. The normative PSL 1.1 / FIR 1.1 specification and the IP-00–IP-06 implementation work plan were explicitly validated by the Project Owner in Linear on 2026-11-30 at 12:57:53 UTC (comment `53856718-8ed5-4130-b09e-35e7c50494d9`).
5. The separate execution authorization for IP-00 through IP-06 was recorded at 13:00:04 UTC (comment `93754045-18c5-4a54-8ec3-740eb709dfec`). The later IP-06 review comment identified a stale “Proposed — pending Project Owner validation” display in the implementation work-plan record. The authoritative decision history resolves the approval state: the work plan and normative specification are validated; the stale display is a documentation inconsistency and does not reverse those decisions.

**Current recommendation:** treat this as a technically verified, non-production candidate. Do not label it production-ready.

## 3. Decision sequence and independent authorization gates

### Decision D-00 — Reconcile governing records

**Question:** Documentary reconciliation of the implementation work-plan validation status and confirmation of the normative specification approval state.

**Outcome:** COMPLETED — the Project Owner validated both the complete normative specification and implementation work plan in Linear comment `53856718-8ed5-4130-b09e-35e7c50494d9` (2026-11-30 12:57:53 UTC). The separate IP-00–IP-06 execution authorization is recorded in comment `93754045-18c5-4a54-8ec3-740eb709dfec` (13:00:04 UTC). The later IP-06 note about “Proposed — pending validation” is stale display text and is superseded by the explicit validation record. The normative specification is APPROVED v1.0; no further normative approval is outstanding for this candidate.

Scope if approved:
- inspect the exact work-plan and specification records;
- record the already-issued Project Owner authorization accurately, with its date and scope;
- preserve the distinction between authorization to execute IP-00–IP-06 and approval of a release baseline;
- identify any missing normative approvals and submit them separately if required.

Not included:
- changing technical specifications;
- approving PSL 1.1 / FIR 1.1 as a release baseline;
- creating a PR, merging, tagging, publishing, migrating or deploying.

**Project Owner decision:** APPROVED — COMPLETED  
**Date:** 2026-11-30  
**Evidence:** Linear comments `53856718-8ed5-4130-b09e-35e7c50494d9` and `93754045-18c5-4a54-8ec3-740eb709dfec`; D-00 reconciliation recorded in this dossier.

### Decision D-01 — Authorize release-candidate preparation

**Question:** After D-00 is resolved, authorize the team to prepare a frozen release-candidate package for final review?

Scope if approved:
- select and freeze an exact candidate commit SHA;
- produce a release manifest containing `PSL/1.1`, `FIR/1.1`, `FK-RUNTIME/1.1`, `FK-EVENT/1.1`, `FIR-C14N/1.1` and `FK-CONFORMANCE/1.1`;
- verify repository cleanliness and protected PSL 1.0 / FIR 1.0 paths;
- run the complete required CI matrix against that exact frozen SHA;
- prepare release notes, known limitations, compatibility statement and rollback considerations;
- return the evidence package to the Project Owner for review.

Not included:
- creating a Git tag or GitHub Release;
- creating or merging a PR;
- promoting the default/production baseline;
- migration, deployment or runtime transition.

**Project Owner decision:** APPROVED — CONDITIONAL; condition satisfied by completion of D-00  
**Date:** 2026-11-30  
**Conditions:** D-00 must be completed and documented before any D-01 work begins. D-00 is now completed. D-01 scope remains strictly limited to candidate preparation and evidence; no PR, merge, tag, release publication, baseline promotion, migration, deployment or runtime transition.

### Decision D-02 — Authorize pull-request creation

**Question:** Authorize creation of a PR for the exact candidate SHA after the release-candidate evidence package is accepted?

Preconditions:
- D-00 resolved;
- D-01 completed and candidate SHA frozen;
- all required CI checks successful on that SHA;
- final diff and baseline-isolation review completed;
- target branch and PR scope explicitly identified.

Scope if approved:
- create one PR from the candidate branch to the explicitly approved target branch;
- include the evidence dossier and limitations;
- do not merge it.

Not included:
- PR approval on behalf of the Project Owner;
- merge, tag, release, migration, deployment or runtime transition.

**Source branch:** `psl-1.1/ip-05-phoenix-fixture`  
**Target branch:** TO BE SPECIFIED / VERIFIED: __________________  
**Exact candidate SHA:** TO BE FROZEN: __________________

**Project Owner decision:** PENDING  
**Choice:** APPROVE / REJECT / DEFER  
**Conditions or notes:** ______________________________________

### Decision D-03 — Authorize merge

**Question:** Authorize merging the reviewed PR after all required reviews and checks pass?

Preconditions:
- D-02 approved and PR exists;
- PR diff reviewed against the frozen PSL 1.0 / FIR 1.0 baseline;
- all required CI and repository protection checks green;
- no unresolved blocking review comments;
- merge strategy and resulting commit SHA identified.

Scope if approved:
- merge only the specified PR using the specified merge strategy.

Not included:
- creating tags/releases;
- changing the production/default baseline unless D-04 is separately approved;
- migration, deployment or runtime transition.

**PR URL / number:** TO BE FILLED AFTER D-02: __________________  
**Merge strategy:** TO BE SPECIFIED: __________________

**Project Owner decision:** PENDING  
**Choice:** APPROVE / REJECT / DEFER  
**Conditions or notes:** ______________________________________

### Decision D-04 — Authorize baseline promotion

**Question:** Authorize promotion of PSL 1.1 / FIR 1.1 to the explicitly named repository baseline after merge?

Preconditions:
- D-03 approved and completed;
- exact merged commit SHA recorded;
- normative specification approvals confirmed;
- version compatibility and support policy documented;
- PSL 1.0 / FIR 1.0 preservation and coexistence policy confirmed;
- promotion and rollback procedures reviewed.

Scope if approved:
- update only the explicitly named baseline pointer/reference;
- record the prior baseline and rollback reference;
- preserve PSL 1.0 / FIR 1.0 artifacts as frozen, versioned contracts.

Not included:
- database/data migration;
- deployment or runtime traffic transition;
- removal or alteration of PSL 1.0 / FIR 1.0.

**Target baseline/reference:** TO BE SPECIFIED: __________________  
**Exact commit SHA:** TO BE SPECIFIED: __________________

**Project Owner decision:** PENDING  
**Choice:** APPROVE / REJECT / DEFER  
**Conditions or notes:** ______________________________________

### Decision D-05 — Authorize Git tag and GitHub Release publication

**Question:** Authorize publication of a versioned tag and GitHub Release for the approved baseline?

Preconditions:
- D-04 separately approved and completed, or an explicitly documented alternative release policy approved;
- exact tag name, target SHA, release title, notes and artifact contents reviewed;
- release classification clearly states whether it is experimental, preview, candidate or stable.

Scope if approved:
- create only the named tag and GitHub Release for the named SHA.

Not included:
- deployment, migration, runtime transition or claims of production readiness.

**Tag:** TO BE SPECIFIED: __________________  
**Release classification:** TO BE SPECIFIED: __________________  
**Target SHA:** TO BE SPECIFIED: __________________

**Project Owner decision:** PENDING  
**Choice:** APPROVE / REJECT / DEFER  
**Conditions or notes:** ______________________________________

### Decision D-06 — Authorize migration design and execution

**Question:** Authorize a separate migration workstream?

This is not required merely to publish versioned specifications or libraries. Migration must be independently designed if existing consumers, contracts, data or runtime state must move to 1.1.

Two separate decisions are required:
- D-06A: authorize migration analysis/design and a migration plan;
- D-06B: authorize execution of a specific reviewed migration plan.

No implicit migration is permitted. Backward compatibility, data transformation, idempotency, rollback, reconciliation and coexistence requirements must be explicit.

**D-06A decision:** PENDING — APPROVE / REJECT / DEFER  
**D-06B decision:** NOT PRESENTED — requires a reviewed plan and a separate decision  
**Conditions or notes:** ______________________________________

### Decision D-07 — Authorize deployment

**Question:** Authorize deployment of a specified build to a specified environment?

This decision must not be requested until operational readiness has been independently demonstrated. At minimum, the deployment dossier must cover environment/configuration, secrets, persistence, monitoring, alerting, SLOs, backup/restore, incident response, security, rollback and accountable operational ownership.

The current IP-00–IP-06 evidence is insufficient to claim production deployment readiness. A non-production test deployment, if desired, must also have its own target environment, scope and authorization.

**Decision:** NOT READY / NOT PRESENTED  
**Environment and build:** TO BE SPECIFIED  
**Project Owner decision:** PENDING — APPROVE / REJECT / DEFER only after a separate deployment dossier.

### Decision D-08 — Authorize runtime transition

**Question:** Authorize any consumer or production runtime to begin using PSL 1.1 / FIR 1.1?

Preconditions:
- D-04 baseline promotion completed;
- any required D-06 migration completed and reconciled;
- D-07 deployment approved and verified;
- consumer compatibility, version dispatch, observability, rollback and operational ownership approved;
- explicit cutover plan and stop/rollback criteria accepted.

No runtime transition may be inferred from merge, baseline promotion, tagging, publication or deployment.

**Decision:** NOT READY / NOT PRESENTED  
**Target runtime / consumers:** TO BE SPECIFIED  
**Project Owner decision:** PENDING — requires a separate cutover dossier.

## 4. Recommended approval order

The recommended sequence is:

1. D-00 — reconcile records and specification approval.
2. D-01 — prepare a frozen release candidate and evidence package.
3. Project Owner reviews the candidate package and decides whether to proceed.
4. D-02 — create a PR, only if separately approved.
5. D-03 — merge, only if separately approved.
6. D-04 — promote the baseline, only if separately approved.
7. D-05 — publish tag/release, only if separately approved.
8. D-06 — migration analysis and, later, migration execution, only if needed and separately approved.
9. D-07 — deployment, after operational readiness is established and separately approved.
10. D-08 — runtime transition, after deployment and cutover readiness, separately approved.

D-05 publication can be scheduled according to the approved release policy, but it does not authorize D-06, D-07 or D-08. The Project Owner may reject or defer any gate without invalidating previously accepted IP-04/IP-05 work.

## 5. Explicitly preserved invariants

- PSL 1.0 and FIR 1.0 remain frozen and immutable.
- PSL 1.1 / FIR 1.1 remain separately versioned.
- No implicit fallback or implicit migration.
- No implicit restoration of revoked authority.
- Human Project Owner remains the unique human authority.
- IP-04 and IP-05 acceptance remains valid and is not reopened by this decision dossier.
- M2 remains open until its own acceptance criteria are met.
- M3 remains inactive until separately authorized.
- A release candidate is not a production release.
- A published release is not a deployment.
- A deployment is not a runtime cutover.

## 6. Decision record summary

| Gate | Decision | Date | Conditions / reference |
|---|---|---|---|
| D-00 Record reconciliation | APPROVED — COMPLETED | 2026-11-30 | Normative specification and implementation work plan validated; stale status display reconciled |
| D-01 Release-candidate preparation | APPROVED — CONDITIONAL; condition satisfied | 2026-11-30 | D-00 completed; preparation authorized within §3 scope only |
| D-02 PR creation | PENDING | — | — |
| D-03 Merge | PENDING | — | — |
| D-04 Baseline promotion | PENDING | — | — |
| D-05 Tag / GitHub Release | PENDING | — | — |
| D-06A Migration analysis/design | PENDING | — | — |
| D-06B Migration execution | NOT PRESENTED | — | Requires separate plan |
| D-07 Deployment | NOT PRESENTED | — | Requires operational readiness dossier |
| D-08 Runtime transition | NOT PRESENTED | — | Requires cutover dossier |

## 7. Current recommendation to the Project Owner

**Recorded Project Owner decisions (2026-11-30):** D-00 APPROVED and COMPLETED; D-01 APPROVED CONDITIONALLY, with its condition satisfied by D-00 completion.

D-01 authorizes preparation of a frozen, fully evidenced release candidate for final Project Owner review. It does not authorize PR creation, merge, baseline promotion, publication, migration, deployment or runtime transition.

All other gates remain pending or not presented. No action beyond D-01's bounded preparation scope may be performed without a new explicit Project Owner decision.
