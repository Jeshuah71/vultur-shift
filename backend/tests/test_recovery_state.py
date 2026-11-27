"""Pure recovery-history validation; no database or network required."""

import unittest
from datetime import datetime, timezone
from unittest.mock import patch
from uuid import uuid4

from app.recovery_events import JournalEvent
from app.recovery_models import MutationIntent, RecoveryExperiment
from app.recovery_state import RecoveryStateError, replay_recovery, value_digest
from app.safety_models import EnvironmentScope
from app.snapshot_models import ConfigurationSnapshot, FeatureSnapshot, SnapshotValue
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum


class RecoveryStateTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 11, 26, 12, tzinfo=timezone.utc)
        self.snapshot = ConfigurationSnapshot(
            snapshot_id=uuid4(),
            scope=EnvironmentScope(
                instance_id=uuid4(),
                instance_url="http://localhost:8000",
                project_id=101,
                environment_id=202,
            ),
            target_id=uuid4(),
            capture_started_at=self.now,
            capture_completed_at=self.now,
            features=(
                FeatureSnapshot(
                    feature_id=1,
                    feature_state_id=11,
                    enabled=False,
                    remote_value=SnapshotValue(kind="integer", value=5),
                ),
            ),
        )
        self.header = RecoveryExperiment(
            experiment_id=uuid4(),
            scope=self.snapshot.scope,
            target_id=self.snapshot.target_id,
            snapshot_id=self.snapshot.snapshot_id,
            snapshot_checksum=snapshot_checksum(serialize_snapshot(self.snapshot)),
            created_at=self.now,
        )
        self.before = value_digest(SnapshotValue(kind="boolean", value=False))
        self.after = value_digest(SnapshotValue(kind="boolean", value=True))
        self.intent = MutationIntent(
            operation_id=uuid4(),
            feature_id=1,
            feature_state_id=11,
            field_name="enabled",
            expected_before_digest=self.before,
            intended_after_digest=self.after,
        )

    def event(self, kind, position, **fields):
        return JournalEvent(
            event_id=uuid4(),
            experiment_id=self.header.experiment_id,
            position=position,
            recorded_at=self.now,
            kind=kind,
            **fields,
        )

    def history(self):
        return (
            self.event("experiment_prepared", 1),
            self.event("mutation_intended", 2, intent=self.intent),
            self.event("mutation_attempted", 3, operation_id=self.intent.operation_id),
        )

    def replay(self, events):
        return replay_recovery(self.header, self.snapshot, events)

    def test_prepared_cancelled_and_interrupted_prefixes(self):
        events = self.history()
        self.assertEqual(self.replay(events[:1]).lifecycle, "prepared")
        self.assertFalse(self.replay(events[:1]).requires_recovery)
        for prefix in (events[:2], events):
            view = self.replay(prefix)
            self.assertTrue(view.requires_recovery)
            self.assertEqual(view.unresolved_operation_ids, (self.intent.operation_id,))
        cancelled = events[:1] + (self.event("experiment_cancelled", 2),)
        self.assertEqual(self.replay(cancelled).lifecycle, "cancelled")

    def test_confirmation_is_not_restoration(self):
        events = self.history() + (
            self.event(
                "mutation_confirmed",
                4,
                operation_id=self.intent.operation_id,
                observed_digest=self.after,
            ),
        )
        view = self.replay(events)
        self.assertTrue(view.requires_recovery)
        self.assertEqual(view.unresolved_operation_ids, ())
        self.assertEqual(view.operations[0].status, "confirmed")
        self.assertEqual(view, self.replay(events))

    def test_failed_and_unknown_outcomes_remain_recovery_obligations(self):
        for kind, reason in (
            ("mutation_failed", "external_failure"),
            ("mutation_unknown", "outcome_unknown"),
        ):
            events = self.history() + (
                self.event(
                    kind,
                    4,
                    operation_id=self.intent.operation_id,
                    reason=reason,
                ),
            )
            self.assertEqual(self.replay(events).lifecycle, "recovery_required")
            manual = events + (
                self.event("manual_required", 5, reason="operator_required"),
            )
            self.assertEqual(self.replay(manual).lifecycle, "manual_required")
            self.assertTrue(self.replay(manual).requires_recovery)

    def test_invalid_operation_order_and_unresolved_concurrency(self):
        prepared, intended, attempted = self.history()
        confirmation = self.event(
            "mutation_confirmed",
            3,
            operation_id=self.intent.operation_id,
            observed_digest=self.after,
        )
        other = self.intent.model_copy(update={"operation_id": uuid4()})
        for events in (
            (prepared, confirmation.model_copy(update={"position": 2})),
            (prepared, intended, confirmation),
            (prepared, intended, self.event("mutation_intended", 3, intent=other)),
            (prepared, intended, self.event("experiment_cancelled", 3)),
            (
                prepared,
                intended,
                attempted,
                attempted.model_copy(update={"position": 4}),
            ),
        ):
            with self.assertRaises(RecoveryStateError):
                self.replay(events)

    def test_snapshot_and_operation_binding_and_value_conflicts(self):
        for updates in (
            {"snapshot_id": uuid4()},
            {"target_id": uuid4()},
            {"snapshot_checksum": "0" * 64},
        ):
            with self.assertRaises(RecoveryStateError):
                replay_recovery(
                    self.header.model_copy(update=updates),
                    self.snapshot,
                    self.history(),
                )
        for updates in (
            {"feature_id": 2},
            {"feature_state_id": 12},
            {"expected_before_digest": self.after},
        ):
            events = self.history()[:1] + (
                self.event(
                    "mutation_intended",
                    2,
                    intent=self.intent.model_copy(update=updates),
                ),
            )
            with self.assertRaises(RecoveryStateError):
                self.replay(events)

    def test_confirmed_value_chain_and_wrong_observation(self):
        events = self.history()
        with self.assertRaises(RecoveryStateError):
            self.replay(
                events
                + (
                    self.event(
                        "mutation_confirmed",
                        4,
                        operation_id=self.intent.operation_id,
                        observed_digest=self.before,
                    ),
                )
            )
        confirmed = events + (
            self.event(
                "mutation_confirmed",
                4,
                operation_id=self.intent.operation_id,
                observed_digest=self.after,
            ),
        )
        next_intent = self.intent.model_copy(
            update={
                "operation_id": uuid4(),
                "expected_before_digest": self.after,
                "intended_after_digest": self.before,
            }
        )
        self.assertEqual(
            len(
                self.replay(
                    confirmed
                    + (
                        self.event(
                            "mutation_intended",
                            5,
                            intent=next_intent,
                        ),
                    )
                ).operations
            ),
            2,
        )

    def test_history_order_identity_and_terminal_states(self):
        events = self.history()
        for modified in (
            events[1].model_copy(update={"position": 3}),
            events[1].model_copy(update={"experiment_id": uuid4()}),
            events[1].model_copy(update={"event_id": events[0].event_id}),
        ):
            with self.assertRaises(RecoveryStateError):
                self.replay((events[0], modified))
        terminal = (
            events[0],
            self.event("recovery_conflict", 2, reason="configuration_conflict"),
        )
        with self.assertRaises(RecoveryStateError):
            self.replay(terminal + (self.event("recovery_requested", 3),))

    def test_resource_limits_before_unbounded_replay(self):
        with self.assertRaises(RecoveryStateError):
            self.replay(self.history()[:1] * 257)
        with patch("app.recovery_state.MAX_OPERATIONS_PER_EXPERIMENT", 0):
            with self.assertRaises(RecoveryStateError):
                self.replay(self.history()[:2])
        with patch("app.recovery_state.MAX_EVENTS_PER_EXPERIMENT", 5):
            with self.assertRaises(RecoveryStateError):
                self.replay(self.history()[:2])

    def test_value_fingerprints_preserve_types(self):
        self.assertNotEqual(
            value_digest(SnapshotValue(kind="boolean", value=True)),
            value_digest(SnapshotValue(kind="integer", value=1)),
        )
