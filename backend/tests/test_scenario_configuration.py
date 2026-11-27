"""Scenario configuration boundaries; no execution or external services."""

import unittest

from pydantic import ValidationError

from app.scenario_configuration import (
    BooleanAssignment,
    BooleanChange,
    ScenarioConfiguration,
)
from app.state_generator import MAX_FLAG_ID, MAX_FLAGS, BooleanStateSpace


class ScenarioConfigurationTests(unittest.TestCase):
    def test_canonical_state_matches_existing_generator(self) -> None:
        first = {"flag_id": 2, "value": True}
        second = {"flag_id": 1, "value": False}
        for assignments in ([first, second], [second, first]):
            configuration = ScenarioConfiguration(assignments=assignments)
            expected = next(
                state for state in BooleanStateSpace((1, 2))
                if state.assignments == ((1, False), (2, True))
            )
            self.assertEqual(configuration.to_state(), expected)
            self.assertEqual(configuration.to_state().state_id, expected.state_id)

    def test_json_round_trip_preserves_types_and_state(self) -> None:
        original = ScenarioConfiguration(
            assignments=[{"flag_id": MAX_FLAG_ID, "value": False}]
        )
        restored = ScenarioConfiguration.model_validate_json(original.model_dump_json())
        self.assertEqual(restored, original)
        self.assertIs(type(restored.assignments[0].flag_id), int)
        self.assertIs(type(restored.assignments[0].value), bool)

    def test_empty_and_maximum_configuration(self) -> None:
        self.assertEqual(
            ScenarioConfiguration().to_state(), next(iter(BooleanStateSpace(())))
        )
        configuration = ScenarioConfiguration(assignments=[
            {"flag_id": i + 1, "value": False} for i in range(MAX_FLAGS)
        ])
        self.assertEqual(len(configuration.assignments), MAX_FLAGS)
        with self.assertRaises(ValidationError):
            ScenarioConfiguration(assignments=[
                {"flag_id": i + 1, "value": False} for i in range(MAX_FLAGS + 1)
            ])

    def test_strict_identifiers_and_booleans(self) -> None:
        for identifier in (True, False, 0, -1, "1", 1.0, MAX_FLAG_ID + 1):
            with self.subTest(identifier=identifier), self.assertRaises(
                ValidationError
            ):
                BooleanAssignment(flag_id=identifier, value=True)
        for value in (0, 1, "true", None, 1.0):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                BooleanAssignment(flag_id=1, value=value)
            for field in ("previous_value", "new_value"):
                with self.subTest(field=field), self.assertRaises(ValidationError):
                    BooleanChange(**{
                        "flag_id": 1, "previous_value": False, "new_value": True,
                        field: value,
                    })

    def test_duplicate_identifiers_rejected_even_if_values_match(self) -> None:
        for value in (False, True):
            with self.subTest(value=value), self.assertRaises(ValidationError):
                ScenarioConfiguration(assignments=[
                    {"flag_id": 1, "value": False}, {"flag_id": 1, "value": value},
                ])

    def test_non_collections_and_iterators_not_consumed(self) -> None:
        def forbidden_iterator():
            raise AssertionError("Iterator must not be consumed")
            yield  # pragma: no cover

        for value in (None, {}, "[]", set(), forbidden_iterator()):
            with self.subTest(type=type(value)), self.assertRaises(ValidationError):
                ScenarioConfiguration(assignments=value)

    def test_input_aliases_and_frozen_nested_models(self) -> None:
        payload = [{"flag_id": 1, "value": True}]
        configuration = ScenarioConfiguration(assignments=payload)
        payload[0]["value"] = False
        payload.clear()
        self.assertTrue(configuration.assignments[0].value)
        with self.assertRaises(ValidationError):
            configuration.assignments = ()
        with self.assertRaises(ValidationError):
            configuration.assignments[0].value = False

    def test_unknown_fields_and_executable_declarations_rejected(self) -> None:
        for extra in ("expression", "command", "url", "authorized", "status"):
            with self.subTest(extra=extra), self.assertRaises(ValidationError):
                ScenarioConfiguration(**{extra: "synthetic"})
            with self.assertRaises(ValidationError):
                BooleanAssignment(flag_id=1, value=False, **{extra: "synthetic"})
            with self.assertRaises(ValidationError):
                BooleanChange(
                    flag_id=1, previous_value=False, new_value=True,
                    **{extra: "synthetic"},
                )

    def test_nested_validation_bypass_is_rechecked(self) -> None:
        invalid = BooleanAssignment.model_construct(flag_id=1, value=1)
        with self.assertRaises(ValidationError):
            ScenarioConfiguration(assignments=(invalid,))
        invalid_configuration = ScenarioConfiguration.model_construct(
            assignments=(invalid,)
        )
        with self.assertRaises(ValidationError):
            ScenarioConfiguration.model_validate(invalid_configuration)
        invalid_change = BooleanChange.model_construct(
            flag_id=1, previous_value=False, new_value=False
        )
        with self.assertRaises(ValidationError):
            BooleanChange.model_validate(invalid_change)

    def test_changes_support_both_directions_but_reject_no_ops(self) -> None:
        for previous in (False, True):
            change = BooleanChange(
                flag_id=1, previous_value=previous, new_value=not previous
            )
            self.assertEqual(change.previous_value, previous)
            with self.assertRaises(ValidationError):
                BooleanChange(flag_id=1, previous_value=previous, new_value=previous)


if __name__ == "__main__":
    unittest.main()
