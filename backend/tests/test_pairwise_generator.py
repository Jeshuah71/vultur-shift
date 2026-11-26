"""Greedy selection tests include independent evidence and adversarial caches."""

import math
import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import patch

from app.pairwise_coverage import verify_pairwise_coverage
from app.pairwise_generator import generate_pairwise_suite
from app.state_generator import MAX_CASES, BooleanStateSpace
from app.state_graph import build_state_graph


class PairwiseGeneratorTests(unittest.TestCase):
    def test_complete_coverage_reduction_and_no_duplicates(self) -> None:
        for size in (2, 3, 6, 10):
            with self.subTest(size=size):
                space = BooleanStateSpace(tuple(range(1, size + 1)))
                result = generate_pairwise_suite(space)
                identifiers = frozenset(
                    state.state_id for state in result.selected_states
                )
                self.assertEqual(len(identifiers), len(result.selected_states))
                self.assertEqual(
                    result.coverage.total_required_pairs, 4 * math.comb(size, 2)
                )
                self.assertEqual(result.coverage.coverage_percentage, 100.0)
                self.assertEqual(result.coverage.uncovered_pairs, ())
                self.assertEqual(
                    result.coverage, verify_pairwise_coverage(space, identifiers)
                )
                if size >= 3:
                    self.assertLess(len(result.selected_states), space.state_count)
                    self.assertGreater(result.coverage.reduction_percentage, 0)
                else:
                    self.assertEqual(len(result.selected_states), 4)
                self.assertEqual(result.optimality, "not_proven")

    def test_deterministic_first_candidate_tie_breaking(self) -> None:
        space = BooleanStateSpace((3, 1, 2))
        candidates = tuple(space)
        first = generate_pairwise_suite(space)
        second = generate_pairwise_suite(BooleanStateSpace((2, 3, 1)))
        self.assertEqual(first, second)
        self.assertEqual(
            first.selected_states, tuple(candidates[index] for index in (0, 3, 5, 6))
        )
        self.assertEqual(first.selected_states[0], candidates[0])

    def test_feasible_universe_and_f06_identifier_compatibility(self) -> None:
        space = BooleanStateSpace((1, 2, 3))
        included = frozenset(state.state_id for state in tuple(space)[:2])
        result = generate_pairwise_suite(space, included_state_ids=included)
        graph = build_state_graph(space, included_state_ids=included)
        self.assertEqual(
            frozenset(state.state_id for state in result.selected_states),
            frozenset(graph.nodes),
        )
        self.assertEqual(result.coverage.total_required_pairs, 5)
        self.assertEqual(result.coverage.coverage_percentage, 100.0)
        self.assertEqual(result.coverage.exhaustive_state_count, 8)
        self.assertEqual(result.coverage.feasible_state_count, 2)
        self.assertEqual(result.coverage.reduction_percentage, 75.0)
        self.assertEqual(result.coverage.feasible_reduction_percentage, 0.0)

    def test_zero_one_flag_preserve_all_feasible_configurations(self) -> None:
        for flags in ((), (1,)):
            with self.subTest(flags=flags):
                space = BooleanStateSpace(flags)
                result = generate_pairwise_suite(space)
                self.assertEqual(result.selected_states, tuple(space))
                self.assertIsNone(result.coverage.coverage_percentage)
                self.assertEqual(result.coverage.reduction_percentage, 0.0)
        space = BooleanStateSpace((1,))
        included = frozenset((next(iter(space)).state_id,))
        result = generate_pairwise_suite(
            space, included_state_ids=included, max_selected_states=1,
        )
        self.assertEqual(len(result.selected_states), 1)

    def test_no_feasible_states_and_zero_selection_budget(self) -> None:
        result = generate_pairwise_suite(
            BooleanStateSpace((1, 2)), included_state_ids=frozenset(),
            max_selected_states=0,
        )
        self.assertEqual(result.selected_states, ())
        self.assertEqual(result.coverage.feasible_state_count, 0)
        self.assertEqual(result.coverage.total_required_pairs, 0)
        self.assertIsNone(result.coverage.coverage_percentage)
        self.assertIsNone(result.coverage.feasible_reduction_percentage)

    def test_insufficient_budget_rejects_partial_success(self) -> None:
        for flags, budget in (((), 0), ((1,), 1), ((1, 2), 3), ((1, 2, 3), 3)):
            with self.subTest(flags=flags), self.assertRaises(ValueError):
                generate_pairwise_suite(
                    BooleanStateSpace(flags), max_selected_states=budget
                )
        exact = generate_pairwise_suite(
            BooleanStateSpace((1, 2, 3)), max_selected_states=4
        )
        self.assertEqual(len(exact.selected_states), 4)

    def test_invalid_budgets_fail_before_candidate_work(self) -> None:
        for budget in (-1, True, 1.5, "4", None, MAX_CASES + 1):
            with self.subTest(budget=budget), patch(
                "app.pairwise_generator.verify_pairwise_coverage"
            ) as verifier, self.assertRaises(ValueError):
                generate_pairwise_suite(
                    BooleanStateSpace((1, 2)), max_selected_states=budget
                )
            verifier.assert_not_called()

    def test_unknown_subset_rejected_before_pair_cache(self) -> None:
        for included in ([], set(), frozenset({"unknown"})):
            with self.subTest(included=included), patch(
                "app.pairwise_generator.combinations"
            ) as pairs, self.assertRaises(ValueError):
                generate_pairwise_suite(
                    BooleanStateSpace((1, 2)), included_state_ids=included
                )
            pairs.assert_not_called()

    def test_invalid_and_altered_plans_rejected(self) -> None:
        for plan in (None, (), "space"):
            with self.subTest(plan=plan), self.assertRaises(ValueError):
                generate_pairwise_suite(plan)
        plan = BooleanStateSpace((1,))
        object.__setattr__(plan, "flag_ids", tuple(range(1, 12)))
        with self.assertRaises(ValueError):
            generate_pairwise_suite(plan)

    def test_independent_verifier_detects_incorrect_greedy_cache(self) -> None:
        space = BooleanStateSpace((1, 2, 3))
        required = verify_pairwise_coverage(space, frozenset()).required_pairs
        # Deliberately lie that every candidate covers the whole universe.
        # Greedy bookkeeping accepts one state; independent recomputation must fail.
        with patch(
            "app.pairwise_generator.combinations", return_value=required
        ), self.assertRaisesRegex(
            RuntimeError, "Independent pairwise verification failed"
        ):
            generate_pairwise_suite(space)

    def test_missing_candidate_interactions_cannot_loop_or_claim_coverage(self) -> None:
        with patch(
            "app.pairwise_generator.combinations", return_value=()
        ), self.assertRaisesRegex(RuntimeError, "No candidate covers"):
            generate_pairwise_suite(BooleanStateSpace((1, 2)))

    def test_result_and_optimality_label_are_immutable(self) -> None:
        result = generate_pairwise_suite(BooleanStateSpace((1, 2, 3)))
        self.assertIsInstance(result.selected_states, tuple)
        self.assertEqual(result.algorithm, "deterministic_greedy_set_cover")
        with self.assertRaises(FrozenInstanceError):
            result.optimality = "proven"
