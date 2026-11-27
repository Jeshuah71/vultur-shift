"""Complete scenario semantics; all registry data is synthetic and local."""

import unittest
from copy import deepcopy
from unittest.mock import patch

from pydantic import ValidationError
from test_scenario_invariant_validation import retry_payload
from test_scenario_models import parse, scenario_payload

from app.scenario_validation import validate_scenario
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class ScenarioValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError(
            "Scenario validation must not contact a service"
        )))
        self.registry = TargetRegistry()

    def declaration(self, payload: dict):
        target = self.registry.register(TargetRegistration.model_validate(
            payload["target"]["registration"]
        ))
        payload["target"]["target_id"] = str(target.id)
        return parse(payload)

    def validate(self, payload: dict):
        return validate_scenario(self.declaration(payload), self.registry)

    def change(self, identifier: str, previous: bool, new: bool) -> dict:
        return {"kind": "configuration", "step_id": identifier, "change": {
            "flag_id": 1, "previous_value": previous, "new_value": new,
        }}

    def test_registered_observation_and_empty_configuration_sequence(self) -> None:
        result = self.validate(scenario_payload())
        self.assertEqual(result.configuration_sequence.transition_count, 0)
        self.assertEqual(result.final_configuration.assignments, ())
        self.assertEqual(result.configuration_sequence.status, "candidate")

    def test_unknown_target_and_changed_declaration_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "not registered"):
            validate_scenario(parse(scenario_payload()), self.registry)
        declaration = self.declaration(scenario_payload())
        changed = declaration.target.registration.model_copy(update={"name": "Changed"})
        declaration = declaration.model_copy(update={"target":
            declaration.target.model_copy(update={"registration": changed})})
        with self.assertRaisesRegex(ValueError, "does not match"):
            validate_scenario(declaration, self.registry)

    def test_ambiguous_reset_and_observation_rejected(self) -> None:
        payload = scenario_payload()
        payload["target"]["registration"]["observation"]["path"] = "/reset"
        with self.assertRaisesRegex(ValueError, "distinct"):
            self.validate(payload)

    def test_continuous_mixed_direction_path_reuses_graph_edges(self) -> None:
        payload = scenario_payload()
        payload["baseline"]["configuration"]["assignments"] = [
            {"flag_id": 1, "value": False},
        ]
        payload["program"]["steps"] = [self.change("on", False, True),
            payload["program"]["steps"][0], self.change("off", True, False)]
        result = self.validate(payload)
        sequence = result.configuration_sequence
        self.assertEqual(sequence.transition_count, 2)
        self.assertEqual(sequence.initial_state_id, sequence.target_state_id)
        self.assertEqual(sequence.transitions[0].target_id,
                         sequence.transitions[1].source_id)
        self.assertTrue(all(edge.status == "possible" for edge in sequence.transitions))
        self.assertEqual(result.final_configuration.assignments, ((1, False),))
        self.assertEqual(len(result.scenario.program.steps), 3)

    def test_undeclared_flag_and_broken_previous_value_rejected(self) -> None:
        payload = scenario_payload()
        payload["program"]["steps"].insert(0, self.change("on", False, True))
        with self.assertRaisesRegex(ValueError, "undeclared flag"):
            self.validate(deepcopy(payload))
        payload["baseline"]["configuration"]["assignments"] = [
            {"flag_id": 1, "value": True},
        ]
        with self.assertRaisesRegex(ValueError, "continuity"):
            self.validate(payload)

    def test_undeclared_operation_and_invariant_cohorts_rejected(self) -> None:
        payload = scenario_payload()
        context = {"kind": "identity", "cohort_id": "premium"}
        payload["program"]["steps"][0]["evaluation"] = context
        with self.assertRaisesRegex(ValueError, "undeclared cohort"):
            self.validate(deepcopy(payload))
        payload["program"]["steps"][0].pop("evaluation")
        payload["invariants"] = [{"kind": "bank_consistency", "invariant_id": "bank",
            "observation_operation_id": "observe", "expected_total_cents": 150000,
            "evaluation": context}]
        with self.assertRaisesRegex(ValueError, "undeclared cohort"):
            self.validate(payload)

    def test_declared_cohort_is_valid_declaration_not_execution(self) -> None:
        payload = scenario_payload()
        payload["identities"] = {"identities": [
            {"cohort_id": "premium", "identifier": "test-premium"},
        ]}
        payload["program"]["steps"][0]["evaluation"] = {
            "kind": "identity", "cohort_id": "premium",
        }
        self.validate(payload)

    def test_reset_flags_and_unapproved_operations_rejected(self) -> None:
        for path in ("/reset", "/flags", "/admin", "/api/connection"):
            payload = scenario_payload()
            payload["program"]["steps"][0]["path"] = path
            with self.subTest(path=path), self.assertRaises(ValueError):
                self.validate(payload)
        payload = scenario_payload()
        payload["program"]["steps"][0]["method"] = "POST"
        with self.assertRaises(ValueError):
            self.validate(payload)

    def test_setup_only_program_rejected(self) -> None:
        payload = scenario_payload()
        payload["program"]["steps"][0]["purpose"] = "setup"
        with self.assertRaisesRegex(ValueError, "verification HTTP"):
            self.validate(payload)

    def test_invariant_relationships_composed_at_entry_point(self) -> None:
        self.validate(retry_payload())
        payload = retry_payload()
        payload["invariants"][0]["after_retry_observation_id"] = "unknown"
        with self.assertRaisesRegex(ValueError, "unknown HTTP"):
            self.validate(payload)

    def test_outer_bypass_models_revalidated(self) -> None:
        declaration = self.declaration(scenario_payload())
        invalid = declaration.model_copy(update={"program": {"steps": []}})
        with self.assertRaises(ValidationError):
            validate_scenario(invalid, self.registry)

    def test_full_ten_flag_budget_remains_bounded(self) -> None:
        payload = scenario_payload()
        payload["baseline"]["configuration"]["assignments"] = [
            {"flag_id": i + 1, "value": False} for i in range(10)
        ]
        result = self.validate(payload)
        self.assertEqual(len(result.final_configuration.assignments), 10)


if __name__ == "__main__":
    unittest.main()
