"""SFI-15 deterministic execution and event identity tests.

Uses the frozen SFI-14 generic executable fixture as pinned synthetic input.
No runtime, PSL 1.0 or FIR 1.0 behavior is changed by this test module.
"""
from __future__ import annotations

from dataclasses import asdict, replace
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path

import pytest

from finkernel.fir.canonicalizer import canonical_json
from finkernel.runtime.lifecycle import FixingSnapshot, LifecycleReducer
from finkernel.runtime.scheduler import EVENT_SCHEMA_VERSION, deterministic_event_id

import test_sfi14_executable_reference as sfi14


ROOT = Path(__file__).parents[2]
MANIFEST = ROOT / "tests" / "fixtures" / "sfi15_determinism_manifest_v1.json"


@pytest.fixture(scope="module")
def source():
    return sfi14.FIXTURE.read_text(encoding="utf-8")


@pytest.fixture
def compiled(compiler, source):
    result = compiler.compile(source)
    assert result.success, [item.format() for item in result.diagnostics]
    return result.fir


@pytest.fixture(scope="module")
def scheduler():
    return sfi14.scheduler.__wrapped__()


@pytest.fixture
def fixings(compiled, scheduler):
    return sfi14.make_fixings(compiled, scheduler)


def _canonical_execution(result) -> str:
    payload = {
        "run_id": result.run_id,
        "state": result.state,
        "trace": [asdict(item) for item in result.trace],
        "ledger": [asdict(item) for item in result.ledger.entries],
        "diagnostics": [asdict(item) for item in result.diagnostics],
        "reconciliation": result.reconcile(),
    }
    return canonical_json(payload)


def test_pinned_input_manifest_matches_repository_artifacts():
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    assert manifest["manifest_id"] == "SFI15-DETERMINISM-INPUTS-001"
    assert manifest["version"] == "1.0"
    assert manifest["baseline_commit"] == "616105908adc58b0b382eea642d797a6a5c18de5"
    assert manifest["runtime_version"] == "1.0.0"
    assert manifest["event_schema_version"] == EVENT_SCHEMA_VERSION

    for artifact in manifest["artifacts"]:
        content = (ROOT / artifact["path"]).read_bytes()
        # Git stores text artifacts with LF; normalize Windows checkouts before hashing.
        content = content.replace(b"\r\n", b"\n")
        assert sha256(content).hexdigest() == artifact["sha256"], artifact["path"]


def test_identical_pinned_execution_has_identical_canonical_outputs(compiled, scheduler, fixings):
    first = sfi14.run(compiled, scheduler, fixings)
    second = sfi14.run(compiled, scheduler, fixings)

    first_canonical = _canonical_execution(first)
    second_canonical = _canonical_execution(second)

    assert first.run_id == second.run_id
    assert first_canonical == second_canonical
    assert sha256(first_canonical.encode("utf-8")).hexdigest() == sha256(
        second_canonical.encode("utf-8")
    ).hexdigest()
    assert tuple(item.event_id for item in first.trace) == tuple(
        item.event_id for item in second.trace
    )
    assert first.state.value == "MATURED"


def test_changed_fixing_snapshot_changes_run_identity(compiled, scheduler, fixings):
    first = sfi14.run(compiled, scheduler, fixings)
    first_record = fixings.records[0]
    changed_record = replace(
        first_record,
        value=str(Decimal(first_record.value) + Decimal("0.01")),
    )
    changed_fixings = FixingSnapshot((changed_record, *fixings.records[1:]))

    second = sfi14.run(compiled, scheduler, changed_fixings)

    assert first.fixing_snapshot_hash != second.fixing_snapshot_hash
    assert first.run_id != second.run_id


def test_event_ids_are_stable_and_address_the_pinned_input_identity(compiled, scheduler, fixings):
    contract = compiled.contract
    contract_hash = compiled.contract_hash

    first = scheduler.build_events(contract, contract_hash, fixings.content_hash)
    second = scheduler.build_events(contract, contract_hash, fixings.content_hash)
    first_ids = tuple(item.event_id for item in first)
    second_ids = tuple(item.event_id for item in second)

    assert first_ids == second_ids
    assert len(first_ids) == len(set(first_ids))

    for event in first:
        identity = {
            "contract_hash": event.contract_hash,
            "schema_version": event.schema_version,
            "kind": event.kind,
            "component_id": event.component_id,
            "observation_index": event.observation_index,
            "nominal_date": event.nominal_date.isoformat() if event.nominal_date else None,
            "effective_date": event.effective_date.isoformat(),
            "payment_date": event.payment_date.isoformat() if event.payment_date else None,
            "calendar_bundle_hash": event.calendar_bundle_hash,
            "fixing_snapshot_hash": event.fixing_snapshot_hash,
        }
        assert event.event_id == deterministic_event_id(identity)

    changed_identity_events = scheduler.build_events(
        contract, contract_hash, "0" * 64
    )
    assert tuple(item.event_id for item in changed_identity_events) != first_ids


def test_duplicate_identical_event_is_an_idempotent_noop(compiled, scheduler, fixings, monkeypatch):
    baseline = sfi14.run(compiled, scheduler, fixings)
    original_build_events = scheduler.build_events
    events = list(original_build_events(compiled.contract, compiled.contract_hash, fixings.content_hash))
    duplicate = next(item for item in events if item.kind == "COUPON_EVALUATION")
    monkeypatch.setattr(
        scheduler, "build_events",
        lambda contract, contract_hash, fixing_hash: (*events, duplicate),
    )

    result = LifecycleReducer().execute(compiled, scheduler, fixings)

    assert result.state == baseline.state
    assert result.run_id == baseline.run_id
    assert result.trace == baseline.trace
    assert result.ledger.entries == baseline.ledger.entries
    assert result.diagnostics == baseline.diagnostics
    assert result.reconcile() == baseline.reconcile()


def test_reused_event_id_with_different_content_is_rejected(compiled, scheduler, fixings, monkeypatch):
    original_build_events = scheduler.build_events
    events = list(original_build_events(compiled.contract, compiled.contract_hash, fixings.content_hash))
    original = next(item for item in events if item.kind == "COUPON_EVALUATION")
    changed_payload = json.loads(original.payload_json)
    changed_payload["sfi15_collision_probe"] = True
    conflicting = replace(original, payload_json=json.dumps(
        changed_payload, sort_keys=True, separators=(",", ":"),
    ))
    monkeypatch.setattr(
        scheduler, "build_events",
        lambda contract, contract_hash, fixing_hash: (*events, conflicting),
    )

    result = LifecycleReducer().execute(compiled, scheduler, fixings)

    assert result.state.value == "FAILED"
    assert result.diagnostics[-1].code == "EVENT_ID_COLLISION"
    assert result.diagnostics[-1].event_id == original.event_id
    assert sum(item.event_id == original.event_id for item in result.trace) == 2
    assert result.trace[-1].diagnostic_code == "EVENT_ID_COLLISION"
    assert len({item.entry_id for item in result.ledger.entries}) == len(result.ledger.entries)
