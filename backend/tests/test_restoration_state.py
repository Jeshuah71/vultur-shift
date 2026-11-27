"""Restoration journal transitions, bounded retries and reservation release."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import test_recovery_state as fixtures

from app.recovery_models import MutationIntent
from app.recovery_state import RecoveryStateError
from app.recovery_store import RecoveryJournalStore
from app.restoration_state import RestorationStateError, configuration_digest
from app.snapshot_store import SnapshotStore


class RestorationStateTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.RecoveryStateTests()
        self.fixture.setUp()
        self.restore = MutationIntent(
            operation_id=uuid4(),
            feature_id=1,
            feature_state_id=11,
            field_name="enabled",
            expected_before_digest=self.fixture.after,
            intended_after_digest=self.fixture.before,
        )

    def prefix(self):
        return self.fixture.history() + (
            self.fixture.event("restoration_started", 4),
            self.fixture.event("restoration_intended", 5, intent=self.restore),
        )

    def test_verified_restoration_resolves_obligation_and_is_terminal(self):
        events = self.prefix() + (
            self.fixture.event(
                "restoration_attempted", 6, operation_id=self.restore.operation_id
            ),
            self.fixture.event(
                "restoration_confirmed",
                7,
                operation_id=self.restore.operation_id,
                observed_digest=self.fixture.before,
            ),
            self.fixture.event(
                "restoration_verified",
                8,
                observed_digest=configuration_digest(self.fixture.snapshot.features),
            ),
        )
        view = self.fixture.replay(events)
        self.assertEqual(view.lifecycle, "restored")
        self.assertFalse(view.requires_recovery)
        self.assertEqual(view.unresolved_operation_ids, ())
        self.assertEqual(view.restorations[0].attempts, 1)
        with self.assertRaises(RecoveryStateError):
            self.fixture.replay(events + (self.fixture.event("recovery_requested", 9),))

    def test_unknown_requires_reconciliation_and_preserves_retry_budget(self):
        events = self.prefix()
        for attempt in range(2):
            position = len(events) + 1
            events += (
                self.fixture.event(
                    "restoration_attempted",
                    position,
                    operation_id=self.restore.operation_id,
                ),
                self.fixture.event(
                    "restoration_unknown",
                    position + 1,
                    operation_id=self.restore.operation_id,
                    reason="outcome_unknown",
                ),
                self.fixture.event(
                    "restoration_reconciled",
                    position + 2,
                    operation_id=self.restore.operation_id,
                    observed_digest=self.fixture.after,
                ),
            )
            self.assertEqual(
                self.fixture.replay(events).restorations[0].attempts, attempt + 1
            )
        with self.assertRaisesRegex(RestorationStateError, "retry_limit_exceeded"):
            self.fixture.replay(
                events
                + (
                    self.fixture.event(
                        "restoration_attempted",
                        len(events) + 1,
                        operation_id=self.restore.operation_id,
                    ),
                )
            )

    def test_wrong_baseline_pending_verification_and_conflicting_values(self):
        for event in (
            self.fixture.event(
                "restoration_verified",
                6,
                observed_digest=configuration_digest(self.fixture.snapshot.features),
            ),
            self.fixture.event(
                "restoration_confirmed",
                6,
                operation_id=self.restore.operation_id,
                observed_digest="0" * 64,
            ),
        ):
            with self.assertRaises(RestorationStateError):
                self.fixture.replay(self.prefix() + (event,))
        bad_intent = self.restore.model_copy(update={"intended_after_digest": "0" * 64})
        with self.assertRaises(RestorationStateError):
            self.fixture.replay(
                self.prefix()[:4]
                + (self.fixture.event("restoration_intended", 5, intent=bad_intent),)
            )

    def test_full_fresh_verification_can_confirm_already_original_configuration(self):
        events = self.fixture.history()[:1] + (
            self.fixture.event("restoration_started", 2),
            self.fixture.event(
                "restoration_verified",
                3,
                observed_digest=configuration_digest(self.fixture.snapshot.features),
            ),
        )
        self.assertEqual(self.fixture.replay(events).lifecycle, "restored")

    def test_verified_journal_releases_reservation_and_survives_reopen(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "restoration.sqlite3"
            snapshots = SnapshotStore(path)
            snapshots.save(self.fixture.snapshot)
            journal = RecoveryJournalStore(snapshots, clock=lambda: self.fixture.now)
            journal.create(self.fixture.header, uuid4())
            selectors = dict(
                expected_scope=self.fixture.snapshot.scope,
                expected_target_id=self.fixture.snapshot.target_id,
            )
            journal.append(
                self.fixture.header.experiment_id,
                uuid4(),
                "restoration_started",
                expected_last_position=1,
                **selectors,
            )
            journal.append(
                self.fixture.header.experiment_id,
                uuid4(),
                "restoration_verified",
                expected_last_position=2,
                observed_digest=configuration_digest(self.fixture.snapshot.features),
                **selectors,
            )
            reopened = RecoveryJournalStore(SnapshotStore(path))
            self.assertEqual(
                reopened.get(
                    self.fixture.header.experiment_id, **selectors
                ).view.lifecycle,
                "restored",
            )
            self.assertEqual(reopened.list_unfinished().experiments, ())
            reopened.create(
                self.fixture.header.model_copy(
                    update={
                        "experiment_id": uuid4(),
                    }
                ),
                uuid4(),
            )
