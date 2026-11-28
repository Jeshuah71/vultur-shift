"""Bounded actual experiment routes, isolated ASGI Bank and temporary SQLite."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from app.experiment_lab import ControlledExperimentLab
from app.main import app
from app.target_registry import TargetRegistry


class ExperimentRouterTests(unittest.TestCase):
    def setUp(self):
        root = Path(__file__).resolve().parents[2]
        self.enterContext(patch("sys.path", [str(root / "sandbox-app"), *sys.path]))
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.enterContext(
            patch(
                "app.safety_guard.check_compatibility",
                side_effect=AssertionError("No live reads"),
            )
        )
        self.directory = Path(
            self.enterContext(TemporaryDirectory(prefix="vultur-api-"))
        )
        registry = TargetRegistry()
        self.enterContext(patch.object(app.state, "target_registry", registry))
        self.lab = ControlledExperimentLab(self.directory, registry=registry)
        self.enterContext(
            patch.object(app.state, "experiment_lab", self.lab, create=True)
        )
        self.client = self.enterContext(
            TestClient(app, base_url="http://127.0.0.1:8002")
        )

    def run_fixture(self, scenario="bank-schema-first"):
        response = self.client.post("/api/experiments", json={"scenario_id": scenario})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_execute_retrieve_query_compare_and_coverage(self):
        safe = self.run_fixture()
        unsafe = self.run_fixture("bank-engine-first")
        self.assertEqual(safe["execution"], "completed")
        self.assertEqual(unsafe["code"], "invariant_failed")
        self.assertEqual(
            self.client.get("/api/experiments/" + safe["experiment_id"]).json(), safe
        )
        page = self.client.get("/api/experiments?limit=1").json()
        self.assertEqual(len(page["records"]), 1)
        self.assertIsNotNone(page["next_after"])
        second = self.client.get(
            "/api/experiments", params={"limit": 1, "after": page["next_after"]}
        ).json()
        self.assertEqual(len(second["records"]), 1)
        response = self.client.post(
            "/api/experiments/compare",
            json={
                "left_id": safe["experiment_id"],
                "right_id": unsafe["experiment_id"],
            },
        )
        self.assertEqual(response.status_code, 200, response.text)
        comparison = response.json()
        self.assertEqual(comparison["status"], "observed_divergence")
        self.assertEqual(
            self.client.get(
                "/api/experiments/comparisons/" + comparison["comparison_id"]
            ).json(),
            comparison,
        )
        response = self.client.post(
            "/api/experiments/coverage",
            json={"experiment_ids": [safe["experiment_id"], unsafe["experiment_id"]]},
        )
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["denominator"], 384)
        self.assertNotIn("demo-transfer", str(safe))
        self.assertNotIn("accounts", safe)

    def test_disabled_without_explicit_configuration(self):
        with patch.object(app.state, "experiment_lab", None):
            response = self.client.post(
                "/api/experiments", json={"scenario_id": "bank-schema-first"}
            )
            self.assertEqual(response.status_code, 503)
            self.assertEqual(
                response.json(), {"detail": "controlled_lab_not_configured"}
            )
            self.assertFalse(
                self.client.get("/api/experiments/capabilities").json()["enabled"]
            )

    def test_arbitrary_scenarios_destinations_and_credentials_rejected(self):
        for declaration in (
            {"scenario_id": "external"},
            {"scenario_id": "bank-schema-first", "url": "http://external.invalid"},
            {"scenario_id": "bank-schema-first", "api_key": "private-test-value"},
            {"scenario_id": True},
        ):
            response = self.client.post("/api/experiments", json=declaration)
            self.assertEqual(response.status_code, 422)
            self.assertEqual(response.json(), {"detail": "invalid_request"})
        self.assertEqual(self.lab.history.list().records, ())

    def test_unapproved_browser_and_host_rejected(self):
        for headers in (
            {"Origin": "https://external.invalid"},
            {"Host": "external.invalid"},
            {"Sec-Fetch-Site": "cross-site"},
        ):
            response = self.client.post(
                "/api/experiments",
                json={"scenario_id": "bank-schema-first"},
                headers=headers,
            )
            self.assertEqual(response.status_code, 403)

    def test_size_media_type_and_invalid_json(self):
        for body, media, expected in (
            (b"x" * 4097, "application/json", 413),
            (b"private", "text/plain", 415),
            (b'{"private":', "application/json", 422),
        ):
            response = self.client.post(
                "/api/experiments", content=body, headers={"Content-Type": media}
            )
            self.assertEqual(response.status_code, expected)
            self.assertNotIn("private", response.text)

    def test_history_limits_missing_records_and_duplicate_coverage(self):
        self.assertEqual(self.client.get("/api/experiments?limit=51").status_code, 422)
        self.assertEqual(
            self.client.get("/api/experiments/" + str(uuid4())).status_code, 404
        )
        missing = str(uuid4())
        response = self.client.post(
            "/api/experiments/coverage", json={"experiment_ids": [missing, missing]}
        )
        self.assertEqual(response.status_code, 422)
        response = self.client.post(
            "/api/experiments/compare",
            json={"left_id": missing, "right_id": str(uuid4())},
        )
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            self.client.get(
                "/api/experiments/00000000-0000-0000-0000-000000000000"
            ).status_code,
            422,
        )

    def test_duplicate_host_and_origin_rejected(self):
        for headers in (
            [("host", "127.0.0.1:8002"), ("host", "127.0.0.1:8002")],
            [("origin", "http://localhost:5173"), ("origin", "http://localhost:5173")],
        ):
            response = self.client.post(
                "/api/experiments",
                json={"scenario_id": "bank-schema-first"},
                headers=headers,
            )
            self.assertEqual(response.status_code, 403)

    def test_concurrent_admission_rejected_without_execution(self):
        self.lab._busy.acquire()
        try:
            response = self.client.post(
                "/api/experiments", json={"scenario_id": "bank-schema-first"}
            )
            self.assertEqual(response.status_code, 409)
            self.assertEqual(response.json(), {"detail": "experiment_busy"})
        finally:
            self.lab._busy.release()

    def test_openapi_resolves_new_request_models(self):
        document = app.openapi()
        for route in (
            "/api/experiments",
            "/api/experiments/compare",
            "/api/experiments/coverage",
        ):
            schema = document["paths"][route]["post"]["requestBody"]["content"][
                "application/json"
            ]["schema"]
            self.assertEqual(schema["type"], "object")
        self.assertIn("ExperimentRecord", document["components"]["schemas"])

        def check(value):
            if isinstance(value, dict):
                if "$ref" in value:
                    current = document
                    for part in value["$ref"].split("/")[1:]:
                        current = current[part]
                for child in value.values():
                    check(child)
            elif isinstance(value, list):
                for child in value:
                    check(child)

        check(document)


if __name__ == "__main__":
    unittest.main()
