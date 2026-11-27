"""Temporary SQLite recovery persistence, retries, corruption and concurrency."""

import sqlite3
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import UUID, uuid4

import test_recovery_state as fixtures

from app.recovery_serialization import RecoveryCodecError
from app.recovery_state import RecoveryStateError
from app.recovery_store import RecoveryJournalStore, RecoveryStoreError
from app.snapshot_store import SnapshotStore


class RecoveryStoreTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.RecoveryStateTests()
        self.fixture.setUp()
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "recovery.sqlite3"
        self.snapshots = SnapshotStore(self.path)
        self.snapshots.save(self.fixture.snapshot)
        self.store = RecoveryJournalStore(
            self.snapshots, clock=lambda: self.fixture.now
        )
        self.prepared = self.store.create(self.fixture.header, uuid4())

    def get(self, store=None):
        return (store or self.store).get(
            self.fixture.header.experiment_id,
            expected_scope=self.fixture.snapshot.scope,
            expected_target_id=self.fixture.snapshot.target_id,
        )

    def append(
        self,
        kind="mutation_intended",
        *,
        event_id=None,
        position=1,
        store=None,
        **fields,
    ):
        if kind == "mutation_intended" and "intent" not in fields:
            fields["intent"] = self.fixture.intent
        return (store or self.store).append(
            self.fixture.header.experiment_id,
            event_id or uuid4(),
            kind,
            expected_scope=self.fixture.snapshot.scope,
            expected_target_id=self.fixture.snapshot.target_id,
            expected_last_position=position,
            **fields,
        )

    def test_create_reopen_order_and_unresolved_intent(self):
        intended = self.append()
        reopened = RecoveryJournalStore(SnapshotStore(self.path))
        history = self.get(reopened)
        self.assertEqual(history.events, (self.prepared, intended))
        self.assertEqual(
            history.view.unresolved_operation_ids, (self.fixture.intent.operation_id,)
        )
        self.assertTrue(history.view.requires_recovery)

    def test_exact_retry_after_later_events_and_conflicting_retry(self):
        intended = self.append()
        attempted = self.append(
            "mutation_attempted",
            position=2,
            operation_id=self.fixture.intent.operation_id,
        )
        self.assertEqual(self.append(event_id=intended.event_id), intended)
        self.assertEqual(len(self.get().events), 3)
        with self.assertRaisesRegex(RecoveryStoreError, "recovery_event_conflict"):
            self.append(
                "mutation_attempted",
                event_id=intended.event_id,
                operation_id=self.fixture.intent.operation_id,
            )
        self.assertEqual(self.get().events[-1], attempted)

    def test_stale_submission_and_invalid_lifecycle_leave_history_unchanged(self):
        self.append()
        with self.assertRaisesRegex(RecoveryStoreError, "stale_recovery_position"):
            self.append(
                "mutation_attempted", operation_id=self.fixture.intent.operation_id
            )
        with self.assertRaises(RecoveryStateError):
            self.append(
                "mutation_confirmed",
                position=2,
                operation_id=self.fixture.intent.operation_id,
                observed_digest=self.fixture.after,
            )
        self.assertEqual(len(self.get().events), 2)

    def test_unknown_outcome_manual_escalation_keeps_reservation(self):
        self.append()
        self.append(
            "mutation_attempted",
            position=2,
            operation_id=self.fixture.intent.operation_id,
        )
        self.append(
            "mutation_unknown",
            position=3,
            operation_id=self.fixture.intent.operation_id,
            reason="outcome_unknown",
        )
        self.append("manual_required", position=4, reason="operator_required")
        self.assertEqual(self.get().view.lifecycle, "manual_required")
        competing = self.fixture.header.model_copy(update={"experiment_id": uuid4()})
        with self.assertRaisesRegex(
            RecoveryStoreError, "recovery_environment_reserved"
        ):
            self.store.create(competing, uuid4())

    def test_clean_cancellation_releases_reservation_and_is_idempotent(self):
        cancelled = self.append("experiment_cancelled")
        self.assertEqual(self.get().view.lifecycle, "cancelled")
        self.assertEqual(
            self.append("experiment_cancelled", event_id=cancelled.event_id), cancelled
        )
        next_header = self.fixture.header.model_copy(update={"experiment_id": uuid4()})
        self.store.create(next_header, uuid4())
        self.assertEqual(self.get().view.lifecycle, "cancelled")

    def test_missing_snapshot_checksum_and_target_mismatches(self):
        self.append("experiment_cancelled")
        for changes in (
            {"snapshot_id": uuid4()},
            {"snapshot_checksum": "0" * 64},
            {"target_id": uuid4()},
        ):
            header = self.fixture.header.model_copy(
                update={
                    "experiment_id": uuid4(),
                    **changes,
                }
            )
            with self.assertRaises((RecoveryStoreError, RecoveryStateError)):
                self.store.create(header, uuid4())
        with self.assertRaisesRegex(RecoveryStoreError, "recovery_context_mismatch"):
            self.store.get(
                self.fixture.header.experiment_id,
                expected_scope=self.fixture.snapshot.scope,
                expected_target_id=uuid4(),
            )

    def test_atomic_append_rollback_on_head_update_failure(self):
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("""
                    CREATE TRIGGER injected_head_failure
                    BEFORE UPDATE ON recovery_heads_v1
                    BEGIN SELECT RAISE(ABORT, 'synthetic-private-error'); END
                """)
        with self.assertRaisesRegex(RecoveryStoreError, "^recovery_append_failed$"):
            self.append()
        self.assertEqual(self.get().events, (self.prepared,))

    def test_atomic_creation_rollback_on_reservation_insert_failure(self):
        self.append("experiment_cancelled")
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("""
                    CREATE TRIGGER injected_reservation_failure
                    BEFORE INSERT ON recovery_reservations_v1
                    BEGIN SELECT RAISE(ABORT, 'synthetic-private-error'); END
                """)
        new_header = self.fixture.header.model_copy(update={"experiment_id": uuid4()})
        with self.assertRaises(RecoveryStoreError):
            self.store.create(new_header, uuid4())
        with closing(sqlite3.connect(self.path)) as connection:
            self.assertEqual(
                connection.execute(
                    "SELECT COUNT(*) FROM recovery_headers_v1"
                ).fetchone()[0],
                1,
            )

    def test_corrupt_event_and_missing_tail_are_rejected(self):
        self.append()
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("DROP TRIGGER recovery_events_v1_no_update")
                connection.execute(
                    "UPDATE recovery_events_v1 SET payload = ? WHERE position = 2",
                    (b"{}",),
                )
        with self.assertRaises(RecoveryCodecError):
            self.get()

    def test_missing_tail_and_wrong_head_digest_are_rejected(self):
        self.append()
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("DROP TRIGGER recovery_events_v1_no_delete")
                connection.execute("DELETE FROM recovery_events_v1 WHERE position = 2")
        with self.assertRaisesRegex(RecoveryStoreError, "incomplete_recovery_history"):
            self.get()

    def test_sql_replace_and_update_are_blocked(self):
        with closing(sqlite3.connect(self.path)) as connection:
            row = connection.execute("SELECT * FROM recovery_headers_v1").fetchone()
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "INSERT OR REPLACE INTO recovery_headers_v1 VALUES (?, ?, ?)", row
                )
            with self.assertRaises(sqlite3.IntegrityError):
                connection.execute(
                    "UPDATE recovery_headers_v1 SET checksum = ?", ("0" * 64,)
                )

    def test_capacity_and_event_limits(self):
        with patch("app.recovery_store.MAX_EVENTS_PER_EXPERIMENT", 1):
            with self.assertRaises(RecoveryStoreError):
                self.append()
        with patch("app.recovery_store.MAX_RECOVERY_EXPERIMENTS", 1):
            with self.assertRaisesRegex(
                RecoveryStoreError, "recovery_capacity_exceeded"
            ):
                self.store.create(
                    self.fixture.header.model_copy(
                        update={
                            "experiment_id": uuid4(),
                        }
                    ),
                    uuid4(),
                )

    def test_concurrent_append_has_one_winner_and_one_stale_submission(self):
        other = RecoveryJournalStore(
            SnapshotStore(self.path), clock=lambda: self.fixture.now
        )

        def submit(store):
            try:
                return self.append(store=store).kind
            except RecoveryStoreError as error:
                return error.code

        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(submit, (self.store, other)))
        self.assertCountEqual(results, ["mutation_intended", "stale_recovery_position"])
        self.assertEqual(len(self.get().events), 2)

    def test_restart_discovery_identifies_unresolved_operations(self):
        self.append()
        reopened = RecoveryJournalStore(SnapshotStore(self.path))
        summary = reopened.list_unfinished().experiments[0]
        self.assertEqual(summary.experiment, self.fixture.header)
        self.assertEqual(summary.last_position, 2)
        self.assertTrue(summary.requires_recovery)
        self.assertEqual(
            summary.unresolved_operation_ids, (self.fixture.intent.operation_id,)
        )

    def test_pagination_scans_cancelled_entries_and_terminates(self):
        self.append("experiment_cancelled")
        for number in (2, 1, 3):
            header = self.fixture.header.model_copy(
                update={
                    "experiment_id": UUID(int=number),
                }
            )
            self.store.create(header, uuid4())
            if number != 3:
                self.store.append(
                    header.experiment_id,
                    uuid4(),
                    "experiment_cancelled",
                    expected_scope=header.scope,
                    expected_target_id=header.target_id,
                    expected_last_position=1,
                )
        first = self.store.list_unfinished(limit=1)
        self.assertEqual(first.experiments, ())
        self.assertEqual(first.next_after, UUID(int=1))
        second = self.store.list_unfinished(
            limit=1, after_experiment_id=first.next_after
        )
        self.assertEqual(second.experiments, ())
        self.assertEqual(second.next_after, UUID(int=2))
        third = self.store.list_unfinished(
            limit=1, after_experiment_id=second.next_after
        )
        self.assertEqual(third.experiments[0].experiment.experiment_id, UUID(int=3))
        self.assertFalse(third.experiments[0].requires_recovery)
        last = self.store.list_unfinished(limit=1, after_experiment_id=third.next_after)
        self.assertEqual(last.experiments, ())
        self.assertIsNone(last.next_after)

    def test_discovery_rejects_invalid_paging_and_corrupt_reservations(self):
        for arguments in (
            {"limit": True},
            {"limit": 0},
            {"limit": 51},
            {"after_experiment_id": "invalid"},
        ):
            with self.assertRaises(RecoveryStoreError):
                self.store.list_unfinished(**arguments)
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("DELETE FROM recovery_reservations_v1")
        with self.assertRaisesRegex(RecoveryStoreError, "invalid_recovery_reservation"):
            self.store.list_unfinished()
