"""Additive FIR/1.2 exact arithmetic, canonicalization, event and runtime kernel.

This package is deliberately isolated from the frozen FIR/1.0 and FIR/1.1 paths.
It implements the validated v1.2 contracts; it does not provide external persistence,
payment rails, settlement execution, deployment or production operations.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from fractions import Fraction
from math import gcd
from typing import Any, Callable, Mapping, Sequence

SET = (
    "FIR/1.2",
    "FIR-C14N/1.2",
    "FK-RUNTIME/1.2",
    "FK-EVENT/1.2",
    "FK-EXEC-PROFILE/1.2",
)
FAMILY_PRIORITY = {
    "CONTRACT_OBSERVATION": 10,
    "COUPON_EVALUATION_INPUT": 20,
    "COUPON_EVALUATION_RESULT": 30,
    "AUTOCALL_EVALUATION_RESULT": 40,
    "PRINCIPAL_MATURITY_TRIGGER": 50,
    "CORRECTION": 60,
    "STREAM_RESET": 90,
    "REPLAY_CONTROL": 100,
}
FINANCIAL_FAMILIES = frozenset(FAMILY_PRIORITY) - {"STREAM_RESET", "REPLAY_CONTROL"}
HARD_LIMITS = {
    "numerator_digits": 4096,
    "denominator_digits": 4096,
    "intermediate_digits": 8192,
    "record_bytes": 1_048_576,
    "event_bytes": 1_048_576,
    "event_payload_bytes": 786_432,
    "batch_events": 10_000,
    "sequence_window": 100_000,
    "ordering_buffer": 10_000,
    "replay_suffix": 100_000,
}
INTEGER_RE = re.compile(r"(?:0|-?[1-9][0-9]*)\Z")
POSITIVE_INTEGER_RE = re.compile(r"[1-9][0-9]*\Z")
CURRENCY_RE = re.compile(r"[A-Z]{3}\Z")


class FIR12Error(ValueError):
    def __init__(self, code: str, layer: str, message_key: str,
                 field_path: str | None = None, retryability: str = "AFTER_INPUT_CHANGE",
                 context: Mapping[str, Any] | None = None, state_committed: bool = False):
        self.code = code
        self.layer = layer
        self.message_key = message_key
        self.field_path = field_path
        self.retryability = retryability
        self.context = context
        self.state_committed = state_committed
        super().__init__(f"{code}: {message_key}")


def fail(code: str, layer: str, message_key: str, field_path: str | None = None,
         retryability: str = "AFTER_INPUT_CHANGE", **context: Any) -> None:
    raise FIR12Error(code, layer, message_key, field_path, retryability, context or None, False)


def _check_integer_string(value: Any, positive: bool, field: str) -> int:
    pattern = POSITIVE_INTEGER_RE if positive else INTEGER_RE
    if not isinstance(value, str) or not pattern.fullmatch(value):
        fail("INVALID_RATIONAL_FORMAT", "FIR", "invalid_integer_string", field)
    digits = value.lstrip("-")
    limit = HARD_LIMITS["numerator_digits" if field.endswith("numerator") else "denominator_digits"]
    if len(digits) > limit:
        fail("RESOURCE_LIMIT_EXCEEDED", "FIR", "rational_input_limit", field)
    return int(value)


@dataclass(frozen=True)
class RationalAmount:
    numerator: str
    denominator: str
    currency: str

    def __post_init__(self) -> None:
        n = _check_integer_string(self.numerator, False, "amount.numerator")
        d = _check_integer_string(self.denominator, True, "amount.denominator")
        if not CURRENCY_RE.fullmatch(self.currency or ""):
            fail("UNSUPPORTED_CURRENCY", "FIR", "invalid_currency_code", "amount.currency")
        if gcd(abs(n), d) != 1 or (n == 0 and d != 1):
            fail("NON_NORMALIZED_RATIONAL", "FIR", "rational_must_be_reduced")
    
    @classmethod
    def from_mapping(cls, value: Mapping[str, Any]) -> "RationalAmount":
        if not isinstance(value, Mapping) or set(value) != {"numerator", "denominator", "currency"}:
            fail("INVALID_RATIONAL_FORMAT", "FIR", "rational_shape_invalid")
        return cls(value["numerator"], value["denominator"], value["currency"])

    @classmethod
    def from_decimal(cls, value: str, currency: str) -> "RationalAmount":
        if not isinstance(value, str) or not re.fullmatch(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", value):
            fail("INVALID_RATIONAL_FORMAT", "FIR", "invalid_decimal_source")
        sign = -1 if value.startswith("-") else 1
        raw = value[1:] if sign < 0 else value
        whole, dot, fraction = raw.partition(".")
        if len(whole) + len(fraction) > HARD_LIMITS["numerator_digits"]:
            fail("RESOURCE_LIMIT_EXCEEDED", "FIR", "decimal_source_digit_limit")
        scale = 10 ** len(fraction) if dot else 1
        numerator = sign * (int(whole) * scale + (int(fraction) if fraction else 0))
        if sign < 0 and numerator == 0:
            fail("INVALID_RATIONAL_FORMAT", "FIR", "negative_zero_is_invalid")
        divisor = gcd(abs(numerator), scale)
        return cls(str(numerator // divisor), str(scale // divisor), currency)

    @property
    def fraction(self) -> Fraction:
        return Fraction(int(self.numerator), int(self.denominator))

    def to_dict(self) -> dict[str, str]:
        return {"numerator": self.numerator, "denominator": self.denominator, "currency": self.currency}

    def _same_currency(self, other: "RationalAmount") -> None:
        if self.currency != other.currency:
            fail("CURRENCY_MISMATCH", "FIR", "currency_mismatch")

    def add(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other)
        return from_fraction(self.fraction + other.fraction, self.currency)

    def subtract(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other)
        return from_fraction(self.fraction - other.fraction, self.currency)

    def multiply_ratio(self, numerator: int, denominator: int = 1) -> "RationalAmount":
        if denominator == 0:
            fail("ZERO_DENOMINATOR", "FIR", "zero_ratio_denominator")
        return from_fraction(self.fraction * Fraction(numerator, denominator), self.currency)

    def divide(self, other: "RationalAmount") -> "RationalAmount":
        self._same_currency(other)
        if other.fraction == 0:
            fail("DIVISION_BY_ZERO", "FIR", "division_by_zero")
        return from_fraction(self.fraction / other.fraction, self.currency)


def from_fraction(value: Fraction, currency: str) -> RationalAmount:
    n, d = value.numerator, value.denominator
    if len(str(abs(n))) > HARD_LIMITS["intermediate_digits"] or len(str(d)) > HARD_LIMITS["intermediate_digits"]:
        fail("RESOURCE_LIMIT_EXCEEDED", "FIR", "rational_intermediate_limit")
    return RationalAmount(str(n), str(d), currency)


@dataclass(frozen=True)
class ExactRatio:
    numerator: str
    denominator: str

    def __post_init__(self) -> None:
        n = _check_integer_string(self.numerator, False, "ratio.numerator")
        d = _check_integer_string(self.denominator, True, "ratio.denominator")
        if gcd(abs(n), d) != 1:
            fail("NON_NORMALIZED_RATIONAL", "FIR", "ratio_must_be_reduced")

    @property
    def fraction(self) -> Fraction:
        return Fraction(int(self.numerator), int(self.denominator))

    @classmethod
    def from_decimal(cls, value: str) -> "ExactRatio":
        amount = RationalAmount.from_decimal(value, "RAT")
        return cls(amount.numerator, amount.denominator)


def accrue(notional: RationalAmount, annual_rate: ExactRatio, start: str,
           end: str, convention: str) -> RationalAmount:
    if convention not in {"ACT/360", "ACT/365F"}:
        fail("UNSUPPORTED_DAY_COUNT_CONVENTION", "FIR", "unsupported_day_count")
    try:
        start_date, end_date = date.fromisoformat(start), date.fromisoformat(end)
    except ValueError:
        fail("INVALID_EFFECTIVE_DATE", "FIR", "invalid_accrual_date")
    days = (end_date - start_date).days
    if days < 0:
        fail("INVALID_EFFECTIVE_DATE", "FIR", "negative_accrual_interval")
    basis = 360 if convention == "ACT/360" else 365
    return from_fraction(notional.fraction * annual_rate.fraction * Fraction(days, basis), notional.currency)


def settlement_projection(amount: RationalAmount, precision: int, mode: str) -> tuple[str, RationalAmount]:
    if amount.fraction <= 0:
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "obligation_amount_must_be_positive")
    if not isinstance(precision, int) or isinstance(precision, bool) or not 0 <= precision <= 9:
        fail("INVALID_PROFILE", "PROFILE", "invalid_settlement_precision")
    if mode not in {"half_even", "half_up", "toward_zero"}:
        fail("UNSUPPORTED_ROUNDING_MODE", "FIR", "unsupported_rounding_mode")
    scale = 10 ** precision
    units, remainder = divmod(amount.fraction.numerator * scale, amount.fraction.denominator)
    twice = 2 * remainder
    if mode == "half_up" and twice >= amount.fraction.denominator:
        units += 1
    elif mode == "half_even" and (twice > amount.fraction.denominator or
                                  (twice == amount.fraction.denominator and units % 2 == 1)):
        units += 1
    if units == 0:
        fail("SETTLEMENT_AMOUNT_ROUNDS_TO_ZERO", "FIR", "settlement_projection_is_zero")
    whole, fractional = divmod(units, scale)
    settlement = f"{whole}" if precision == 0 else f"{whole}.{fractional:0{precision}d}"
    projected = Fraction(units, scale)
    difference = from_fraction(projected - amount.fraction, amount.currency)
    return settlement, difference


def _validate_unicode(value: Any, path: str = "$") -> None:
    if isinstance(value, str):
        if any(0xD800 <= ord(ch) <= 0xDFFF for ch in value):
            fail("INVALID_UNICODE_SCALAR", "C14N", "unpaired_surrogate", path)
    elif isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                fail("CANONICALIZATION_ERROR", "C14N", "object_key_must_be_string", path)
            _validate_unicode(key, path)
            _validate_unicode(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _validate_unicode(item, f"{path}[{index}]")
    elif isinstance(value, float):
        fail("INVALID_JSON_NUMBER", "C14N", "floating_point_forbidden", path)
    elif isinstance(value, int) and not isinstance(value, bool):
        if abs(value) > 9_007_199_254_740_991:
            fail("INVALID_JSON_NUMBER", "C14N", "integer_out_of_safe_range", path)
    elif value is not None and not isinstance(value, bool):
        fail("CANONICALIZATION_ERROR", "C14N", "unsupported_canonical_type", path)


def _pairs_no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            fail("DUPLICATE_OBJECT_KEY", "C14N", "duplicate_json_object_key", key)
        result[key] = value
    return result


def parse_strict_json(raw: str | bytes) -> Any:
    try:
        text = raw.decode("utf-8", errors="strict") if isinstance(raw, bytes) else raw
        value = json.loads(
            text,
            object_pairs_hook=_pairs_no_duplicates,
            parse_float=lambda _: fail("INVALID_JSON_NUMBER", "C14N", "fractional_json_number_forbidden"),
            parse_int=lambda token: _parse_bounded_int(token),
            parse_constant=lambda _: fail("INVALID_JSON_NUMBER", "C14N", "non_json_numeric_constant"),
        )
        _validate_unicode(value)
        return value
    except FIR12Error:
        raise
    except (UnicodeDecodeError, json.JSONDecodeError, TypeError) as exc:
        fail("CANONICALIZATION_ERROR", "C14N", "invalid_json_input", detail=str(exc))


def _parse_bounded_int(token: str) -> int:
    if not re.fullmatch(r"(?:0|-?[1-9][0-9]*)", token):
        fail("INVALID_JSON_NUMBER", "C14N", "noncanonical_integer_token")
    value = int(token)
    if abs(value) > 9_007_199_254_740_991:
        fail("INVALID_JSON_NUMBER", "C14N", "integer_out_of_safe_range")
    return value


def canonical_bytes(value: Any) -> bytes:
    _validate_unicode(value)
    try:
        return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                          allow_nan=False).encode("utf-8")
    except (TypeError, ValueError, UnicodeEncodeError) as exc:
        fail("CANONICALIZATION_ERROR", "C14N", "canonical_encoding_failed", detail=str(exc))


def domain_hash(domain: str, value: Any, excluded_field: str | None = None) -> str:
    payload = dict(value)
    if excluded_field:
        payload.pop(excluded_field, None)
    data = canonical_bytes(payload)
    return hashlib.sha256(domain.encode("ascii") + b"\x00" + data).hexdigest()


def record_hash(record: Mapping[str, Any]) -> str:
    payload = dict(record)
    payload.pop("record_hash", None)
    data = canonical_bytes(payload)
    if len(data) > HARD_LIMITS["record_bytes"]:
        fail("RESOURCE_LIMIT_EXCEEDED", "C14N", "canonical_record_size_limit")
    return hashlib.sha256(b"FIR-C14N/1.2\x00" + data).hexdigest()


EVENT_TRANSPORT_FIELDS = frozenset({"event_hash", "transport_headers", "broker_offset",
                                    "delivery_counter", "arrival_timestamp"})


def event_hash(event: Mapping[str, Any]) -> str:
    payload = {key: value for key, value in event.items() if key not in EVENT_TRANSPORT_FIELDS}
    return hashlib.sha256(b"FK-EVENT/1.2\x00" + canonical_bytes(payload)).hexdigest()


def profile_hash(profile: Mapping[str, Any]) -> str:
    return domain_hash("FK-EXEC-PROFILE/1.2", profile, "profile_hash")


EVENT_REQUIRED = {
    "event_id", "event_type", "event_schema_version", "producer_namespace", "producer_id",
    "stream_id", "producer_sequence", "contract_id", "contract_content_hash", "event_time",
    "effective_date", "correlation_id", "causation_id", "payload", "SET", "profile_id",
    "profile_hash", "provenance_refs", "event_hash",
}
PAYLOAD_REQUIRED = {
    "CONTRACT_OBSERVATION": {"observation_id", "underlying_or_instrument", "source", "observed_at",
        "value_kind", "exact_value", "quality", "source_hash"},
    "COUPON_EVALUATION_INPUT": {"coupon_period", "observation_reference", "eligibility_inputs",
        "accrual_start", "accrual_end", "day_count_convention"},
    "COUPON_EVALUATION_RESULT": {"coupon_period", "eligible", "currency", "source_observations", "rule_feature_id"},
    "AUTOCALL_EVALUATION_RESULT": {"observation_reference", "triggered", "trigger_feature_id",
        "redemption_feature_id", "source_observations"},
    "PRINCIPAL_MATURITY_TRIGGER": {"trigger_kind", "lifecycle_feature_id", "source_observations",
        "exact_principal_amount"},
    "CORRECTION": {"target_event", "action", "reason", "replacement_or_reversal_reference"},
    "STREAM_RESET": {"prior_stream", "final_sequence", "reason", "authorized_control_reference"},
    "REPLAY_CONTROL": {"replay_id", "checkpoint_id", "target_sequence", "reason"},
}


def _utc_timestamp(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", value):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "timestamp_must_be_utc_seconds", field)
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_timestamp", field)
    if parsed.tzinfo is None or parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "timestamp_must_be_utc", field)
    return parsed


def validate_event(event: Mapping[str, Any], profile_id: str, pinned_profile_hash: str,
                   limits: Mapping[str, int] | None = None) -> str:
    effective_limits = {**HARD_LIMITS, **dict(limits or {})}
    missing = EVENT_REQUIRED - set(event)
    allowed = EVENT_REQUIRED | {"contract_observation_sequence", "same_observation_group"} | EVENT_TRANSPORT_FIELDS
    unknown = set(event) - allowed
    if missing:
        fail("INVALID_EVENT_SCHEMA", "EVENT", "missing_event_fields", fields=sorted(missing))
    if unknown:
        fail("INVALID_EVENT_SCHEMA", "EVENT", "unknown_event_fields", fields=sorted(unknown))
    if event["event_type"] not in PAYLOAD_REQUIRED:
        fail("UNKNOWN_EVENT_TYPE", "EVENT", "unknown_event_family")
    if event["event_schema_version"] != "1.2":
        fail("UNSUPPORTED_VERSION_TUPLE", "EVENT", "unsupported_event_schema")
    if tuple(event["SET"]) != SET:
        fail("UNSUPPORTED_VERSION_TUPLE", "EVENT", "semantic_execution_tuple_mismatch")
    if not re.fullmatch(r"[0-9a-f]{64}", str(event["contract_content_hash"])):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_contract_content_hash")
    if not isinstance(event["provenance_refs"], list):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "provenance_refs_must_be_array")
    if event["profile_id"] != profile_id or event["profile_hash"] != pinned_profile_hash:
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "event_profile_binding_mismatch")
    for field in ("event_id", "producer_namespace", "producer_id", "stream_id", "contract_id", "correlation_id"):
        if not isinstance(event[field], str) or not event[field]:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "required_identity_string", field)
    if not isinstance(event["producer_sequence"], int) or isinstance(event["producer_sequence"], bool) or event["producer_sequence"] < 1:
        fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_producer_sequence", "producer_sequence")
    _utc_timestamp(event["event_time"], "event_time")
    try:
        date.fromisoformat(event["effective_date"])
    except (TypeError, ValueError):
        fail("INVALID_EFFECTIVE_DATE", "EVENT", "invalid_effective_date")
    if event["causation_id"] is not None and not isinstance(event["causation_id"], str):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_causation_id")
    payload = event["payload"]
    if not isinstance(payload, Mapping) or PAYLOAD_REQUIRED[event["event_type"]] - set(payload):
        fail("INVALID_EVENT_SCHEMA", "EVENT", "payload_schema_invalid", event_type=event["event_type"])
    if event["event_type"] in FINANCIAL_FAMILIES:
        seq = event.get("contract_observation_sequence")
        if not isinstance(seq, int) or isinstance(seq, bool) or seq < 1:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "observation_sequence_required")
    if event["event_type"] == "COUPON_EVALUATION_RESULT" and payload.get("eligible"):
        if "exact_coupon_amount" not in payload:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "eligible_coupon_requires_amount")
        RationalAmount.from_mapping(payload["exact_coupon_amount"])
    if event["event_type"] == "PRINCIPAL_MATURITY_TRIGGER":
        if payload.get("trigger_kind") not in {"MATURITY", "AUTOCALL"}:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_principal_trigger")
        RationalAmount.from_mapping(payload["exact_principal_amount"])
    if event["event_type"] == "CONTRACT_OBSERVATION":
        for field in ("observation_id", "underlying_or_instrument", "source", "quality"):
            if not isinstance(payload.get(field), str) or not payload[field]:
                fail("INVALID_EVENT_SCHEMA", "EVENT", "observation_identity_field_invalid", field)
        _utc_timestamp(payload["observed_at"], "payload.observed_at")
        kind = payload.get("value_kind")
        if kind not in {"PRICE", "LEVEL", "RATIO", "MONETARY"}:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_observation_value_kind")
        if not re.fullmatch(r"[0-9a-f]{64}", str(payload.get("source_hash", ""))):
            fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_observation_source_hash")
        if kind == "MONETARY":
            if not payload.get("currency") or not isinstance(payload.get("exact_value"), Mapping):
                fail("INVALID_EVENT_SCHEMA", "EVENT", "monetary_observation_requires_rational_and_currency")
            observed = RationalAmount.from_mapping(payload["exact_value"])
            if observed.currency != payload["currency"]:
                fail("CURRENCY_MISMATCH", "EVENT", "observation_currency_mismatch")
        elif "currency" in payload:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "non_monetary_observation_must_not_have_currency")
        elif kind == "RATIO":
            exact = payload.get("exact_value")
            if not isinstance(exact, Mapping) or set(exact) != {"numerator", "denominator"}:
                fail("INVALID_EVENT_SCHEMA", "EVENT", "ratio_observation_requires_rational_pair")
            ExactRatio(str(exact["numerator"]), str(exact["denominator"]))
        elif not isinstance(payload.get("exact_value"), str):
            fail("INVALID_EVENT_SCHEMA", "EVENT", "market_observation_requires_decimal_string")
    if event["event_type"] == "COUPON_EVALUATION_INPUT":
        if payload["day_count_convention"] not in {"ACT/360", "ACT/365F"}:
            fail("UNSUPPORTED_DAY_COUNT_CONVENTION", "EVENT", "unsupported_coupon_day_count")
        try:
            start, end = date.fromisoformat(payload["accrual_start"]), date.fromisoformat(payload["accrual_end"])
        except (TypeError, ValueError):
            fail("INVALID_EFFECTIVE_DATE", "EVENT", "invalid_coupon_accrual_dates")
        if end <= start:
            fail("INVALID_EFFECTIVE_DATE", "EVENT", "coupon_accrual_interval_must_be_positive")
    if event["event_type"] == "COUPON_EVALUATION_RESULT":
        if not isinstance(payload.get("eligible"), bool):
            fail("INVALID_EVENT_SCHEMA", "EVENT", "coupon_eligibility_must_be_boolean")
        if payload["eligible"]:
            amount = RationalAmount.from_mapping(payload["exact_coupon_amount"])
            if amount.currency != payload["currency"]:
                fail("CURRENCY_MISMATCH", "EVENT", "coupon_currency_mismatch")
        elif "exact_coupon_amount" in payload:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "ineligible_coupon_must_not_have_amount")
    if event["event_type"] == "AUTOCALL_EVALUATION_RESULT":
        if not isinstance(payload.get("triggered"), bool):
            fail("INVALID_EVENT_SCHEMA", "EVENT", "autocall_trigger_must_be_boolean")
        if payload["triggered"]:
            RationalAmount.from_mapping(payload["exact_redemption_amount"])
        elif "exact_redemption_amount" in payload:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "untriggered_autocall_must_not_have_amount")
    if event["event_type"] == "CORRECTION" and payload.get("action") not in {"SUPERSEDE", "REVERSE"}:
        fail("INVALID_EVENT_SCHEMA", "EVENT", "invalid_correction_action")
    if len(canonical_bytes({k: v for k, v in event.items() if k != "event_hash"})) > effective_limits["event_bytes"]:
        fail("RESOURCE_LIMIT_EXCEEDED", "EVENT", "event_envelope_limit")
    if len(canonical_bytes(payload)) > effective_limits["event_payload_bytes"]:
        fail("RESOURCE_LIMIT_EXCEEDED", "EVENT", "event_payload_limit")
    digest = event_hash(event)
    if event["event_hash"] != digest:
        fail("EVENT_HASH_MISMATCH", "EVENT", "event_hash_mismatch")
    return digest


def order_events(events: Sequence[Mapping[str, Any]], profile_id: str,
                 pinned_profile_hash: str, same_observation_groups: set[tuple[int, str]] | None = None,
                 limits: Mapping[str, int] | None = None
                 ) -> tuple[Mapping[str, Any], ...]:
    effective_limits = {**HARD_LIMITS, **dict(limits or {})}
    if len(events) > effective_limits["batch_events"]:
        fail("RESOURCE_LIMIT_EXCEEDED", "EVENT", "event_batch_limit")
    groups = same_observation_groups or set()
    seen_identity: dict[tuple[str, str], str] = {}
    streams: dict[tuple[str, str, str, str], list[Mapping[str, Any]]] = {}
    unique: list[Mapping[str, Any]] = []
    for event in events:
        digest = validate_event(event, profile_id, pinned_profile_hash, effective_limits)
        identity = (event["producer_namespace"], event["event_id"])
        prior = seen_identity.get(identity)
        if prior is not None:
            if prior != digest:
                fail("EVENT_ID_CONTENT_CONFLICT", "EVENT", "event_identity_reused_with_new_content")
            continue
        seen_identity[identity] = digest
        stream_key = (event["producer_namespace"], event["producer_id"], event["contract_id"], event["stream_id"])
        streams.setdefault(stream_key, []).append(event)
        unique.append(event)
    for stream_key, stream_events in streams.items():
        ordered = sorted(stream_events, key=lambda item: item["producer_sequence"])
        if len(ordered) > effective_limits["sequence_window"]:
            fail("RESOURCE_LIMIT_EXCEEDED", "EVENT", "producer_sequence_window_limit")
        expected = 1
        for item in ordered:
            sequence = item["producer_sequence"]
            if sequence != expected:
                fail("PRODUCER_SEQUENCE_GAP", "EVENT", "producer_sequence_gap",
                     stream=stream_key, expected=expected, received=sequence)
            expected += 1
    financial_by_sequence = sorted(
        (item for item in unique if item["event_type"] in FINANCIAL_FAMILIES),
        key=lambda item: item["contract_observation_sequence"],
    )
    prior_effective_date = None
    for item in financial_by_sequence:
        current_date = date.fromisoformat(item["effective_date"])
        if prior_effective_date is not None and current_date < prior_effective_date:
            fail("EVENT_ORDER_AMBIGUOUS", "EVENT", "effective_date_decreases_with_observation_sequence")
        prior_effective_date = current_date

    observation_owner: dict[int, str] = {}
    for item in unique:
        if item["event_type"] not in FINANCIAL_FAMILIES:
            continue
        sequence = item["contract_observation_sequence"]
        group = item.get("same_observation_group")
        prior = observation_owner.get(sequence)
        if prior is not None and (not group or (sequence, group) not in groups):
            fail("EVENT_ORDER_AMBIGUOUS", "EVENT", "duplicate_contract_observation_sequence",
                 observation_sequence=sequence)
        observation_owner[sequence] = group or item["event_id"]

    def key(item: Mapping[str, Any]) -> tuple[Any, ...]:
        financial = item["event_type"] in FINANCIAL_FAMILIES
        return (
            0 if financial else 1,
            item.get("contract_observation_sequence", 0) if financial else 0,
            item["effective_date"],
            FAMILY_PRIORITY[item["event_type"]],
            item["producer_namespace"].encode("utf-8"),
            item["producer_id"].encode("utf-8"),
            item["stream_id"].encode("utf-8"),
            item["producer_sequence"],
            item["event_id"].encode("utf-8"),
        )
    return tuple(sorted(unique, key=key))


def validate_profile(profile: Mapping[str, Any]) -> str:
    required = {"profile_id", "profile_schema_version", "SET", "supported_psl_version", "supported_cca_schema_version",
                "day_count_conventions", "currency_registry_id",
                "currency_registry_hash", "currency_registry_version", "currency_registry", "calendar_id", "calendar_version",
                "calendar_hash", "ordering_policy_id", "ordering_policy_version", "ordering_policy_hash",
                "settlement_policy_id", "settlement_policy_version", "settlement_policy_hash",
                "cca_id", "cca_hash", "supported_feature_ids", "settlement_precision", "rounding_mode", "rounding_modes",
                "resource_limits", "effective_from", "effective_until", "profile_hash"}
    if required - set(profile):
        fail("INVALID_PROFILE", "PROFILE", "profile_fields_missing")
    if not isinstance(profile["SET"], (list, tuple)) or tuple(profile["SET"]) != SET:
        fail("UNSUPPORTED_VERSION_TUPLE", "PROFILE", "profile_set_mismatch")
    if profile["profile_schema_version"] != "1.2":
        fail("INVALID_PROFILE", "PROFILE", "unsupported_profile_schema_version")
    if profile["supported_psl_version"] != "PSL/1.1" or profile["supported_cca_schema_version"] != "1.2":
        fail("UNSUPPORTED_VERSION_TUPLE", "PROFILE", "unsupported_profile_language_or_cca_schema")
    if (not isinstance(profile["day_count_conventions"], (list, tuple))
            or not profile["day_count_conventions"]
            or not set(profile["day_count_conventions"]) <= {"ACT/360", "ACT/365F"}):
        fail("INVALID_PROFILE", "PROFILE", "unsupported_profile_day_count_policy")
    actual = profile_hash(profile)
    if actual != profile["profile_hash"]:
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "profile_hash_invalid")
    if not isinstance(profile["currency_registry"], Mapping) or not isinstance(profile["supported_feature_ids"], (list, tuple)):
        fail("INVALID_PROFILE", "PROFILE", "currency_registry_or_feature_registry_invalid")
    if (len(profile["supported_feature_ids"]) != len(set(profile["supported_feature_ids"]))
            or any(not isinstance(item, str) or not item for item in profile["supported_feature_ids"])):
        fail("INVALID_PROFILE", "PROFILE", "supported_feature_registry_invalid")
    for hash_field in ("currency_registry_hash", "calendar_hash", "ordering_policy_hash", "settlement_policy_hash", "cca_hash"):
        if not re.fullmatch(r"[0-9a-f]{64}", str(profile[hash_field])):
            fail("INVALID_PROFILE", "PROFILE", "invalid_pinned_artifact_hash", hash_field)
    if not isinstance(profile["resource_limits"], Mapping):
        fail("INVALID_PROFILE", "PROFILE", "resource_limits_must_be_mapping")
    _utc_timestamp(profile["effective_from"], "effective_from")
    _utc_timestamp(profile["effective_until"], "effective_until")
    precision_policy = profile["settlement_precision"]
    if isinstance(precision_policy, int) and not isinstance(precision_policy, bool):
        if not 0 <= precision_policy <= 9:
            fail("INVALID_PROFILE", "PROFILE", "profile_precision_invalid")
    elif isinstance(precision_policy, Mapping):
        if not precision_policy or any(not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 9
                                       for value in precision_policy.values()):
            fail("INVALID_PROFILE", "PROFILE", "profile_precision_policy_invalid")
    else:
        fail("INVALID_PROFILE", "PROFILE", "profile_precision_policy_invalid")
    if (not isinstance(profile["rounding_modes"], (list, tuple))
            or not profile["rounding_modes"]
            or not set(profile["rounding_modes"]) <= {"half_even", "half_up", "toward_zero"}):
        fail("INVALID_PROFILE", "PROFILE", "profile_rounding_mode_invalid")
    if profile["rounding_mode"] not in profile["rounding_modes"]:
        fail("INVALID_PROFILE", "PROFILE", "default_rounding_mode_not_permitted")
    for key, value in profile["resource_limits"].items():
        if key not in HARD_LIMITS or not isinstance(value, int) or isinstance(value, bool) or value < 1 or value > HARD_LIMITS[key]:
            fail("INVALID_PROFILE", "PROFILE", "resource_limit_exceeds_hard_limit", key)
    return actual


def _required_created_at(value: str | None) -> str:
    if value is None:
        fail("INVALID_OBLIGATION_AMOUNT", "PROVENANCE", "created_at_must_be_supplied_for_determinism")
    _utc_timestamp(value, "created_at")
    return value


def make_obligation(kind: str, exact_amount: RationalAmount, *, record_id: str,
                    contract_id: str, contract_hash: str, cca_id: str, cca_hash: str,
                    profile: Mapping[str, Any], source_event_refs: Sequence[Mapping[str, str]],
                    lifecycle_cause: str, source_balance_ref: str | None = None,
                    source_principal_ref: str | None = None, payment_reason: str | None = None,
                    refund_reason: str | None = None, original_obligation_ref: str | None = None,
                    principal_trigger_kind: str | None = None,
                    principal_basis: RationalAmount | None = None,
                    lifecycle_feature_id: str | None = None,
                    created_at: str | None = None) -> dict[str, Any]:
    if kind not in {"PaymentObligation", "RefundObligation", "PrincipalPaymentObligation"}:
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "unknown_obligation_type")
    if kind == "PrincipalPaymentObligation" and (not source_principal_ref or not principal_basis or
                                                  principal_trigger_kind not in {"MATURITY", "AUTOCALL"}):
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "principal_fields_required")
    if kind == "PaymentObligation" and not payment_reason:
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "payment_reason_required")
    if not record_id or not contract_id or not contract_hash or not cca_id or not cca_hash or not lifecycle_cause:
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "obligation_identity_fields_required")
    if not source_event_refs:
        fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "obligation_requires_source_event_refs")
    if kind == "RefundObligation" and (not refund_reason or not original_obligation_ref):
        fail("INVALID_OBLIGATION_AMOUNT", "FIR", "refund_fields_required")
    precision_policy = profile["settlement_precision"]
    precision = precision_policy.get(exact_amount.currency) if isinstance(precision_policy, Mapping) else precision_policy
    if precision is None:
        fail("INVALID_PROFILE", "PROFILE", "currency_precision_not_declared")
    currency_entry = profile["currency_registry"].get(exact_amount.currency)
    if currency_entry is None:
        fail("UNSUPPORTED_CURRENCY", "PROFILE", "obligation_currency_not_in_registry")
    minor_units = currency_entry.get("minor_unit_precision") if isinstance(currency_entry, Mapping) else currency_entry
    if not isinstance(minor_units, int) or isinstance(minor_units, bool) or not 0 <= minor_units <= 9:
        fail("INVALID_PROFILE", "PROFILE", "currency_minor_unit_precision_invalid")
    if precision != minor_units and not profile.get("settlement_profile_id"):
        fail("INVALID_PROFILE", "PROFILE", "nonstandard_precision_requires_named_settlement_profile")
    mode = profile["rounding_mode"]
    if mode not in profile["rounding_modes"]:
        fail("UNSUPPORTED_ROUNDING_MODE", "PROFILE", "rounding_mode_not_allowed")
    settlement, difference = settlement_projection(exact_amount, precision, mode)
    body: dict[str, Any] = {
        "record_id": record_id, "record_type": kind, "record_schema_version": "1.2",
        "contract_id": contract_id, "contract_hash": contract_hash,
        "cca_id": cca_id, "cca_hash": cca_hash, "exact_amount": exact_amount.to_dict(),
        "settlement_amount": settlement, "rounding_difference": difference.to_dict(),
        "currency": exact_amount.currency, "settlement_precision": precision, "rounding_mode": mode,
        "currency_registry_id": profile["currency_registry_id"],
        "currency_registry_hash": profile["currency_registry_hash"],
        "settlement_profile_id": profile.get("settlement_profile_id"),
        "execution_profile_id": profile["profile_id"], "execution_profile_hash": profile["profile_hash"],
        "SET": list(SET), "source_event_refs": list(source_event_refs),
        "source_balance_ref": source_balance_ref, "lifecycle_cause": lifecycle_cause,
        "created_at": _required_created_at(created_at),
        "predecessor_refs": [], "provenance_root": record_id,
    }
    if kind == "PrincipalPaymentObligation":
        body.update({"source_principal_ref": source_principal_ref,
                     "principal_basis": principal_basis.to_dict(),
                     "trigger_kind": principal_trigger_kind,
                     "lifecycle_feature_id": lifecycle_feature_id})
    elif kind == "PaymentObligation":
        body["payment_reason"] = payment_reason
    else:
        body.update({"refund_reason": refund_reason, "original_obligation_ref": original_obligation_ref})
    body["record_hash"] = record_hash(body)
    return body


@dataclass(frozen=True)
class CompiledContractArtifact:
    value: Mapping[str, Any]

    def validate(self, profile: Mapping[str, Any], verify_cca: Callable[[Mapping[str, Any]], bool]) -> None:
        required = {"cca_schema_version", "source_language_version", "source_contract_id",
                    "source_contract_hash", "compiler_name", "compiler_version", "compiler_build",
                    "compiled_contract_id", "compiled_contract_hash", "stable_feature_ids", "SET",
                    "calendar_id", "calendar_version", "currency", "exact_notional", "exact_notional_source",
                    "exact_rate", "exact_rate_source", "day_count_convention", "contractual_dates", "normalized_rules"}
        if required - set(self.value):
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_fields_missing")
        if self.value["source_language_version"] != "PSL/1.1" or self.value["cca_schema_version"] != "1.2" or tuple(self.value["SET"]) != SET:
            fail("UNSUPPORTED_VERSION_TUPLE", "RUNTIME", "unsupported_source_language_or_cca_schema")
        for hash_field in ("source_contract_hash", "compiled_contract_hash"):
            if not re.fullmatch(r"[0-9a-f]{64}", str(self.value[hash_field])):
                fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "invalid_cca_content_hash", hash_field)
        if not verify_cca(self.value):
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_hash_verification_failed")
        if self.value["calendar_id"] != profile["calendar_id"] or self.value["calendar_version"] != profile["calendar_version"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_calendar_mismatch")
        if self.value["compiled_contract_hash"] != profile["cca_hash"] or self.value["compiled_contract_id"] != profile["cca_id"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_profile_binding_mismatch")
        if any(not isinstance(self.value[field], str) or not self.value[field].strip()
               for field in ("source_contract_id", "compiler_name", "compiler_version", "compiler_build", "compiled_contract_id")):
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_identity_or_compiler_metadata_invalid")
        notional = RationalAmount.from_mapping(self.value["exact_notional"])
        if notional.currency != self.value["currency"]:
            fail("CURRENCY_MISMATCH", "RUNTIME", "cca_notional_currency_mismatch")
        notional_source = RationalAmount.from_decimal(self.value["exact_notional_source"], self.value["currency"])
        if notional_source != notional:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_notional_source_mismatch")
        rate = ExactRatio.from_decimal(self.value["exact_rate"])
        rate_source = ExactRatio.from_decimal(self.value["exact_rate_source"])
        if rate != rate_source:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_rate_source_mismatch")
        coupon_rules = self.value["normalized_rules"]["coupon"]
        if coupon_rules.get("annual_rate") != self.value["exact_rate_source"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_coupon_rate_binding_mismatch")
        if coupon_rules.get("memory_enabled") is not False:
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_coupon_memory_not_supported")
        precision_policy = profile["settlement_precision"]
        profile_precision = (precision_policy.get(self.value["currency"])
                             if isinstance(precision_policy, Mapping) else precision_policy)
        if profile_precision != coupon_rules["settlement_precision"]:
            fail("INVALID_PROFILE", "PROFILE", "profile_coupon_precision_mismatch")
        if profile["rounding_mode"] != coupon_rules["rounding_mode"]:
            fail("INVALID_PROFILE", "PROFILE", "profile_coupon_rounding_mode_mismatch")
        if self.value["currency"] not in profile.get("currency_registry", {}):
            fail("UNSUPPORTED_CURRENCY", "PROFILE", "cca_currency_not_in_registry")
        if self.value["day_count_convention"] not in {"ACT/360", "ACT/365F"} or self.value["day_count_convention"] not in profile.get("day_count_conventions", ()):
            fail("UNSUPPORTED_DAY_COUNT_CONVENTION", "FIR", "cca_day_count_unsupported")
        if len(self.value["stable_feature_ids"]) != len(set(self.value["stable_feature_ids"])) or not self.value["stable_feature_ids"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_feature_registry_invalid")
        normalized = self.value["normalized_rules"]
        if not isinstance(normalized, Mapping) or not isinstance(normalized.get("coupon"), Mapping) or not isinstance(normalized.get("capital_protection"), Mapping):
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_normalized_feature_sections_missing")
        if normalized["coupon"].get("feature_id") not in self.value["stable_feature_ids"] or normalized["capital_protection"].get("feature_id") not in self.value["stable_feature_ids"] or normalized.get("maturity", {}).get("feature_id") not in self.value["stable_feature_ids"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_feature_binding_invalid")
        if normalized.get("reference", {}).get("aggregation", "").lower() != "worst_of" or normalized.get("performance", {}).get("formula") != "price_over_initial":
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_reference_or_performance_formula_unsupported")
        if normalized.get("autocall") is not None and normalized["autocall"].get("feature_id") not in self.value["stable_feature_ids"]:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_autocall_feature_binding_invalid")
        if (normalized["capital_protection"].get("observation") != "maturity"
                or normalized["maturity"].get("below_barrier_formula") != "worst_of_performance"
                or normalized["maturity"].get("equality_treatment") not in {"protected", "unprotected"}
                or normalized["maturity"].get("coupon_memory_disposition") != "forfeit"):
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_maturity_semantics_unsupported")
        if tuple(normalized.get("same_date_priority", ())) != ("coupon", "autocall", "capital_redemption"):
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_same_date_priority_unsupported")
        if normalized.get("autocall") is not None and (
                normalized["autocall"].get("terminate_product") is not True
                or normalized["autocall"].get("unpaid_coupon_policy") != "forfeit"):
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_autocall_semantics_unsupported")
        if any(row.get("currency") != self.value["currency"] for row in normalized.get("underlyings", ())):
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_cross_currency_underlying_unsupported")
        unsupported = set(self.value["stable_feature_ids"]) - set(profile.get("supported_feature_ids", ()))
        if unsupported:
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "cca_feature_not_supported",
                 features=sorted(unsupported))


def validate_obligation_record(record: Mapping[str, Any], *, event: Mapping[str, Any],
                               cca: Mapping[str, Any], profile: Mapping[str, Any]) -> None:
    required = {"record_id", "record_type", "record_schema_version", "contract_id", "contract_hash",
                "cca_id", "cca_hash", "exact_amount", "settlement_amount", "rounding_difference",
                "currency", "settlement_precision", "rounding_mode", "currency_registry_id",
                "currency_registry_hash", "execution_profile_id", "execution_profile_hash",
                "SET", "source_event_refs", "lifecycle_cause", "created_at", "record_hash"}
    if required - set(record):
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "obligation_fields_missing")
    if record["record_type"] not in {"PaymentObligation", "RefundObligation", "PrincipalPaymentObligation"}:
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "unknown_obligation_type")
    if tuple(record["SET"]) != SET:
        fail("UNSUPPORTED_VERSION_TUPLE", "RUNTIME", "obligation_set_mismatch")
    if (record["contract_id"] != cca["source_contract_id"] or
        record["contract_hash"] != cca["source_contract_hash"] or
        record["cca_id"] != cca["compiled_contract_id"] or
        record["cca_hash"] != cca["compiled_contract_hash"]):
        fail("CONTRACT_HASH_MISMATCH", "RUNTIME", "obligation_contract_binding_mismatch")
    if (record["execution_profile_id"] != profile["profile_id"] or
        record["execution_profile_hash"] != profile["profile_hash"]):
        fail("PROFILE_HASH_MISMATCH", "RUNTIME", "obligation_profile_binding_mismatch")
    exact = RationalAmount.from_mapping(record["exact_amount"])
    difference = RationalAmount.from_mapping(record["rounding_difference"])
    if exact.fraction <= 0 or exact.currency != record["currency"] or exact.currency != cca["currency"] or difference.currency != exact.currency:
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "obligation_amount_currency_invalid")
    settlement = record["settlement_amount"]
    precision = record["settlement_precision"]
    if not isinstance(precision, int) or isinstance(precision, bool) or not 0 <= precision <= 9:
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "settlement_precision_invalid")
    if not isinstance(settlement, str) or not re.fullmatch(
        rf"(?:0|[1-9][0-9]*)" + (rf"\.[0-9]{{{precision}}}" if precision else ""), settlement
    ):
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "settlement_decimal_format_invalid")
    projected = Fraction(RationalAmount.from_decimal(settlement, exact.currency).fraction)
    if projected <= 0 or projected - exact.fraction != difference.fraction:
        fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "obligation_rounding_triad_invalid")
    if record["record_hash"] != record_hash(record):
        fail("CANONICALIZATION_ERROR", "C14N", "obligation_record_hash_invalid")
    refs = record["source_event_refs"]
    if not isinstance(refs, list) or not any(
        ref.get("event_id") == event["event_id"] and ref.get("event_hash") == event["event_hash"]
        for ref in refs if isinstance(ref, Mapping)
    ):
        fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "obligation_missing_trigger_event_reference")


@dataclass(frozen=True)
class RuntimeResult:
    state: Mapping[str, Any]
    ordered_event_ids: tuple[str, ...]
    obligations: tuple[Mapping[str, Any], ...]
    transitions: tuple[Mapping[str, Any], ...]
    set: tuple[str, ...]
    profile_id: str
    profile_hash: str
    cca_hash: str


class FIR12Runtime:
    """Deterministic, side-effect-free logical reducer with explicit feature handlers.

    Handlers receive a private state copy and one validated event. A handler must
    return (new_state, emitted_records). No implicit PSL payoff rule is invented.
    """
    def __init__(self, handlers: Mapping[str, Callable[..., tuple[dict[str, Any], Sequence[Mapping[str, Any]]]]] | None = None):
        self.handlers = {
            "CONTRACT_OBSERVATION": self._handle_observation,
            "COUPON_EVALUATION_INPUT": self._handle_coupon_input,
            "COUPON_EVALUATION_RESULT": self._handle_coupon_result,
            "AUTOCALL_EVALUATION_RESULT": self._handle_autocall_result,
            "PRINCIPAL_MATURITY_TRIGGER": self._handle_principal_trigger,
            "CORRECTION": self._handle_correction,
            "STREAM_RESET": self._handle_stream_reset,
            "REPLAY_CONTROL": self._handle_replay_control,
        }
        if handlers:
            self.handlers.update(handlers)

    @staticmethod
    def _event_ref(event: Mapping[str, Any]) -> dict[str, str]:
        return {"event_id": event["event_id"], "event_hash": event["event_hash"]}

    def _handle_observation(self, state: dict[str, Any], event: Mapping[str, Any],
                            cca: Mapping[str, Any], profile: Mapping[str, Any]):
        payload = event["payload"]
        observations = state.setdefault("observations", {})
        observation_id = payload["observation_id"]
        if observation_id in observations:
            fail("INVALID_EVENT_SCHEMA", "EVENT", "observation_id_reused")
        observations[observation_id] = {
            "event_id": event["event_id"], "event_hash": event["event_hash"],
            "value_kind": payload["value_kind"], "exact_value": payload["exact_value"],
            "currency": payload.get("currency"), "source_hash": payload["source_hash"],
            "underlying_or_instrument": payload["underlying_or_instrument"],
            "source": payload["source"],
            "effective_date": event["effective_date"],
            "contract_observation_sequence": event.get("contract_observation_sequence"),
            "observed_at": payload["observed_at"],
        }
        return state, ()

    def _handle_coupon_input(self, state: dict[str, Any], event: Mapping[str, Any],
                             cca: Mapping[str, Any], profile: Mapping[str, Any]):
        payload = event["payload"]
        if payload["day_count_convention"] != cca["day_count_convention"]:
            fail("UNSUPPORTED_DAY_COUNT_CONVENTION", "RUNTIME", "coupon_input_day_count_mismatch")
        observation_id = payload["observation_reference"]
        if observation_id not in state.setdefault("observations", {}):
            fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "coupon_input_observation_missing")
        notional = RationalAmount.from_mapping(cca["exact_notional"])
        rate = ExactRatio.from_decimal(cca["exact_rate"])
        amount = accrue(notional, rate, payload["accrual_start"], payload["accrual_end"],
                        payload["day_count_convention"])
        components = state.setdefault("accrual_components", {})
        period = payload["coupon_period"]
        contract_dates = cca["contractual_dates"]
        expected_start = (contract_dates["inception_date"] if not components else
                          max(row["accrual_end"] for row in components.values()))
        if payload["accrual_start"] != expected_start:
            fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "coupon_accrual_period_not_contiguous")
        if payload["accrual_end"] > contract_dates["maturity_date"]:
            fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "coupon_accrual_exceeds_maturity")
        if period in components:
            fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "coupon_period_input_reused")
        coupon_rules = cca["normalized_rules"]["coupon"]
        if payload["day_count_convention"] != cca["day_count_convention"] or coupon_rules.get("memory_enabled") is not False:
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "coupon_feature_not_supported_by_exact_accrual_handler")
        if event["effective_date"] != payload["accrual_end"]:
            fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "coupon_accrual_end_must_match_observation_date")
        components[period] = {
            "exact_amount": amount.to_dict(), "day_count_convention": payload["day_count_convention"],
            "coupon_feature_id": coupon_rules["feature_id"],
            "observation_reference": observation_id,
            "accrual_start": payload["accrual_start"], "accrual_end": payload["accrual_end"],
            "observation_event_id": state["observations"][observation_id]["event_id"],
            "source_event_id": event["event_id"], "source_event_hash": event["event_hash"],
        }
        return state, ()

    def _handle_coupon_result(self, state: dict[str, Any], event: Mapping[str, Any],
                              cca: Mapping[str, Any], profile: Mapping[str, Any]):
        payload = event["payload"]
        period = payload["coupon_period"]
        if period not in state.setdefault("accrual_components", {}):
            fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "coupon_result_without_accrual_input")
        if period in state.setdefault("coupon_results", {}):
            fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "coupon_result_period_already_resolved")
        coupon_rules = cca["normalized_rules"]["coupon"]
        if event["effective_date"] != state["accrual_components"][period]["accrual_end"]:
            fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "coupon_result_date_must_match_observation_date")
        if payload["rule_feature_id"] != coupon_rules["feature_id"] or state["accrual_components"][period]["coupon_feature_id"] != coupon_rules["feature_id"]:
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "coupon_result_feature_binding_mismatch")
        state.setdefault("coupon_results", {})[period] = {
            "eligible": payload["eligible"], "event_id": event["event_id"],
            "event_hash": event["event_hash"], "rule_feature_id": payload["rule_feature_id"],
        }
        if not payload["eligible"]:
            return state, ()
        exact = RationalAmount.from_mapping(payload["exact_coupon_amount"])
        accrued = RationalAmount.from_mapping(state["accrual_components"][period]["exact_amount"])
        if exact.currency != payload["currency"] or exact.currency != cca["currency"]:
            fail("CURRENCY_MISMATCH", "RUNTIME", "coupon_result_currency_mismatch")
        if exact.fraction != accrued.fraction:
            fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "coupon_result_amount_differs_from_exact_accrual")
        refs = [self._event_ref(event)]
        input_observation_id = state["accrual_components"][period]["observation_reference"]
        if input_observation_id not in payload["source_observations"]:
            fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "coupon_result_omits_accrual_observation")
        for observation_id in payload["source_observations"]:
            observation = state.setdefault("observations", {}).get(observation_id)
            if observation is None:
                fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "coupon_result_observation_missing")
            refs.append({"event_id": observation["event_id"], "event_hash": observation["event_hash"]})
        refs.append({
            "event_id": state["accrual_components"][period]["source_event_id"],
            "event_hash": state["accrual_components"][period]["source_event_hash"],
        })
        record_id = f'{event["producer_namespace"]}:{event["event_id"]}:PAYMENT'
        obligation = make_obligation(
            "PaymentObligation", exact, record_id=record_id,
            contract_id=cca["source_contract_id"], contract_hash=cca["source_contract_hash"],
            cca_id=cca["compiled_contract_id"], cca_hash=cca["compiled_contract_hash"],
            profile=profile, source_event_refs=refs, lifecycle_cause="COUPON_ELIGIBLE",
            payment_reason=f"COUPON:{period}", created_at=event["event_time"],
        )
        return state, (obligation,)

    def _handle_autocall_result(self, state: dict[str, Any], event: Mapping[str, Any],
                                cca: Mapping[str, Any], profile: Mapping[str, Any]):
        payload = event["payload"]
        observation = state.setdefault("observations", {}).get(payload["observation_reference"])
        if observation is None:
            fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "autocall_observation_missing")
        if payload["observation_reference"] not in payload["source_observations"]:
            fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "autocall_result_omits_trigger_observation")
        if event["effective_date"] != observation["effective_date"]:
            fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "autocall_result_date_mismatch")
        autocall_rules = cca["normalized_rules"].get("autocall")
        if not autocall_rules or payload["trigger_feature_id"] != autocall_rules["trigger_feature_id"] or payload["redemption_feature_id"] != autocall_rules["redemption_feature_id"]:
            fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "autocall_feature_binding_mismatch")
        if observation.get("contract_observation_sequence") is None or observation["contract_observation_sequence"] < autocall_rules["start_observation"]:
            fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "autocall_before_start_observation")
        exact_redemption = None
        if payload["triggered"]:
            exact_redemption = RationalAmount.from_mapping(payload["exact_redemption_amount"])
            fraction = ExactRatio.from_decimal(autocall_rules["principal_fraction"])
            expected = RationalAmount.from_mapping(cca["exact_notional"]).multiply_ratio(
                int(fraction.numerator), int(fraction.denominator)
            )
            if exact_redemption.currency != cca["currency"] or exact_redemption.fraction != expected.fraction:
                fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "autocall_redemption_amount_mismatch")
        state["autocall_evaluation"] = {
            "triggered": payload["triggered"], "event_id": event["event_id"],
            "event_hash": event["event_hash"], "observation_event_id": observation["event_id"],
            "effective_date": observation["effective_date"],
            "exact_redemption_amount": exact_redemption.to_dict() if exact_redemption else None,
            "feature_id": autocall_rules["feature_id"],
        }
        return state, ()

    def _handle_principal_trigger(self, state: dict[str, Any], event: Mapping[str, Any],
                                  cca: Mapping[str, Any], profile: Mapping[str, Any]):
        payload = event["payload"]
        rules = cca["normalized_rules"]
        maturity_rules = rules.get("maturity")
        autocall_rules = rules.get("autocall")
        if not maturity_rules:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_maturity_rules_missing")
        refs = [self._event_ref(event)]
        for observation_id in payload["source_observations"]:
            observation = state.setdefault("observations", {}).get(observation_id)
            if observation is None:
                fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "principal_trigger_observation_missing")
            refs.append({"event_id": observation["event_id"], "event_hash": observation["event_hash"]})
        exact = RationalAmount.from_mapping(payload["exact_principal_amount"])
        basis = RationalAmount.from_mapping(cca["exact_notional"])
        if exact.currency != cca["currency"]:
            fail("CURRENCY_MISMATCH", "RUNTIME", "principal_trigger_currency_mismatch")
        if payload["trigger_kind"] == "AUTOCALL":
            evaluation = state.get("autocall_evaluation")
            if not autocall_rules or evaluation is None or not evaluation.get("triggered"):
                fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "autocall_principal_without_triggered_evaluation")
            if payload["lifecycle_feature_id"] != autocall_rules["feature_id"]:
                fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "autocall_principal_feature_mismatch")
            if event["effective_date"] != evaluation["effective_date"]:
                fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "autocall_trigger_date_mismatch")
            expected = RationalAmount.from_mapping(evaluation["exact_redemption_amount"])
            if exact.fraction != expected.fraction:
                fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "autocall_principal_amount_mismatch")
            refs.append({"event_id": evaluation["event_id"], "event_hash": evaluation["event_hash"]})
            principal_ref = autocall_rules["feature_id"]
        else:
            capital = rules.get("capital_protection")
            if not capital or payload["lifecycle_feature_id"] != maturity_rules["feature_id"]:
                fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "maturity_feature_binding_mismatch")
            if event["effective_date"] != maturity_rules["maturity_date"]:
                fail("INVALID_EFFECTIVE_DATE", "RUNTIME", "maturity_trigger_date_mismatch")
            referenced = {key: state.setdefault("observations", {}).get(key) for key in payload["source_observations"]}
            if any(value is None for value in referenced.values()):
                fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "maturity_source_observation_missing")
            performance_rules = rules["performance"]
            initial_date = performance_rules["initial_fixing_date"]
            maturity_date = maturity_rules["maturity_date"]
            ratios = []
            underlying_by_id = {row["id"]: row for row in rules["underlyings"]}
            for underlying_id in rules["reference"]["underlyings"]:
                underlying = underlying_by_id[underlying_id]
                aliases = {underlying["id"]}
                market = underlying.get("market_identifier")
                if market:
                    aliases.add(market["value"])
                initial = [item for item in referenced.values() if item["underlying_or_instrument"] in aliases
                           and item["effective_date"] == initial_date and item["value_kind"] == "PRICE"]
                final = [item for item in referenced.values() if item["underlying_or_instrument"] in aliases
                         and item["effective_date"] == maturity_date and item["value_kind"] == "PRICE"]
                if len(initial) != 1 or len(final) != 1:
                    fail("PROVENANCE_INCOMPLETE", "PROVENANCE", "maturity_requires_unique_initial_and_final_fixings",
                         underlying=underlying["id"])
                if initial[0].get("source") != performance_rules["initial_fixing_source"]:
                    fail("INVALID_EVENT_SCHEMA", "EVENT", "initial_fixing_source_mismatch",
                         underlying=underlying["id"])
                initial_value = ExactRatio.from_decimal(initial[0]["exact_value"])
                final_value = ExactRatio.from_decimal(final[0]["exact_value"])
                if initial_value.fraction <= 0 or final_value.fraction <= 0:
                    fail("INVALID_EVENT_SCHEMA", "EVENT", "maturity_price_must_be_positive")
                ratios.append(final_value.fraction / initial_value.fraction)
                refs.extend([{"event_id": initial[0]["event_id"], "event_hash": initial[0]["event_hash"]},
                             {"event_id": final[0]["event_id"], "event_hash": final[0]["event_hash"]}])
            worst = min(ratios)
            barrier = ExactRatio.from_decimal(capital["barrier_level"]).fraction
            protected = (worst >= barrier if maturity_rules["equality_treatment"] == "protected" else worst > barrier)
            if protected:
                fraction = ExactRatio.from_decimal(maturity_rules["above_barrier_principal_fraction"]).fraction
                expected_fraction = fraction
            else:
                expected_fraction = worst
            expected = from_fraction(basis.fraction * expected_fraction, basis.currency)
            if exact.fraction != expected.fraction:
                fail("INVALID_OBLIGATION_AMOUNT", "RUNTIME", "maturity_principal_formula_mismatch")
            principal_ref = maturity_rules["feature_id"]
        record_id = f'{event["producer_namespace"]}:{event["event_id"]}:PRINCIPAL'
        obligation = make_obligation(
            "PrincipalPaymentObligation", exact, record_id=record_id,
            contract_id=cca["source_contract_id"], contract_hash=cca["source_contract_hash"],
            cca_id=cca["compiled_contract_id"], cca_hash=cca["compiled_contract_hash"],
            profile=profile, source_event_refs=refs, lifecycle_cause=payload["trigger_kind"],
            source_principal_ref=str(principal_ref), principal_basis=basis,
            principal_trigger_kind=payload["trigger_kind"],
            lifecycle_feature_id=payload["lifecycle_feature_id"], created_at=event["event_time"],
        )
        state["principal_trigger"] = {
            "trigger_kind": payload["trigger_kind"], "event_id": event["event_id"],
            "event_hash": event["event_hash"], "obligation_id": record_id,
        }
        return state, (obligation,)

    def _handle_correction(self, state: dict[str, Any], event: Mapping[str, Any],
                           cca: Mapping[str, Any], profile: Mapping[str, Any]):
        state.setdefault("corrections", []).append({
            "event_id": event["event_id"], "event_hash": event["event_hash"],
            **dict(event["payload"]),
        })
        return state, ()

    def _handle_stream_reset(self, state: dict[str, Any], event: Mapping[str, Any],
                             cca: Mapping[str, Any], profile: Mapping[str, Any]):
        state.setdefault("stream_resets", []).append(self._event_ref(event))
        return state, ()

    def _handle_replay_control(self, state: dict[str, Any], event: Mapping[str, Any],
                               cca: Mapping[str, Any], profile: Mapping[str, Any]):
        state.setdefault("replay_controls", []).append(self._event_ref(event))
        return state, ()

    def execute(self, *, cca: CompiledContractArtifact, profile: Mapping[str, Any],
                events: Sequence[Mapping[str, Any]], initial_state: Mapping[str, Any] | None = None,
                verify_cca: Callable[[Mapping[str, Any]], bool] | None = None) -> RuntimeResult:
        if verify_cca is None:
            fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_verifier_required")
        pinned_hash = validate_profile(profile)
        cca.validate(profile, verify_cca)
        for event in events:
            if event.get("contract_id") != self._contract_id(cca.value) or event.get("contract_content_hash") != cca.value["source_contract_hash"]:
                fail("CONTRACT_HASH_MISMATCH", "EVENT", "event_contract_binding_mismatch")
            for feature_field in ("rule_feature_id", "trigger_feature_id", "redemption_feature_id", "lifecycle_feature_id"):
                feature_id = event.get("payload", {}).get(feature_field)
                if feature_id is not None and feature_id not in cca.value["stable_feature_ids"]:
                    fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "event_references_unknown_cca_feature",
                         feature_id=feature_id)
        effective_from = _utc_timestamp(profile["effective_from"], "effective_from")
        effective_until = _utc_timestamp(profile["effective_until"], "effective_until")
        if effective_until <= effective_from:
            fail("INVALID_PROFILE", "PROFILE", "invalid_profile_effective_interval")
        for event in events:
            event_time = _utc_timestamp(event.get("event_time"), "event_time")
            if not (effective_from <= event_time < effective_until):
                fail("PROFILE_BOUNDARY_CROSSED", "PROFILE", "event_outside_profile_effective_interval")
        group_rows = cca.value.get("normalized_rules", {}).get("same_observation_groups", [])
        same_groups = {(int(row["sequence"]), str(row["group_id"])) for row in group_rows}
        ordered = order_events(events, profile["profile_id"], pinned_hash, same_groups, profile["resource_limits"])
        state = copy.deepcopy(dict(initial_state or {}))
        obligations: list[Mapping[str, Any]] = []
        transitions: list[Mapping[str, Any]] = []
        for event in ordered:
            if state.get("principal_trigger") and event["event_type"] in FINANCIAL_FAMILIES:
                fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "contract_already_has_principal_trigger")
            autocall_state = state.get("autocall_evaluation")
            if (autocall_state and autocall_state.get("triggered")
                    and event["event_type"] in FINANCIAL_FAMILIES
                    and event["event_type"] != "PRINCIPAL_MATURITY_TRIGGER"):
                fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "contract_terminated_by_autocall")
            handler = self.handlers.get(event["event_type"])
            if handler is None:
                feature = event["payload"].get("rule_feature_id") or event["payload"].get("lifecycle_feature_id")
                if feature not in cca.value["stable_feature_ids"]:
                    fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "no_handler_for_event_feature",
                         event_type=event["event_type"], feature_id=feature)
                fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "event_handler_not_registered",
                     event_type=event["event_type"], feature_id=feature)
            working = copy.deepcopy(state)
            new_state, emitted = handler(working, event, cca.value, profile)
            if not isinstance(new_state, dict):
                fail("INVALID_LIFECYCLE_TRANSITION", "RUNTIME", "handler_state_must_be_mapping")
            emitted_ids = []
            for record in emitted:
                validate_obligation_record(record, event=event, cca=cca.value, profile=profile)
                obligations.append(record)
                emitted_ids.append(record["record_id"])
            canonical_bytes(new_state)
            transitions.append({"transition_index": len(transitions) + 1,
                                "event_id": event["event_id"], "event_hash": event["event_hash"],
                                "emitted_record_ids": emitted_ids})
            state = new_state
        return RuntimeResult(state, tuple(e["event_id"] for e in ordered), tuple(obligations),
                             tuple(transitions), SET, profile["profile_id"], pinned_hash,
                             cca.value["compiled_contract_hash"])

    @staticmethod
    def _contract_id(cca: Mapping[str, Any]) -> str:
        return cca["source_contract_id"]
