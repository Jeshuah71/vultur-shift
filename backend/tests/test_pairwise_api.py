"""Validate unrestricted and constrained pairwise API generation."""

import unittest
from itertools import combinations
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app


class PairwiseApiTests(unittest.TestCase):

    def setUp(self) -> None:
        self.enterContext(
            patch(
                "socket.socket.connect",
                side_effect=AssertionError("Network access forbidden"),
            )
        )

        self.client = self.enterContext(TestClient(app))

    def generate(self, **overrides):
        """Submit a pairwise declaration to the actual FastAPI route."""

        return self.client.post(
            "/api/planning/pairwise",
            json={
                "flag_ids": [1, 2, 3],
                **overrides,
            },
        )

    def test_unrestricted_pairwise_generation(self) -> None:
        response = self.generate()

        self.assertEqual(response.status_code, 200)

        data = response.json()
        coverage = data["coverage"]

        self.assertEqual(coverage["exhaustive_state_count"], 8)
        self.assertEqual(coverage["feasible_state_count"], 8)
        self.assertEqual(coverage["selected_state_count"], 4)

        self.assertEqual(coverage["total_required_pairs"], 12)
        self.assertEqual(coverage["total_covered_pairs"], 12)
        self.assertEqual(coverage["coverage_percentage"], 100.0)
        self.assertEqual(coverage["reduction_percentage"], 50.0)

        self.assertEqual(coverage["uncovered_pairs"], [])

        self.assertEqual(
            data["algorithm"],
            "deterministic_greedy_set_cover",
        )

        self.assertEqual(data["optimality"], "not_proven")

    def test_independent_pairwise_coverage(self) -> None:
        response = self.generate(
            flag_ids=[1, 2, 3, 4, 5, 6],
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()

        # Independently reconstruct interactions from selected states.
        actual_pairs = set()

        for state in data["selected_states"]:
            assignments = tuple(
                tuple(assignment)
                for assignment in state["assignments"]
            )

            actual_pairs.update(combinations(assignments, 2))

        required_pairs = {
            ((left, a), (right, b))
            for left, right in combinations(range(1, 7), 2)
            for a in (False, True)
            for b in (False, True)
        }

        self.assertEqual(actual_pairs, required_pairs)
        self.assertEqual(len(required_pairs), 60)

        self.assertEqual(
            data["coverage"]["total_covered_pairs"],
            60,
        )

        self.assertEqual(
            data["coverage"]["exhaustive_state_count"],
            64,
        )

    def test_constrained_pairwise_generation(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    {
                        "rule_id": "disable-first",
                        "kind": "forbid",
                        "conditions": [
                            {"flag_id": 1, "value": True}
                        ],
                    }
                ]
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()
        coverage = data["coverage"]

        # Flag 1 must be disabled in every feasible state.
        self.assertEqual(coverage["exhaustive_state_count"], 8)
        self.assertEqual(coverage["feasible_state_count"], 4)
        self.assertEqual(coverage["selected_state_count"], 4)

        # Four of the original twelve interactions are impossible.
        self.assertEqual(coverage["total_required_pairs"], 8)
        self.assertEqual(coverage["total_covered_pairs"], 8)
        self.assertEqual(coverage["coverage_percentage"], 100.0)

        self.assertEqual(coverage["reduction_percentage"], 50.0)
        self.assertEqual(coverage["feasible_reduction_percentage"], 0.0)

        for state in data["selected_states"]:
            assignments = dict(state["assignments"])
            self.assertIs(assignments[1], False)

    def test_contradictory_constraints_reject_all_states(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    {
                        "rule_id": "forbid-on",
                        "conditions": [
                            {"flag_id": 1, "value": True}
                        ],
                    },
                    {
                        "rule_id": "forbid-off",
                        "conditions": [
                            {"flag_id": 1, "value": False}
                        ],
                    },
                ]
            }
        )

        self.assertEqual(response.status_code, 200)

        data = response.json()
        coverage = data["coverage"]

        # The exhaustive universe still contains eight configurations,
        # even though none satisfy the declared constraints.
        self.assertEqual(coverage["exhaustive_state_count"], 8)
        self.assertEqual(coverage["feasible_state_count"], 0)
        self.assertEqual(coverage["selected_state_count"], 0)

        self.assertEqual(data["selected_states"], [])
        self.assertEqual(coverage["total_required_pairs"], 0)

        # No feasible interactions is not equivalent to 100% coverage.
        self.assertIsNone(coverage["coverage_percentage"])
        self.assertIsNone(coverage["feasible_reduction_percentage"])

    def test_deterministic_selection(self) -> None:
        first = self.generate(flag_ids=[1, 2, 3])
        second = self.generate(flag_ids=[3, 2, 1])

        self.assertEqual(first.status_code, 200)
        self.assertEqual(second.status_code, 200)

        self.assertEqual(first.json(), second.json())

    def test_selected_state_budget_is_enforced(self) -> None:
        response = self.generate(
            max_selected_states=3,
        )

        self.assertEqual(response.status_code, 422)

        self.assertEqual(
            response.json(),
            {"detail": "invalid_planning_request"},
        )

    def test_exhaustive_state_budget_is_enforced(self) -> None:
        response = self.generate(
            max_cases=4,
        )

        self.assertEqual(response.status_code, 422)

    def test_unknown_constraint_flag_is_rejected(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    {
                        "rule_id": "unknown-flag",
                        "conditions": [
                            {"flag_id": 99, "value": True}
                        ],
                    }
                ]
            }
        )

        self.assertEqual(response.status_code, 422)

    def test_invalid_constraint_value_is_rejected(self) -> None:
        response = self.generate(
            constraints={
                "rules": [
                    {
                        "rule_id": "invalid-value",
                        "conditions": [
                            {"flag_id": 1, "value": 1}
                        ],
                    }
                ]
            }
        )

        # Integer 1 must not be silently converted to Boolean True.
        self.assertEqual(response.status_code, 422)

    def test_zero_and_single_flag_spaces(self) -> None:
        for flag_ids, expected in (
            ([], 1),
            ([1], 2),
        ):
            with self.subTest(flag_ids=flag_ids):
                response = self.generate(flag_ids=flag_ids)

                self.assertEqual(response.status_code, 200)

                coverage = response.json()["coverage"]

                self.assertEqual(
                    coverage["selected_state_count"],
                    expected,
                )

                self.assertEqual(
                    coverage["total_required_pairs"],
                    0,
                )

                self.assertIsNone(
                    coverage["coverage_percentage"],
                )

    def test_oversized_constrained_request_is_rejected(self) -> None:
        response = self.client.post(
            "/api/planning/pairwise",
            content=b"x" * 32769,
            headers={"Content-Type": "application/json"},
        )

        self.assertEqual(response.status_code, 413)

        self.assertEqual(
            response.json(),
            {"detail": "request_too_large"},
        )

    def test_openapi_documents_constraint_structure(self) -> None:
        operation = app.openapi()["paths"][
            "/api/planning/pairwise"
        ]["post"]

        schema = operation["requestBody"]["content"][
            "application/json"
        ]["schema"]

        properties = schema["properties"]

        self.assertIn("flag_ids", properties)
        self.assertIn("constraints", properties)
        self.assertIn("max_selected_states", properties)

        rules = properties["constraints"]["properties"]["rules"]
        rule_properties = rules["items"]["properties"]

        self.assertIn("rule_id", rule_properties)
        self.assertIn("conditions", rule_properties)


if __name__ == "__main__":
    unittest.main()