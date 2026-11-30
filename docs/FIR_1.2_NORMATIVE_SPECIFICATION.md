# FIR 1.2 — Normative Financial Intermediate Representation
## Exact rational monetary semantics

**Document status:** ACCEPTED — Project Owner formal documentary validation  
**Specification version:** FIR/1.2 v1.0 — accepted normative documentary baseline  
**Companion contract identifiers:** FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2, FK-EXEC-PROFILE/1.2, FK-CONFORMANCE/1.2  
**Design branch:** fir-1.2/documentary-design  
**Design base:** f1385d814e5eee0da3fc34df3d978b95f86414d7  
**Protected baseline:** 4137f31f13655d89a722c2213227daae44f2a42b  
**Implementation:** NOT AUTHORIZED  
**Formal validation:** ACCEPTED BY PROJECT OWNER — 2026-11-30

---

## 1. Purpose and normative language

This specification defines the FIR/1.2 financial record model and the normative representation of exact monetary quantities. Its purpose is to preserve exact financial values through accrual, aggregation, memory, lifecycle transitions and provenance, and to make quantization explicit and auditable at the creation of a settlement obligation.

The key words MUST, MUST NOT, REQUIRED, SHALL, SHALL NOT, SHOULD, SHOULD NOT and MAY are to be interpreted as normative requirements.

This specification was formally validated by the Project Owner on 2026-11-30 and is the accepted normative documentary baseline for FIR/1.2. This acceptance does not authorize implementation, test implementation or execution, pull requests, merging, release, migration, deployment, external persistence, settlement execution or runtime transition.

## 2. Scope and non-goals

FIR/1.2 defines:
- exact rational monetary quantities and their canonical form;
- typed financial lifecycle records;
- payment and refund obligation semantics;
- the exact-to-settlement quantization boundary;
- version binding, provenance and canonicalization requirements;
- compatibility and conformance requirements.

FIR/1.2 does not define:
- a new product-language syntax or new payoff economics;
- external durable persistence, settlement rails or actual transfer execution;
- a production database, operational SLOs, incident response or deployment architecture;
- automatic migration of FIR/1.0 or FIR/1.1 records.

FIR/1.0 and FIR/1.1 remain frozen and unchanged. No provision in this specification retroactively changes their meaning.

## 3. Version and execution binding

### 3.1 Version identifiers

A conforming FIR/1.2 execution MUST declare the Semantic Execution Tuple (SET): FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. The invocation MUST additionally pin one immutable execution profile ID and content hash. FK-CONFORMANCE/1.2 and the corpus are not runtime dependencies; they belong only to the Conformance Evidence Tuple (CET) in conformance reports. Consumers MUST reject unknown, incomplete, mixed or unsupported SET/profile bindings. They MUST NOT infer a missing version, silently fall back to FIR/1.1, or hash a FIR/1.2 record using FIR-C14N/1.1. See FIR-1.2-ICR/1.0 for the controlling tuple definition.

### 3.2 PSL binding

The initial binding is PSL/1.1 paired with FK-EXEC-PROFILE/1.2. The execution profile MUST explicitly identify the supported PSL version, FIR version, runtime version, event version, canonicalization version, day-count conventions and rounding policy.

This binding does not change PSL/1.1 semantics. A profile MUST NOT reinterpret an existing PSL/1.1 field or silently alter payoff economics. If a future capability requires a change to the PSL language or its economic semantics, that change requires a separately versioned PSL specification and compatibility decision.

### 3.3 Fail-closed dispatch

Dispatch MUST use the complete declared tuple. Unsupported day-count conventions, currencies, rounding modes, profile identifiers or record versions MUST fail with a typed error. Implementations MUST NOT guess a compatible version.

## 4. RationalAmount

### 4.1 Logical structure

Every monetary quantity in FIR/1.2 MUST use the following reusable logical structure:

    RationalAmount {
      numerator: IntegerString,
      denominator: PositiveIntegerString,
      currency: CurrencyCode
    }

The numerator and denominator are base-10 integer strings. They MUST NOT be JSON numeric values. Currency is an explicit currency code from the currency registry snapshot declared by the execution profile.

### 4.2 Integer string grammar

An IntegerString MUST match:

    0 | -?[1-9][0-9]*

A PositiveIntegerString MUST match:

    [1-9][0-9]*

A leading plus sign, leading zero, whitespace, decimal point, exponent notation, separator or non-ASCII digit is invalid. Negative zero is invalid.

