"""Validate runner declarations without executing adapters or requests."""

import unittest
from unittest.mock import patch
from uuid import UUID, uuid4

from pydantic import ValidationError

from app.http_operation_results import HttpOperationResult
from app.invariant_checks import combine_checks, evaluated_check
from app.runner_contracts import (
    ResetAcknowledgment,
    RunnerChange,
    RunnerContext,
    RunnerResult,
)
from app.safety_models import EnvironmentScope
from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_identities import EnvironmentEvaluation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class RunnerContractTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.target = TargetRegistry().register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.scenario = build_bank_scenarios(
            self.target,
            {name: index + 1 for index, name in enumerate(BANK_FLAG_NAMES)},
        )[0]
        self.scope = EnvironmentScope(
            instance_id=uuid4(),
            instance_url="http://127.0.0.1:8000",
            project_id=1,
            environment_id=1,
        )
        self.context = dict(
            experiment_id=uuid4(), scope=self.scope, scenario=self.scenario
        )
        self.summary = dict(
            experiment_id=self.context["experiment_id"],
            target_id=self.target.id,
            scenario_id=self.scenario.scenario_id,
            execution="completed",
            code="completed",
            recovery="verified",
            application_reset="verified",
        )

    def operation(self, identifier="read", **updates):
        return HttpOperationResult.model_validate(
            dict(
                operation_id=identifier,
                target_id=self.target.id,
                status="completed",
                code="completed",
                request_outcome="response_received",
                duration_seconds=0.0,
                status_code=200,
                **updates,
            )
        )

    def test_context_roundtrip_frozen_and_scope_revalidation(self):
        context = RunnerContext(**self.context)
        self.assertEqual(
            RunnerContext.model_validate_json(context.model_dump_json()), context
        )
        with self.assertRaises(ValidationError):
            context.experiment_id = uuid4()
        for update in (
            {"experiment_id": UUID(int=0)},
            {"scope": self.scope.model_copy(update={"project_id": True})},
            {"scope": self.scope.model_copy(update={"instance_id": UUID(int=0)})},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                RunnerContext(**(self.context | update))

    def test_context_rejects_identity_and_empty_selection(self):
        data = self.scenario.model_dump()
        data["invariants"][0]["evaluation"] = {"kind": "identity", "cohort_id": "test"}
        with self.assertRaises(ValidationError):
            RunnerContext(**(self.context | {"scenario": data}))
        data = self.scenario.model_dump()
        data["baseline"]["configuration"]["assignments"] = ()
        with self.assertRaises(ValidationError):
            RunnerContext(**(self.context | {"scenario": data}))

    def test_change_strict_types_identifiers_and_noops(self):
        valid = dict(
            feature_state_id=7,
            change=dict(flag_id=1, previous_value=False, new_value=True),
        )
        self.assertTrue(RunnerChange(**valid).change.new_value)
        for update in (
            {"feature_state_id": True},
            {"feature_state_id": 0},
            {"change": dict(flag_id=1, previous_value=False, new_value=False)},
            {"change": dict(flag_id=1, previous_value=0, new_value=True)},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                RunnerChange(**(valid | update))

    def test_reset_acknowledgment_cannot_claim_verification(self):
        for outcome in ("acknowledged", "rejected", "unknown"):
            self.assertEqual(ResetAcknowledgment(outcome=outcome).outcome, outcome)
        with self.assertRaises(ValidationError):
            ResetAcknowledgment(outcome="verified")

    def test_execution_and_recovery_are_independent(self):
        for recovery in (
            "pending",
            "verified",
            "blocked",
            "manual_required",
            "incomplete",
        ):
            self.assertEqual(
                RunnerResult(**(self.summary | {"recovery": recovery})).recovery,
                recovery,
            )
        result = RunnerResult(
            **(self.summary | {"execution": "failed", "code": "http_failed"})
        )
        self.assertEqual(result.recovery, "verified")

    def test_outcome_code_pairing_and_completed_baseline(self):
        for update in (
            {"execution": "unknown"},
            {"execution": "cancelled"},
            {"execution": "failed"},
            {"code": "http_failed"},
            {"application_reset": "not_performed"},
        ):
            with self.subTest(update=update), self.assertRaises(ValidationError):
                RunnerResult(**(self.summary | update))
        for execution, code in (
            ("unknown", "outcome_unknown"),
            ("cancelled", "cancelled"),
        ):
            RunnerResult(**(self.summary | {"execution": execution, "code": code}))

    def test_result_binding_duplicates_and_collection_limits(self):
        operation = self.operation()
        for operations in (
            (operation, operation),
            (operation.model_copy(update={"target_id": uuid4()}),),
            (operation.model_copy(update={"operation_id": None}),),
            [operation] * 33,
            iter([operation]),
        ):
            with (
                self.subTest(kind=type(operations)),
                self.assertRaises(ValidationError),
            ):
                RunnerResult(**self.summary, operations=operations)
        invariant = combine_checks(
            "integrity",
            EnvironmentEvaluation(),
            (evaluated_check("sum", checked_items=1, violations=0),),
        )
        for invariants in ((invariant, invariant), [invariant] * 17, iter([invariant])):
            with self.assertRaises(ValidationError):
                RunnerResult(**self.summary, invariants=invariants)

    def test_completed_rejects_failures_and_internal_evidence_is_retained(self):
        failure = self.operation().model_copy(
            update={
                "status": "timeout",
                "code": "request_timeout",
                "request_outcome": "unknown",
            }
        )
        with self.assertRaises(ValidationError):
            RunnerResult(**self.summary, operations=(failure,))
        violated = combine_checks(
            "integrity",
            EnvironmentEvaluation(),
            (evaluated_check("sum", checked_items=1, violations=1),),
        )
        with self.assertRaises(ValidationError):
            RunnerResult(**self.summary, invariants=(violated,))
        result = RunnerResult(**self.summary, operations=[self.operation()])
        self.assertNotIn("operations=", repr(result))
        self.assertEqual(len(result.model_dump()["operations"]), 1)
        self.assertEqual(result.live_integration, "unverified")
        with self.assertRaises(ValidationError):
            RunnerResult(**(self.summary | {"live_integration": "verified"}))


if __name__ == "__main__":
    unittest.main()
