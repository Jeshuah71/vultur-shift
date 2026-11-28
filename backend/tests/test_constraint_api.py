"""Validate constraint evaluation and cross-endpoint consistency."""

import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class ConstraintApiTests(unittest.TestCase):

    def setUp(self) -> None:
        # Planning algorithms must not communicate with external services.
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access forbidden"),
            )
        )

        self.client = self.enterContext(TestClient(app))

    def rule(self, rule_id, conditions):
        """Construct a declarative forbidden combination."""

        return {
            "rule_id": rule_id,
            "kind": "forbid",
            "conditions": [
                {"flag_id": flag_id, "value": value}
                for flag_id, value in conditions
            ],
        }

    def payload(self, rules=(), **overrides):
        """Create a reusable planning request."""

        return {
            "flag_ids": [1, 2],
            "constraints": {
                "rules": list(rules),
            },
            **overrides,
        }

    def evaluate(self, rules=(), **overrides):
        return self.client.post(
            "/api/planning/constraints",
            json=self.payload(rules, **overrides),
        )

    def test_unrestricted_configuration_space(self) -> None:
        response = self.evaluate()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total_state_count"], 4)
        self.assertEqual(data["feasible_state_count"], 4)
        self.assertEqual(data["rejected_state_count"], 0)

        self.assertEqual(data["feasible_pair_count"], 4)
        self.assertEqual(data["impossible_pair_count"], 0)

        self.assertTrue(
            all(row["is_valid"] for row in data["evaluations"])
        )

    def test_implication_constraint(self) -> None:
        # A implies B is equivalent to forbidding A=True and B=False.
        rule = self.rule(
            "require-schema",
            [(1, True), (2, False)],
        )

        response = self.evaluate([rule])

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total_state_count"], 4)
        self.assertEqual(data["feasible_state_count"], 3)
        self.assertEqual(data["rejected_state_count"], 1)

        self.assertEqual(data["feasible_pair_count"], 3)
        self.assertEqual(data["impossible_pair_count"], 1)

        rejected = [
            row
            for row in data["evaluations"]
            if not row["is_valid"]
        ]

        self.assertEqual(len(rejected), 1)

        self.assertEqual(
            dict(rejected[0]["state"]["assignments"]),
            {1: True, 2: False},
        )

        self.assertEqual(
            rejected[0]["violated_constraints"],
            ["require-schema"],
        )

    def test_all_constraint_violations_are_reported(self) -> None:
        rules = [
            self.rule("disable-first", [(1, True)]),
            self.rule("disable-second", [(2, True)]),
        ]

        response = self.evaluate(rules)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["feasible_state_count"], 1)

        row = next(
            row
            for row in data["evaluations"]
            if dict(row["state"]["assignments"])
            == {1: True, 2: True}
        )

        self.assertFalse(row["is_valid"])

        self.assertEqual(
            row["violated_constraints"],
            ["disable-first", "disable-second"],
        )

    def test_contradictory_constraints(self) -> None:
        rules = [
            self.rule("forbid-on", [(1, True)]),
            self.rule("forbid-off", [(1, False)]),
        ]

        response = self.evaluate(rules)

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["total_state_count"], 4)
        self.assertEqual(data["feasible_state_count"], 0)
        self.assertEqual(data["rejected_state_count"], 4)

        self.assertEqual(data["feasible_state_ids"], [])
        self.assertEqual(data["feasible_pair_count"], 0)
        self.assertEqual(data["impossible_pair_count"], 4)

    def test_constrained_graph_matches_feasible_states(self) -> None:
        rules = [
            self.rule(
                "require-schema",
                [(1, True), (2, False)],
            )
        ]

        payload = self.payload(rules)

        constraints = self.client.post(
            "/api/planning/constraints",
            json=payload,
        )

        graph = self.client.post(
            "/api/planning/graph",
            json=payload,
        )

        self.assertEqual(constraints.status_code, 200)
        self.assertEqual(graph.status_code, 200)

        constraint_data = constraints.json()
        graph_data = graph.json()

        feasible_ids = set(
            constraint_data["feasible_state_ids"]
        )

        graph_ids = {
            node["state_id"]
            for node in graph_data["nodes"]
        }

        self.assertEqual(graph_ids, feasible_ids)

        self.assertEqual(graph_data["node_count"], 3)
        self.assertEqual(graph_data["edge_count"], 4)

        for edge in graph_data["edges"]:
            self.assertIn(edge["source_id"], feasible_ids)
            self.assertIn(edge["target_id"], feasible_ids)
            self.assertEqual(edge["status"], "possible")

    def test_constrained_pairwise_matches_feasible_pairs(self) -> None:
        rules = [
            self.rule(
                "require-schema",
                [(1, True), (2, False)],
            )
        ]

        payload = self.payload(rules)

        constraints = self.client.post(
            "/api/planning/constraints",
            json=payload,
        )

        pairwise = self.client.post(
            "/api/planning/pairwise",
            json=payload,
        )

        self.assertEqual(constraints.status_code, 200)
        self.assertEqual(pairwise.status_code, 200)

        constraint_data = constraints.json()
        pairwise_data = pairwise.json()

        self.assertEqual(
            pairwise_data["coverage"]["required_pairs"],
            constraint_data["feasible_pairs"],
        )

        feasible_ids = set(
            constraint_data["feasible_state_ids"]
        )

        for state in pairwise_data["selected_states"]:
            self.assertIn(state["state_id"], feasible_ids)

    def test_empty_feasible_graph(self) -> None:
        rules = [
            self.rule("forbid-on", [(1, True)]),
            self.rule("forbid-off", [(1, False)]),
        ]

        response = self.client.post(
            "/api/planning/graph",
            json=self.payload(
                rules,
                max_nodes=0,
                max_edges=0,
            ),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["node_count"], 0)
        self.assertEqual(data["edge_count"], 0)

        self.assertEqual(data["nodes"], [])
        self.assertEqual(data["edges"], [])

    def test_graph_budget_uses_retained_states(self) -> None:
        rules = [
            self.rule("disable-first", [(1, True)]),
            self.rule("disable-second", [(2, True)]),
        ]

        response = self.client.post(
            "/api/planning/graph",
            json=self.payload(
                rules,
                max_nodes=1,
                max_edges=0,
            ),
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertEqual(data["node_count"], 1)
        self.assertEqual(data["edge_count"], 0)

    def test_unknown_flag_is_rejected(self) -> None:
        response = self.evaluate(
            [self.rule("unknown", [(99, True)])]
        )

        self.assertEqual(response.status_code, 422)

    def test_duplicate_rule_identifiers_are_rejected(self) -> None:
        rules = [
            self.rule("duplicate", [(1, True)]),
            self.rule("duplicate", [(2, True)]),
        ]

        response = self.evaluate(rules)

        self.assertEqual(response.status_code, 422)

    def test_duplicate_constraint_definitions_are_rejected(self) -> None:
        rules = [
            self.rule("first", [(1, True), (2, False)]),
            self.rule("second", [(2, False), (1, True)]),
        ]

        response = self.evaluate(rules)

        self.assertEqual(response.status_code, 422)

    def test_executable_expressions_are_rejected(self) -> None:
        response = self.evaluate(
            [
                {
                    "rule_id": "expression",
                    "kind": "expression",
                    "expression": "True",
                }
            ]
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json(),
            {"detail": "invalid_request"},
        )

    def test_deterministic_results(self) -> None:
        rules = [
            self.rule("first", [(1, True)]),
            self.rule("second", [(2, True)]),
        ]

        first = self.evaluate(rules)

        second = self.evaluate(
            list(reversed(rules)),
            flag_ids=[2, 1],
        )

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(first.json(), second.json())

    def test_oversized_request_is_rejected(self) -> None:
        response = self.client.post(
            "/api/planning/constraints",
            content=b"x" * 32769,
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 413)

    def test_openapi_documents_constraint_endpoint(self) -> None:
        operation = app.openapi()["paths"][
            "/api/planning/constraints"
        ]["post"]

        schema = operation["requestBody"]["content"][
            "application/json"
        ]["schema"]

        self.assertIn("flag_ids", schema["properties"])
        self.assertIn("constraints", schema["properties"])


if __name__ == "__main__":
    unittest.main()