### 4.3 Normalized rational form

Every serialized RationalAmount MUST satisfy all of the following:
1. denominator is strictly positive;
2. numerator and denominator are coprime;
3. zero is represented only as numerator "0" and denominator "1";
4. the sign is carried only by the numerator;
5. the currency is present and valid.

A parser MUST reject a non-normalized serialized value. It MUST NOT silently normalize signed evidence during parsing. Arithmetic constructors MUST reduce intermediate results before serialization.

Examples:
- 1/360: numerator "1", denominator "360";
- 90/360: numerator "1", denominator "4";
- negative one half: numerator "-1", denominator "2";
- zero: numerator "0", denominator "1".

### 4.4 Currency invariance

Addition and subtraction are permitted only when currency codes and registry snapshots are identical. Multiplication and division by dimensionless exact ratios preserve the amount currency. Operations combining different currencies MUST fail unless an explicit, separately typed FX conversion record supplies the conversion rate, source and target currencies, timestamp or fixing, provenance and version tuple.

A currency MUST NOT be inferred from a notional, product name, settlement account or external environment.

## 5. Exact arithmetic

All monetary arithmetic MUST use arbitrary-precision integer arithmetic over rational values. Implementations MUST NOT use binary floating point or finite-precision Decimal arithmetic in the exact accrual, aggregation or memory path.

For normalized rationals a/b and c/d:
- addition: (a*d + c*b)/(b*d), reduced;
- subtraction: (a*d - c*b)/(b*d), reduced;
- multiplication: (a*c)/(b*d), reduced;
- division: (a*d)/(b*c), reduced, provided c is non-zero.

Implementations SHOULD cross-cancel factors before multiplication to limit intermediate growth. Every operation MUST return a normalized result or a typed failure. Division by zero MUST fail.

The result MUST be independent of ambient Decimal context, locale, machine word size and process-global numeric settings.

## 6. Accrual and day-count semantics

### 6.1 Exact inputs

Contractual finite decimal strings used as notionals or rates MUST be parsed exactly into rational values. A decimal string with scale s and integer coefficient k is represented as k / 10^s, reduced. No binary float conversion is permitted.

### 6.2 Supported conventions

FIR/1.2 initially supports only:
- ACT/360: actual calendar-day count divided by 360;
- ACT/365F: actual calendar-day count divided by 365.

The day-count interval MUST use the start-inclusive, end-exclusive convention [start_date, end_date). The dates MUST be valid dates in the calendar specified by the contract and execution profile. A negative interval is invalid unless a separately defined event explicitly requires reversal; such reversal MUST preserve signed arithmetic and provenance.

30/360 and all its variants are unsupported in this specification. A request for 30/360 MUST fail with UNSUPPORTED_DAY_COUNT_CONVENTION. No implementation may substitute ACT/360, ACT/365F or another convention.

### 6.3 Accrual equation

For notional N, annual rate r and day-count fraction d/b:

    accrued_amount = N * r * d / b

All terms are exact rationals. The result MUST remain rational through coupon aggregation, coupon-memory accumulation and lifecycle processing. No intermediate quantization is permitted.

### 6.4 Coupon memory

A coupon-memory balance MUST be a RationalAmount with an explicit currency, as-of date, source event identifiers and provenance. Each accrual or balance adjustment MUST be recorded as a versioned event. The resulting balance MUST equal the exact rational sum of its source components.

FIR/1.2 changes representation, not payoff economics. Coupon eligibility, observation ordering, autocall priority, barrier interpretation and maturity disposition MUST continue to follow their separately versioned contractual rules. They MUST NOT be inferred or altered by the rational representation.

## 7. Monetary record taxonomy

All monetary fields in FIR/1.2 MUST use RationalAmount unless a field is explicitly defined as a settlement projection in Section 8.

At minimum, FIR/1.2 MUST define the following immutable typed record families:

1. CouponMemoryBalance — exact accumulated coupon amount, currency, as-of date, source event references and provenance.
2. PaymentObligation — positive exact amount, settlement projection, rational rounding difference, currency, precision, rounding mode, source references and provenance.
3. RefundObligation — positive exact refund amount, settlement projection, rational rounding difference, currency, precision, rounding mode, source references and provenance.
4. PrincipalPaymentObligation — positive exact principal amount and its settlement projection, with source contract, lifecycle event and provenance.
5. MaturityDisposition — exact amount disposed, explicit disposition action, currency, source references and provenance.
6. MonetaryAdjustment — signed exact amount, explicit adjustment reason/type, source references and provenance.

