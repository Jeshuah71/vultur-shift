"""Canonical internal snapshot serialization and integrity verification."""

import json
import re
from datetime import datetime
from hashlib import sha256
from hmac import compare_digest
from uuid import UUID

from app.snapshot_models import ConfigurationSnapshot
from app.state_generator import MAX_FLAGS

MAX_SNAPSHOT_BYTES = 256 * 1024


class SnapshotCodecError(Exception):
    """Fixed error codes; never include snapshot values or parser details."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _check_payload(payload: bytes) -> None:
    if type(payload) is not bytes:
        raise SnapshotCodecError("invalid_snapshot")
    if not payload:
        raise SnapshotCodecError("invalid_snapshot")
    if len(payload) > MAX_SNAPSHOT_BYTES:
        raise SnapshotCodecError("snapshot_too_large")


def serialize_snapshot(snapshot: ConfigurationSnapshot) -> bytes:
    """Validate a detached snapshot and produce canonical UTF-8 JSON."""

    if type(snapshot) is not ConfigurationSnapshot:
        raise SnapshotCodecError("invalid_snapshot")

    try:
        # Revalidation catches nested objects created using validation bypasses.
        validated = ConfigurationSnapshot.model_validate(
            snapshot.model_dump(warnings="error")
        )

        # Serialization converts UUIDs, timestamps and tuples to JSON types.
        # Sorted keys and fixed separators eliminate formatting differences.
        payload = json.dumps(
            validated.model_dump(mode="json", warnings="error"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except Exception:
        raise SnapshotCodecError("invalid_snapshot") from None

    _check_payload(payload)
    return payload


def snapshot_checksum(payload: bytes) -> str:
    """Fingerprint exact serialized bytes; this is not authentication."""

    _check_payload(payload)
    return sha256(payload).hexdigest()


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        # Duplicate JSON keys are ambiguous and must never silently overwrite.
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def _reject_constant(value: str) -> None:
    # Python's JSON parser otherwise accepts nonstandard NaN and Infinity.
    raise ValueError("Nonstandard JSON constant")


def _restore_python_types(data: dict) -> dict:
    """Deserialize JSON primitives into the model's strict Python types."""

    features = data["features"]
    if type(features) is not list or not 1 <= len(features) <= MAX_FLAGS:
        raise ValueError("Invalid snapshot feature collection")

    # JSON has arrays and strings, but no tuple, UUID or datetime types.
    # Convert only these declared fields; Pydantic validates everything else.
    data["features"] = tuple(features)

    for field in ("snapshot_id", "target_id"):
        if type(data[field]) is not str:
            raise ValueError("Invalid snapshot identifier")
        data[field] = UUID(data[field])

    scope = data["scope"]
    if type(scope) is not dict or type(scope["instance_id"]) is not str:
        raise ValueError("Invalid snapshot scope")
    scope["instance_id"] = UUID(scope["instance_id"])

    for field in ("capture_started_at", "capture_completed_at"):
        if type(data[field]) is not str:
            raise ValueError("Invalid snapshot timestamp")
        data[field] = datetime.fromisoformat(data[field])

    return data


def deserialize_snapshot(
    payload: bytes,
    expected_checksum: str,
) -> ConfigurationSnapshot:
    """Verify integrity and reject malformed or noncanonical recovery data."""

    _check_payload(payload)

    if (
        type(expected_checksum) is not str
        or re.fullmatch(r"[0-9a-f]{64}", expected_checksum) is None
    ):
        raise SnapshotCodecError("invalid_checksum")

    actual_checksum = snapshot_checksum(payload)
    if not compare_digest(actual_checksum, expected_checksum):
        raise SnapshotCodecError("snapshot_integrity_mismatch")

    try:
        data = json.loads(
            payload.decode("utf-8"),
            object_pairs_hook=_unique_object,
            parse_constant=_reject_constant,
        )
        if type(data) is not dict:
            raise ValueError("Snapshot must be an object")

        snapshot = ConfigurationSnapshot.model_validate(
            _restore_python_types(data)
        )
    except Exception:
        raise SnapshotCodecError("invalid_snapshot") from None

    # Round-trip comparison also rejects omitted fields filled by defaults,
    # alternate ordering and timestamp formats outside our stored format.
    if serialize_snapshot(snapshot) != payload:
        raise SnapshotCodecError("noncanonical_snapshot")

    return snapshot
