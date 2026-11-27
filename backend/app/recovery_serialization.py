"""Canonical recovery records with bounded integrity validation."""

import json
import re
from hashlib import sha256
from hmac import compare_digest

from app.recovery_events import JournalEvent
from app.recovery_models import RecoveryExperiment

MAX_RECOVERY_RECORD_BYTES = 16 * 1024

RecoveryRecord = RecoveryExperiment | JournalEvent
RecoveryRecordType = type[RecoveryExperiment] | type[JournalEvent]


class RecoveryCodecError(Exception):
    """Fixed errors without journal contents or parser details."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def encode_recovery_record(record: RecoveryRecord) -> tuple[bytes, str]:
    """Return canonical JSON bytes and their SHA-256 checksum."""

    if type(record) not in (RecoveryExperiment, JournalEvent):
        raise RecoveryCodecError("invalid_recovery_record")

    try:
        # Validate nested models again rather than trusting bypass-created data.
        validated = type(record).model_validate(
            record.model_dump(warnings="error")
        )
        payload = json.dumps(
            validated.model_dump(mode="json", warnings="error"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except Exception:
        raise RecoveryCodecError("invalid_recovery_record") from None

    if len(payload) > MAX_RECOVERY_RECORD_BYTES:
        raise RecoveryCodecError("recovery_record_too_large")

    return payload, sha256(payload).hexdigest()


def decode_recovery_record(
    payload: bytes,
    expected_checksum: str,
    record_type: RecoveryRecordType,
) -> RecoveryRecord:
    """Reject corrupted, malformed or noncanonical stored records."""

    if record_type not in (RecoveryExperiment, JournalEvent):
        raise RecoveryCodecError("invalid_recovery_record_type")

    if type(payload) is not bytes or not payload:
        raise RecoveryCodecError("invalid_recovery_record")
    if len(payload) > MAX_RECOVERY_RECORD_BYTES:
        raise RecoveryCodecError("recovery_record_too_large")

    if (
        type(expected_checksum) is not str
        or re.fullmatch(r"[0-9a-f]{64}", expected_checksum) is None
    ):
        raise RecoveryCodecError("invalid_recovery_checksum")

    actual = sha256(payload).hexdigest()
    if not compare_digest(actual, expected_checksum):
        raise RecoveryCodecError("recovery_integrity_mismatch")

    try:
        # JSON validation reconstructs UUIDs and aware datetimes while
        # preserving the models' strict field and event-shape validation.
        record = record_type.model_validate_json(payload)
    except Exception:
        raise RecoveryCodecError("invalid_recovery_record") from None

    canonical, _ = encode_recovery_record(record)
    if canonical != payload:
        # Reject duplicate keys, omitted defaults and alternate formatting.
        # A valid checksum alone cannot establish a valid recovery record.
        raise RecoveryCodecError("noncanonical_recovery_record")

    return record