A principal obligation MUST be a typed FIR/1.2 record. It MUST NOT exist solely as an untyped runtime object.

PaymentObligation and RefundObligation MUST have strictly positive exact amounts. A zero amount MUST NOT create an obligation. A refund MUST NOT be represented as a negative PaymentObligation. MonetaryAdjustment MAY be signed, but MUST NOT itself imply a settlement instruction.

Each record MUST include a globally unique record identifier, record type, record schema version, contract identifier or hash, event provenance, creation context and the complete version tuple. Records MUST be immutable after creation; correction requires a new linked record and MUST NOT rewrite the original evidence.

## 8. Quantization and settlement projection

### 8.1 Sole quantization boundary

Quantization MUST occur exactly once, when a PaymentObligation, RefundObligation or PrincipalPaymentObligation is created. No earlier stage may round, truncate, clamp or approximate a monetary value.

### 8.2 Required obligation fields

Each settlement obligation MUST carry:
- exact_amount: positive RationalAmount;
- settlement_amount: canonical finite decimal string;
- rounding_difference: signed RationalAmount;
- currency;
- settlement_precision: integer from 0 through 9;
- rounding_mode: half_even, half_up or toward_zero;
- currency_registry_id and, where applicable, settlement_profile_id;
- source event IDs and hashes;
- source balance or principal reference;
- complete version tuple and provenance.

The settlement_amount MUST have exactly settlement_precision digits after the decimal point. It MUST use a period as decimal separator, no grouping separator, no plus sign and no exponent notation. Negative settlement amounts are prohibited for these obligation records.

The rounding_difference MUST equal settlement_amount interpreted exactly as a rational minus exact_amount. It MUST NOT be discarded, carried implicitly to a later period or folded into another obligation.

### 8.3 Precision policy

The execution profile MUST pin a currency registry snapshot and declare the applicable settlement precision. The declared precision MUST equal the registry's minor-unit precision unless a named, versioned settlement profile explicitly authorizes another precision. The effective precision MUST be between 0 and 9 inclusive.

No implementation may infer precision from a host locale, database column, programming-language type or payment provider default. Unsupported currency codes or precision combinations MUST fail closed.

### 8.4 Integer rounding algorithm

Let x be the positive exact rational amount n/d and p the settlement precision. Define scale q = 10^p. Compute integer quotient and remainder:

    u = n * q
    k = floor(u / d)
    r = u mod d

The settlement unit count is k, adjusted only according to the selected rounding mode:

- toward_zero: retain k;
- half_up: increment k if 2*r >= d;
- half_even: increment k if 2*r > d, or if 2*r = d and k is odd; otherwise retain k.

The settlement_amount is the integer unit count formatted at scale p. The algorithm MUST use integer arithmetic only.

### 8.5 Rounding mode definitions

half_even rounds to the nearest settlement unit; exact ties select the even integer unit count.

half_up rounds to the nearest settlement unit; exact ties increase the absolute amount away from zero. Obligation amounts are positive, but the same signed definition MUST be used for signed rounding-difference calculations.

toward_zero discards any fractional settlement unit, moving toward zero.

A zero exact amount MUST remain zero under every mode and MUST NOT create an obligation. An obligation whose settlement projection is zero MUST fail with SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO; the system MUST NOT silently create a zero-value payment.

### 8.6 No residual carry

Rounding differences are evidence only. FIR/1.2 MUST NOT carry a rounding difference into a later coupon, balance or obligation unless a future separately versioned contractual feature explicitly authorizes such behavior.

## 9. Canonicalization and hashing

### 9.1 Canonicalization identifier

FIR/1.2 records MUST use FIR-C14N/1.2. FIR-C14N/1.1 MUST remain unchanged and MUST NOT be applied to FIR/1.2 records.

### 9.2 Canonical JSON profile

