"""Validate candidate sequence generation through the public API."""

import unittest
from itertools import permutations
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.state_generator import BooleanStateSpace


class SequenceApiTests(unittest.TestCase):

    def setUp(self) -> None:
        # Planning must not execute external operations.
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access forbidden"),
            )
        )

        self.client = self.enterContext(TestClient(app))

    def state_id(self, flags, values):
        """Find a canonical identifier using the domain algorithm."""

        expected = dict(zip(flags, values, strict=True))

        for state in BooleanStateSpace(tuple(flags)):
            if dict(state.assignments) == expected:
                return state.state_id

        raise AssertionError("Configuration not found")

    def payload(
        self,
        flags=(1, 2),
        initial=None,
        target=None,
        **overrides,
    ):
        """Build a request with canonical configuration identifiers."""

        if initial is None:
            initial = (False,) * len(flags)

        if target is None:
            target = (True,) * len(flags)

        return {
            "flag_ids": list(flags),
            "initial_state_id": self.state_id(flags, initial),
            "target_state_id": self.state_id(flags, target),
            **overrides,
        }

    def generate(self, **kwargs):
        return self.client.post(
            "/api/planning/sequences",
            json=self.payload(**kwargs),
        )

    def rule(self, rule_id, conditions):
        """Declare a forbidden Boolean combination."""

        return {
            "rule_id": rule_id,
            "kind": "forbid",
            "conditions": [
                {"flag_id": flag_id, "value": value}
                for flag_id, value in conditions
            ],
        }

    def test_two_candidate_orders(self) -> None:
        response = self.generate()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "generated")
        self.assertEqual(data["candidate_order_count"], 2)
        self.assertEqual(data["blocked_order_count"], 0)
        self.assertEqual(data["sequence_count"], 2)

        orders = [
            [edge["flag_id"] for edge in sequence["transitions"]]
            for sequence in data["sequences"]
        ]

        self.assertEqual(orders, [[1, 2], [2, 1]])

        for sequence in data["sequences"]:
            self.assertEqual(sequence["status"], "candidate")

    def test_constraint_blocks_one_order(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    self.rule(
                        "require-schema",
                        [(1, True), (2, False)],
                    )
                ]
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["candidate_order_count"], 2)
        self.assertEqual(data["blocked_order_count"], 1)
        self.assertEqual(data["sequence_count"], 1)

        order = [
            edge["flag_id"]
            for edge in data["sequences"][0]["transitions"]
        ]

        self.assertEqual(order, [2, 1])

    def test_sequences_follow_existing_graph_edges(self) -> None:
        flags = (1, 2, 3)

        graph = self.client.post(
            "/api/planning/graph",
            json={"flag_ids": list(flags)},
        )

        response = self.generate(flags=flags)

        self.assertEqual(graph.status_code, 200)
        self.assertEqual(response.status_code, 200)

        graph_edges = {
            edge["edge_id"]: edge
            for edge in graph.json()["edges"]
        }

        data = response.json()

        for sequence in data["sequences"]:
            transitions = sequence["transitions"]

            self.assertEqual(
                len(sequence["state_ids"]),
                len(transitions) + 1,
            )

            self.assertEqual(
                sequence["state_ids"][0],
                data["initial_state_id"],
            )

            self.assertEqual(
                sequence["state_ids"][-1],
                data["target_state_id"],
            )

            for index, edge in enumerate(transitions):
                self.assertEqual(
                    edge,
                    graph_edges[edge["edge_id"]],
                )

                self.assertEqual(
                    edge["source_id"],
                    sequence["state_ids"][index],
                )

                self.assertEqual(
                    edge["target_id"],
                    sequence["state_ids"][index + 1],
                )

                self.assertEqual(edge["status"], "possible")

    def test_identical_endpoints(self) -> None:
        response = self.generate(
            initial=(False, True),
            target=(False, True),
            max_sequence_length=0,
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "unchanged")
        self.assertEqual(data["candidate_order_count"], 1)
        self.assertEqual(data["sequence_count"], 1)

        sequence = data["sequences"][0]

        self.assertEqual(sequence["transition_count"], 0)
        self.assertEqual(sequence["transitions"], [])
        self.assertEqual(len(sequence["state_ids"]), 1)

    def test_all_monotonic_orders_are_blocked(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    self.rule(
                        "block-first",
                        [(1, True), (2, False)],
                    ),
                    self.rule(
                        "block-second",
                        [(1, False), (2, True)],
                    ),
                ]
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["status"], "no_monotonic_path")
        self.assertEqual(data["candidate_order_count"], 2)
        self.assertEqual(data["blocked_order_count"], 2)
        self.assertEqual(data["sequence_count"], 0)
        self.assertEqual(data["sequences"], [])

    def test_unknown_endpoint_is_rejected(self) -> None:
        response = self.generate(
            target_state_id="state-v1-" + "0" * 64,
        )

        self.assertEqual(response.status_code, 422)

    def test_excluded_endpoint_is_rejected(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    self.rule("disable-first", [(1, True)])
                ]
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_deterministic_generation(self) -> None:
        first = self.generate(flags=(1, 2, 3))
        second = self.generate(flags=(3, 2, 1))

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(first.json(), second.json())

    def test_mixed_enable_and_disable_operations(self) -> None:
        response = self.generate(
            initial=(True, False),
            target=(False, True),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["sequence_count"], 2)

        for sequence in data["sequences"]:
            operations = {
                edge["flag_id"]: (
                    edge["previous_value"],
                    edge["new_value"],
                )
                for edge in sequence["transitions"]
            }

            self.assertEqual(
                operations,
                {
                    1: (True, False),
                    2: (False, True),
                },
            )

    def test_six_flags_generate_720_unique_orders(self) -> None:
        flags = (1, 2, 3, 4, 5, 6)

        response = self.generate(flags=flags)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["candidate_order_count"], 720)
        self.assertEqual(data["sequence_count"], 720)
        self.assertEqual(data["blocked_order_count"], 0)

        identifiers = {
            sequence["sequence_id"]
            for sequence in data["sequences"]
        }

        self.assertEqual(len(identifiers), 720)

        actual_orders = {
            tuple(
                edge["flag_id"]
                for edge in sequence["transitions"]
            )
            for sequence in data["sequences"]
        }

        # Independently verify the complete permutation universe.
        self.assertEqual(
            actual_orders,
            set(permutations(flags)),
        )

    def test_seven_differing_flags_exceed_budget(self) -> None:
        response = self.generate(
            flags=(1, 2, 3, 4, 5, 6, 7),
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json(),
            {"detail": "invalid_planning_request"},
        )

    def test_sequence_budgets_are_enforced(self) -> None:
        for limits in (
            {"max_sequence_length": 1},
            {"max_candidate_orders": 1},
            {"max_cases": 2},
            {"max_nodes": 3},
            {"max_edges": 7},
        ):
            with self.subTest(limits=limits):
                response = self.generate(**limits)

                self.assertEqual(response.status_code, 422)

    def test_invalid_request_fields(self) -> None:
        for overrides in (
            {"initial_state_id": "invalid"},
            {"max_candidate_orders": True},
            {"max_sequence_length": -1},
            {"max_candidate_orders": 1025},
            {"execute": True},
        ):
            with self.subTest(overrides=overrides):
                response = self.generate(**overrides)

                self.assertEqual(response.status_code, 422)

    def test_oversized_request_is_rejected(self) -> None:
        response = self.client.post(
            "/api/planning/sequences",
            content=b"x" * 32769,
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 413)

    def test_openapi_documents_sequence_contract(self) -> None:
        operation = app.openapi()["paths"][
            "/api/planning/sequences"
        ]["post"]

        schema = operation["requestBody"]["content"][
            "application/json"
        ]["schema"]

        properties = schema["properties"]

        for name in (
            "flag_ids",
            "initial_state_id",
            "target_state_id",
            "constraints",
            "max_sequence_length",
            "max_candidate_orders",
        ):
            self.assertIn(name, properties)


if __name__ == "__main__":
    unittest.main()