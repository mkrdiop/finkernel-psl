"""Verified, read-only loading of FK-EXEC-PROFILE/1.2 pinned artifacts.

This module verifies bytes and cross-artifact bindings before runtime use.
It does not publish, mutate, refresh or revoke any artifact.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Mapping
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from .core import (
    FAMILY_PRIORITY, CompiledContractArtifact, domain_hash, fail,
    parse_strict_json, validate_profile,
)
from .psl_adapter import verify_cca_hash

REGISTRY_DOMAIN = "FK-CURRENCY-REGISTRY/1.2"
CALENDAR_DOMAIN = "FK-CALENDAR/1.2"
ORDERING_DOMAIN = "FK-EVENT-ORDER/1.2"
SETTLEMENT_DOMAIN = "FK-SETTLEMENT-POLICY/1.2"
MAX_ARTIFACT_BYTES = 1_048_576
ORDER_KEYS = (
    "contract_observation_sequence", "effective_date", "event_family_priority",
    "producer_namespace", "producer_id", "stream_id", "producer_sequence", "event_id",
)


class FrozenDict(dict):
    """JSON-serializable dict that rejects mutation after construction."""
    def _immutable(self, *args: Any, **kwargs: Any) -> None:
        raise TypeError("verified artifact mappings are immutable")
    __setitem__ = __delitem__ = clear = pop = popitem = setdefault = update = __ior__ = _immutable


def _freeze(value: Any) -> Any:
    if isinstance(value, Mapping):
        return FrozenDict({key: _freeze(item) for key, item in value.items()})
    if isinstance(value, list):
        return tuple(_freeze(item) for item in value)
    return value


def _read_json(path: str | Path, label: str) -> dict[str, Any]:
    target = Path(path)
    try:
        raw = target.read_bytes()
    except OSError as exc:
        fail("PROFILE_ARTIFACT_UNAVAILABLE", "PROFILE", "artifact_file_unavailable",
             str(target), detail=str(exc), artifact=label)
    if len(raw) > MAX_ARTIFACT_BYTES:
        fail("RESOURCE_LIMIT_EXCEEDED", "PROFILE", "profile_artifact_size_limit",
             str(target), artifact=label)
    value = parse_strict_json(raw)
    if not isinstance(value, dict):
        fail("INVALID_PROFILE", "PROFILE", "artifact_root_must_be_object", str(target))
    return value


def _verify_domain_artifact(value: Mapping[str, Any], hash_field: str,
                            domain: str, label: str) -> str:
    claimed = value.get(hash_field)
    if not isinstance(claimed, str) or len(claimed) != 64:
        fail("INVALID_PROFILE", "PROFILE", "artifact_hash_missing_or_invalid", hash_field, artifact=label)
    actual = domain_hash(domain, value, hash_field)
    if actual != claimed:
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "pinned_artifact_hash_mismatch",
             hash_field, artifact=label)
    return actual


def _iso_date(value: Any, field: str) -> date:
    try:
        parsed = date.fromisoformat(value)
    except (TypeError, ValueError):
        fail("INVALID_PROFILE", "PROFILE", "artifact_date_invalid", field)
    if parsed.isoformat() != value:
        fail("INVALID_PROFILE", "PROFILE", "artifact_date_not_canonical", field)
    return parsed


def _utc(value: Any, field: str) -> datetime:
    if not isinstance(value, str) or not value.endswith("Z"):
        fail("INVALID_PROFILE", "PROFILE", "artifact_timestamp_must_be_utc", field)
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        fail("INVALID_PROFILE", "PROFILE", "artifact_timestamp_invalid", field)
    if parsed.utcoffset() != timezone.utc.utcoffset(parsed):
        fail("INVALID_PROFILE", "PROFILE", "artifact_timestamp_must_be_utc", field)
    return parsed


@dataclass(frozen=True)
class LoadedExecutionArtifacts:
    profile: Mapping[str, Any]
    currency_registry: Mapping[str, Any]
    calendar: Mapping[str, Any]
    ordering_policy: Mapping[str, Any]
    settlement_policy: Mapping[str, Any]
    cca: CompiledContractArtifact
    cca_value: Mapping[str, Any]

    source_contract_hash: str

    def verify_cca(self, value: Mapping[str, Any]) -> bool:
        return (
            value.get("source_contract_hash") == self.source_contract_hash
            and verify_cca_hash(value)
        )


def load_execution_artifacts(
    *,
    profile_path: str | Path,
    currency_registry_path: str | Path,
    calendar_path: str | Path,
    ordering_policy_path: str | Path,
    settlement_policy_path: str | Path,
    cca_path: str | Path,
    execution_time: str,
    source_text: str,
) -> LoadedExecutionArtifacts:
    """Load and verify the complete immutable profile/CCA/artifact set.

    execution_time is mandatory so effective dating and prospective revocation
    are evaluated deterministically rather than against an implicit host clock.
    """
    profile = _read_json(profile_path, "execution_profile")
    registry = _read_json(currency_registry_path, "currency_registry")
    calendar = _read_json(calendar_path, "calendar_snapshot")
    ordering = _read_json(ordering_policy_path, "ordering_policy")
    settlement = _read_json(settlement_policy_path, "settlement_policy")
    cca = _read_json(cca_path, "compiled_contract_artifact")

    validate_profile(profile)
    registry_digest = _verify_domain_artifact(
        registry, "currency_registry_hash", REGISTRY_DOMAIN, "currency_registry"
    )
    calendar_digest = _verify_domain_artifact(
        calendar, "calendar_hash", CALENDAR_DOMAIN, "calendar"
    )
    ordering_digest = _verify_domain_artifact(
        ordering, "ordering_policy_hash", ORDERING_DOMAIN, "ordering_policy"
    )
    settlement_digest = _verify_domain_artifact(
        settlement, "settlement_policy_hash", SETTLEMENT_DOMAIN, "settlement_policy"
    )
    if not isinstance(source_text, str) or not verify_cca_hash(cca, source_text):
        fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_hash_or_source_hash_verification_failed")

    required_registry = {
        "registry_id", "version", "source_authority", "publication_date",
        "effective_date", "currencies", "currency_registry_hash",
    }
    if required_registry - set(registry) or not isinstance(registry["currencies"], Mapping):
        fail("INVALID_PROFILE", "PROFILE", "currency_registry_schema_invalid")
    _iso_date(registry["publication_date"], "currency_registry.publication_date")
    _iso_date(registry["effective_date"], "currency_registry.effective_date")
    for code, entry in registry["currencies"].items():
        if not isinstance(code, str) or not isinstance(entry, Mapping):
            fail("INVALID_PROFILE", "PROFILE", "currency_registry_entry_invalid")
        precision = entry.get("minor_unit_precision")
        if (not isinstance(precision, int) or isinstance(precision, bool)
                or not 0 <= precision <= 9
                or entry.get("alpha_code") != code
                or entry.get("status") not in {"ACTIVE", "WITHDRAWN"}):
            fail("INVALID_PROFILE", "PROFILE", "currency_registry_entry_invalid", code)
    if profile["currency_registry_id"] != registry["registry_id"]:
        fail("INVALID_PROFILE", "PROFILE", "currency_registry_id_mismatch")
    if profile.get("currency_registry_version") != registry["version"]:
        fail("INVALID_PROFILE", "PROFILE", "currency_registry_version_mismatch")
    if profile["currency_registry_hash"] != registry_digest:
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "currency_registry_profile_pin_mismatch")
    if profile["currency_registry"] != registry["currencies"]:
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "currency_registry_snapshot_content_mismatch")

    required_calendar = {
        "calendar_id", "version", "timezone", "weekend_days", "holiday_dates",
        "exceptional_working_days", "source_authority", "publication_date", "calendar_hash",
    }
    if required_calendar - set(calendar):
        fail("INVALID_PROFILE", "PROFILE", "calendar_snapshot_schema_invalid")
    _iso_date(calendar["publication_date"], "calendar.publication_date")
    if not isinstance(calendar["timezone"], str) or not calendar["timezone"]:
        fail("INVALID_PROFILE", "PROFILE", "calendar_timezone_missing")
    try:
        ZoneInfo(calendar["timezone"])
    except (ZoneInfoNotFoundError, ValueError):
        fail("INVALID_PROFILE", "PROFILE", "calendar_timezone_unknown")
    weekends = calendar["weekend_days"]
    if (not isinstance(weekends, list) or len(weekends) != len(set(weekends))
            or any(not isinstance(day, int) or isinstance(day, bool) or not 0 <= day <= 6 for day in weekends)):
        fail("INVALID_PROFILE", "PROFILE", "calendar_weekend_definition_invalid")
    for field in ("holiday_dates", "exceptional_working_days"):
        values = calendar[field]
        if not isinstance(values, list) or len(values) != len(set(values)):
            fail("INVALID_PROFILE", "PROFILE", "calendar_date_list_invalid", field)
        for index, item in enumerate(values):
            _iso_date(item, f"calendar.{field}[{index}]")
        if values != sorted(values):
            fail("INVALID_PROFILE", "PROFILE", "calendar_dates_must_be_sorted", field)
    if (profile["calendar_id"] != calendar["calendar_id"]
            or profile["calendar_version"] != calendar["version"]
            or profile["calendar_hash"] != calendar_digest):
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "calendar_profile_pin_mismatch")
    if cca["calendar_id"] != calendar["calendar_id"] or cca["calendar_version"] != calendar["version"]:
        fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "cca_calendar_artifact_mismatch")

    required_ordering = {
        "policy_id", "version", "family_priority", "ordering_keys", "ordering_policy_hash",
    }
    if required_ordering - set(ordering):
        fail("INVALID_PROFILE", "PROFILE", "ordering_policy_schema_invalid")
    if ordering["family_priority"] != FAMILY_PRIORITY:
        fail("INVALID_PROFILE", "PROFILE", "ordering_policy_family_priority_mismatch")
    if not isinstance(ordering["ordering_keys"], list) or tuple(ordering["ordering_keys"]) != ORDER_KEYS:
        fail("INVALID_PROFILE", "PROFILE", "ordering_policy_key_sequence_mismatch")
    if (profile["ordering_policy_id"] != ordering["policy_id"]
            or profile.get("ordering_policy_version") != ordering["version"]
            or profile["ordering_policy_hash"] != ordering_digest):
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "ordering_policy_profile_pin_mismatch")

    required_settlement = {
        "policy_id", "version", "currency", "precision", "rounding_modes",
        "default_rounding_mode", "effective_from", "effective_until", "settlement_policy_hash",
    }
    if required_settlement - set(settlement):
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_schema_invalid")
    if (profile["settlement_policy_id"] != settlement["policy_id"]
            or profile["settlement_policy_version"] != settlement["version"]
            or profile["settlement_policy_hash"] != settlement_digest):
        fail("PROFILE_HASH_MISMATCH", "PROFILE", "settlement_policy_profile_pin_mismatch")
    if settlement["currency"] != cca["currency"]:
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_currency_mismatch")
    if (not isinstance(settlement["precision"], int) or isinstance(settlement["precision"], bool)
            or not 0 <= settlement["precision"] <= 9):
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_precision_invalid")
    if (not isinstance(settlement["rounding_modes"], list)
            or not set(settlement["rounding_modes"]) <= {"half_even", "half_up", "toward_zero"}
            or settlement["default_rounding_mode"] not in settlement["rounding_modes"]):
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_rounding_modes_invalid")
    if (profile["rounding_mode"] != settlement["default_rounding_mode"]
            or not set(profile["rounding_modes"]) <= set(settlement["rounding_modes"])):
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_rounding_binding_mismatch")

    if (profile["cca_id"] != cca["compiled_contract_id"]
            or profile["cca_hash"] != cca["compiled_contract_hash"]):
        fail("INVALID_COMPILED_CONTRACT", "RUNTIME", "profile_cca_pin_mismatch")
    if not set(cca["stable_feature_ids"]) <= set(profile["supported_feature_ids"]):
        fail("UNSUPPORTED_CONTRACT_FEATURE", "RUNTIME", "profile_does_not_allow_all_cca_features")
    if cca["currency"] not in registry["currencies"]:
        fail("UNSUPPORTED_CURRENCY", "PROFILE", "cca_currency_not_in_registry")
    if registry["currencies"][cca["currency"]]["status"] != "ACTIVE":
        fail("UNSUPPORTED_CURRENCY", "PROFILE", "cca_currency_not_active")
    precision_policy = profile["settlement_precision"]
    selected_precision = (precision_policy.get(cca["currency"])
                          if isinstance(precision_policy, Mapping) else precision_policy)
    if selected_precision != registry["currencies"][cca["currency"]]["minor_unit_precision"]:
        fail("INVALID_PROFILE", "PROFILE", "nonstandard_settlement_precision_requires_separate_exception_artifact")
    if selected_precision != settlement["precision"]:
        fail("INVALID_PROFILE", "PROFILE", "settlement_policy_precision_mismatch")

    now = _utc(execution_time, "execution_time")
    start = _utc(profile["effective_from"], "profile.effective_from")
    end = _utc(profile["effective_until"], "profile.effective_until")
    if end <= start or not (start <= now < end):
        fail("PROFILE_BOUNDARY_CROSSED", "PROFILE", "profile_not_effective_at_execution_time")
    settlement_start = _utc(settlement["effective_from"], "settlement_policy.effective_from")
    settlement_end = _utc(settlement["effective_until"], "settlement_policy.effective_until")
    if settlement_end <= settlement_start or not (settlement_start <= now < settlement_end):
        fail("PROFILE_BOUNDARY_CROSSED", "PROFILE", "settlement_policy_not_effective_at_execution_time")
    revocation = profile.get("revocation")
    if revocation is not None:
        if not isinstance(revocation, Mapping):
            fail("INVALID_PROFILE", "PROFILE", "profile_revocation_metadata_invalid")
        effective = revocation.get("effective_at")
        if effective is not None and now >= _utc(effective, "profile.revocation.effective_at"):
            fail("PROFILE_REVOKED", "PROFILE", "profile_revoked_for_new_execution")

    return LoadedExecutionArtifacts(
        profile=_freeze(profile),
        currency_registry=_freeze(registry),
        calendar=_freeze(calendar),
        ordering_policy=_freeze(ordering),
        settlement_policy=_freeze(settlement),
        cca=CompiledContractArtifact(_freeze(cca)),
        cca_value=_freeze(cca),
        source_contract_hash=cca["source_contract_hash"],
    )
