"""Release gating evaluates actual evidence and never authorizes deployment."""

import unittest

from pydantic import ValidationError
from test_experiment_evidence import example_record

from app.experiment_models import ExperimentRecord
from app.release_gate import GatePolicy, evaluate_gate


class GateTests(unittest.TestCase):
    def test_success_is_structured_and_no_deployment_authorization(self):
        result = evaluate_gate(example_record())
        self.assertEqual((result.decision, result.exit_code), ("passed", 0))
        self.assertFalse(result.deployment_authorized)

    def test_failure_cannot_be_overridden_by_policy(self):
        result = evaluate_gate(
            example_record(unsafe=True),
            GatePolicy(min_confirmed_transitions=0, min_http_results=1),
        )
        self.assertEqual((result.decision, result.exit_code), ("failed", 1))

    def test_live_requirement_cannot_pass_controlled_evidence(self):
        result = evaluate_gate(
            example_record(), GatePolicy(require_live_verification=True)
        )
        self.assertEqual((result.decision, result.exit_code), ("unverified", 4))

    def test_missing_evidence_is_uncertain(self):
        source = example_record().model_copy(
            update={"execution": "unknown", "code": "outcome_unknown"}
        )
        for update in (
            {"http_results": ()},
            {"invariants": ()},
            {"baseline_verified": False, "baseline_fingerprint": None},
            {"program_completed": False},
            {"workload_completed": False},
            {"application_reset": "not_performed"},
            {"final_configuration_verified": False},
        ):
            record = ExperimentRecord.model_validate(source.model_copy(update=update))
            self.assertEqual(evaluate_gate(record).exit_code, 3)

    def test_unverified_recovery_is_uncertain(self):
        record = example_record().model_copy(update={"recovery": "incomplete"})
        self.assertEqual(evaluate_gate(record).exit_code, 3)

    def test_cancelled_and_unknown_are_uncertain(self):
        for execution, code in (
            ("cancelled", "cancelled"),
            ("unknown", "outcome_unknown"),
        ):
            record = example_record().model_copy(
                update={"execution": execution, "code": code}
            )
            self.assertEqual(evaluate_gate(record).exit_code, 3)

    def test_unevaluable_is_not_passed(self):
        record = example_record()
        invariant = record.invariants[0]
        from app.invariant_checks import unevaluable_check

        check = unevaluable_check(invariant.checks[0].check_id, "missing_field")
        changed = invariant.model_copy(
            update={"outcome": "unevaluable", "checks": (check,)}
        )
        record = record.model_copy(
            update={
                "invariants": (changed,),
                "execution": "unknown",
                "code": "outcome_unknown",
            }
        )
        self.assertEqual(evaluate_gate(record).exit_code, 3)

    def test_policy_is_bounded_closed_and_strict(self):
        for raw in (
            {"min_http_results": 0},
            {"min_invariant_checks": True},
            {"allow_failed": True},
            {"require_live_verification": "false"},
            {"min_confirmed_transitions": 1000},
        ):
            with self.assertRaises(ValidationError):
                GatePolicy.model_validate(raw)

    def test_gate_deterministic(self):
        record = example_record(unsafe=True)
        self.assertEqual(evaluate_gate(record), evaluate_gate(record))

    def test_threshold_greater_than_evidence_is_incomplete(self):
        self.assertEqual(
            evaluate_gate(example_record(), GatePolicy(min_http_results=32)).decision,
            "uncertain",
        )
