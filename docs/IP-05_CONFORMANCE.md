# IP-05 — Phoenix PSL/FIR 1.1 Integrated Conformance Evidence

**Status:** implementation evidence recorded; hosted CI matrix evidence pending retrieval  
**Branch:** `psl-1.1/ip-05-phoenix-fixture`  
**Baseline:** IP-04 accepted; branch is 3 commits ahead and 0 behind `3dc7bb34a0ac0592b82717436a7f708845f18bb4`  
**Scope:** integrated Phoenix reference scenarios for PSL 1.1 / FIR 1.1 / FK-RUNTIME 1.1

## 1. Scope and boundaries

This dossier records the integrated Phoenix reference conformance suite. It does not qualify a new release baseline and does not authorize a pull request, merge, deployment, migration, runtime transition, or promotion of PSL/FIR 1.1.

PSL 1.0 and FIR 1.0 remain frozen. Their schemas, models, canonicalization, hashing, golden vectors, and conformance artifacts are outside the change scope. M2 remains open; M3 remains inactive.

## 2. Integrated scenario coverage

Source: `tests/runtime/test_runtime_1_1_phoenix_reference.py`.

| Scenario | Evidence asserted |
|---|---|
| Full Phoenix lifecycle | 20 quarterly observations; deterministic initial/observation/maturity event stream; maturity below barrier; coupon memory and payment obligations; principal redemption |
| Autocall | Early termination at the second observation; coupon and principal obligations; no subsequent lifecycle processing |
| Barrier equality | Exactly 60% final worst-of level is treated as protected; full nominal redemption |
| Determinism and replay | Independently rebuilt event stream equality; replay produces identical state and records all event IDs as replayed |

The suite also checks provenance links from generated financial records to source events and contract hash, explicit PSL/FIR/runtime/event/canonicalization/conformance versions, settlement currency and precision, and maturity disposition.

## 3. Repository and branch evidence

- Branch exists: `psl-1.1/ip-05-phoenix-fixture`.
- Compare against IP-04 acceptance commit `3dc7bb34a0ac0592b82717436a7f708845f18bb4`: 3 commits ahead, 0 behind.
- The only file reported by that compare is the new integrated test module `tests/runtime/test_runtime_1_1_phoenix_reference.py` (222 additions, no deletions).
- CI workflow: `.github/workflows/ci.yml`.
- The workflow runs the FK-RUNTIME 1.1 suite using `pytest -q tests/runtime/test_runtime_1_1_*.py` on Python 3.10, 3.11, and 3.12.

## 4. Hosted CI evidence — pending

The GitHub Actions run IDs and per-version job conclusions for the IP-05 branch were not available from the evidence retrieval performed for this dossier. The combined commit-status lookup using the branch ref returned no statuses. Therefore:

| Python | Hosted run ID | Conclusion |
|---|---:|---|
| 3.10 | Not retrieved | Not verified |
| 3.11 | Not retrieved | Not verified |
| 3.12 | Not retrieved | Not verified |

No CI failure has been established from the retrieved evidence; equally, no successful matrix result can be claimed. This dossier intentionally does not infer success from workflow configuration.

## 5. Required closure evidence

Before IP-05 can be considered technically verified, attach:
1. The exact GitHub Actions workflow run URL and run ID for the branch head.
2. The three matrix job IDs and terminal conclusions for Python 3.10, 3.11, and 3.12.
3. If any job fails, the failing step/log evidence, corrective commit(s), and a successful rerun for the affected version(s).
4. Confirmation that the final verified run corresponds to the final IP-05 branch head.

## 6. Acceptance boundary

IP-05 remains **pending CI evidence**. This is not a rejection of IP-04, which remains accepted. M2 remains open and M3 inactive. No PR, merge, deployment, migration, runtime transition, or baseline promotion has been performed or authorized by this dossier.
