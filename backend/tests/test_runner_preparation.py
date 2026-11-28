"""Prepare actual recovery journals without external configuration effects."""

import unittest
from dataclasses import replace
from unittest.mock import patch
from uuid import uuid4

import test_controlled_snapshot_capture as capture_tests

from app.recovery_store import RecoveryJournalStore
from app.runner_contracts import RunnerContext
from app.runner_preparation import RunnerPreparationError, prepare_run
from app.scenario_bank_fixtures import build_bank_scenarios
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum
from app.snapshot_store import SnapshotStore
from app.target_registry import TargetRegistry


class RunnerPreparationTests(unittest.TestCase):
    def setUp(self):
        self.fixture = capture_tests.ControlledSnapshotCaptureTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.bank = self.fixture.bank
        self.snapshots = self.fixture.store
        self.journal = RecoveryJournalStore(self.snapshots)
        scenario = build_bank_scenarios(
            self.bank.registry.get(self.bank.target.target_id),
            {flag.name: flag.feature_id for flag in self.bank.flags},
        )[0]
        self.context = RunnerContext(
            experiment_id=uuid4(), scope=self.bank.scope, scenario=scenario
        )
        self.snapshot = self.fixture.run_capture(tuple(range(1, 7)))

    def prepare(self, context=None, snapshot=None, **updates):
        return prepare_run(
            self.context if context is None else context,
            self.snapshot if snapshot is None else snapshot,
            **(
                dict(
                    snapshots=self.snapshots,
                    journal=self.journal,
                    registry=self.bank.registry,
                )
                | updates
            ),
        )

    def assert_code(self, code, function, *args, **kwargs):
        with self.assertRaises(RunnerPreparationError) as caught:
            function(*args, **kwargs)
        self.assertEqual(str(caught.exception), code)

    def test_prepare_complete_durable_history_without_bank_changes(self):
        before = self.bank.store.observe()
        history = self.prepare()
        self.assertEqual(history.view.lifecycle, "prepared")
        self.assertEqual(history.view.last_position, 1)
        self.assertEqual(history.events[0].kind, "experiment_prepared")
        self.assertEqual(
            history.experiment.snapshot_checksum,
            snapshot_checksum(serialize_snapshot(self.snapshot)),
        )
        reopened = RecoveryJournalStore(SnapshotStore(self.fixture.path))
        persisted = reopened.get(
            self.context.experiment_id,
            expected_scope=self.bank.scope,
            expected_target_id=self.bank.target.target_id,
        )
        self.assertEqual(history, persisted)
        self.assertEqual(self.bank.store.observe(), before)

    def test_duplicate_and_competing_experiments_do_not_replace_history(self):
        original = self.prepare()
        self.assert_code("journal_preparation_failed", self.prepare)
        other = self.context.model_copy(update={"experiment_id": uuid4()})
        self.assert_code("journal_preparation_failed", self.prepare, context=other)
        self.assertEqual(
            self.journal.get(
                self.context.experiment_id,
                expected_scope=self.bank.scope,
                expected_target_id=self.bank.target.target_id,
            ),
            original,
        )

    def test_wrong_registry_and_invalid_context_reject_before_create(self):
        with patch.object(self.journal, "create") as create:
            self.assert_code(
                "invalid_preparation_context", self.prepare, registry=TargetRegistry()
            )
            self.assert_code(
                "invalid_preparation_context",
                self.prepare,
                context=self.context.model_copy(update={"experiment_id": True}),
            )
        create.assert_not_called()

    def test_partial_unsaved_and_substituted_snapshots_reject(self):
        partial = self.fixture.run_capture((1,))
        modified = self.snapshot.model_copy(
            update={
                "features": (
                    self.snapshot.features[0].model_copy(update={"enabled": True}),
                    *self.snapshot.features[1:],
                )
            }
        )
        with patch.object(self.journal, "create") as create:
            for snapshot in (
                partial,
                modified,
                self.snapshot.model_copy(update={"snapshot_id": uuid4()}),
            ):
                self.assert_code(
                    "invalid_preparation_snapshot", self.prepare, snapshot=snapshot
                )
        create.assert_not_called()

    def test_mismatched_scope_and_dependencies_reject(self):
        context = self.context.model_copy(
            update={"scope": self.bank.scope.model_copy(update={"environment_id": 2})}
        )
        self.assert_code("invalid_preparation_snapshot", self.prepare, context=context)
        other_store = SnapshotStore(self.fixture.path.with_name("other.sqlite3"))
        self.assert_code(
            "invalid_preparation_dependencies", self.prepare, snapshots=other_store
        )

    def test_failed_readback_retains_committed_reservation(self):
        with patch.object(
            self.journal, "get", side_effect=RuntimeError("private details")
        ):
            self.assert_code("journal_preparation_failed", self.prepare)
        history = self.journal.get(
            self.context.experiment_id,
            expected_scope=self.bank.scope,
            expected_target_id=self.bank.target.target_id,
        )
        self.assertEqual(history.view.lifecycle, "prepared")
        other = self.context.model_copy(update={"experiment_id": uuid4()})
        self.assert_code("journal_preparation_failed", self.prepare, context=other)

    def test_inconsistent_readback_is_rejected_without_removing_history(self):
        original_get = self.journal.get

        def inconsistent(*args, **kwargs):
            return replace(original_get(*args, **kwargs), events=())

        with patch.object(self.journal, "get", side_effect=inconsistent):
            self.assert_code("journal_preparation_failed", self.prepare)
        self.assertEqual(
            len(
                original_get(
                    self.context.experiment_id,
                    expected_scope=self.bank.scope,
                    expected_target_id=self.bank.target.target_id,
                ).events
            ),
            1,
        )


if __name__ == "__main__":
    unittest.main()
