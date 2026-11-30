from dataclasses import replace
import pytest

from finkernel.runtime.v1_1.dispatch import dispatch_runtime, UnsupportedRuntimeVersion
from finkernel.runtime.v1_1.events import EventStream, build_event


def test_dispatch_accepts_only_explicit_version_tuples():
    result = dispatch_runtime(psl_version="1.1", fir_version="1.1",
        runtime_version="FK-RUNTIME/1.1", event_schema_version="FK-EVENT/1.1")
    assert result.family == "psl_1_1"
    with pytest.raises(UnsupportedRuntimeVersion):
        dispatch_runtime(psl_version="1.0", fir_version="1.1",
            runtime_version="FK-RUNTIME/1.1", event_schema_version="FK-EVENT/1.1")


def test_event_identity_and_hash_are_deterministic():
    kwargs = dict(event_kind="OBSERVATION_FIXING", contract_hash="a" * 64,
        effective_date="2026-01-31", source_reference="fixing:1",
        payload={"performances": {"A": "0.95"}, "accrual_start_date": "2025-12-31"},
        sequence=1)
    first, second = build_event(**kwargs), build_event(**kwargs)
    assert first.event_id == second.event_id
    assert first.event_hash == second.event_hash
    assert EventStream((first,)).events == (first,)


def test_event_payload_rejects_binary_float():
    with pytest.raises(TypeError):
        build_event(event_kind="OBSERVATION_FIXING", contract_hash="a" * 64,
            effective_date="2026-01-31", source_reference="fixing:1",
            payload={"performance": 0.95}, sequence=1)


def test_event_stream_rejects_duplicate_ids():
    event = build_event(event_kind="INITIAL_FIXING", contract_hash="a" * 64,
        effective_date="2025-01-01", source_reference="initial:1", payload={}, sequence=0)
    with pytest.raises(ValueError, match="Duplicate event identity"):
        EventStream((event, event))
