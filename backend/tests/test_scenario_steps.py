"""Ordered declaration structure and budgets, without an executor."""

import unittest

from pydantic import ValidationError

from app.scenario_steps import (
    MAX_HTTP_OPERATIONS,
    MAX_SCENARIO_STEPS,
    ConfigurationStep,
    ScenarioSteps,
    step_identifier,
)
from app.sequence_generator import MAX_SEQUENCE_LENGTH


class ScenarioStepTests(unittest.TestCase):
    def change(self, index: int = 0) -> dict:
        return {"kind": "configuration", "step_id": f"change-{index}",
                "change": {"flag_id": index + 1,
                           "previous_value": False, "new_value": True}}

    def http(self, index: int = 0) -> dict:
        return {"kind": "http", "operation_id": f"http-{index}",
                "method": "GET", "path": "/observe", "expectations": {
                    "assertions": [{"kind": "status", "assertion_id": "ok",
                                    "expected": 200}]}}

    def test_order_and_union_types_survive_json_round_trip(self) -> None:
        result = ScenarioSteps(steps=[self.change(1), self.http(), self.change()])
        self.assertIsInstance(result.steps[0], ConfigurationStep)
        expected = ("change-1", "http-0", "change-0")
        self.assertEqual(tuple(map(step_identifier, result.steps)), expected)
        restored = ScenarioSteps.model_validate_json(result.model_dump_json())
        self.assertEqual(restored, result)
        self.assertEqual(tuple(map(step_identifier, restored.steps)), expected)

    def test_duplicate_ids_within_and_across_kinds_rejected(self) -> None:
        for steps in ([self.change(), self.change()], [self.http(), self.http()],
                      [self.change(), {**self.http(), "operation_id": "change-0"}]):
            with self.assertRaises(ValidationError):
                ScenarioSteps(steps=steps)

    def test_individual_and_combined_budget_boundaries(self) -> None:
        changes = [self.change(i) for i in range(MAX_SEQUENCE_LENGTH)]
        operations = [self.http(i) for i in range(MAX_HTTP_OPERATIONS)]
        result = ScenarioSteps(steps=changes + operations)
        self.assertEqual(len(result.steps), MAX_SCENARIO_STEPS)
        for steps in (changes + [self.change(MAX_SEQUENCE_LENGTH)],
                      operations + [self.http(MAX_HTTP_OPERATIONS)],
                      changes + operations + [self.http(MAX_HTTP_OPERATIONS)]):
            with self.assertRaises(ValidationError):
                ScenarioSteps(steps=steps)

    def test_unknown_tags_and_invalid_nested_changes_rejected(self) -> None:
        for step in ({"kind": "shell", "command": "synthetic"},
                     {"step_id": "a"},
                     {**self.change(), "change": {"flag_id": 1,
                        "previous_value": False, "new_value": False}}):
            with self.assertRaises(ValidationError):
                ScenarioSteps(steps=[step])

    def test_repeated_request_definitions_allow_distinct_ids(self) -> None:
        result = ScenarioSteps(steps=[self.http(), self.http(1)])
        self.assertEqual(len(result.steps), 2)

    def test_collections_are_nonempty_and_iterators_not_consumed(self) -> None:
        def forbidden():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        for value in ([], (), None, {}, "[]", forbidden()):
            with self.assertRaises(ValidationError):
                ScenarioSteps(steps=value)

    def test_aliasing_and_immutability(self) -> None:
        steps = [self.change()]
        result = ScenarioSteps(steps=steps)
        steps[0]["change"]["new_value"] = False
        steps.clear()
        self.assertTrue(result.steps[0].change.new_value)
        with self.assertRaises(ValidationError):
            result.steps = ()

    def test_bypass_models_revalidated(self) -> None:
        invalid = ConfigurationStep.model_construct(step_id="a", change={})
        with self.assertRaises(ValidationError):
            ScenarioSteps(steps=(invalid,))
        invalid_outer = ScenarioSteps.model_construct(steps=())
        with self.assertRaises(ValidationError):
            ScenarioSteps.model_validate(invalid_outer)


if __name__ == "__main__":
    unittest.main()
