"""Restoration orchestration uses synthetic state and temporary databases only."""

import sqlite3
import unittest
from contextlib import closing
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

import test_recovery_state as fixtures

from app.compatibility_models import CapabilityResult, CompatibilityReport
from app.config import Settings
from app.recovery_models import MutationIntent
from app.recovery_state import value_digest
from app.recovery_store import RecoveryJournalStore
from app.restoration_contracts import RestorationAdapterError, RestorationObservation
from app.restoration_service import RestorationService
from app.safety_guard import EnvironmentSafetyGuard
from app.safety_models import EnvironmentAuthorization, SafetyDecision
from app.safety_policy import ClassifiedEnvironment, InstanceBinding, SafetyPolicy
from app.snapshot_models import SnapshotValue
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum
from app.snapshot_store import SnapshotStore
from app.target_registry import TargetRegistry
from app.targets import ObservationContract, ResetContract, TargetRegistration


class MemoryAdapter:
    def __init__(self, owner):
        self.owner = owner
        self.features = owner.snapshot.features
        self.reads = 0
        self.writes = 0
        self.mode = "normal"
        self.fail_field = None
        self.fail_reads = False
        self.before_read = None

    def read(self, scope, target_id, feature_ids):
        self.reads += 1
        if self.before_read is not None:
            self.before_read()
        if self.fail_reads:
            raise RestorationAdapterError("adapter_unavailable")
        return RestorationObservation(
            scope=scope,
            target_id=target_id,
            observed_at=self.owner.now,
            features=self.features,
        )

    def compare_and_set(self, scope, target_id, change):
        # Independently inspect durable progress at the external boundary.
        history = self.owner.history()
        self.owner.assertEqual(history.events[-1].kind, "restoration_attempted")
        feature = self.features[0]
        actual = (
            SnapshotValue(kind="boolean", value=feature.enabled)
            if change.field_name == "enabled"
            else feature.remote_value
        )
        if actual != change.expected_current:
            raise RestorationAdapterError("configuration_conflict")
        self.writes += 1
        mode = self.mode if self.fail_field in (None, change.field_name) else "normal"
        if mode == "unsupported":
            raise RestorationAdapterError("conditional_write_unsupported")
        if mode in {"never_applied", "not_applied_once"}:
            if mode == "not_applied_once":
                self.mode = "normal"
            raise RestorationAdapterError("outcome_unknown")
        if mode == "ack_without_change":
            return
        update = (
            {"enabled": change.desired_original.value}
            if change.field_name == "enabled"
            else {"remote_value": change.desired_original}
        )
        self.features = (feature.model_copy(update=update),)
        if mode == "lost_response":
            raise RestorationAdapterError("outcome_unknown")
        if mode == "interrupt_after_apply":
            raise KeyboardInterrupt("Synthetic process interruption")
        if mode == "read_failure_after_apply":
            self.fail_reads = True


