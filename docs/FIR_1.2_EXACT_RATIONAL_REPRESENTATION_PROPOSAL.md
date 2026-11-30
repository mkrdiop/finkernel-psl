# FIR 1.2 — Exact Rational Financial Amounts
## Documentary architecture proposal

**Status:** Project Owner-authorized documentary design; proposal, not normative specification  
**Design scope:** exact representation of accrued coupon amounts, coupon-memory balances, payment obligations and rounding deltas  
**Repository:** `mkrdiop/finkernel-psl`  
**Design base:** reviewed non-production candidate `bae46654914abefb1003826ad2d8af862f10b41b`  
**Protected baseline:** `4137f31f13655d89a722c2213227daae44f2a42b`  
**Implementation status:** NOT AUTHORIZED  
**Release / PR / merge / migration / deployment:** NOT AUTHORIZED

---

## 1. Executive proposal

Introduce **FIR/1.2** as a separately versioned financial intermediate representation whose exact monetary quantities can be represented as normalized rational numbers. Pair it with separately versioned runtime and canonicalization contracts (proposed identifiers: `FK-RUNTIME/1.2`, `FK-EVENT/1.2`, `FIR-C14N/1.2`, and `FK-CONFORMANCE/1.2`).

The proposal addresses a representational incompatibility in FIR/1.1: ACT/360 and ACT/365F accrual fractions can be recurring decimals, while FIR/1.1 coupon-memory and obligation amount fields are finite decimal strings. Increasing Decimal context precision only moves the approximation boundary; it cannot make the representation exact.

The intended invariant is:

> Accrual, coupon-memory accumulation, and aggregation remain exact rational operations. Quantization occurs once, when a payment obligation is created, using explicit currency precision and rounding mode. The exact amount and exact rounding delta remain auditable.

This is a design proposal only. It does not amend or supersede FIR/1.1, authorize code changes, or approve any release gate.

## 2. Problem statement and constraints

For ACT/360, one day is (1/360); for ACT/365F, one day is (1/365). These fractions do not have finite base-10 representations. Decimal division therefore applies a finite context precision. The current runtime can consequently approximate an accrual before obligation creation.

FIR/1.1 stores `exact_amount` and `rounding_difference` as finite decimal strings. That shape cannot preserve an arbitrary rational exactly. A rational encoded as an ad hoc string would violate the existing FIR/1.1 schema and canonicalization profile.

Constraints:
1. FIR/1.0 and FIR/1.1 remain frozen and unchanged.
2. No reinterpretation of historical FIR/1.1 decimal values as rational values.
3. No implicit fallback, mixed-version dispatch, or implicit migration.
4. Exact rational values must be deterministic across implementations and languages.
5. Settlement amounts must remain explicit finite decimal amounts at declared currency precision.
6. No binary floating-point arithmetic or serialization.
7. The proposal must preserve provenance, replay determinism and immutable evidence.

## 3. Proposed version boundary

| Contract | Proposed version | Responsibility |
|---|---|---|
| Financial IR | `FIR/1.2` | Rational amount types and typed financial records |
| Canonicalization | `FIR-C14N/1.2` | Canonical rational serialization and record bytes |
| Runtime | `FK-RUNTIME/1.2` | Exact accrual, accumulation, payment-obligation creation |
| Event model | `FK-EVENT/1.2` | Versioned event contract if event payloads or semantics change |
| Conformance | `FK-CONFORMANCE/1.2` | Schemas, canonical vectors, arithmetic and lifecycle vectors |

PSL/1.1 may remain an input language only if its execution contract explicitly permits pairing with the new FIR/runtime versions. This proposal does **not** assume that pairing. A compatibility matrix and Project Owner decision must establish whether a PSL/1.2 contract version is required or whether a separately declared execution-profile binding is sufficient.

The intended strict dispatch tuple is explicit and complete. Unknown, mixed or unsupported tuples fail closed.

## 4. Rational amount primitive

### 4.1 Logical type

Proposed logical type:

```text
RationalAmount {
  numerator: IntegerString,
  denominator: PositiveIntegerString,
  currency: CurrencyCode
}
```

The integer fields are strings to avoid JSON number precision differences across runtimes and languages. They are not decimal strings.

### 4.2 Normal form

Every rational MUST be normalized:
- denominator is strictly positive;
- numerator and denominator are base-10 integer strings with no leading plus sign and no unnecessary leading zeroes;
- numerator and denominator are reduced by their greatest common divisor;
- zero has exactly one representation: numerator `"0"`, denominator `"1"`;
- negative values use a leading minus sign on the numerator only;
- denominator zero is invalid.

