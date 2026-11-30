# FIR-C14N/1.2 — Canonical Encoding and Hash Contract

**Status:** Documentary companion; revised under FIR-1.2-ICR/1.0; separate Project Owner validation pending.  
**Version:** FIR-C14N/1.2 v1.0

This is a documentary companion contract to the Project Owner-accepted FIR/1.2 v1.0 specification. It is submitted for separate formal review and is not yet independently validated. The Semantic Execution Tuple (SET) is FIR/1.2, FIR-C14N/1.2, FK-RUNTIME/1.2, FK-EVENT/1.2 and FK-EXEC-PROFILE/1.2. FK-CONFORMANCE/1.2 and FK-CONFORMANCE-CORPUS/1.2 belong only to the Conformance Evidence Tuple (CET); they are not runtime dependencies. Each invocation separately pins an immutable profile ID/hash. Initial language binding is PSL/1.1 through an explicit FK-EXEC-PROFILE/1.2. Unknown or mixed versions MUST fail closed. FIR/1.0 and FIR/1.1 remain frozen. This document authorizes no implementation, test execution, PR, merge, release, migration, deployment, external persistence, settlement execution or runtime transition. Normative keywords MUST, MUST NOT, SHOULD and MAY have their usual specification meaning.


## 1. Purpose
Define a unique byte representation and domain-separated digest for every valid FIR/1.2 record. Equivalent valid records MUST produce identical canonical bytes and hashes across conforming implementations.

## 2. Validation before encoding
Canonicalization MUST accept only schema-valid FIR/1.2 records. Duplicate object keys, invalid UTF-8, unpaired surrogates, non-normalized rationals, unknown fields, unsupported versions and invalid record structures MUST be rejected. The encoder MUST NOT repair malformed input.

## 3. Canonical JSON profile
Output MUST be one UTF-8 JSON object, without BOM, leading/trailing whitespace or trailing newline. Object keys are sorted lexicographically by Unicode scalar-value sequence. Duplicate keys are invalid. No insignificant whitespace is emitted.

Strings preserve their Unicode scalar sequence; no Unicode normalization is performed. Quote and reverse solidus are escaped. U+0000–U+001F use shortest permitted JSON escapes, with short escapes for backspace, tab, line feed, form feed and carriage return, and lowercase hexadecimal for other controls. Other scalar values are emitted directly as UTF-8. Unpaired surrogates are invalid.

Arrays preserve schema-defined semantic order. Any unordered collection MUST declare a stable schema-level sort key; duplicate set members are invalid. Absent fields are omitted; explicit null is preserved as distinct. Rational numerator and denominator are strings. Monetary quantities use RationalAmount. Settlement projections are decimal strings with exactly the declared precision.

JSON numeric tokens are allowed only for schema-defined bounded integers. They MUST use base-10 integer notation, without plus sign, fraction, exponent or unnecessary leading zero, and absolute value MUST NOT exceed 9,007,199,254,740,991. Floating point, NaN and Infinity are prohibited. Boolean and null tokens use standard lowercase JSON spelling.

## 4. Rational canonical form
Integer strings use grammar 0 or optional minus followed by a non-zero digit and further decimal digits. Denominators are positive integer strings. Numerator and denominator MUST be coprime; zero MUST be exactly 0/1; sign occurs only in numerator. Currency is explicit. Non-normalized values MUST be rejected, not silently rewritten.

## 5. Hash construction
Record hash is SHA-256 over UTF8("FIR-C14N/1.2") concatenated with byte 0x00 and canonical record bytes. The record's own hash field is excluded. Digest is 64 lowercase hexadecimal characters. Domain prefix is included exactly once. Event, contract, aggregate and trace hashes require separately declared versioned domains and MUST NOT be interchanged.

## 6. Determinism and errors
Canonicalization MUST be independent of locale, timezone, process environment, map iteration order, Decimal context and machine word size. It returns canonical bytes plus digest or a deterministic typed error. At minimum distinguish INVALID_UTF8, DUPLICATE_OBJECT_KEY, INVALID_UNICODE_SCALAR, INVALID_JSON_NUMBER, NON_NORMALIZED_RATIONAL, UNKNOWN_FIELD, UNSUPPORTED_SCHEMA_VERSION and CANONICALIZATION_ERROR.

## 7. Golden vectors
Each vector MUST include source value, canonical UTF-8 bytes as lowercase hex, domain prefix and expected SHA-256. Coverage MUST include positive/negative/zero rationals, reducible rational rejection, absent versus null, Unicode/control characters, quote and reverse-solidus escaping, array ordering, set ordering, each obligation family, numeric bounds, duplicate keys, surrogate and float rejection.

## 8. Compatibility
FIR-C14N/1.1 remains unchanged. FIR-C14N/1.2 MUST NOT recompute historical FIR/1.1 hashes. A conversion creates a new 1.2 record/hash while preserving original bytes and digest as provenance. No automatic migration is implied.

**Disposition:** Companion contract prepared; separate Project Owner validation required. No implementation or tests authorized.


## Integrated resolution and precedence

FIR-1.2-ICR/1.0 (docs/FIR_1.2_INTEGRATED_CONTRACT_RESOLUTION.md) is the proposed controlling clarification for cross-contract interfaces, tuple semantics, event ordering and hashing, CCA, profile artifacts, obligation schemas, provenance and errors. Where earlier wording in this document conflicts with that addendum, the addendum controls subject to Project Owner validation. FK-CONFORMANCE-CORPUS/1.2 is specified in docs/FK_CONFORMANCE_1.2_CORPUS_MANIFEST.md. No implementation or test execution is authorized by these documentary revisions.
