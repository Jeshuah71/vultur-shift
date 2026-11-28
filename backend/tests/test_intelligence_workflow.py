"""Real controlled replay, reduction, planning and export integration."""

import json
import unittest
from unittest.mock import AsyncMock, patch
from uuid import uuid4

import test_sequence_runner as runner_tests

from app.experiment_history import ExperimentHistoryError
from app.experiment_lab import ControlledExperimentLab
from app.experiment_manifests import IntelligenceError, IntelligenceStore
from app.failure_fingerprints import fingerprint_experiment, group_failures
from app.fault_intelligence import (
    FaultIntelligenceService,
    MinimizationReport,
    ReplayReport,
)
from app.release_service import ReleasePlanningService
from app.scenario_http import HttpOperation


class IntelligenceWorkflowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.fixture = runner_tests.SequenceRunnerTests()
        self.fixture.addCleanup = self.addCleanup
        self.fixture.setUp()
        self.lab = self.fixture.lab
        self.service = FaultIntelligenceService(self.lab)

    async def test_complete_bank_fault_and_validated_release_workflow(self):
        safe = await self.lab.run("bank-schema-first")
        failing = await self.lab.run("bank-engine-first")
        failure = fingerprint_experiment(failing)
        self.assertEqual(failure.category, "failure")
        replay = await self.service.replay(failing.experiment_id)
        self.assertEqual(replay.status, "reproduced")
        self.assertNotEqual(replay.replay_experiment_id, failing.experiment_id)
        child = self.lab.history.get(replay.replay_experiment_id)
        self.assertEqual(child.source_experiment_id, failing.experiment_id)
        self.assertEqual(child.purpose, "replay")
        self.assertEqual(
            group_failures((safe, failing, child)).groups[0].experiment_ids,
            tuple(sorted((failing.experiment_id, child.experiment_id), key=str)),
        )
        minimized = await self.service.minimize(failing.experiment_id)
        self.assertEqual(minimized.status, "reproduced")
        self.assertLess(minimized.reduced_step_count, minimized.original_step_count)
        self.assertLessEqual(minimized.execution_attempts, 12)
        best = self.lab.history.get(minimized.best_experiment_id)
        self.assertEqual(fingerprint_experiment(best).fingerprint, failure.fingerprint)
        self.assertEqual(best.recovery, "verified")
        self.assertEqual(best.purpose, "minimization")
        release = ReleasePlanningService(self.lab)
        candidate = release.plan(
            [safe.experiment_id, failing.experiment_id],
            safe.initial_state_id,
            safe.final_state_id,
        )
        self.assertEqual(candidate.status, "observed_complete")
        self.assertIn(failing.experiment_id, candidate.evidence_ids)
        validated = await release.validate(candidate.plan_id)
        self.assertEqual(validated.status, "validated")
        self.assertEqual(
            release.risk(validated.plan_id).conflicting_edge_ids,
            release.risk(candidate.plan_id).conflicting_edge_ids,
        )
        self.assertTrue(release.risk(validated.plan_id).conflicting_edge_ids)
        count = len(self.lab.history.list(limit=50).records)
        exported = json.loads(release.export(validated.plan_id))
        self.assertEqual(exported["plan"]["status"], "validated")
        self.assertTrue(exported["environment_resolved"])
        self.assertEqual(
            exported["environment"]["environment_id"], self.lab.scope.environment_id
        )
        self.assertIn("Recovery", release.export(validated.plan_id, "markdown"))
        self.assertEqual(len(self.lab.history.list(limit=50).records), count)
        reopened = IntelligenceStore(self.lab.snapshots)
        self.assertEqual(
            reopened.get_artifact(replay.replay_id, "replay", ReplayReport), replay
        )
        self.assertEqual(
            reopened.get_artifact(
                minimized.minimization_id, "minimization", MinimizationReport
            ),
            minimized,
        )
        self.assertNotIn("demo-transfer", replay.model_dump_json())

    async def test_passing_replay_has_new_identity_and_no_failure(self):
        source = await self.lab.run("bank-schema-first")
        replay = await self.service.replay(source.experiment_id)
        self.assertEqual(replay.status, "matched_success")
        self.assertIsNone(replay.original_fingerprint)
        self.assertIsNone(replay.replay_fingerprint)
        with self.assertRaises(IntelligenceError):
            await self.service.minimize(source.experiment_id)

    async def test_empty_reduction_candidate_is_invalid_not_an_execution(self):
        declaration = self.lab.scenarios[0]
        operation = HttpOperation(
            operation_id="health",
            method="GET",
            path="/health",
            expectations={
                "assertions": [
                    {"kind": "status", "assertion_id": "wrong-status", "expected": 201}
                ]
            },
        )
        declaration = declaration.model_copy(
            update={
                "invariants": (),
                "program": declaration.program.model_copy(
                    update={"steps": (operation,)}
                ),
            }
        )
        source = await self.lab.run_declaration(declaration)
        self.assertEqual(source.code, "http_failed")
        result = await self.service.minimize(source.experiment_id)
        self.assertEqual(result.execution_attempts, 0)
        self.assertEqual(result.attempts[0].outcome, "invalid")
        self.assertEqual(result.attempts[0].retained_step_count, 0)

    async def test_restart_without_trusted_rebinding_refuses_replay(self):
        source = await self.lab.run("bank-engine-first")
        other = ControlledExperimentLab(self.lab.directory)
        with self.assertRaises(IntelligenceError) as caught:
            await FaultIntelligenceService(other).replay(source.experiment_id)
        self.assertEqual(caught.exception.code, "replay_context_mismatch")
        self.assertEqual(len(self.lab.history.list().records), 1)

    async def test_missing_manifest_or_fabricated_child_never_reproduces(self):
        source = await self.lab.run("bank-engine-first")
        with patch.object(
            self.lab.intelligence,
            "get_manifest",
            side_effect=IntelligenceError("intelligence_not_found"),
        ):
            with self.assertRaises(IntelligenceError):
                await self.service.replay(source.experiment_id)
        with patch.object(
            self.lab, "run_declaration", new=AsyncMock(return_value=source)
        ):
            with self.assertRaises(IntelligenceError) as caught:
                await self.service.replay(source.experiment_id)
        self.assertEqual(caught.exception.code, "derived_execution_evidence_mismatch")

    async def test_uncertain_child_is_not_a_reproduced_failure(self):
        source = await self.lab.run("bank-engine-first")

        def hook(runner, context):
            original = runner.transitions.adapter.apply_change

            def lost(*args):
                original(*args)
                raise RuntimeError("lost acknowledgment")

            runner.transitions.adapter.apply_change = lost

        self.lab.runner_hook = hook
        replay = await self.service.replay(source.experiment_id)
        self.assertEqual(replay.status, "unresolved")
        self.assertFalse(replay.configuration_match)

    async def test_reduction_budget_and_elapsed_admission(self):
        source = await self.lab.run("bank-engine-first")
        for budget in (0, True, 17):
            with self.assertRaises(IntelligenceError):
                await self.service.minimize(source.experiment_id, max_attempts=budget)
        report = await self.service.minimize(source.experiment_id, max_attempts=1)
        self.assertLessEqual(report.execution_attempts, 1)
        self.assertTrue(report.budget_exhausted)
        self.assertEqual(report.minimality, "observed_reduction_not_global_minimum")
        with patch("app.fault_intelligence.monotonic", side_effect=[0.0, 2.0, 2.0]):
            expired = await self.service.minimize(source.experiment_id, max_seconds=1)
        self.assertEqual(expired.execution_attempts, 0)
        self.assertEqual(expired.status, "unresolved")

    async def test_no_fabricated_reduction_from_reused_original(self):
        source = await self.lab.run("bank-engine-first")
        with patch.object(
            self.lab, "run_declaration", new=AsyncMock(return_value=source)
        ):
            report = await self.service.minimize(source.experiment_id, max_attempts=1)
        self.assertEqual(report.status, "unresolved")
        self.assertEqual(report.best_experiment_id, source.experiment_id)

    async def test_intermediate_start_cannot_be_silently_reset_to_baseline(self):
        source = await self.lab.run("bank-schema-first")
        service = ReleasePlanningService(self.lab)
        plan = service.plan(
            [source.experiment_id],
            source.transitions[-1].source_state_id,
            source.final_state_id,
        )
        self.assertEqual(plan.status, "candidate")
        result = await service.validate(plan.plan_id)
        self.assertEqual(result.status, "unresolved")
        self.assertEqual(result.reason, "baseline_setup_required")
        self.assertEqual(len(self.lab.history.list().records), 1)

    async def test_interleaved_workload_is_not_silently_moved_after_changes(self):
        declaration = self.lab.scenarios[0]
        steps = list(declaration.program.steps)
        transfer = steps.pop(6)
        steps.insert(2, transfer)
        declaration = declaration.model_copy(
            update={
                "program": declaration.program.model_copy(
                    update={"steps": tuple(steps)}
                )
            }
        )
        source = await self.lab.run_declaration(declaration)
        self.assertEqual(source.execution, "completed")
        service = ReleasePlanningService(self.lab)
        plan = service.plan(
            [source.experiment_id], source.initial_state_id, source.final_state_id
        )
        self.assertEqual(plan.status, "observed_complete")
        result = await service.validate(plan.plan_id)
        self.assertEqual(result.status, "unresolved")
        self.assertEqual(result.reason, "workload_interleaving_requires_preservation")
        self.assertEqual(len(self.lab.history.list().records), 1)

    async def test_unsafe_parent_and_unknown_provenance_rejected(self):
        source = await self.lab.run("bank-engine-first")
        with patch.object(
            self.lab.history,
            "get",
            return_value=source.model_copy(update={"recovery": "manual_required"}),
        ):
            with self.assertRaises(IntelligenceError):
                self.service.source(source.experiment_id)
        with self.assertRaises(ExperimentHistoryError):
            await self.lab.run_declaration(
                self.lab.scenarios[0], source_experiment_id=uuid4(), purpose="replay"
            )


if __name__ == "__main__":
    unittest.main()
