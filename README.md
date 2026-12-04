# FINKERNEL Platform v1.0

*The Engine Behind Financial Innovation.*

FINKERNEL is a software infrastructure to specify, validate, compile and execute structured financial products through deterministic, evidence-bound contractual lifecycles.

## Current project status

The PSL 1.0 compiler and the first bounded deterministic runtime capabilities are implemented. SFI-11 through SFI-15 have been merged into `main`. This does **not** mean that M2 has received final Project Owner acceptance or that the platform is production-ready.

See [docs/PROJECT_STATUS.md](docs/PROJECT_STATUS.md) for the dated milestone status, implementation evidence and remaining acceptance gates.

## Architecture

1. **PSL** (Financial Product Specification Language): declarative, typed YAML specifications.
2. **PSL Compiler**: strict parser (duplicate keys, aliases and YAML 1.1 coercions rejected), typed AST, type checker, semantic and contractual validators, normalizer, structured diagnostics (code, severity, path, line/column).
3. **FIR** (Financial Intermediate Representation): versioned, canonical, pricing-agnostic contract with a SHA-256 `contract_hash`; valuation and risk configurations have their own hashes; provenance is recorded but never hashed.
4. **Financial Execution Runtime**: bounded deterministic scheduler, lifecycle reducer, cashflow ledger, trace and deterministic lifecycle replay/idempotency controls. See the SFI implementation and evidence dossiers in `docs/`.
5. **Quantitative engines**: not implemented as part of the current compiler/runtime milestone.

## Authoritative language contract

The normative PSL 1.0 language contract is [docs/PSL_1.0_SPEC.md](docs/PSL_1.0_SPEC.md).
It defines the grammar's field contract, types, units, enumerations, validation rules,
fail-closed requirements, canonical FIR/hash semantics and compatibility policy.
The implementation and examples MUST conform to this specification. The executable contract schema is [schemas/psl/v1/psl.schema.json](schemas/psl/v1/psl.schema.json), and the canonical FIR 1.0 schema is [schemas/fir/v1/fir.schema.json](schemas/fir/v1/fir.schema.json).

## Quick start

```bash
pip install -e ".[dev]"
pytest -q
python scripts/run_demo.py
```

```python
from finkernel.psl.compiler.compiler import PSLCompiler

result = PSLCompiler().compile(open("examples/phoenix_autocall_worst_of/phoenix_autocall.yaml").read())
for d in result.diagnostics:
    print(d.severity.value, d.format())
if result.success:
    print(result.fir.contract_hash)
```

Optional extras: `.[quant]` (numpy, scipy, QuantLib), `.[api]` (FastAPI, uvicorn).