class RestorationServiceTests(unittest.TestCase):
    def setUp(self):
        blocker = patch("httpx.Client.send", side_effect=AssertionError("No live HTTP"))
        blocker.start()
        self.addCleanup(blocker.stop)
        probe = patch("app.safety_guard.check_compatibility", side_effect=self.report)
        probe.start()
        self.addCleanup(probe.stop)
        self.build()

    def report(self, settings, registry, project_id, environment_id, *, target_id):
        capabilities = [
            CapabilityResult(
                capability=name, status="verified", reason="read_succeeded"
            )
            for name in (
                "connection",
                "projects_read",
                "environments_read",
                "feature_states_read",
            )
        ]
        capabilities.append(
            CapabilityResult(
                capability="target_registration",
                status="verified",
                reason="declaration_registered",
            )
        )
        capabilities.extend(
            CapabilityResult(
                capability=name, status="untested", reason="not_probed_read_only"
            )
            for name in (
                "configuration_write",
                "target_observation",
                "target_reset",
            )
        )
        return CompatibilityReport(
            project_id=project_id,
            environment_id=environment_id,
            target_id=target_id,
            read_status="verified",
            capabilities=tuple(capabilities),
        )

    def build(self, original_value=None):
        fixture = fixtures.RecoveryStateTests()
        fixture.setUp()
        self.now = fixture.now
        self.registry = TargetRegistry()
        self.target = self.registry.register(
            TargetRegistration(
                name="Synthetic target",
                base_url="http://localhost:8003",
                reset=ResetContract(path="/reset"),
                observation=ObservationContract(path="/observe"),
            )
        )
        feature = fixture.snapshot.features[0]
        if original_value is not None:
            feature = feature.model_copy(update={"remote_value": original_value})
        self.snapshot = fixture.snapshot.model_copy(
            update={
                "target_id": self.target.id,
                "features": (feature,),
            }
        )
        self.header = fixture.header.model_copy(
            update={
                "target_id": self.target.id,
                "snapshot_checksum": snapshot_checksum(
                    serialize_snapshot(self.snapshot)
                ),
            }
        )
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "restoration.sqlite3"
        self.snapshots = SnapshotStore(self.path)
        self.snapshots.save(self.snapshot)
        self.journal = RecoveryJournalStore(self.snapshots, clock=lambda: self.now)
        self.journal.create(self.header, uuid4())
        revision = uuid4()
        policy = SafetyPolicy(
            revision=revision,
            instance=InstanceBinding(
                instance_id=self.snapshot.scope.instance_id,
                instance_url=self.snapshot.scope.instance_url,
            ),
            own_control_project_id=999,
            environments=(
                ClassifiedEnvironment(scope=self.snapshot.scope, role="disposable"),
            ),
            authorizations=(
                EnvironmentAuthorization(
                    scope=self.snapshot.scope,
                    target_id=self.target.id,
                    policy_revision=revision,
                    issued_at=self.now,
                    expires_at=self.now + timedelta(minutes=5),
                ),
            ),
        )
        self.guard = EnvironmentSafetyGuard(
            policy, self.registry, clock=lambda: self.now
        )
        self.settings = Settings()
        self.adapter = MemoryAdapter(self)
        self.service = self.new_service()
        self.record_change("enabled", SnapshotValue(kind="boolean", value=True))

    def new_service(self, registry=None, guard=None):
        return RestorationService(
            self.snapshots,
            self.journal,
            registry or self.registry,
            guard or self.guard,
            self.adapter,
            clock=lambda: self.now,
        )

    def selectors(self):
        return dict(
            expected_scope=self.snapshot.scope, expected_target_id=self.target.id
        )

    def history(self):
        return self.journal.get(self.header.experiment_id, **self.selectors())

    def append(self, kind, **fields):
        return self.journal.append(
            self.header.experiment_id,
            uuid4(),
            kind,
            expected_last_position=self.history().view.last_position,
            **self.selectors(),
            **fields,
        )

    def record_change(self, field_name, desired):
        feature = self.adapter.features[0]
        before = (
            SnapshotValue(kind="boolean", value=feature.enabled)
            if field_name == "enabled"
            else feature.remote_value
        )
        intent = MutationIntent(
            operation_id=uuid4(),
            feature_id=1,
            feature_state_id=11,
            field_name=field_name,
            expected_before_digest=value_digest(before),
            intended_after_digest=value_digest(desired),
        )
        self.append("mutation_intended", intent=intent)
        self.append("mutation_attempted", operation_id=intent.operation_id)
        self.append(
            "mutation_confirmed",
            operation_id=intent.operation_id,
            observed_digest=intent.intended_after_digest,
        )
        update = (
            {"enabled": desired.value}
            if field_name == "enabled"
            else {"remote_value": desired}
        )
        self.adapter.features = (feature.model_copy(update=update),)

    def restore(self, service=None, **changes):
        arguments = dict(scope=self.snapshot.scope, target_id=self.target.id)
        arguments.update(changes)
        return (service or self.service).restore(
            self.settings, self.header.experiment_id, **arguments
        )

    def test_success_requires_readback_and_releases_reservation(self):
        result = self.restore()
        self.assertEqual(result.status, "verified")
        self.assertEqual(result.live_integration, "unverified")
        self.assertEqual(result.application_reset, "not_performed")
        self.assertEqual(self.adapter.writes, 1)
        self.assertGreater(self.adapter.reads, self.adapter.writes)
        self.assertEqual(self.adapter.features, self.snapshot.features)
        self.assertEqual(self.history().view.lifecycle, "restored")
        self.assertEqual(self.journal.list_unfinished().experiments, ())

    def test_already_original_and_repeated_recovery_never_toggle(self):
        self.adapter.features = self.snapshot.features
        self.assertEqual(self.restore().status, "verified")
        first_count = len(self.history().events)
        self.assertEqual(self.restore().status, "verified")
        self.assertEqual(self.adapter.writes, 0)
        self.assertEqual(len(self.history().events), first_count)

    def test_lost_response_reconciles_without_duplicate_write(self):
        self.adapter.mode = "lost_response"
        self.assertEqual(self.restore().status, "verified")
        self.assertEqual(self.adapter.writes, 1)
        kinds = [event.kind for event in self.history().events]
        self.assertIn("restoration_unknown", kinds)
        self.assertIn("restoration_confirmed", kinds)

    def test_nonapplied_request_reconciles_before_bounded_retry(self):
        self.adapter.mode = "not_applied_once"
        self.assertEqual(self.restore().status, "verified")
        self.assertEqual(self.adapter.writes, 2)
        self.assertEqual(self.history().view.restorations[0].attempts, 2)

    def test_acknowledgement_without_effect_is_not_success(self):
        self.adapter.mode = "ack_without_change"
        result = self.restore()
        self.assertEqual(
            (result.status, result.reason), ("manual_required", "retry_limit_exceeded")
        )
        self.assertEqual(self.adapter.writes, 2)
        self.assertTrue(self.history().view.requires_recovery)
        self.assertEqual(self.restore().status, "blocked")
        self.assertEqual(self.adapter.writes, 2)

    def test_interruption_after_apply_resumes_from_durable_attempt(self):
        self.adapter.mode = "interrupt_after_apply"
        with self.assertRaises(KeyboardInterrupt):
            self.restore()
        self.assertEqual(self.history().view.restorations[0].status, "attempted")
        self.adapter.mode = "normal"
        self.assertEqual(self.restore(self.new_service()).status, "verified")
        self.assertEqual(self.adapter.writes, 1)

    def test_read_failure_after_apply_retains_obligation_until_reconciliation(self):
        self.adapter.mode = "read_failure_after_apply"
        self.assertEqual(self.restore().status, "incomplete")
        self.assertTrue(self.history().view.requires_recovery)
        self.adapter.fail_reads = False
        self.adapter.mode = "normal"
        self.assertEqual(self.restore().status, "verified")
        self.assertEqual(self.adapter.writes, 1)

    def test_unauthorized_and_expired_scopes_never_reach_adapter(self):
        self.guard._policy = self.guard._policy.model_copy(
            update={"authorizations": ()}
        )
        self.assertEqual(self.restore().reason, "authorization_denied")
        self.assertEqual((self.adapter.reads, self.adapter.writes), (0, 0))

    def test_untrusted_target_after_restart_is_blocked(self):
        registry = TargetRegistry()
        guard = EnvironmentSafetyGuard(
            self.guard._policy, registry, clock=lambda: self.now
        )
        result = self.restore(self.new_service(registry, guard))
        self.assertEqual(
            (result.status, result.reason), ("blocked", "target_untrusted")
        )
        self.assertEqual(self.adapter.reads, 0)

    def test_mismatched_target_and_corrupt_snapshot_are_not_restored(self):
        self.assertEqual(self.restore(target_id=uuid4()).status, "incomplete")
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:
                connection.execute("DROP TRIGGER snapshot_v1_no_update")
                connection.execute(
                    "UPDATE configuration_snapshots_v1 SET payload = ?", (b"{}",)
                )
        self.assertEqual(self.restore().status, "incomplete")
        self.assertEqual(self.adapter.writes, 0)

    def test_unrelated_change_requires_manual_intervention(self):
        feature = self.adapter.features[0].model_copy(
            update={
                "remote_value": SnapshotValue(kind="integer", value=99),
            }
        )
        self.adapter.features = (feature,)
        result = self.restore()
        self.assertEqual(result.status, "manual_required")
        self.assertEqual(self.adapter.writes, 0)
        self.assertEqual(self.history().view.lifecycle, "manual_required")

    def test_partial_restoration_keeps_environment_reserved(self):
        self.record_change("remote_value", SnapshotValue(kind="integer", value=9))
        self.adapter.mode = "never_applied"
        self.adapter.fail_field = "remote_value"
        self.assertEqual(self.restore().status, "manual_required")
        self.assertFalse(self.adapter.features[0].enabled)
        self.assertEqual(self.adapter.features[0].remote_value.value, 9)
        self.assertTrue(self.history().view.requires_recovery)
        self.assertEqual(len(self.journal.list_unfinished().experiments), 1)

    def test_all_supported_original_remote_types_are_preserved(self):
        for original in (
            SnapshotValue(kind="boolean", value=True),
            SnapshotValue(kind="integer", value=5),
            SnapshotValue(kind="string", value="synthetic-original"),
            SnapshotValue(kind="null", value=None),
        ):
            self.build(original)
            self.record_change(
                "remote_value", SnapshotValue(kind="string", value="changed")
            )
            self.assertEqual(self.restore().status, "verified")
            self.assertEqual(self.adapter.features[0].remote_value, original)

    def test_unsupported_conditional_adapter_never_claims_success(self):
        self.adapter.mode = "unsupported"
        self.assertEqual(self.restore().reason, "adapter_unsupported")
        self.assertTrue(self.history().view.requires_recovery)

    def test_final_independent_verification_failure_is_not_success(self):
        confirmed_reads = 0

        def interfere():
            nonlocal confirmed_reads
            restorations = self.history().view.restorations
            if restorations and restorations[0].status == "confirmed":
                confirmed_reads += 1
                if confirmed_reads == 2:
                    feature = self.adapter.features[0].model_copy(
                        update={
                            "remote_value": SnapshotValue(kind="integer", value=99),
                        }
                    )
                    self.adapter.features = (feature,)

        self.adapter.before_read = interfere
        result = self.restore()
        self.assertEqual(
            (result.status, result.reason), ("manual_required", "verification_failed")
        )
        self.assertNotEqual(self.history().view.lifecycle, "restored")

    def test_authorization_is_rechecked_immediately_before_write(self):
        original = self.guard.check

        def decision(settings, scope, target):
            if self.history().events[-1].kind == "restoration_attempted":
                return SafetyDecision(reason="expired_authorization")
            return original(settings, scope, target)

        with patch.object(self.guard, "check", side_effect=decision):
            self.assertEqual(self.restore().status, "blocked")
        self.assertEqual(self.adapter.writes, 0)
        self.assertTrue(self.history().view.requires_recovery)

    def test_cooperating_services_do_not_restore_concurrently(self):
        with self.service._exclusive():
            self.assertEqual(
                self.restore(self.new_service()).reason, "restoration_busy"
            )
        self.assertEqual(self.adapter.writes, 0)

    def test_advisory_lock_allows_sqlite_transactions(self):
        connect = sqlite3.connect

        def short_timeout(*args, **kwargs):
            kwargs["timeout"] = 0.05
            return connect(*args, **kwargs)

        with patch("app.snapshot_store.sqlite3.connect", side_effect=short_timeout):
            with self.service._exclusive():
                with closing(self.snapshots._connect()) as connection:
                    with connection:
                        connection.execute("BEGIN IMMEDIATE")
                        self.assertEqual(
                            connection.execute("SELECT 1").fetchone(), (1,)
                        )
