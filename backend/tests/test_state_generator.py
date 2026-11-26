"""Pure F05 tests: no services, framework dependencies or credentials required."""

import subprocess
import sys
import unittest
from dataclasses import FrozenInstanceError
from pathlib import Path
from unittest.mock import PropertyMock, patch

from app.integrations.feature_models import FeatureSummary
from app.state_generator import (
    MAX_CASES,
    MAX_FLAG_ID,
    MAX_FLAGS,
    BooleanStateSpace,
    ConfigurationState,
)


class StateGeneratorTests(unittest.TestCase):
    def test_two_flag_order(self) -> None:
        space = BooleanStateSpace((2, 1), max_cases=4)
        self.assertEqual(space.flag_ids, (1, 2))
        self.assertEqual(space.state_count, 4)
        self.assertEqual([state.assignments for state in space], [
            ((1, False), (2, False)), ((1, False), (2, True)),
            ((1, True), (2, False)), ((1, True), (2, True)),
        ])

    def test_counts_and_uniqueness_through_hard_limit(self) -> None:
        for size in range(MAX_FLAGS + 1):
            with self.subTest(size=size):
                space = BooleanStateSpace(tuple(range(1, size + 1)))
                states = list(space)
                self.assertEqual(space.state_count, 2 ** size)
                self.assertEqual(len(states), space.state_count)
                self.assertEqual(
                    len({state.assignments for state in states}), len(states)
                )
                self.assertEqual(len({state.state_id for state in states}), len(states))
                for state in states:
                    self.assertEqual(len(state.assignments), size)
                    self.assertTrue(all(
                        type(value) is bool for _, value in state.assignments
                    ))

    def test_empty_input_has_one_empty_configuration(self) -> None:
        space = BooleanStateSpace((), max_cases=1)
        states = list(space)
        self.assertEqual(space.state_count, 1)
        self.assertEqual(len(states), 1)
        self.assertEqual(states[0].assignments, ())
        self.assertEqual(states[0].state_id, list(BooleanStateSpace(()))[0].state_id)

    def test_duplicates_rejected(self) -> None:
        for identifiers in ((1, 1), (2, 1, 2)):
            with self.subTest(ids=identifiers), self.assertRaises(ValueError):
                BooleanStateSpace(identifiers)

    def test_invalid_identifiers_and_containers_rejected(self) -> None:
        for identifiers in (
            [1, 2], {1, 2}, "12", None, (0,), (-1,), (True,),
            (1.5,), ("1",), (None,), ([],), (MAX_FLAG_ID + 1,),
        ):
            with self.subTest(ids=identifiers), self.assertRaises(ValueError):
                BooleanStateSpace(identifiers)

    def test_arbitrary_iterator_is_not_consumed(self) -> None:
        def forbidden_input():
            raise AssertionError("Input iterator must not be consumed")
            yield 1

        with self.assertRaises(ValueError):
            BooleanStateSpace(forbidden_input())

    def test_invalid_budgets_rejected(self) -> None:
        for budget in (0, -1, True, 1.5, "4", None, MAX_CASES + 1):
            with self.subTest(budget=budget), self.assertRaises(ValueError):
                BooleanStateSpace((1,), max_cases=budget)

    def test_budget_checked_before_state_generation(self) -> None:
        with patch("app.state_generator.product") as product_factory, patch(
            "app.state_generator.ConfigurationState"
        ) as state_factory:
            with self.assertRaises(ValueError):
                BooleanStateSpace((1, 2, 3), max_cases=7)
            product_factory.assert_not_called()
            state_factory.assert_not_called()
        self.assertEqual(len(list(BooleanStateSpace((1, 2, 3), max_cases=8))), 8)

    def test_flag_limit_precedes_power_calculation(self) -> None:
        with patch.object(
            BooleanStateSpace, "state_count", new_callable=PropertyMock
        ) as count:
            with self.assertRaises(ValueError):
                BooleanStateSpace(tuple(range(1, MAX_FLAGS + 2)))
            count.assert_not_called()

    def test_lazy_generation_and_repeatable_iteration(self) -> None:
        with patch(
            "app.state_generator.ConfigurationState", wraps=ConfigurationState
        ) as factory:
            space = BooleanStateSpace((1, 2))
            iterator = iter(space)
            factory.assert_not_called()
            self.assertEqual(next(iterator).assignments, ((1, False), (2, False)))
            self.assertEqual(factory.call_count, 1)
            next(iterator)
            self.assertEqual(factory.call_count, 2)
        self.assertEqual(list(space), list(space))

    def test_selection_order_and_budget_do_not_change_identifiers(self) -> None:
        first = list(BooleanStateSpace((3, 1, 2), max_cases=8))
        second = list(BooleanStateSpace((2, 3, 1), max_cases=MAX_CASES))
        self.assertEqual(first, second)
        self.assertEqual(
            [state.state_id for state in first], [state.state_id for state in second]
        )
        ids = {
            state.state_id
            for flag in (1, 2)
            for state in BooleanStateSpace((flag,))
        }
        self.assertEqual(len(ids), 4)
        self.assertEqual(
            list(BooleanStateSpace((2, 1)))[1].state_id,
            "state-v1-7a9145c74c536decc4967232eb0c0808d1ad47a67d19bd84e8908ec616ed1265",
        )

    def test_identifiers_stable_across_process_hash_seeds(self) -> None:
        script = (
            "from app.state_generator import BooleanStateSpace; "
            "print([s.state_id for s in BooleanStateSpace((2, 1))])"
        )
        outputs = []
        for seed in (1, 2):
            # -S excludes site packages, demonstrating standard-library-only use.
            # Supply a minimal environment rather than copying real credentials.
            result = subprocess.run(
                [sys.executable, "-B", "-S", "-c", script],
                cwd=Path(__file__).resolve().parents[1],
                env={"PYTHONHASHSEED": str(seed)},
                check=True, capture_output=True, text=True, timeout=10,
            )
            outputs.append(result.stdout)
        self.assertEqual(outputs[0], outputs[1])

    def test_models_are_immutable(self) -> None:
        space = BooleanStateSpace((1,))
        state = next(iter(space))
        with self.assertRaises(FrozenInstanceError):
            space.max_cases = MAX_CASES + 1
        with self.assertRaises(FrozenInstanceError):
            space.flag_ids = (2,)
        with self.assertRaises(FrozenInstanceError):
            state.assignments = ((1, True),)

    def test_maximum_identifier_is_supported(self) -> None:
        states = list(BooleanStateSpace((MAX_FLAG_ID,)))
        self.assertEqual(len(states), 2)
        self.assertNotEqual(states[0].state_id, states[1].state_id)

    def test_selected_f02_identifiers_without_mutating_discovery(self) -> None:
        features = tuple(FeatureSummary(
            id=identifier, name="synthetic_flag", project=1,
            state_available=True, enabled=False, value_type="null",
        ) for identifier in (2, 1))
        space = BooleanStateSpace(tuple(feature.id for feature in features))
        self.assertEqual(space.flag_ids, (1, 2))
        self.assertEqual(len(list(space)), 4)
        self.assertTrue(all(feature.enabled is False for feature in features))
