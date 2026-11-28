"""Controlled F30 capture with real private temporary recovery storage."""

import sqlite3
import unittest
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

import test_controlled_bank_adapter as bank_tests

from app.controlled_snapshot_capture import ControlledSnapshotCapture
from app.snapshot_capture import SnapshotCaptureError
from app.snapshot_models import SnapshotValue
from app.snapshot_serialization import serialize_snapshot
from app.snapshot_store import SnapshotStore


class ControlledSnapshotCaptureTests(unittest.TestCase):
    def setUp(self):
        # Reuse the established real Bank fixture without inheriting its tests.
        self.bank = bank_tests.ControlledBankAdapterTests()
        self.addCleanup(self.bank.doCleanups)
        self.bank.setUp()
        self.path = Path(self.bank.store.path).with_name("recovery.sqlite3")
        self.store = SnapshotStore(self.path)
        self.capture = ControlledSnapshotCapture(self.store, self.bank.adapter)

    def run_capture(self, selection=(2, 1), **updates):
        return self.capture.capture(
            updates.get("scope", self.bank.scope),
            updates.get("target_id", self.bank.target.target_id),
            selection,
        )

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(SnapshotCaptureError) as caught:
            function(*args, **kwargs)
        self.assertEqual(str(caught.exception), code)

    def count(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute(
                "SELECT COUNT(*) FROM configuration_snapshots_v1"
            ).fetchone()[0]

    def test_persisted_originals_canonical_fresh_and_not_bank_mutation(self):
        self.bank.adapter.apply_change(
            self.bank.scope, self.bank.target.target_id, self.bank.change()
        )
        before = self.bank.store.observe()
        snapshot = self.run_capture()
        self.assertEqual(tuple(f.feature_id for f in snapshot.features), (1, 2))
        self.assertTrue(snapshot.features[0].enabled)
        reopened = SnapshotStore(self.path).get(
            snapshot.snapshot_id,
            expected_scope=self.bank.scope,
            expected_target_id=self.bank.target.target_id,
        )
        self.assertEqual(serialize_snapshot(snapshot), serialize_snapshot(reopened))
        self.assertEqual(self.bank.store.observe(), before)
        self.assertEqual(snapshot.restoration_contract, "unverified")
        self.assertEqual(snapshot.consistency, "non_atomic_read")
        self.assertEqual(self.count(), 1)

    def test_invalid_selection_and_context_do_not_save(self):
        for selection in ((), (1, 1), (True,), [1], iter([1]), tuple(range(1, 12))):
            self.assert_code("invalid_capture_selection", self.run_capture, selection)
        self.assert_code(
            "invalid_capture_selection", self.run_capture, target_id=UUID(int=0)
        )
        self.assert_code("snapshot_read_failed", self.run_capture, target_id=uuid4())
        self.assert_code(
            "snapshot_read_failed",
            self.run_capture,
            scope=self.bank.scope.model_copy(update={"environment_id": 2}),
        )
        self.assertEqual(self.count(), 0)

    def test_stale_wrong_target_scope_or_selection_rejected(self):
        observation = self.bank.adapter.read(
            self.bank.scope, self.bank.target.target_id, (1, 2)
        )
        for update in (
            {"observed_at": datetime.now(timezone.utc) - timedelta(days=1)},
            {"target_id": uuid4()},
            {"scope": self.bank.scope.model_copy(update={"environment_id": 2})},
            {"features": observation.features[:1]},
        ):
            with patch.object(
                self.bank.adapter,
                "read",
                return_value=observation.model_copy(update=update),
            ):
                self.assert_code("invalid_captured_snapshot", self.run_capture)
        self.assertEqual(self.count(), 0)

    def test_unsupported_remote_value_and_bypass_boolean_rejected(self):
        observation = self.bank.adapter.read(
            self.bank.scope, self.bank.target.target_id, (1, 2)
        )
        for feature in (
            observation.features[0].model_copy(
                update={"remote_value": SnapshotValue(kind="integer", value=1)}
            ),
            observation.features[0].model_copy(update={"enabled": 1}),
        ):
            modified = observation.model_copy(
                update={"features": (feature, observation.features[1])}
            )
            with patch.object(self.bank.adapter, "read", return_value=modified):
                self.assert_code("invalid_captured_snapshot", self.run_capture)
        self.assertEqual(self.count(), 0)

    def test_read_errors_are_fixed_and_prevent_save(self):
        with patch.object(
            self.bank.adapter, "read", side_effect=RuntimeError("private detail")
        ):
            self.assert_code("snapshot_read_failed", self.run_capture)
        self.assertEqual(self.count(), 0)

    def test_save_and_readback_failures_are_not_success(self):
        with patch.object(self.store, "save", side_effect=RuntimeError("private path")):
            self.assert_code("snapshot_persistence_failed", self.run_capture)
        self.assertEqual(self.count(), 0)
        with patch.object(
            self.store, "get", side_effect=RuntimeError("readback failure")
        ):
            self.assert_code("snapshot_persistence_failed", self.run_capture)
        # The saved original is deliberately retained after failed readback.
        self.assertEqual(self.count(), 1)

    def test_different_valid_readback_record_is_rejected(self):
        original_get = self.store.get

        def different(*args, **kwargs):
            return original_get(*args, **kwargs).model_copy(
                update={"snapshot_id": uuid4()}
            )

        with patch.object(self.store, "get", side_effect=different):
            self.assert_code("snapshot_persistence_failed", self.run_capture)
        self.assertEqual(self.count(), 1)

    def test_dependencies_and_clock_are_validated(self):
        self.assert_code(
            "invalid_capture_dependencies",
            ControlledSnapshotCapture,
            object(),
            self.bank.adapter,
        )
        for clock in (lambda: None, lambda: datetime(2026, 1, 1)):
            capture = ControlledSnapshotCapture(
                self.store, self.bank.adapter, clock=clock
            )
            self.assert_code(
                "invalid_capture_timestamp",
                capture.capture,
                self.bank.scope,
                self.bank.target.target_id,
                (1,),
            )
        self.assertEqual(self.count(), 0)


if __name__ == "__main__":
    unittest.main()
