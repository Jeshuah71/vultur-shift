"""Release planning uses bounded observations, never configuration optimism."""

import json
import unittest
from unittest.mock import patch
from uuid import uuid4

from pydantic import ValidationError
from test_experiment_evidence import example_record

from app.experiment_models import HttpEvidence, evidence_fingerprint
from app.release_export import render_release_plan
from app.release_planning import (
    ReleasePath,
    assess_path_risk,
    plan_candidate,
    revalidate_path,
    shortest_tested_path,
)
from app.safety_models import EnvironmentScope


def changed_failure(record):
    failure = example_record(unsafe=True)
    return record.model_copy(
        update={
            "experiment_id": uuid4(),
            "execution": "failed",
            "code": "invariant_failed",
            "invariants": failure.invariants,
            "final_business_fingerprint": failure.final_business_fingerprint,
            "transitions": tuple(
                item.model_copy(
                    update={
                        "observation": "failed"
                        if index == len(record.transitions) - 1
                        else "unknown"
                    }
                )
                for index, item in enumerate(record.transitions)
            ),
        }
    )


class ReleasePlanningTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.safe, self.unsafe = example_record(), example_record(unsafe=True)
        self.records = (self.safe, self.unsafe)

    def plan(self, records=None, initial=None, target=None):
        return plan_candidate(
            self.records if records is None else records,
            self.safe.initial_state_id if initial is None else initial,
            self.safe.final_state_id if target is None else target,
        )

    def test_complete_passing_history_is_observed_not_freshly_validated(self):
        path = self.plan()
        self.assertEqual(path.status, "observed_complete")
        self.assertEqual(
            set(path.evidence_ids), {self.safe.experiment_id, self.unsafe.experiment_id}
        )
        self.assertTrue(
            all(step.evidence_ids == (self.safe.experiment_id,) for step in path.steps)
        )
        self.assertEqual(tuple(step.flag_id for step in path.steps), (1, 2))
        self.assertIsNone(path.validation_experiment_id)
        self.assertEqual(self.plan(tuple(reversed(self.records))), path)
        self.assertEqual(
            shortest_tested_path(
                self.records, path.initial_state_id, path.target_state_id
            ),
            path,
        )

    def test_only_failed_complete_history_is_unreachable(self):
        path = self.plan((self.unsafe,))
        self.assertEqual(path.status, "unreachable")
        self.assertEqual(path.steps, ())

    def test_bfs_on_explicit_checkpoint_edges_is_only_a_candidate(self):
        record = self.safe.model_copy(
            update={
                "transitions": (
                    self.safe.transitions[0].model_copy(
                        update={"observation": "passed"}
                    ),
                    self.safe.transitions[1].model_copy(update={"sequence": 3}),
                ),
                "http_results": (
                    HttpEvidence(
                        operation_id="checkpoint",
                        sequence=2,
                        status="completed",
                        code="completed",
                        request_outcome="response_received",
                        status_code=200,
                        duration_seconds=0.01,
                    ),
                    self.safe.http_results[0].model_copy(update={"sequence": 4}),
                ),
            }
        )
        goal = record.transitions[0].target_state_id
        path = self.plan((record,), target=goal)
        self.assertEqual(path.status, "candidate")
        self.assertEqual(len(path.steps), 1)
        self.assertEqual(path.reason, "local_passing_edges_only")

    def test_unchanged_and_no_evidence_do_not_invent_a_pass(self):
        path = self.plan((), target=self.safe.initial_state_id)
        self.assertEqual(path.status, "unchanged")
        self.assertEqual(path.steps, ())
        self.assertIsNone(path.scope_fingerprint)
        self.assertEqual(self.plan(()).status, "unreachable")

    def test_mixed_contexts_and_missing_baselines_reject(self):
        for update in (
            {"scope_fingerprint": "f" * 64},
            {"workload_fingerprint": "f" * 64},
            {"baseline_fingerprint": "f" * 64},
            {"target_id": uuid4()},
            {"baseline_verified": False, "baseline_fingerprint": None},
            {
                "http_results": (
                    self.unsafe.http_results[0].model_copy(update={"sequence": 4}),
                )
            },
        ):
            with self.subTest(update=update), self.assertRaises(ValueError):
                self.plan((self.safe, self.unsafe.model_copy(update=update)))

    def test_duplicate_oversized_and_iterator_evidence_reject(self):
        for records in (
            (self.safe, self.safe),
            tuple(self.safe for _ in range(65)),
            iter(self.records),
            list(self.records),
        ):
            with self.assertRaises(ValueError):
                self.plan(records)

    def test_noncanonical_edge_and_discontinuous_history_reject(self):
        changed = self.safe.transitions[0].model_copy(update={"flag_id": 2})
        record = self.safe.model_copy(
            update={"transitions": (changed, self.safe.transitions[1])}
        )
        with self.assertRaises(ValueError):
            self.plan((record,))
        with self.assertRaises(ValueError):
            self.plan(
                (
                    self.safe.model_copy(
                        update={"transitions": (self.safe.transitions[1],)}
                    ),
                )
            )

    def test_reversed_or_fabricated_plan_chain_reject(self):
        path = self.plan()
        with self.assertRaises(ValidationError):
            ReleasePath.model_validate(
                path.model_copy(update={"steps": tuple(reversed(path.steps))})
            )
        with self.assertRaises(ValidationError):
            ReleasePath.model_validate(path.model_copy(update={"limitations": ()}))

    def test_risk_discloses_conflicts_and_missing_prefix_checkpoints(self):
        records = (self.safe, changed_failure(self.safe))
        path = self.plan(records)
        self.assertIn(records[1].experiment_id, path.evidence_ids)
        restored = ReleasePath.model_validate_json(path.model_dump_json())
        persisted = {record.experiment_id: record for record in records}
        risk = assess_path_risk(
            restored,
            tuple(persisted[identifier] for identifier in restored.evidence_ids),
        )
        self.assertEqual(len(risk.conflicting_edge_ids), 1)
        self.assertEqual(len(risk.missing_checkpoint_edge_ids), 1)
        self.assertIn("conflicting_history_observations", risk.indicators)
        self.assertEqual(risk.latency_sample_count, 2)
        self.assertEqual(risk.maximum_http_duration_seconds, 0.01)
        self.assertNotIn("probability", risk.model_dump_json())

    def test_uncertain_attempt_is_not_a_confirmed_or_passed_edge(self):
        partial = self.safe.model_copy(
            update={
                "experiment_id": uuid4(),
                "execution": "unknown",
                "code": "outcome_unknown",
                "program_completed": False,
                "workload_completed": False,
                "final_configuration_verified": False,
                "final_state_id": None,
                "transitions": (
                    self.safe.transitions[0].model_copy(
                        update={"status": "uncertain", "observation": "unknown"}
                    ),
                ),
                "http_results": (),
            }
        )
        path = self.plan((self.safe, partial))
        risk = assess_path_risk(path, (self.safe, partial))
        self.assertIn(path.steps[0].edge_id, risk.uncertain_edge_ids)
        self.assertNotIn(path.steps[0].edge_id, risk.passed_edge_ids)

    def test_risk_refuses_evidence_from_another_context(self):
        path = self.plan()
        record = self.safe.model_copy(update={"scope_fingerprint": "f" * 64})
        with self.assertRaises(ValueError):
            assess_path_risk(path, (record,))

    def test_json_and_markdown_exports_are_passive_and_bounded(self):
        path = self.plan()
        document = json.loads(render_release_plan(path))
        self.assertEqual(document["plan"]["status"], "observed_complete")
        self.assertFalse(document["environment_resolved"])
        markdown = render_release_plan(path, "markdown")
        self.assertIn("does not authorize or execute", markdown)
        self.assertIn("Exact environment is unresolved", markdown)
        self.assertIn("Configuration restoration does not repair", markdown)
        self.assertNotIn("Authorization:", markdown)
        with self.assertRaises(ValueError):
            render_release_plan(path, "shell")
        with (
            patch("app.release_export.MAX_PLAN_BYTES", 8),
            self.assertRaises(ValueError),
        ):
            render_release_plan(path)

    def test_export_resolves_only_the_matching_explicit_environment(self):
        scope = EnvironmentScope(
            instance_id=uuid4(),
            instance_url="http://127.0.0.1:8000",
            project_id=1,
            environment_id=2,
        )
        record = self.safe.model_copy(
            update={
                "scope_fingerprint": evidence_fingerprint(scope.model_dump(mode="json"))
            }
        )
        path = self.plan((record,))
        document = json.loads(render_release_plan(path, environment=scope))
        self.assertEqual(document["environment"]["environment_id"], 2)
        self.assertTrue(document["environment_resolved"])
        with self.assertRaises(ValueError):
            render_release_plan(
                path, environment=scope.model_copy(update={"environment_id": 3})
            )


class ReleaseValidationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.safe = example_record()
        self.records = (self.safe,)
        self.path = plan_candidate(
            self.records, self.safe.initial_state_id, self.safe.final_state_id
        )

    async def test_new_complete_authorized_callback_evidence_is_required(self):
        async def execute(path):
            self.assertEqual(path, self.path)
            return self.safe.model_copy(update={"experiment_id": uuid4()})

        result = await revalidate_path(self.path, self.records, execute)
        self.assertEqual(result.status, "validated")
        self.assertEqual(result.candidate_plan_id, self.path.plan_id)
        self.assertNotEqual(result.plan_id, self.path.plan_id)
        self.assertNotEqual(result.validation_experiment_id, self.safe.experiment_id)

    async def test_old_identity_or_changed_baseline_cannot_validate(self):
        for record in (
            self.safe,
            self.safe.model_copy(
                update={"experiment_id": uuid4(), "baseline_fingerprint": "f" * 64}
            ),
        ):

            async def execute(path):
                return record

            result = await revalidate_path(self.path, self.records, execute)
            self.assertEqual(result.status, "unresolved")
            self.assertEqual(result.reason, "validation_evidence_mismatch")

    async def test_matching_complete_failure_is_not_validated(self):
        failure = changed_failure(self.safe)

        async def execute(path):
            return failure

        result = await revalidate_path(self.path, self.records, execute)
        self.assertEqual(result.status, "validation_failed")
        self.assertEqual(result.reason, "complete_rerun_failed")
        risk = assess_path_risk(result, (self.safe, failure))
        self.assertEqual(len(risk.conflicting_edge_ids), 1)

    async def test_shorter_validation_child_can_shift_workload_slots(self):
        source = self.safe.model_copy(
            update={
                "transitions": (
                    self.safe.transitions[0].model_copy(
                        update={"observation": "passed"}
                    ),
                    self.safe.transitions[1],
                ),
                "http_results": (
                    self.safe.http_results[0].model_copy(
                        update={"operation_id": "checkpoint", "sequence": 3}
                    ),
                    self.safe.http_results[0].model_copy(update={"sequence": 4}),
                ),
            }
        )
        candidate = plan_candidate(
            (source,), source.initial_state_id, source.transitions[0].target_state_id
        )
        child = source.model_copy(
            update={
                "experiment_id": uuid4(),
                "final_state_id": candidate.target_state_id,
                "transitions": (source.transitions[0],),
                "http_results": (
                    source.http_results[0].model_copy(update={"sequence": 2}),
                    source.http_results[1].model_copy(update={"sequence": 3}),
                ),
            }
        )

        async def execute(path):
            return child

        validated = await revalidate_path(candidate, (source,), execute)
        self.assertEqual(validated.status, "validated")
        risk = assess_path_risk(validated, (source, child))
        self.assertEqual(risk.experiment_count, 2)
        self.assertEqual(len(risk.passed_edge_ids), 1)
        missing = assess_path_risk(validated, (source,))
        self.assertIn("validation_evidence_missing", missing.indicators)

    async def test_callback_error_and_incomplete_evidence_are_unresolved(self):
        async def execute(path):
            raise RuntimeError("private transport detail")

        result = await revalidate_path(self.path, self.records, execute)
        self.assertEqual(result.status, "unresolved")
        self.assertNotIn("private", result.model_dump_json())

    async def test_maximum_source_budget_plus_validation_child_is_supported(self):
        sources = tuple(
            self.safe.model_copy(update={"experiment_id": uuid4()}) for _ in range(64)
        )
        plan = plan_candidate(
            sources, self.safe.initial_state_id, self.safe.final_state_id
        )
        child = self.safe.model_copy(update={"experiment_id": uuid4()})

        async def execute(path):
            return child

        validated = await revalidate_path(plan, sources, execute)
        self.assertEqual(validated.status, "validated")
        self.assertEqual(len(validated.evidence_ids), 65)
        risk = assess_path_risk(validated, (*sources, child))
        self.assertEqual(risk.experiment_count, 65)

    async def test_forged_plan_and_unreachable_route_never_execute(self):
        calls = []

        async def execute(path):
            calls.append(path)
            return self.safe

        with self.assertRaises(ValueError):
            await revalidate_path(
                self.path.model_copy(update={"plan_id": uuid4()}), self.records, execute
            )
        unreachable = plan_candidate(
            (), self.safe.initial_state_id, self.safe.final_state_id
        )
        result = await revalidate_path(unreachable, (), execute)
        self.assertEqual(result.status, "unreachable")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