Examples:
- one day ACT/360: `{"numerator":"1","denominator":"360"}`;
- 90 days ACT/360: `{"numerator":"1","denominator":"4"}`;
- negative one half: `{"numerator":"-1","denominator":"2"}`;
- zero: `{"numerator":"0","denominator":"1"}`.

A parser MUST reject non-normalized input rather than silently normalize signed contractual evidence. Construction helpers may reduce intermediate arithmetic results before serialization.

### 4.3 Arithmetic

Addition and subtraction use exact integer cross-products followed by reduction. Multiplication and division use exact integer products with cross-cancellation before multiplication to limit intermediate growth. Division by zero fails closed.

Implementations MUST:
- avoid Decimal or binary-float approximations in the exact accrual path;
- enforce configurable resource bounds on numerator/denominator digit counts and arithmetic work;
- fail with a typed error on bound exhaustion, never silently round or truncate;
- test arithmetic independently of the ambient Decimal context and process locale.

Resource limits are operational safeguards, not numeric rounding rules. Their values and failure codes remain to be specified.

## 5. Accrual semantics

For a notional (N), annual coupon rate (r), and day-count fraction (d/n):

[
A = N 	imes r 	imes rac{d}{n}
]

The notional and annual rate are parsed from their contractual finite decimal strings into exact rationals. The day-count fraction is an integer ratio. All multiplication and memory aggregation remain rational.

Day-count proposal:
- ACT/360: actual calendar days divided by 360;
- ACT/365F: actual calendar days divided by 365;
- 30/360: exact integer day-count numerator divided by 360, with the precise 30/360 convention explicitly selected and versioned in the contract.

The proposal does not select among competing 30/360 variants. The exact convention identifier and date-adjustment rules must be resolved before normative specification.

Coupon-memory state is a rational amount in the same explicit currency. Accumulation is exact rational addition. Eligibility, event ordering, autocall priority and maturity disposition remain governed by their explicit versioned contracts; FIR/1.2 must not silently change those economic rules.

## 6. Payment-obligation boundary and rounding

Rounding occurs only when an immutable payment obligation is created.

The obligation should retain:
- `exact_amount`: normalized rational;
- `settlement_amount`: canonical finite decimal string at explicit precision;
- `rounding_difference`: normalized rational equal to settlement amount minus exact amount;
- currency, precision and rounding mode;
- source balance/event identifiers and hashes;
- provenance and version tuple.

The settlement amount is produced using integer arithmetic, not Decimal context arithmetic. For precision (p), the settlement quantum is (10^{-p}). The rational amount is scaled by (10^p); quotient and remainder determine the integer number of settlement units. The selected rounding mode determines whether the quotient is adjusted. The final integer units are formatted as a finite decimal with exactly the declared scale in the canonical settlement representation.

Proposed rounding modes carried forward:
- `half_even`;
- `half_up`;
- `toward_zero`.

Tie behavior, negative-value behavior, maximum precision and currency-specific scale policy must be defined normatively. Payment obligations currently reject non-positive amounts; FIR/1.2 must explicitly decide whether refunds/negative obligations are represented by a separate typed record or permitted by the common obligation type. This proposal does not silently broaden the current positive-only rule.

The exact delta is calculated as:

[
Delta = 	ext{settlement amount} - 	ext{exact rational amount}
]

and remains rational. No residual is carried implicitly into a later coupon period. Any residual carry policy would be a separate contractual economic feature and is not proposed here.

## 7. Typed record changes

At minimum, review and version the following FIR record families:
1. Coupon-memory balance: exact rational balance, currency, as-of date, source event IDs and provenance.
2. Payment obligation: exact rational amount, finite settlement amount, rational rounding difference, currency, precision, mode and provenance.
3. Maturity-disposition evidence: exact rational amount disposed and disposition action.
4. Principal payment obligation: decide whether to bring the current runtime-only principal obligation into the FIR typed taxonomy. The current FIR/1.1 runtime-level object is not a typed FIR/1.1 lifecycle record. FIR/1.2 should resolve this explicitly rather than implying that it already is one.

Record IDs, source event hashes, contract hash, version tuple, timestamps and canonicalization identifiers must remain bound to each record. The precise field names and required/optional status belong in the normative schema design.

## 8. Canonicalization and hashing

Proposed `FIR-C14N/1.2` rules:
- canonical rational numbers use the normalized integer-string pair;
- object key ordering and string escaping are deterministic and specified;
- absent fields remain distinct from explicit null;
- arrays preserve declared semantic order; unordered collections require a deterministic ordering key;
- no binary floats, NaN, Infinity or implementation-dependent numeric serialization;
- hash domains include the explicit FIR/canonicalization version;
- all golden vectors include both canonical bytes and expected hashes.

