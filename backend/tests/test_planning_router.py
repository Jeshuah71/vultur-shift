"""Validate the public API for bounded configuration planning."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app
from app.state_generator import BooleanStateSpace


class PlanningRouterTests(unittest.TestCase):

    def setUp(self) -> None:
        # Planning must never communicate with external services.
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access forbidden"),
            )
        )

        self.client = self.enterContext(TestClient(app))

    def test_generate_three_flag_states(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            json={"flag_ids": [1, 2, 3]},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["state_count"], 8)
        self.assertEqual(len(data["states"]), 8)
        self.assertEqual(data["flag_ids"], [1, 2, 3])

    def test_state_ids_match_domain_algorithm(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            json={"flag_ids": [3, 1, 2]},
        )

        self.assertEqual(response.status_code, 200)

        # The API must preserve identifiers from the domain algorithm.
        expected = [
            state.state_id
            for state in BooleanStateSpace((1, 2, 3))
        ]

        actual = [
            state["state_id"]
            for state in response.json()["states"]
        ]

        self.assertEqual(actual, expected)

    def test_empty_flag_selection(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            json={"flag_ids": []},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        # Zero flags still produce one empty configuration: 2^0 = 1.
        self.assertEqual(data["state_count"], 1)
        self.assertEqual(data["states"][0]["assignments"], [])

    def test_generate_six_flag_graph(self) -> None:
        response = self.client.post(
            "/api/planning/graph",
            json={"flag_ids": [1, 2, 3, 4, 5, 6]},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["node_count"], 64)
        self.assertEqual(data["edge_count"], 384)
        self.assertEqual(len(data["nodes"]), 64)
        self.assertEqual(len(data["edges"]), 384)

    def test_edges_change_exactly_one_flag(self) -> None:
        response = self.client.post(
            "/api/planning/graph",
            json={"flag_ids": [1, 2, 3]},
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        nodes = {
            node["state_id"]: dict(node["assignments"])
            for node in data["nodes"]
        }

        for edge in data["edges"]:
            source = nodes[edge["source_id"]]
            target = nodes[edge["target_id"]]

            # Hamming distance: count differing configuration values.
            changed = [
                flag_id
                for flag_id in source
                if source[flag_id] != target[flag_id]
            ]

            self.assertEqual(changed, [edge["flag_id"]])

            self.assertEqual(
                edge["previous_value"],
                source[edge["flag_id"]],
            )

            self.assertEqual(
                edge["new_value"],
                target[edge["flag_id"]],
            )

            # Generated transitions have not been experimentally tested.
            self.assertEqual(edge["status"], "possible")

    def test_graph_contains_reverse_edges(self) -> None:
        response = self.client.post(
            "/api/planning/graph",
            json={"flag_ids": [1, 2]},
        )

        self.assertEqual(response.status_code, 200)

        edges = {
            (edge["source_id"], edge["target_id"])
            for edge in response.json()["edges"]
        }

        for source, target in edges:
            self.assertIn((target, source), edges)

    def test_invalid_flag_identifiers(self) -> None:
        invalid_inputs = [
            [1, 1],
            [True],
            [0],
            [-1],
            ["1"],
            [1.0],
            [1 << 53],
            list(range(1, 12)),
        ]

        for flags in invalid_inputs:
            with self.subTest(flags=flags):
                response = self.client.post(
                    "/api/planning/states",
                    json={"flag_ids": flags},
                )

                self.assertEqual(response.status_code, 422)

    def test_state_budget_is_enforced(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            json={
                "flag_ids": [1, 2, 3],
                "max_cases": 4,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_graph_budgets_are_enforced(self) -> None:
        for limits in (
            {"max_nodes": 7},
            {"max_edges": 23},
        ):
            with self.subTest(limits=limits):
                response = self.client.post(
                    "/api/planning/graph",
                    json={
                        "flag_ids": [1, 2, 3],
                        **limits,
                    },
                )

                self.assertEqual(response.status_code, 422)

    def test_unknown_request_fields_are_rejected(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            json={
                "flag_ids": [1, 2],
                "execute": True,
            },
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_json_is_redacted(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            content=b'{"private-value":',
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(
            response.json(),
            {"detail": "invalid_request"},
        )

        self.assertNotIn("private-value", response.text)

    def test_unsupported_content_type(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            content="flag_ids=1",
            headers={"Content-Type": "text/plain"},
        )

        self.assertEqual(response.status_code, 415)

    def test_oversized_request_is_rejected(self) -> None:
        response = self.client.post(
            "/api/planning/states",
            content=b"x" * 5000,
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 413)
        self.assertEqual(
            response.json(),
            {"detail": "request_too_large"},
        )

    def test_openapi_documents_both_endpoints(self) -> None:
        paths = app.openapi()["paths"]

        for path in (
            "/api/planning/states",
            "/api/planning/graph",
        ):
            self.assertIn(path, paths)
            self.assertIn("post", paths[path])
            self.assertIn("requestBody", paths[path]["post"])


if __name__ == "__main__":
    unittest.main()