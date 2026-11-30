#!/usr/bin/env python3
"""Materialize the FIR/1.2 conformance manifest from the committed vector bundle.

This command creates evidence fixtures and their deterministic digests. It does not
execute conformance tests or claim that an implementation passes the corpus.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "tests/fixtures/fir12/vectors_v1.json"
MANIFEST = ROOT / "tests/fixtures/fir12/manifest_v1.json"
SET = [
    "FIR/1.2", "FIR-C14N/1.2", "FK-RUNTIME/1.2",
    "FK-EVENT/1.2", "FK-EXEC-PROFILE/1.2",
]


def canonical(value: Any) -> bytes:
    def validate(item: Any) -> None:
        if isinstance(item, float):
            raise ValueError("Floating-point values are forbidden in canonical fixtures")
        if isinstance(item, int) and not isinstance(item, bool) and abs(item) > 9_007_199_254_740_991:
            raise ValueError("Integer token exceeds FIR-C14N/1.2 safe range")
        if isinstance(item, str) and any(0xD800 <= ord(char) <= 0xDFFF for char in item):
            raise ValueError("Unpaired surrogate is forbidden")
        if isinstance(item, dict):
            for key, child in item.items():
                validate(key)
                validate(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                validate(child)
    validate(value)
    return json.dumps(value, ensure_ascii=False, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def build_manifest(bundle: dict[str, Any], bundle_digest: str) -> dict[str, Any]:
    entries = []
    for index, vector in enumerate(bundle["vectors"]):
        vector_id = vector["vector_id"]
        vector_class = vector["class"]
        source = vector["source"]
        expected = vector.get("expected")
        entry: dict[str, Any] = {
            "vector_id": vector_id,
            "class": vector_class,
            "fixture_path": "tests/fixtures/fir12/vectors_v1.json",
            "fixture_selector": f"/vectors/{index}",
            "fixture_sha256": bundle_digest,
            "expected_outcome": (
                {"error": vector["expected_error"]["code"], "state_committed": False}
                if "expected_error" in vector else expected
            ),
        }
        if vector_class == "GOLDEN":
            if vector_id == "EVT-HASH-001":
                preimage = {key: value for key, value in source.items() if key != "event_hash"}
                canonical_record = canonical(preimage)
                domain = "FK-EVENT/1.2"
                expected_digest = sha256(domain.encode("ascii") + b"\x00" + canonical_record)
                if source.get("event_hash") != expected_digest:
                    raise ValueError(f"{vector_id}: committed event_hash does not match canonical preimage")
            else:
                canonical_value = source if vector_id == "CAN-001" else expected
                canonical_record = canonical(canonical_value)
                domain = "FIR-C14N/1.2"
                expected_digest = sha256(domain.encode("ascii") + b"\x00" + canonical_record)
            entry.update({
                "domain_prefix": domain,
                "canonical_bytes_hex": canonical_record.hex(),
                "expected_sha256": expected_digest,
            })
        entries.append(entry)

    manifest: dict[str, Any] = {
        "manifest_schema": "FK-CONFORMANCE-CORPUS-MANIFEST/1.0",
        "corpus_id": "FK-CONFORMANCE-CORPUS/1.2",
        "version": "1.0",
        "SET": SET,
        "CET_component": "FK-CONFORMANCE/1.2",
        "fixture_bundle_path": "tests/fixtures/fir12/vectors_v1.json",
        "fixture_bundle_sha256": bundle_digest,
        "vector_count": len(entries),
        "vectors": entries,
    }
    manifest["manifest_hash"] = sha256(
        b"FK-CONFORMANCE-CORPUS/1.2\x00" + canonical(manifest)
    )
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true",
                        help="verify the committed manifest without rewriting it")
    args = parser.parse_args()
    bundle_bytes = BUNDLE.read_bytes()
    bundle = json.loads(bundle_bytes.decode("utf-8"))
    if bundle.get("corpus_id") != "FK-CONFORMANCE-CORPUS/1.2":
        raise SystemExit("Unexpected corpus identifier")
    if len(bundle.get("vectors", [])) != 23:
        raise SystemExit("Corpus v1.0 must contain exactly 23 immutable vector IDs")
    ids = [row["vector_id"] for row in bundle["vectors"]]
    if len(ids) != len(set(ids)):
        raise SystemExit("Duplicate vector ID")
    result = canonical(build_manifest(bundle, sha256(bundle_bytes)))
    if args.check:
        if not MANIFEST.exists() or MANIFEST.read_bytes() != result:
            raise SystemExit("Manifest is stale or does not match its fixtures")
        print(f"OK vectors={len(ids)} fixture_sha256={sha256(bundle_bytes)} manifest_sha256={json.loads(result)['manifest_hash']}")
        return 0
    MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    MANIFEST.write_bytes(result)
    print(f"Materialized {len(ids)} vectors")
    print(f"Fixture SHA-256: {sha256(bundle_bytes)}")
    print(f"Manifest SHA-256: {json.loads(result)['manifest_hash']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
