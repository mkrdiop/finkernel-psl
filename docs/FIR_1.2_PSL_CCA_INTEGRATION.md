# FIR/1.2 — PSL/1.1 Compiler Integration

## 1. Pipeline

PSL source is compiled by the existing version-isolated PSL11Compiler. The adapter consumes its typed PSL11DocumentAST and emits a content-addressed CCA/1.2. The runtime then consumes that CCA together with a verified immutable execution profile, currency registry snapshot, calendar snapshot, event-order policy and FK-EVENT/1.2 events.

```text
PSL/1.1 source
    -> PSL11Compiler (strict YAML + schema + typed immutable AST)
    -> compile_psl11_to_cca(...)
    -> CCA/1.2 + FK-CCA/1.2 digest
    -> load_execution_artifacts(...)
    -> FIR12Runtime.execute(..., verify_cca=loaded.verify_cca)
    -> logical state + typed FIR/1.2 obligations
```

## 2. Compile PSL/1.1 to CCA/1.2

The caller must supply the governed source contract ID, compiler build identifier and immutable calendar version. These values are never inferred.

```python
from finkernel.v12 import compile_psl11_to_cca

result = compile_psl11_to_cca(
    psl_source,
    source_contract_id="contract-2026-0001",
    compiler_build="git:COMMIT_SHA",
    calendar_version="TARGET:2026.1",
)
if not result.success:
    raise ValueError(result.compilation.diagnostics)
cca = result.cca
```

The adapter computes the source SHA-256 over UTF-8 source with CRLF normalized to LF. The CCA digest is domain-separated with FK-CCA/1.2 over canonical CCA content excluding compiled_contract_hash. verify_cca_hash can verify both CCA content and, when source_text is supplied, the original PSL source digest.

## 3. Hash and artifact encoding bindings

The integration uses the existing PSL compiler source-digest convention and the following explicit domain-separated content hashes. Each digest is SHA-256 over the exact ASCII domain prefix, one zero byte and FIR-C14N/1.2 canonical UTF-8 JSON bytes with the artifact's own hash field excluded:

| Artifact | Domain prefix | Self-hash field |
|---|---|---|
| CCA | FK-CCA/1.2 | compiled_contract_hash |
| Currency registry | FK-CURRENCY-REGISTRY/1.2 | currency_registry_hash |
| Calendar snapshot | FK-CALENDAR/1.2 | calendar_hash |
| Event-order policy | FK-EVENT-ORDER/1.2 | ordering_policy_hash |
| Settlement policy | FK-SETTLEMENT-POLICY/1.2 | settlement_policy_hash |
| Execution profile | FK-EXEC-PROFILE/1.2 | profile_hash |

The source_contract_hash is SHA-256 over the exact UTF-8 PSL source after CRLF is normalized to LF, matching the existing compiler's source hashing convention. Artifact loading requires the original PSL source text and verifies this source hash before returning a CCA. The CCA and artifact domain prefixes above are the implementation's explicit content-addressing bindings; external artifact producers must use these exact bytes and canonicalization rules.

The loader's JSON artifact shapes are explicit: the currency registry contains registry_id, version, source_authority, publication_date, effective_date and a currencies map whose entries contain alpha_code, minor_unit_precision and ACTIVE/WITHDRAWN status. The calendar contains calendar_id, version, IANA timezone, weekend_days as unique integers (Monday=0 through Sunday=6), sorted ISO holiday_dates and exceptional_working_days, source_authority and publication_date. The event-order policy pins the exact eight-key ordering sequence and family-priority map. The settlement policy contains policy_id, version, currency, precision, permitted rounding_modes, default_rounding_mode and a half-open UTC effective interval.
## 4. Currently supported PSL/1.1 subset

- Exactly one memory_coupon component with memory disabled.
- Exactly one conditional_capital_protection component.
- At most one autocall component.
- worst_of reference aggregation and price_over_initial performance.
- ACT_360 or ACT_365F; mapped to ACT/360 or ACT/365F.
- Local currency only; product, notional, settlement and underlying currencies must match.
- Observation and settlement calendars must be identical and explicitly versioned.
- PSL same-date priority must match the FK-EVENT/1.2 order: coupon, autocall, capital redemption.
- Settlement precision must equal the pinned currency registry minor-unit precision; custom precision exceptions require a separately versioned artifact and are not yet supported.
- Autocall and maturity coupon-memory disposition must be forfeit.

Memory accumulation, FX conversion, quanto, cross-currency, multiple coupon/autocall/capital components and other reference aggregations fail closed. Coupon eligibility and autocall trigger decisions are represented by upstream result events. The runtime validates feature bindings, exact coupon accrual, autocall redemption fraction and the exact worst-of maturity formula; it does not authenticate upstream producer authority or act as a pricing/market-data engine.

## 5. Load verified immutable artifacts

Artifacts are UTF-8 strict JSON files. Registry, calendar and ordering-policy hashes use their own domain prefixes. The profile binds their IDs, versions and hashes and includes the currency registry snapshot used by the obligation quantizer. The settlement policy pins the currency precision and permitted rounding modes. The CCA must be pinned by exact ID/hash in the profile.

```python
from finkernel.v12 import load_execution_artifacts

loaded = load_execution_artifacts(
    profile_path="artifacts/profile.json",
    settlement_policy_path="artifacts/settlement-policy.json",
    currency_registry_path="artifacts/currency-registry.json",
    calendar_path="artifacts/calendar.json",
    ordering_policy_path="artifacts/event-order.json",
    cca_path="artifacts/contract.cca.json",
    execution_time="2026-11-30T12:00:00Z",
    source_text=psl_source,
)
```

The execution timestamp is mandatory. The loader checks the half-open profile effective interval and prospective revocation using that explicit timestamp. Loaded mappings are read-only. Artifact loading verifies and exposes the calendar snapshot; actual business-day adjustment remains outside this reducer.

## 6. Execute the logical reducer

```python
from finkernel.v12 import FIR12Runtime

runtime = FIR12Runtime()
result = runtime.execute(
    cca=loaded.cca,
    profile=loaded.profile,
    events=ordered_event_batch,
    initial_state=prior_logical_state,
    verify_cca=loaded.verify_cca,
)
```

This is an in-memory logical reduction only. It does not persist state, create a durable checkpoint, perform replay storage, connect to payment rails or execute settlement.

## 7. Test authorization boundary

The planned test matrix is documented in FIR_1.2_INTEGRATION_TEST_PLAN.md. No test modules have been implemented and no tests have been executed. A separate Project Owner authorization is required for test implementation, followed by a further explicit authorization for test execution.