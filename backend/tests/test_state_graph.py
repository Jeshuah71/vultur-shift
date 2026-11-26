"""Pure graph integrity, neighbor, determinism and allocation-budget checks."""

import unittest
from dataclasses import FrozenInstanceError
from unittest.mock import PropertyMock, patch

from app.graph_models import StateTransition
from app.state_generator import MAX_CASES, BooleanStateSpace, ConfigurationState
from app.state_graph import MAX_EDGES, build_state_graph


class StateGraphTests(unittest.TestCase):
    def test_hypercube_counts_and_f05_identifiers(self) -> None:
        for flags, nodes, edges in (
            (1, 2, 2), (2, 4, 8), (3, 8, 24), (6, 64, 384), (10, 1024, 10240),
        ):
            with self.subTest(flags=flags):
                space = BooleanStateSpace(tuple(range(1, flags + 1)))
                graph = build_state_graph(space)
                self.assertEqual(graph.node_count, nodes)
                self.assertEqual(graph.edge_count, edges)
                self.assertEqual(
                    tuple(graph.nodes), tuple(state.state_id for state in space)
                )
                self.assertEqual(set(graph.adjacency), set(graph.nodes))
                self.assertTrue(all(
                    len(outgoing) == flags for outgoing in graph.adjacency.values()
                ))

    def test_hamming_distance_metadata_endpoints_and_reverse_edges(self) -> None:
        graph = build_state_graph(BooleanStateSpace((9, 1, 4)))
        edges = tuple(graph.iter_edges())
        by_pair = {(edge.source_id, edge.target_id): edge for edge in edges}
        self.assertEqual(len(by_pair), len(edges))
        self.assertEqual(len({edge.edge_id for edge in edges}), len(edges))
        for source_id, outgoing in graph.adjacency.items():
            for edge in outgoing:
                self.assertEqual(edge.source_id, source_id)
                self.assertIn(edge.target_id, graph.nodes)
                self.assertNotEqual(edge.source_id, edge.target_id)
                source = dict(graph.nodes[edge.source_id].assignments)
                target = dict(graph.nodes[edge.target_id].assignments)
                changed = [flag for flag in source if source[flag] != target[flag]]
                self.assertEqual(changed, [edge.flag_id])
                self.assertIs(edge.previous_value, source[edge.flag_id])
                self.assertIs(edge.new_value, target[edge.flag_id])
                self.assertEqual(edge.status, "possible")
                reverse = by_pair[(edge.target_id, edge.source_id)]
                self.assertEqual(reverse.flag_id, edge.flag_id)
                self.assertIs(reverse.previous_value, edge.new_value)
                self.assertIs(reverse.new_value, edge.previous_value)
                self.assertNotEqual(edge.edge_id, reverse.edge_id)

    def test_deterministic_node_and_adjacency_order(self) -> None:
        first = build_state_graph(BooleanStateSpace((3, 1, 2)))
        second = build_state_graph(BooleanStateSpace((2, 3, 1)), max_edges=24)
        self.assertEqual(tuple(first.nodes), tuple(second.nodes))
        self.assertEqual(tuple(first.iter_edges()), tuple(second.iter_edges()))
        for outgoing in first.adjacency.values():
            self.assertEqual([edge.flag_id for edge in outgoing], [1, 2, 3])
        retained = tuple(first.nodes)[:-1]
        subset = build_state_graph(
            BooleanStateSpace((1, 2, 3)),
            included_state_ids=frozenset(reversed(retained)),
        )
        repeated = build_state_graph(
            BooleanStateSpace((3, 2, 1)), included_state_ids=frozenset(retained),
        )
        self.assertEqual(tuple(subset.nodes), tuple(repeated.nodes))
        self.assertEqual(tuple(subset.iter_edges()), tuple(repeated.iter_edges()))

    def test_excluded_neighbors_match_independent_small_pairwise_oracle(self) -> None:
        space = BooleanStateSpace((1, 2))
        retained = frozenset(state.state_id for state in tuple(space)[:-1])
        graph = build_state_graph(space, included_state_ids=retained)
        self.assertEqual(graph.node_count, 3)
        self.assertEqual(graph.edge_count, 4)
        # Pairwise comparison is affordable as a tiny independent test oracle;
        # the production algorithm uses direct neighbors instead.
        expected = set()
        for source_id, source in graph.nodes.items():
            for target_id, target in graph.nodes.items():
                differences = sum(
                    left[1] != right[1]
                    for left, right in zip(
                        source.assignments, target.assignments, strict=True
                    )
                )
                if differences == 1:
                    expected.add((source_id, target_id))
        actual = {(edge.source_id, edge.target_id) for edge in graph.iter_edges()}
        self.assertEqual(actual, expected)
        self.assertTrue(all(a in retained and b in retained for a, b in actual))

    def test_disconnected_subset_allows_zero_edge_budget(self) -> None:
        space = BooleanStateSpace((1, 2))
        states = tuple(space)
        graph = build_state_graph(
            space, max_nodes=2, max_edges=0,
            included_state_ids=frozenset((states[0].state_id, states[-1].state_id)),
        )
        self.assertEqual(graph.node_count, 2)
        self.assertEqual(graph.edge_count, 0)
        self.assertTrue(all(outgoing == () for outgoing in graph.adjacency.values()))

    def test_zero_flags_have_one_node_and_no_edges(self) -> None:
        graph = build_state_graph(BooleanStateSpace(()), max_nodes=1, max_edges=0)
        self.assertEqual(graph.node_count, 1)
        self.assertEqual(graph.edge_count, 0)
        self.assertEqual(tuple(graph.iter_edges()), ())

    def test_empty_subset_does_not_enumerate_states(self) -> None:
        space = BooleanStateSpace((1, 2, 3))
        with patch.object(BooleanStateSpace, "__iter__") as iterator:
            graph = build_state_graph(
                space, included_state_ids=frozenset(), max_nodes=0, max_edges=0,
            )
            iterator.assert_not_called()
        self.assertEqual(graph.node_count, 0)
        self.assertEqual(graph.edge_count, 0)

    def test_invalid_subset_types_and_identifiers_rejected(self) -> None:
        space = BooleanStateSpace((1,))
        for retained in (
            [], set(), (), "not-a-set", frozenset({1}), frozenset({"bad-id"}),
            frozenset({"state-v1-" + "0" * 64}),
        ):
            with self.subTest(retained=retained), self.assertRaises(ValueError):
                build_state_graph(space, included_state_ids=retained)

    def test_invalid_graph_budgets_rejected(self) -> None:
        space = BooleanStateSpace((1,))
        for name, ceiling in (("max_nodes", MAX_CASES), ("max_edges", MAX_EDGES)):
            for budget in (-1, True, 1.5, "2", None, ceiling + 1):
                with self.subTest(name=name, budget=budget), self.assertRaises(
                    ValueError
                ):
                    build_state_graph(space, **{name: budget})

    def test_full_graph_budgets_checked_before_enumeration(self) -> None:
        space = BooleanStateSpace((1, 2))
        for budget in ({"max_nodes": 3}, {"max_edges": 7}):
            with self.subTest(budget=budget), patch.object(
                BooleanStateSpace, "__iter__"
            ) as iterator, self.assertRaises(ValueError):
                build_state_graph(space, **budget)
            iterator.assert_not_called()

    def test_subset_edge_budget_checked_before_edge_allocation(self) -> None:
        space = BooleanStateSpace((1, 2))
        retained = frozenset(state.state_id for state in tuple(space)[:-1])
        with patch("app.state_graph.StateTransition") as transition:
            with self.assertRaises(ValueError):
                build_state_graph(space, included_state_ids=retained, max_edges=3)
            transition.assert_not_called()
        graph = build_state_graph(space, included_state_ids=retained, max_edges=4)
        self.assertEqual(graph.edge_count, 4)

    def test_subset_node_budget_checked_before_enumeration(self) -> None:
        space = BooleanStateSpace((1, 2))
        retained = frozenset(state.state_id for state in space)
        with patch.object(BooleanStateSpace, "__iter__") as iterator:
            with self.assertRaises(ValueError):
                build_state_graph(space, included_state_ids=retained, max_nodes=3)
            iterator.assert_not_called()

    def test_invalid_plans_rejected_and_changed_plans_revalidated(self) -> None:
        for space in (None, (), [1], "space"):
            with self.subTest(space=space), self.assertRaises(ValueError):
                build_state_graph(space)
        altered = BooleanStateSpace((1, 2))
        object.__setattr__(altered, "flag_ids", (1, 1))
        with self.assertRaises(ValueError):
            build_state_graph(altered)

    def test_generated_graph_is_read_only_and_edges_are_possible_only(self) -> None:
        graph = build_state_graph(BooleanStateSpace((1,)))
        node_id = next(iter(graph.nodes))
        edge = next(graph.iter_edges())
        with self.assertRaises(TypeError):
            graph.nodes[node_id] = None
        with self.assertRaises(TypeError):
            graph.adjacency[node_id] = ()
        with self.assertRaises(FrozenInstanceError):
            graph.flag_ids = ()
        with self.assertRaises(FrozenInstanceError):
            edge.status = "verified"
        with self.assertRaises(TypeError):
            StateTransition(node_id, node_id, 1, False, True, status="verified")
        self.assertIsInstance(graph.adjacency[node_id], tuple)

    def test_identifier_collision_is_rejected(self) -> None:
        with patch.object(
            ConfigurationState, "state_id", new_callable=PropertyMock,
            return_value="state-v1-" + "0" * 64,
        ), self.assertRaises(ValueError):
            build_state_graph(BooleanStateSpace((1,)))
