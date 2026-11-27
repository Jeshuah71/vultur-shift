"""Pure restoration differences and conflict rejection."""

import unittest
from uuid import uuid4

import test_recovery_state as fixtures

from app.restoration_contracts import RestorationObservation
from app.restoration_planner import RestorationPlanError, plan_restoration
from app.snapshot_models import SnapshotValue


class RestorationPlannerTests(unittest.TestCase):
    def setUp(self):
        self.fixture = fixtures.RecoveryStateTests()
        self.fixture.setUp()

    def observation(self, **changes):
        feature = self.fixture.snapshot.features[0].model_copy(update=changes)
        return RestorationObservation(
            scope=self.fixture.snapshot.scope,
            target_id=self.fixture.snapshot.target_id,
            observed_at=self.fixture.now,
            features=(feature,),
        )

    def plan(self, observation):
        return plan_restoration(
            self.fixture.snapshot,
            self.fixture.header,
            self.fixture.history(),
            observation,
        )

    def test_explicit_desired_value_and_determinism(self):
        observed = self.observation(enabled=True)
        changes = self.plan(observed)
        self.assertEqual(changes, self.plan(observed))
        self.assertEqual(len(changes), 1)
        self.assertIs(changes[0].expected_current.value, True)
        self.assertIs(changes[0].desired_original.value, False)

    def test_already_original_needs_no_changes(self):
        self.assertEqual(self.plan(self.observation()), ())

    def test_unrelated_configuration_changes_are_not_overwritten(self):
        observed = self.observation(
            remote_value=SnapshotValue(kind="integer", value=99)
        )
        with self.assertRaisesRegex(RestorationPlanError, "configuration_conflict"):
            self.plan(observed)

    def test_context_and_feature_state_mismatches_rejected(self):
        observed = self.observation()
        for changes in ({"target_id": uuid4()}, {"features": ()}):
            with self.assertRaises(RestorationPlanError):
                self.plan(observed.model_copy(update=changes))
        with self.assertRaises(RestorationPlanError):
            self.plan(self.observation(feature_state_id=999))