Canonical record bytes MUST follow this FIR-C14N/1.2 JSON profile:
- encoding is UTF-8 without a byte-order mark;
- the document is one JSON object with no leading or trailing whitespace and no trailing newline;
- object keys are sorted lexicographically by Unicode scalar value sequence;
- duplicate object keys are invalid and MUST be rejected before canonicalization;
- no insignificant whitespace is emitted;
- strings are not Unicode-normalized; their original scalar sequence is preserved;
- quotation mark and reverse solidus are escaped; U+0000 through U+001F are escaped using the shortest permitted JSON escape, using the short escapes for backspace, tab, line feed, form feed and carriage return, and lowercase hexadecimal for other control characters;
- all other Unicode scalar values are emitted directly as UTF-8; unpaired surrogate code points are invalid;
- arrays are preserved in declared semantic order; unordered collections are sorted by a field-specific stable key defined by the record schema;
- no floating-point, NaN or Infinity tokens are permitted;
- all rational numerators and denominators are represented as strings;
- all monetary values are represented using RationalAmount;
- absent fields are omitted and explicit null is preserved as a distinct state;
- timestamps are represented as strings in UTC RFC 3339 form with the precision required by the record schema.

JSON numeric tokens MAY be used only for schema-defined bounded integers such as precision and schema version. They MUST be base-10 integers with no fractional part, exponent, leading plus sign or unnecessary leading zero. Their absolute value MUST be no greater than 9,007,199,254,740,991. Boolean and null tokens retain their standard JSON spellings. Implementations MUST use the exact canonicalization test vectors as the authority for byte-level behavior.

### 9.3 Hash domains

Record hashes MUST use SHA-256 over the concatenation:

    UTF8("FIR-C14N/1.2") || 0x00 || canonical_record_bytes

The domain prefix MUST be included exactly once. The hash MUST be represented as 64 lowercase hexadecimal characters. The hash field itself MUST be excluded from the bytes being hashed.

Event, contract and aggregate hashes MUST use separately declared domain prefixes under their respective versioned contracts. A hash from one domain MUST NOT be reused as though it were a hash from another domain.

### 9.4 Golden vectors

Every conformance release MUST provide, for each canonical record vector:
- source structured value;
- canonical UTF-8 bytes, represented as lowercase hexadecimal;
- domain prefix;
- expected SHA-256 digest;
- vector identifier and version tuple.

Golden vectors MUST cover normalized positive, negative and zero rationals; all obligation types; absent versus null; Unicode strings; array ordering; and invalid non-canonical inputs.

## 10. Resource limits and typed failures

To bound adversarial or accidental resource exhaustion, conforming implementations MUST enforce these hard limits unless a future version explicitly changes them:

- maximum numerator input length: 4,096 decimal digits, excluding a leading minus sign;
- maximum denominator input length: 4,096 decimal digits;
- maximum intermediate numerator or denominator length: 8,192 decimal digits;
- maximum canonical serialized record size: 1 MiB;
- maximum settlement precision: 9.

Exceeding a limit MUST return a typed error and MUST NOT produce a truncated, rounded or approximate result. Implementations MAY impose stricter local limits, but MUST disclose them as capability constraints and MUST fail consistently before committing any partial lifecycle state.

At minimum, implementations MUST distinguish:
- INVALID_RATIONAL_FORMAT;
- NON_NORMALIZED_RATIONAL;
- ZERO_DENOMINATOR;
- DIVISION_BY_ZERO;
- CURRENCY_MISMATCH;
- UNSUPPORTED_CURRENCY;
- UNSUPPORTED_DAY_COUNT_CONVENTION;
- UNSUPPORTED_VERSION_TUPLE;
- UNSUPPORTED_ROUNDING_MODE;
- RESOURCE_LIMIT_EXCEEDED;
- SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO;
- INVALID_OBLIGATION_AMOUNT;
- CANONICALIZATION_ERROR.

Typed failures MUST be deterministic and MUST NOT disclose sensitive implementation internals.

## 11. Provenance, replay and immutability

Every derived monetary record MUST be traceable to:
1. the originating contract and its content hash;
2. the input event or events and their hashes;
3. the exact source monetary values;
4. the applicable calendar, currency registry and execution profile versions;
5. the arithmetic and rounding contract versions;
6. the resulting record identifier and hash.

Replay over the same ordered event stream and identical version tuple MUST produce byte-identical canonical records and hashes. Duplicate event delivery MUST NOT create duplicate financial effects; idempotency keys and event identity rules MUST be defined by FK-EVENT/1.2.

Corrections MUST be represented as new records with explicit supersession or reversal links. Existing records and hashes MUST remain immutable.

## 12. Compatibility and migration

FIR/1.0 and FIR/1.1 schemas, canonicalization, hashes, fixtures and historical meanings MUST remain unchanged.

A finite decimal from FIR/1.1 MAY be represented as a rational in a separately identified, provenance-preserving transformation. This transformation MUST preserve the original bytes and hash. It MUST NOT claim to recover precision that was lost before the FIR/1.1 value was recorded.

