"""Strict event shapes, UTC normalization and canonical journal records."""

import unittest
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

from pydantic import ValidationError

from app.recovery_events import JournalEvent
from app.recovery_serialization import (
    RecoveryCodecError,
    decode_recovery_record,
    encode_recovery_record,
)


class RecoveryModelTests(unittest.TestCase):
    def event(self):
        return JournalEvent(
            event_id=uuid4(),
            experiment_id=uuid4(),
            position=1,
            recorded_at=datetime(2026, 11, 26, 12, tzinfo=timezone.utc),
            kind="experiment_prepared",
        )

    def test_utc_canonical_round_trip(self):
        event = self.event()
        payload, checksum = encode_recovery_record(event)
        self.assertEqual(decode_recovery_record(payload, checksum, JournalEvent), event)
        local = event.recorded_at.astimezone(timezone(timedelta(hours=-7)))
        equivalent = JournalEvent.model_validate(
            {**event.model_dump(), "recorded_at": local}
        )
        self.assertEqual(encode_recovery_record(equivalent), (payload, checksum))

    def test_shape_validation_rejects_missing_evidence_and_extra_sensitive_fields(self):
        event = self.event()
        for updates in (
            {"position": True},
            {"recorded_at": event.recorded_at.replace(tzinfo=None)},
            {"kind": "mutation_confirmed", "position": 2, "operation_id": uuid4()},
            {"kind": "mutation_unknown", "position": 2, "operation_id": uuid4()},
            {"kind": "mutation_intended", "position": 2},
            {"management_key": "synthetic-private-value"},
            {"reason": "synthetic-upstream-response"},
        ):
            with self.assertRaises(ValidationError):
                JournalEvent.model_validate({**event.model_dump(), **updates})

    def test_codec_rejects_corruption_and_noncanonical_content(self):
        payload, checksum = encode_recovery_record(self.event())
        for body, digest in (
            (payload + b" ", checksum),
            (payload + b" ", sha256(payload + b" ").hexdigest()),
            (b"x" * 16385, "0" * 64),
            (payload, "invalid"),
        ):
            with self.assertRaises(RecoveryCodecError):
                decode_recovery_record(body, digest, JournalEvent)

    def test_forged_models_revalidated_and_immutable(self):
        event = self.event()
        with self.assertRaises(RecoveryCodecError):
            encode_recovery_record(event.model_copy(update={"position": True}))
        with self.assertRaises(ValidationError):
            event.position = 2
