"""Bounded consistency and scenario API contracts using actual local ASGI."""

import unittest
from uuid import uuid4

import test_experiment_router as api_tests

from app.main import app


class EcosystemRouterTests(unittest.TestCase):
    def setUp(self):
        self.fixture = api_tests.ExperimentRouterTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.client, self.lab = self.fixture.client, self.fixture.lab

    def test_actual_consistency_post_get_and_history(self):
        response = self.client.post("/api/consistency/experiments", json={})
        self.assertEqual(response.status_code, 200, response.text)
        body = response.json()
        self.assertEqual(body["outcome"], "converged")
        self.assertEqual(body["recovery"], "verified")
        fetched = self.client.get("/api/consistency/experiments/" + body["report_id"])
        self.assertEqual(fetched.json(), body)
        history = self.client.get("/api/consistency/experiments?limit=1").json()
        self.assertEqual(len(history["records"]), 1)
        self.assertIsNone(history["next_after"])

    def test_consistency_malformed_limits_origin_and_unknown(self):
        for raw in (
            {"instances": []},
            {"url": "http://external"},
            {"timeout_ms": 99999},
            {"max_polls": True},
            {"instances": [{"name": "same", "ttl_ms": 1}] * 2},
        ):
            self.assertEqual(
                self.client.post("/api/consistency/experiments", json=raw).status_code,
                422,
            )
        self.assertEqual(
            self.client.post(
                "/api/consistency/experiments",
                json={},
                headers={"origin": "http://evil"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.get("/api/consistency/experiments/" + str(uuid4())).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/api/consistency/experiments?limit=51").status_code, 422
        )

    def test_consistency_size_bound_and_default_disabled(self):
        self.assertEqual(
            self.client.post(
                "/api/consistency/experiments",
                content=b" " * 4097,
                headers={"content-type": "application/json"},
            ).status_code,
            413,
        )
        del app.state.experiment_lab
        try:
            self.assertEqual(
                self.client.post("/api/consistency/experiments", json={}).status_code,
                503,
            )
        finally:
            app.state.experiment_lab = self.lab

    def test_scenario_template_validate_and_exact_owned_execution(self):
        response = self.client.get("/api/scenarios/templates/bank-schema-first")
        self.assertEqual(response.status_code, 200)
        declaration = response.json()
        checked = self.client.post("/api/scenarios/validate", json=declaration)
        self.assertEqual(checked.status_code, 200, checked.text)
        self.assertFalse(checked.json()["authorized"])
        result = self.client.post("/api/scenarios/run", json=declaration)
        self.assertEqual(result.status_code, 200, result.text)
        self.assertEqual(result.json()["execution"], "completed")
        self.assertEqual(result.json()["recovery"], "verified")

    def test_modified_yaml_declaration_cannot_authorize_execution(self):
        declaration = self.client.get(
            "/api/scenarios/templates/bank-schema-first"
        ).json()
        declaration["scenario_id"] = "modified"
        self.assertEqual(
            self.client.post("/api/scenarios/validate", json=declaration).status_code,
            200,
        )
        self.assertEqual(
            self.client.post("/api/scenarios/run", json=declaration).status_code, 422
        )
        self.assertEqual(len(self.lab.history.list().records), 0)

    def test_scenario_unknown_target_and_expression_errors_redacted(self):
        raw = self.client.get("/api/scenarios/templates/bank-schema-first").json()
        raw["target"]["target_id"] = str(uuid4())
        self.assertEqual(
            self.client.post("/api/scenarios/validate", json=raw).status_code, 422
        )
        raw["eval"] = "sensitive-value"
        result = self.client.post("/api/scenarios/validate", json=raw)
        self.assertEqual(result.status_code, 422)
        self.assertNotIn("sensitive-value", result.text)
        self.assertEqual(
            self.client.get("/api/scenarios/templates/unknown").status_code, 404
        )

    def test_nested_openapi_schemas_resolve(self):
        schema = self.client.get("/openapi.json").json()
        definitions = schema["components"]["schemas"]

        def check(node):
            if isinstance(node, dict):
                if "$ref" in node:
                    self.assertIn(node["$ref"].split("/")[-1], definitions)
                for value in node.values():
                    check(value)
            elif isinstance(node, list):
                for value in node:
                    check(value)

        check(schema)
        self.assertIn("/api/consistency/experiments", schema["paths"])
        self.assertIn("/api/scenarios/validate", schema["paths"])
