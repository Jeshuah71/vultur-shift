"""Reusable matched-history declarations, never Bank or Flagsmith execution."""

import unittest
from unittest.mock import patch

from pydantic import ValidationError

from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_models import ScenarioDefinition
from app.scenario_validation import validate_scenario
from app.target_registry import TargetRegistry
from app.targets import ObservationContract, ResetContract, TargetRegistration


class ScenarioBankFixtureTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError(
                    "Fixture construction must never use network"
                ),
            )
        )
        self.registry = TargetRegistry()
        self.target = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        # Synthetic test IDs, not claimed live Flagsmith resource IDs.
        self.ids = {name: 10 + index for index, name in enumerate(BANK_FLAG_NAMES)}

    def test_both_fixtures_pass_public_validation(self) -> None:
        first, second = build_bank_scenarios(self.target, self.ids)
        for declaration in (first, second):
            result = validate_scenario(declaration, self.registry)
            self.assertEqual(result.configuration_sequence.transition_count, 6)
            self.assertEqual(result.configuration_sequence.status, "candidate")
            self.assertTrue(
                all(value for _, value in result.final_configuration.assignments)
            )

    def test_matched_baseline_workload_invariants_and_final_configuration(self) -> None:
        first, second = build_bank_scenarios(self.target, self.ids)
        self.assertEqual(first.baseline, second.baseline)
        self.assertEqual(first.target, second.target)
        self.assertEqual(first.identities, second.identities)
        self.assertEqual(first.invariants, second.invariants)
        self.assertEqual(first.program.steps[2:], second.program.steps[2:])
        self.assertEqual(
            first.program.steps[:2], tuple(reversed(second.program.steps[:2]))
        )
        a = validate_scenario(first, self.registry)
        b = validate_scenario(second, self.registry)
        self.assertEqual(a.final_configuration, b.final_configuration)
        self.assertNotEqual(
            a.configuration_sequence.sequence_id, b.configuration_sequence.sequence_id
        )

    def test_mapping_order_does_not_change_declarations(self) -> None:
        expected = build_bank_scenarios(self.target, self.ids)
        actual = build_bank_scenarios(
            self.target, dict(reversed(tuple(self.ids.items())))
        )
        self.assertEqual(actual, expected)
        for original in actual:
            self.assertEqual(
                ScenarioDefinition.model_validate_json(original.model_dump_json()),
                original,
            )

    def test_baseline_declares_all_false_flags_and_fixture_assertion(self) -> None:
        first, _ = build_bank_scenarios(self.target, self.ids)
        self.assertEqual(
            first.baseline.configuration.to_state().assignments,
            tuple((identifier, False) for identifier in self.ids.values()),
        )
        assertions = first.baseline.observation_expectations.assertions
        self.assertTrue(
            any(
                getattr(a, "path", ()) == ("fixture",) and a.expected == "bank-v1"
                for a in assertions
            )
        )
        for name in BANK_FLAG_NAMES:
            self.assertTrue(
                any(
                    getattr(a, "path", ()) == ("flags", name) and a.expected is False
                    for a in assertions
                )
            )

    def test_bad_mapping_shapes_and_names_rejected(self) -> None:
        for value in (
            None,
            [],
            {},
            {**self.ids, "unknown": 100},
            {
                **{k: v for k, v in self.ids.items() if k != BANK_FLAG_NAMES[0]},
                "unknown": 100,
            },
        ):
            with self.assertRaises(ValueError):
                build_bank_scenarios(self.target, value)

    def test_duplicate_or_invalid_numeric_ids_rejected(self) -> None:
        for value in (True, 0, -1, "10", 1 << 63, self.ids[BANK_FLAG_NAMES[1]]):
            with self.subTest(value=value), self.assertRaises(ValueError):
                build_bank_scenarios(
                    self.target, {**self.ids, BANK_FLAG_NAMES[0]: value}
                )

    def test_target_contracts_and_bypass_revalidated(self) -> None:
        with self.assertRaises(ValueError):
            build_bank_scenarios(None, self.ids)
        for overrides in (
            {"reset": ResetContract(path="/other")},
            {"observation": ObservationContract(path="/other")},
            {"base_url": "http://evil.invalid"},
        ):
            invalid = self.target.model_copy(
                update={
                    "registration": self.target.registration.model_copy(
                        update=overrides
                    )
                }
            )
            with self.assertRaises((ValueError, ValidationError)):
                build_bank_scenarios(invalid, self.ids)

    def test_input_mapping_is_not_retained_and_registry_binding_still_required(
        self,
    ) -> None:
        first, _ = build_bank_scenarios(self.target, self.ids)
        self.ids.clear()
        self.assertEqual(len(first.baseline.configuration.assignments), 6)
        with self.assertRaisesRegex(ValueError, "not registered"):
            validate_scenario(first, TargetRegistry())


if __name__ == "__main__":
    unittest.main()
