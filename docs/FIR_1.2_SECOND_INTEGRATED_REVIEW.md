# FIR/1.2 — Second Integrated Architecture Review

**Date:** 2026-11-30  
**Scope:** FIR/1.2 and five companion contracts against FIR-1.2-ICR/1.0 and FK-CONFORMANCE-CORPUS/1.2.  
**Disposition:** Documentary second review completed. **Integrated documentary contract set formally validated by the Project Owner on 2026-11-30**, with corpus materialization explicitly outstanding.  
**Execution:** No source code changed; no tests implemented or executed.

## 1. Result
The corrective documentary lot resolves the four blocking findings and specifies closure for the ten high-priority gaps. The architecture now defines the execution/evidence tuple boundary, deterministic event order, event canonicalization/hash, PSL compiler interface, payload families, stream identity, registry/calendar artifacts, resource ceilings, obligation schemas, profile lifecycle, provenance graph, shared error envelope and corpus manifest.

The corpus inventory is defined but exact fixture files, canonical byte strings and verified expected digests are not yet materialized for every vector. Those vectors are SPECIFIED_NOT_MATERIALIZED and cannot support a conformance claim. This is the remaining material evidence gap, not an unresolved runtime interface.

## 2. Finding disposition

| Finding | Result |
|---|---|
| B-01 tuple contamination | CLOSED — SET for semantic execution; CET for evidence |
| B-02 event order | CLOSED — FK-EVENT-ORDER/1.2, observation sequence, tie rules, gap and replay semantics |
| B-03 event hash | CLOSED — canonical envelope, exact FK-EVENT/1.2 domain and self-field exclusion |
| B-04 normative metadata | CLOSED — accepted documentary baseline distinguished from implementation authorization |
| H-01 PSL/runtime interface | CLOSED — immutable CCA and feature registry |
| H-02 payload schemas | CLOSED — closed event-family registry and exact value semantics |
| H-03 identity/sequence | CLOSED — producer namespace/stream scope, gap/reset and dedupe |
| H-04 registry/calendar | CLOSED — immutable artifact schema and day-count distinction |
| H-05 resource bounds | CLOSED — event, payload, batch, sequence, buffer and replay ceilings |
| H-06 obligation schemas | CLOSED — common envelope and type-specific fields |
| H-07 profile lifecycle | CLOSED — effective interval, boundary and prospective revocation |
| H-08 provenance | CLOSED — stable graph node/edge types and trace path |
| H-09 conformance corpus | PARTIALLY CLOSED — manifest/inventory defined; fixture/digest materialization outstanding |
| H-10 error taxonomy | CLOSED — shared error envelope and stable code registry |

## 3. Responsibility separation
FIR owns monetary semantics; FIR-C14N owns record bytes/hashes; FK-EVENT owns identity, payload, ordering and event hashes; FK-RUNTIME consumes the CCA and ordered events; FK-EXEC-PROFILE binds immutable artifacts and policies; FK-CONFORMANCE owns evidence only and is not a runtime dependency. No cross-layer responsibility inversion was identified in the proposed resolution.

## 4. Validation conditions and boundaries
The addendum and revised companion documents remain subject to Project Owner formal validation. Golden corpus materialization is a separate documentary completion item and requires its own authorized work if pursued. No implementation, test implementation/execution, PR, merge, baseline promotion, tag/release, migration, deployment, external persistence, settlement execution, M2 closure or M3 activation is authorized.

**Recommendation:** Submit the integrated documentary contract set for formal validation only with the explicit note that the golden corpus is specified but not yet materialized. The accepted FIR/1.2 economic semantics remain unchanged; FIR/1.0 and FIR/1.1 remain frozen.


## Formal validation outcome

On 2026-11-30, the Project Owner formally validated the integrated FIR/1.2 documentary contract set and the resolutions in FIR-1.2-ICR/1.0. The remaining corpus fixture/digest materialization is an outstanding evidence artifact, not a condition that reverses this documentary validation. No implementation or test execution is authorized.
