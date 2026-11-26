"""Pure constraint truth tables and integration with graph/pairwise cores."""

import unittest
from dataclasses import FrozenInstanceError

from app.constraint_engine import ConstraintEngine
from app.constraint_models import ConstraintSet
from app.pairwise_generator import generate_pairwise_suite
from app.state_generator import BooleanStateSpace, ConfigurationState
from app.state_graph import build_state_graph


def rules(*definitions):
    return ConstraintSet.model_validate({"rules": [
        {"rule_id": name, "conditions": [
            {"flag_id": flag, "value": value} for flag, value in conditions
        ]} for name, conditions in definitions
    ]})


class ConstraintEngineTests(unittest.TestCase):
    def test_dependency_truth_table(self):
        engine = ConstraintEngine(
            BooleanStateSpace((1, 2)),
            rules(("requires", ((1, True), (2, False)))),
        )
        result = engine.filter_states()
        self.assertEqual(
            [row.is_valid for row in result.evaluations],
            [True, True, False, True],
        )
        self.assertEqual(result.feasible_state_count, 3)
        self.assertEqual(result.rejected_state_count, 1)
        self.assertEqual(result.invalid_states[0].assignments, ((1, True), (2, False)))

    def test_mutual_exclusion_truth_table(self):
        result = ConstraintEngine(
            BooleanStateSpace((1, 2)),
            rules(("exclusive", ((1, True), (2, True)))),
        ).filter_states()
        self.assertEqual(
            [row.is_valid for row in result.evaluations],
            [True, True, True, False],
        )

    def test_multiple_violations_and_deterministic_rule_order(self):
        definitions = (
            ("z_rule", ((1, True), (2, False))),
            ("a_rule", ((1, True), (3, False))),
        )
        first = ConstraintEngine(BooleanStateSpace((3, 1, 2)), rules(*definitions))
        second = ConstraintEngine(
            BooleanStateSpace((1, 2, 3)), rules(*reversed(definitions))
        )
        self.assertEqual(first.filter_states(), second.filter_states())
        row = first.evaluate(ConfigurationState(((1, True), (2, False), (3, False))))
        self.assertEqual(row.violated_constraints, ("a_rule", "z_rule"))
        self.assertEqual(row.satisfied_constraints, ())
        for row in first.filter_states().evaluations:
            self.assertEqual(
                set(row.satisfied_constraints) | set(row.violated_constraints),
                {"a_rule", "z_rule"},
            )

    def test_empty_constraints_and_empty_flag_space(self):
        for count in (0, 1, 3):
            result = ConstraintEngine(
                BooleanStateSpace(tuple(range(1, count + 1))), ConstraintSet()
            ).filter_states()
            self.assertEqual(result.total_state_count, 2 ** count)
            self.assertEqual(result.feasible_state_count, 2 ** count)
            self.assertEqual(result.invalid_states, ())
            self.assertEqual(result.impossible_pairs, frozenset())

    def test_unknown_references_rejected_even_in_unmatched_conditions(self):
        with self.assertRaises(ValueError):
            ConstraintEngine(
                BooleanStateSpace((1,)),
                rules(("unknown", ((1, False), (2, True)))),
            )

    def test_contradictions_retain_all_rejected_states(self):
        space = BooleanStateSpace((1, 2))
        result = ConstraintEngine(space, rules(
            ("no_true", ((1, True),)), ("no_false", ((1, False),)),
        )).filter_states()
        self.assertEqual(result.total_state_count, 4)
        self.assertEqual(result.feasible_state_count, 0)
        self.assertEqual(result.rejected_state_count, 4)
        self.assertEqual(result.valid_states, ())
        self.assertEqual(result.invalid_states, tuple(space))
        self.assertEqual(result.feasible_pair_count, 0)
        self.assertEqual(result.impossible_pair_count, 4)
        graph = build_state_graph(space, included_state_ids=result.feasible_state_ids)
        self.assertEqual((graph.node_count, graph.edge_count), (0, 0))
        suite = generate_pairwise_suite(
            space, included_state_ids=result.feasible_state_ids
        )
        self.assertEqual(suite.selected_states, ())
        self.assertIsNone(suite.coverage.coverage_percentage)

    def test_graph_and_pairwise_use_feasible_denominator(self):
        space = BooleanStateSpace((1, 2))
        result = ConstraintEngine(
            space, rules(("requires", ((1, True), (2, False))))
        ).filter_states()
        self.assertEqual(result.feasible_pair_count, 3)
        self.assertEqual(result.impossible_pairs, frozenset({((1, True), (2, False))}))
        graph = build_state_graph(space, included_state_ids=result.feasible_state_ids)
        self.assertEqual((graph.node_count, graph.edge_count), (3, 4))
        self.assertEqual(set(graph.nodes), result.feasible_state_ids)
        suite = generate_pairwise_suite(
            space, included_state_ids=result.feasible_state_ids
        )
        self.assertEqual(suite.coverage.total_required_pairs, 3)
        self.assertEqual(suite.coverage.coverage_percentage, 100)
        self.assertFalse(suite.coverage.uncovered_pairs)

    def test_reject_noncanonical_direct_states(self):
        engine = ConstraintEngine(BooleanStateSpace((1, 2)), ConstraintSet())
        for assignments in (
            [], (), ((1, False),), ((2, False), (1, False)),
            ((True, False), (2, False)), ((1, 0), (2, False)),
            ([1, False], (2, False)), ((1,), (2, False)),
            ((1, False, True), (2, False)),
        ):
            with self.subTest(assignments=assignments), self.assertRaises(ValueError):
                engine.evaluate(ConfigurationState(assignments))
        with self.assertRaises(ValueError):
            engine.evaluate({})

    def test_input_types_and_bypassed_model_revalidation(self):
        space = BooleanStateSpace((1, 2))
        for plan, constraints in (({}, ConstraintSet()), (space, {})):
            with self.assertRaises(ValueError):
                ConstraintEngine(plan, constraints)
        forged = ConstraintSet.model_construct(rules=({"kind": "expression"},))
        with self.assertRaises(ValueError):
            ConstraintEngine(space, forged)

    def test_resource_bounds_and_maximum_plan(self):
        with self.assertRaises(ValueError):
            BooleanStateSpace((1, 2), max_cases=3)
        with self.assertRaises(ValueError):
            BooleanStateSpace(tuple(range(1, 12)))
        definitions = tuple(
            (f"rule_{number}", tuple(
                (index + 1, bool(number & (1 << index))) for index in range(5)
            )) for number in range(32)
        )
        result = ConstraintEngine(
            BooleanStateSpace(tuple(range(1, 11))), rules(*definitions)
        ).filter_states()
        self.assertEqual(result.total_state_count, 1024)
        self.assertEqual(result.rejected_state_count, 1024)
        self.assertTrue(all(len(row.violated_constraints) == 1
                            for row in result.evaluations))

    def test_results_are_immutable_and_partition_original_states(self):
        space = BooleanStateSpace((1, 2, 3))
        result = ConstraintEngine(
            space, rules(("requires", ((1, True), (2, False))))
        ).filter_states()
        valid = {state.state_id for state in result.valid_states}
        invalid = {state.state_id for state in result.invalid_states}
        self.assertFalse(valid & invalid)
        self.assertEqual(valid | invalid, {state.state_id for state in space})
        self.assertEqual(result.feasible_pairs | result.impossible_pairs,
                         frozenset(
                             ((a, x), (b, y))
                             for a in (1, 2) for b in range(a + 1, 4)
                             for x in (False, True) for y in (False, True)
                         ))
        self.assertFalse(result.feasible_pairs & result.impossible_pairs)
        with self.assertRaises(FrozenInstanceError):
            result.evaluations = ()
        with self.assertRaises(FrozenInstanceError):
            result.evaluations[0].violated_constraints = ()