A FIR/1.2 rational MUST NOT be silently coerced to FIR/1.1. Any conversion to a finite decimal is a quantization operation and MUST be explicit, versioned and authorized by the applicable contract.

Migration analysis, migration execution, deployment and runtime cutover are separate Project Owner gates. This specification authorizes none of them.

## 13. Required conformance

A conforming implementation MUST provide machine-verifiable tests and golden vectors for:

### 13.1 Rational primitive
- grammar, reduction, sign and unique zero representation;
- rejection of unreduced or otherwise non-canonical serialized values;
- exact arithmetic identities and cross-currency rejection;
- division by zero and resource-limit boundaries;
- independence from Decimal context, locale and platform.

### 13.2 Accrual
- ACT/360 and ACT/365F day-count boundaries;
- leap years, month boundaries and year boundaries;
- exact accrual from finite decimal notionals and rates;
- repeated coupon-memory accumulation;
- proof that no quantization occurs before obligation creation;
- explicit rejection of every unsupported 30/360 variant.

### 13.3 Settlement obligations
- payment, refund and principal obligation records;
- half_even, half_up and toward_zero;
- values below, at and above half-unit boundaries;
- exact rational rounding differences;
- precision 0 and precision 9 boundaries;
- zero-value and rounds-to-zero rejection;
- currency registry and settlement profile enforcement.

### 13.4 Lifecycle and provenance
- immediate coupon payment;
- multi-period coupon-memory accumulation and payment;
- autocall and maturity disposition without changing their economic rules;
- principal repayment as a typed FIR record;
- deterministic replay, idempotence and event ordering;
- source-to-accrual-to-balance-to-obligation traceability.

### 13.5 Version isolation
- unchanged FIR/1.0 and FIR/1.1 regression vectors;
- strict complete-tuple dispatch;
- rejection of mixed and unknown tuples;
- FIR-C14N/1.2 hash-domain isolation;
- protected-baseline integrity against 4137f31f13655d89a722c2213227daae44f2a42b.

Passing conformance tests does not itself authorize release, migration, deployment or runtime transition.

## 14. Security and operational boundary

Rational arithmetic can be exposed to CPU and memory exhaustion through oversized values or adversarial operation sequences. Implementations MUST enforce the resource limits in Section 10, bound parsing and avoid partially committed lifecycle effects on failure.

This specification does not establish production readiness. Durable persistence, external settlement execution, reconciliation, operational observability, backup and restore, incident response, SLOs, support and deployment controls require separate design and Project Owner authorization.

## 15. Formal decision register

The following ten design decisions are resolved by this proposed specification and require formal Project Owner validation:

1. Language binding: PSL/1.1 with explicit FK-EXEC-PROFILE/1.2; no PSL/1.2 requirement for this representation change.
2. Schema shape: reusable RationalAmount object with numerator, denominator and currency.
3. Day count: ACT/360 and ACT/365F only; 30/360 excluded pending a separately governed convention decision.
4. Negative flows: positive PaymentObligation, RefundObligation and PrincipalPaymentObligation types; signed adjustments are non-settlement records.
5. Currency: pinned ISO 4217 registry snapshot, explicit precision, profile-governed exceptions, maximum precision 9.
6. Rounding: exact signed semantics for half_even, half_up and toward_zero; zero obligation prohibited.
7. Resource limits: 4,096 input digits, 8,192 intermediate digits, 1 MiB canonical record.
8. Principal: PrincipalPaymentObligation is a typed FIR/1.2 record.
9. Monetary representation: every semantic monetary quantity is rational; settlement projection is separately explicit.
10. Canonicalization: deterministic UTF-8 JSON profile, FIR-C14N/1.2 domain separation and SHA-256 golden vectors.

## 16. Approval and authorization boundary

Formal validation of this document would approve the documentary contract only. It would not authorize:
- source-code implementation or test implementation/execution;
- changes to FIR/1.0, FIR/1.1, PSL/1.0 or PSL/1.1;
- PR creation, merge, tag, release publication or baseline promotion;
- migration analysis or execution;
- deployment, external persistence or actual settlement execution;
- runtime transition;
- M2 closure or M3 activation.

Each activity requires its own explicit Project Owner authorization and applicable evidence.

**Current disposition:** Formally accepted by the Project Owner on 2026-11-30 as the documentary normative specification for FIR/1.2. This acceptance establishes the documentary contract only. Implementation has not been started and is not authorized; all downstream gates remain separate.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
