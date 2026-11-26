"""Monotonic path generation: independent path checks and bounded work."""

import unittest
from dataclasses import FrozenInstanceError, replace
from itertools import permutations
from math import factorial
from types import MappingProxyType
from unittest.mock import patch

from app.constraint_engine import ConstraintEngine
from app.constraint_models import ConstraintSet
from app.graph_models import StateGraph
from app.sequence_generator import generate_transition_sequences
from app.sequence_models import CandidateSequence
from app.state_generator import BooleanStateSpace, ConfigurationState
from app.state_graph import build_state_graph


class SequenceGeneratorTests(unittest.TestCase):
    def fixture(self, count):
        space = BooleanStateSpace(tuple(range(1, count + 1)))
        states = tuple(space)
        return build_state_graph(space), states[0].state_id, states[-1].state_id

    def test_required_factorial_counts_and_valid_paths(self):
        for count in (1, 2, 3, 6):
            graph, start, end = self.fixture(count)
            result = generate_transition_sequences(graph, start, end)
            self.assertEqual(result.sequence_count, factorial(count))
            self.assertEqual(result.candidate_order_count, factorial(count))
            self.assertEqual(result.blocked_order_count, 0)
            self.assertEqual(result.status, "generated")
            self.assertEqual(len({s.sequence_id for s in result.sequences}),
                             factorial(count))
            for sequence in result.sequences:
                self.assertEqual(sequence.transition_count, count)
                self.assertEqual(sequence.state_ids[0], start)
                self.assertEqual(sequence.target_state_id, end)
                self.assertEqual(sequence.status, "candidate")
                self.assertEqual(len(set(sequence.state_ids)), count + 1)
                for index, edge in enumerate(sequence.transitions):
                    self.assertEqual(edge.source_id, sequence.state_ids[index])
                    self.assertEqual(edge.target_id, sequence.state_ids[index + 1])
                    self.assertIn(edge, graph.adjacency[edge.source_id])
                    before = dict(graph.nodes[edge.source_id].assignments)
                    after = dict(graph.nodes[edge.target_id].assignments)
                    self.assertEqual([f for f in before if before[f] != after[f]],
                                     [edge.flag_id])
                    self.assertEqual(before[edge.flag_id], edge.previous_value)
                    self.assertEqual(after[edge.flag_id], edge.new_value)

    def test_exact_order_and_determinism(self):
        graph, start, end = self.fixture(3)
        first = generate_transition_sequences(graph, start, end)
        self.assertEqual(first, generate_transition_sequences(graph, start, end))
        self.assertEqual(
            [tuple(e.flag_id for e in s.transitions) for s in first.sequences],
            list(permutations((1, 2, 3))),
        )
        reordered = build_state_graph(BooleanStateSpace((3, 1, 2)))
        self.assertEqual(first, generate_transition_sequences(reordered, start, end))

    def test_mixed_activation_and_deactivation(self):
        space = BooleanStateSpace((1, 2, 3))
        states = tuple(space)
        graph = build_state_graph(space)
        start, end = states[4].state_id, states[2].state_id
        result = generate_transition_sequences(graph, start, end)
        self.assertEqual(result.sequence_count, 2)
        for sequence in result.sequences:
            self.assertEqual({e.flag_id for e in sequence.transitions}, {1, 2})
            self.assertEqual(sequence.target_state_id, end)
            self.assertTrue(all(dict(graph.nodes[s].assignments)[3] is False
                                for s in sequence.state_ids))

    def test_constraint_engine_filters_intermediate_states(self):
        space = BooleanStateSpace((1, 2))
        states = tuple(space)
        constraints = ConstraintSet.model_validate({"rules": [{
            "rule_id": "requires", "conditions": [
                {"flag_id": 1, "value": True},
                {"flag_id": 2, "value": False},
            ],
        }]})
        feasible = ConstraintEngine(space, constraints).filter_states()
        graph = build_state_graph(space, included_state_ids=feasible.feasible_state_ids)
        result = generate_transition_sequences(
            graph, states[0].state_id, states[-1].state_id
        )
        self.assertEqual((result.sequence_count, result.blocked_order_count), (1, 1))
        self.assertEqual([e.flag_id for e in result.sequences[0].transitions], [2, 1])

    def test_unreachable_monotonic_target_report(self):
        space = BooleanStateSpace((1, 2))
        states = tuple(space)
        start, end = states[0].state_id, states[-1].state_id
        graph = build_state_graph(space, included_state_ids=frozenset({start, end}))
        result = generate_transition_sequences(graph, start, end)
        self.assertEqual(result.status, "no_monotonic_path")
        self.assertEqual(result.sequence_count, 0)
        self.assertEqual(result.candidate_order_count, 2)
        self.assertEqual(result.blocked_order_count, 2)

    def test_no_monotonic_path_does_not_claim_general_unreachability(self):
        space = BooleanStateSpace((1, 2, 3))
        states = {tuple(value for _, value in s.assignments): s for s in space}
        # A real detour exists through flag 3, which monotonic planning leaves off.
        path = ((False, False, False), (False, False, True),
                (True, False, True), (True, True, True), (True, True, False))
        graph = build_state_graph(space, included_state_ids=frozenset(
            states[values].state_id for values in path
        ))
        result = generate_transition_sequences(
            graph, states[path[0]].state_id, states[path[-1]].state_id
        )
        self.assertEqual(result.status, "no_monotonic_path")
        for before, after in zip(path, path[1:]):
            self.assertTrue(any(e.target_id == states[after].state_id
                                for e in graph.adjacency[states[before].state_id]))

    def test_identical_endpoints_including_empty_flag_space(self):
        for count in (0, 3):
            graph, start, _ = self.fixture(count)
            result = generate_transition_sequences(
                graph, start, start, max_sequence_length=0, max_candidate_orders=1
            )
            self.assertEqual(result.status, "unchanged")
            self.assertEqual(result.candidate_order_count, 1)
            self.assertEqual(result.sequence_count, 1)
            self.assertEqual(result.blocked_order_count, 0)
            self.assertEqual(result.sequences[0].state_ids, (start,))

    def test_resource_limits_precede_permutation_enumeration(self):
        for count, budgets in (
            (7, {}), (6, {"max_candidate_orders": 719}),
            (3, {"max_sequence_length": 2}),
        ):
            graph, start, end = self.fixture(count)
            with patch("app.sequence_generator.permutations",
                       side_effect=AssertionError("Must reject before enumeration")):
                with self.assertRaises(ValueError):
                    generate_transition_sequences(graph, start, end, **budgets)
        graph, start, end = self.fixture(6)
        self.assertEqual(generate_transition_sequences(
            graph, start, end, max_candidate_orders=720
        ).sequence_count, 720)

    def test_candidate_budget_includes_blocked_orders(self):
        space = BooleanStateSpace((1, 2, 3))
        states = tuple(space)
        start, end = states[0].state_id, states[-1].state_id
        graph = build_state_graph(space, included_state_ids=frozenset({start, end}))
        with self.assertRaises(ValueError):
            generate_transition_sequences(graph, start, end, max_candidate_orders=5)

    def test_invalid_budgets_and_endpoints(self):
        graph, start, end = self.fixture(2)
        for name, values in (
            ("max_candidate_orders", (True, 0, -1, 1025, 2.0, "2")),
            ("max_sequence_length", (True, -1, 11, 2.0, "2")),
        ):
            for value in values:
                with self.subTest(name=name, value=value), self.assertRaises(
                    ValueError
                ):
                    generate_transition_sequences(graph, start, end, **{name: value})
        for initial, target in (("missing", end), (start, "missing"), (None, end)):
            with self.assertRaises(ValueError):
                generate_transition_sequences(graph, initial, target)
        empty = build_state_graph(BooleanStateSpace(()), included_state_ids=frozenset())
        with self.assertRaises(ValueError):
            generate_transition_sequences(empty, start, end)

    def test_malformed_graphs_rejected(self):
        graph, start, end = self.fixture(1)
        edge = graph.adjacency[start][0]
        malformed = [
            {}, replace(graph, nodes=dict(graph.nodes)),
            replace(graph, adjacency=MappingProxyType({start: ()})),
            replace(graph, nodes=MappingProxyType({start: ConfigurationState(
                ((1, 0),)
            ), end: graph.nodes[end]})),
        ]
        for changed in (
            replace(edge, target_id="missing"), replace(edge, source_id=end),
            replace(edge, previous_value=True), replace(edge, flag_id=True),
        ):
            malformed.append(replace(graph, adjacency=MappingProxyType({
                start: (changed,), end: graph.adjacency[end],
            })))
        malformed.append(StateGraph(graph.flag_ids, graph.nodes, MappingProxyType({
            start: (), end: graph.adjacency[end],
        })))
        for item in malformed:
            with self.subTest(item_type=type(item)), self.assertRaises(ValueError):
                generate_transition_sequences(item, start, end)

    def test_stable_identifiers_and_frozen_output(self):
        graph, start, end = self.fixture(2)
        result = generate_transition_sequences(graph, start, end)
        first, second = result.sequences
        self.assertNotEqual(first.sequence_id, second.sequence_id)
        self.assertEqual(first.sequence_id, CandidateSequence(
            first.initial_state_id, first.transitions
        ).sequence_id)
        self.assertNotEqual(CandidateSequence(start, ()).sequence_id,
                            CandidateSequence(end, ()).sequence_id)
        self.assertNotEqual(first.sequence_id, replace(
            first, transitions=(replace(first.transitions[0], new_value=False),)
        ).sequence_id)
        with self.assertRaises(FrozenInstanceError):
            first.status = "verified"
        with self.assertRaises(FrozenInstanceError):
            result.sequences = ()