FIR-C14N/1.1 remains unchanged. A FIR/1.2 record MUST NOT be hashed under FIR-C14N/1.1.

## 9. Compatibility and migration

FIR/1.0 and FIR/1.1 remain frozen. FIR/1.2 is additive and separately versioned.

No automatic conversion is defined:
- FIR/1.1 finite decimal values can be represented as rationals with denominator a power of ten, but this is a new versioned transformation and must preserve the original source bytes/hash and provenance;
- a historical FIR/1.1 amount does not reveal any precision discarded before it was recorded;
- migration cannot reconstruct information that was already quantized;
- a rational FIR/1.2 value must never be silently coerced into FIR/1.1.

Migration analysis, migration execution, deployment and runtime cutover remain separate Project Owner gates and are outside this design authorization.

## 10. Required conformance suite

A future implementation must include, at minimum:

### Rational primitive
- normalization and reduction;
- zero and negative canonical forms;
- rejection of zero denominator, leading zeroes, plus signs and unreduced serialized forms;
- arithmetic identities and cross-cancellation;
- large-integer/resource-bound behavior;
- independence from Decimal context, locale and platform.

### Accrual vectors
- 1/360, 1/365 and multi-period ACT/360 and ACT/365F;
- leap-year and year-boundary periods;
- each supported 30/360 convention;
- repeated coupon-memory accumulation over many periods with an exact expected rational;
- mixed rates/notionals and exact rational multiplication.

### Payment rounding
- half-even, half-up and toward-zero;
- values below, at and above half-quantum;
- positive and negative cases if negative obligations are permitted;
- exact rational rounding delta;
- precision boundaries and very large amounts;
- proof that no quantization occurs before obligation creation.

### Lifecycle and provenance
- coupon paid immediately;
- coupon accumulated over several observations and later paid;
- autocall and maturity disposition;
- replay/idempotence and deterministic event ordering;
- exact source-to-balance-to-obligation provenance;
- principal obligation typed-record decision and conformance.

### Version isolation
- FIR/1.0 and FIR/1.1 regression vectors unchanged;
- strict FIR/1.2 dispatch;
- rejection of mixed/unknown version tuples;
- canonicalization/hash domain isolation;
- baseline integrity against `4137f31f13655d89a722c2213227daae44f2a42b`.

## 11. Security, robustness and operational considerations

Large rational numerators/denominators can create CPU and memory denial-of-service risks. A future implementation requires explicit limits, bounded parsing, arithmetic complexity tests and observable typed failures. It must not fall back to approximate arithmetic when limits are exceeded.

This design does not specify durable storage, database schema, external settlement rails, reconciliation services, production observability, SLOs, backup/restore or incident response. Those remain separate architecture and operational workstreams.

## 12. Open decisions before normative FIR/1.2 specification

The following are deliberately unresolved and require explicit review:
1. Whether the language binding is PSL/1.1 plus an explicit execution profile, or a new PSL/1.2 pairing.
2. Exact schema field names and whether rational amount is a reusable object or embedded numerator/denominator fields.
3. Supported 30/360 convention(s).
4. Negative/refund obligation model.
5. Currency code registry, precision policy and maximum settlement precision.
6. Rounding semantics for negative ties and zero.
7. Resource limits for integer sizes and arithmetic complexity.
8. Whether principal obligations become typed FIR records in 1.2.
9. Whether all monetary values in FIR/1.2 are rational, or only values whose semantics require exact non-terminating fractions.
10. Canonical byte encoding, hash domain strings and golden-vector format.

## 13. Work products and authorization boundary

This proposal is the only work product authorized by the current decision.

A later documentary phase may convert accepted decisions into:
- FIR/1.2 normative schema specification;
- FIR-C14N/1.2 canonicalization specification;
- FK-RUNTIME/1.2 accrual and rounding semantics;
- version compatibility matrix;
- conformance plan and golden-vector catalogue.

Those documents must be separately reviewed and accepted before implementation authorization is requested.

Not authorized by this decision:
- source-code or test implementation;
- modification of FIR/1.0, FIR/1.1, PSL/1.0 or PSL/1.1 artifacts;
- PR creation, merge, tag, release publication or baseline promotion;
- migration, deployment, external persistence or settlement execution;
- runtime transition;
- closure of M2 or activation of M3.

**Current disposition:** FIR/1.2 exact-rational architecture proposal prepared for Project Owner review. No normative specification, implementation or release approval is implied.
