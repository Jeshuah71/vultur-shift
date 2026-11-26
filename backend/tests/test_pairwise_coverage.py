"""Independent pairwise denominators and observed-selection coverage checks."""

import math
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import PropertyMock, patch

from app.pairwise_coverage import verify_pairwise_coverage
from app.state_generator import BooleanStateSpace, ConfigurationState


class PairwiseCoverageTests(unittest.TestCase):
    def test_full_boolean_pair_universe(self) -> None:
        for size in (2, 3, 6, 10):
            with self.subTest(size=size):
                space = BooleanStateSpace(tuple(range(1, size + 1)))
                selected = frozenset(state.state_id for state in space)
                coverage = verify_pairwise_coverage(space, selected)
                self.assertEqual(coverage.total_required_pairs, 4 * math.comb(size, 2))
                self.assertEqual(
                    coverage.total_covered_pairs, coverage.total_required_pairs
                )
                self.assertEqual(coverage.uncovered_pairs, ())
                self.assertEqual(coverage.coverage_percentage, 100.0)
                self.assertEqual(coverage.reduction_percentage, 0.0)

    def test_partial_coverage_reports_actual_missing_interactions(self) -> None:
        space = BooleanStateSpace((2, 1))
        states = tuple(space)
        selected = frozenset((states[0].state_id, states[-1].state_id))
        coverage = verify_pairwise_coverage(space, selected)
        self.assertEqual(coverage.required_pairs, frozenset({
            ((1, False), (2, False)), ((1, False), (2, True)),
            ((1, True), (2, False)), ((1, True), (2, True)),
        }))
        self.assertEqual(coverage.total_covered_pairs, 2)
        self.assertEqual(coverage.coverage_percentage, 50.0)
        self.assertEqual(coverage.uncovered_pairs, (
            ((1, False), (2, True)), ((1, True), (2, False)),
        ))
        self.assertEqual(coverage.reduction_percentage, 50.0)
        with self.assertRaises(FrozenInstanceError):
            coverage.selected_state_count = 4

    def test_feasible_denominator_and_distinct_reduction_baselines(self) -> None:
        space = BooleanStateSpace((1, 2, 3))
        states = tuple(space)
        included = frozenset(state.state_id for state in states[:2])
        coverage = verify_pairwise_coverage(
            space, frozenset((states[0].state_id,)), included_state_ids=included,
        )
        self.assertEqual(coverage.exhaustive_state_count, 8)
        self.assertEqual(coverage.feasible_state_count, 2)
        self.assertEqual(coverage.selected_state_count, 1)
        self.assertEqual(coverage.total_required_pairs, 5)
        self.assertEqual(coverage.total_covered_pairs, 3)
        self.assertEqual(coverage.coverage_percentage, 60.0)
        self.assertEqual(coverage.reduction_percentage, 87.5)
        self.assertEqual(coverage.feasible_reduction_percentage, 50.0)

    def test_zero_one_and_no_feasible_states_are_not_applicable(self) -> None:
        for identifiers in ((), (1,)):
            space = BooleanStateSpace(identifiers)
            selected = frozenset(state.state_id for state in space)
            coverage = verify_pairwise_coverage(space, selected)
            self.assertEqual(coverage.total_required_pairs, 0)
            self.assertEqual(coverage.total_covered_pairs, 0)
            self.assertIsNone(coverage.coverage_percentage)
            self.assertEqual(coverage.reduction_percentage, 0.0)
        coverage = verify_pairwise_coverage(
            BooleanStateSpace((1, 2)), frozenset(), included_state_ids=frozenset(),
        )
        self.assertEqual(coverage.feasible_state_count, 0)
        self.assertEqual(coverage.selected_state_count, 0)
        self.assertIsNone(coverage.coverage_percentage)
        self.assertIsNone(coverage.feasible_reduction_percentage)

    def test_invalid_identifier_collections_and_unknown_ids(self) -> None:
        space = BooleanStateSpace((1,))
        for selected in (None, [], set(), (), frozenset({1}), frozenset({"unknown"})):
            with self.subTest(selected=selected), self.assertRaises(ValueError):
                verify_pairwise_coverage(space, selected)
        for included in ([], set(), frozenset({1}), frozenset({"unknown"})):
            with self.subTest(included=included), self.assertRaises(ValueError):
                verify_pairwise_coverage(
                    space, frozenset(), included_state_ids=included,
                )
        with patch.object(BooleanStateSpace, "__iter__") as iterator:
            with self.assertRaises(ValueError):
                verify_pairwise_coverage(space, frozenset({"one", "two", "three"}))
            iterator.assert_not_called()

    def test_infeasible_selection_rejected_before_enumeration(self) -> None:
        space = BooleanStateSpace((1, 2))
        states = tuple(space)
        with patch.object(BooleanStateSpace, "__iter__") as iterator:
            with self.assertRaises(ValueError):
                verify_pairwise_coverage(
                    space, frozenset((states[-1].state_id,)),
                    included_state_ids=frozenset((states[0].state_id,)),
                )
            iterator.assert_not_called()

    def test_invalid_and_altered_plans_are_rejected(self) -> None:
        for plan in (None, (), "space"):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                verify_pairwise_coverage(plan, frozenset())
        plan = BooleanStateSpace((1,))
        object.__setattr__(plan, "max_cases", 0)
        with self.assertRaises(ValueError):
            verify_pairwise_coverage(plan, frozenset())

    def test_duplicate_fingerprints_are_rejected(self) -> None:
        with patch.object(
            ConfigurationState, "state_id", new_callable=PropertyMock,
            return_value="state-v1-" + "0" * 64,
        ), self.assertRaises(ValueError):
            verify_pairwise_coverage(BooleanStateSpace((1,)), frozenset())
