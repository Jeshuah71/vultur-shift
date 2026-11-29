"""Private durable identity metadata and typed SDK-result projection contracts."""

import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError

from app.experiment_lab import ControlledExperimentLab
from app.experiment_manifests import IntelligenceError, IntelligenceStore
from app.scenario_identities import IdentityEvaluation
from app.sdk_observations import SdkFeatureBinding, capture_sdk_observation
from app.snapshot_store import SnapshotStore
from app.target_identity import IdentityWitness, TargetEnrollment, TargetIdentityCatalog


class FinalInfrastructureTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.directory = Path(tmp.name)
        self.lab = ControlledExperimentLab(self.directory)
        self.catalog = TargetIdentityCatalog(self.lab.intelligence)
        self.enrollment = TargetEnrollment(
            target_id=self.lab.target.id,
            incarnation_id=uuid4(),
            scope=self.lab.scope,
            target=self.lab.target,
            fixture_fingerprint="f" * 64,
        )
        self.catalog.enroll(self.enrollment)

    def witness(self, challenge, **changes):
        fields = dict(
            nonce=challenge.nonce,
            target_id=self.enrollment.target_id,
            incarnation_id=self.enrollment.incarnation_id,
            scope=self.lab.scope,
            registration_fingerprint=self.enrollment.registration_fingerprint,
            fixture_fingerprint=self.enrollment.fixture_fingerprint,
            observed_at=datetime.now(timezone.utc),
        )
        fields.update(changes)
        return IdentityWitness(**fields)

    def test_enrollment_survives_reopen_without_rebinding_or_grant(self):
        reopened = TargetIdentityCatalog(
            IntelligenceStore(SnapshotStore(self.directory / "experiments.sqlite3"))
        )
        self.assertEqual(reopened.get(self.lab.target.id), self.enrollment)
        result = reopened.verify(self.lab.target.id, self.witness)
        self.assertFalse(result.write_authorized)
        self.assertFalse(result.binding_installed)

    def test_replaced_incarnation_url_alias_or_fixture_refused(self):
        for changes in (
            {"incarnation_id": uuid4()},
            {"target_id": uuid4()},
            {"registration_fingerprint": "a" * 64},
            {"fixture_fingerprint": "b" * 64},
            {"scope": self.lab.scope.model_copy(update={"environment_id": 99})},
        ):
            with self.assertRaises(ValueError):
                self.catalog.verify(
                    self.lab.target.id,
                    lambda challenge: self.witness(challenge, **changes),
                )

    def test_stale_or_replayed_witness_rejected(self):
        for changes in (
            {"nonce": uuid4()},
            {"observed_at": datetime.now(timezone.utc) - timedelta(minutes=1)},
        ):
            with self.assertRaises(ValueError):
                self.catalog.verify(
                    self.lab.target.id,
                    lambda challenge: self.witness(challenge, **changes),
                )

    def test_conflicting_enrollment_immutable(self):
        with self.assertRaises(IntelligenceError):
            self.catalog.enroll(
                self.enrollment.model_copy(update={"incarnation_id": uuid4()})
            )
        self.assertEqual(self.catalog.get(self.lab.target.id), self.enrollment)

    def test_nil_and_unsafe_registration_rejected(self):
        from uuid import UUID

        for update in ({"target_id": UUID(int=0)}, {"incarnation_id": UUID(int=0)}):
            with self.assertRaises(ValidationError):
                TargetEnrollment.model_validate(
                    self.enrollment.model_copy(update=update)
                )
        registration = self.lab.target.registration.model_copy(
            update={"base_url": "http://evil"}
        )
        target = self.lab.target.model_copy(update={"registration": registration})
        with self.assertRaises(ValidationError):
            TargetEnrollment.model_validate(
                self.enrollment.model_copy(update={"target": target})
            )

    def capture(self, values, **kwargs):
        class Flags:
            def is_feature_enabled(self, name):
                return True

            def get_feature_value(self, name):
                return values[name]

        defaults = dict(
            target_id=self.lab.target.id,
            scope_fingerprint="a" * 64,
            definition_fingerprint="b" * 64,
        )
        defaults.update(kwargs)
        return capture_sdk_observation(
            Flags(),
            tuple(
                SdkFeatureBinding(feature_id=i, name=name)
                for i, name in enumerate(values, 1)
            ),
            **defaults,
        )

    def test_sdk_supported_types_redacted_and_deterministic(self):
        values = {
            "boolean": True,
            "integer": 1,
            "string": "private-value",
            "nullable": None,
        }
        result = self.capture(values)
        self.assertEqual(result, self.capture(values))
        self.assertEqual(
            [f.kind for f in result.features], ["boolean", "integer", "string", "null"]
        )
        self.assertNotIn("private-value", result.model_dump_json())
        self.assertFalse(result.sdk_live_verified)
        self.assertNotEqual(
            self.capture({"value": True}).configuration_fingerprint,
            self.capture({"value": 1}).configuration_fingerprint,
        )

    def test_sdk_unsupported_values_and_oversize_rejected(self):
        for value in (1.5, {"nested": 1}, [1], "x" * 4097, 1 << 63):
            with self.assertRaises(ValueError):
                self.capture({"value": value})

    def test_identity_projection_requires_explicit_cohort_definition(self):
        context = IdentityEvaluation(cohort_id="premium")
        with self.assertRaises(ValueError):
            self.capture({"value": 1}, context=context)
        result = self.capture(
            {"value": 1}, context=context, cohort_fingerprint="c" * 64
        )
        self.assertEqual(result.context, context)
        self.assertEqual(result.segment_membership, "not_provided_by_flag_result")
        self.assertEqual(
            result.multivariate_allocation, "effective_value_only_not_allocation_proof"
        )

    def test_binding_identity_and_budgets_enforced(self):
        with self.assertRaises(ValueError):
            self.capture({f"value{i}": i for i in range(11)})

        class Failing:
            def is_feature_enabled(self, name):
                raise ValueError("private-key")

        with self.assertRaisesRegex(ValueError, "invalid_or_unavailable_sdk_result"):
            capture_sdk_observation(
                Failing(),
                (SdkFeatureBinding(feature_id=1, name="flag"),),
                target_id=self.lab.target.id,
                scope_fingerprint="a" * 64,
                definition_fingerprint="b" * 64,
            )

    def test_scope_bypass_and_falsey_invalid_sdk_context_rejected(self):
        invalid_scope = self.lab.scope.model_copy(
            update={"instance_url": "http://evil"}
        )
        with self.assertRaises(ValidationError):
            TargetEnrollment.model_validate(
                self.enrollment.model_copy(update={"scope": invalid_scope})
            )
        for context in ({}, "", False, 0, []):
            with self.assertRaises(ValueError):
                self.capture({"value": 1}, context=context)

    def test_identity_probe_failures_are_redacted(self):
        def unavailable(challenge):
            raise RuntimeError("private upstream detail")

        with self.assertRaisesRegex(ValueError, "^target_identity_unavailable$"):
            self.catalog.verify(self.lab.target.id, unavailable)
