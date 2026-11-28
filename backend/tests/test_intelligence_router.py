"""Actual bounded intelligence APIs without sockets, keys or frontend edits."""

import json
import unittest
from unittest.mock import patch
from uuid import uuid4

import test_experiment_router as api_tests

from app.main import app


class IntelligenceRouterTests(unittest.TestCase):
    def setUp(self):
        self.fixture = api_tests.ExperimentRouterTests()
        self.addCleanup(self.fixture.doCleanups)
        self.fixture.setUp()
        self.client, self.lab = self.fixture.client, self.fixture.lab

    def post(self, path, payload):
        response = self.client.post("/api/experiments" + path, json=payload)
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_full_api_fault_and_passive_export_roundtrip(self):
        safe = self.fixture.run_fixture()
        failed = self.fixture.run_fixture("bank-engine-first")
        signature = self.client.get(
            f"/api/experiments/{failed['experiment_id']}/fingerprint"
        ).json()
        self.assertEqual(signature["category"], "failure")
        replay = self.post(f"/{failed['experiment_id']}/replay", {})
        self.assertEqual(replay["status"], "reproduced")
        grouped = self.post(
            "/failures/group",
            {
                "experiment_ids": [
                    failed["experiment_id"],
                    replay["replay_experiment_id"],
                ]
            },
        )
        self.assertEqual(len(grouped["groups"]), 1)
        differences = self.post(
            "/diff",
            {"left_id": safe["experiment_id"], "right_id": failed["experiment_id"]},
        )
        self.assertTrue(differences["transition_order_changed"])
        reduced = self.post(
            f"/{failed['experiment_id']}/minimize",
            {"max_attempts": 1, "max_seconds": 10},
        )
        self.assertLessEqual(reduced["execution_attempts"], 1)
        self.assertEqual(
            self.client.get(
                "/api/experiments/minimizations/" + reduced["minimization_id"]
            ).status_code,
            200,
        )
        candidate = self.post(
            "/release-plans",
            {
                "experiment_ids": [safe["experiment_id"], failed["experiment_id"]],
                "initial_state_id": safe["initial_state_id"],
                "target_state_id": safe["final_state_id"],
            },
        )
        self.assertEqual(candidate["status"], "observed_complete")
        valid = self.post("/release-plans/" + candidate["plan_id"] + "/validate", {})
        self.assertEqual(valid["status"], "validated")
        risk = self.client.get(
            "/api/experiments/release-plans/" + valid["plan_id"] + "/risk"
        ).json()
        self.assertTrue(risk["conflicting_edge_ids"])
        count = len(self.lab.history.list(limit=50).records)
        exported = self.client.get(
            "/api/experiments/release-plans/" + valid["plan_id"] + "/export"
        )
        self.assertEqual(exported.status_code, 200, exported.text)
        self.assertTrue(json.loads(exported.text)["environment_resolved"])
        markdown = self.client.get(
            "/api/experiments/release-plans/"
            + valid["plan_id"]
            + "/export?format=markdown"
        )
        self.assertEqual(markdown.status_code, 200)
        self.assertIn("text/markdown", markdown.headers["content-type"])
        self.assertEqual(len(self.lab.history.list(limit=50).records), count)
        self.assertNotIn("demo-transfer", exported.text)

    def test_remote_candidates_and_report_retrieval(self):
        report = self.post(
            "/remote-config",
            {
                "feature": "credit_limit",
                "candidates": [{"kind": "integer", "value": 2000}],
            },
        )
        self.assertEqual(report["cases"][0]["outcome"], "matched")
        self.assertEqual(report["cases"][0]["recovery"], "verified")
        self.assertEqual(
            self.client.get(
                "/api/experiments/remote-config/" + report["report_id"]
            ).json(),
            report,
        )
        self.assertEqual(report["live_integration"], "unverified")
        same = self.post(
            "/remote-config/diff",
            {"left_id": report["report_id"], "right_id": report["report_id"]},
        )
        self.assertFalse(same["requested_changed"])
        self.assertTrue(same["configuration_identity_match"])

    def test_malformed_budgets_and_unsafe_declarations_are_redacted(self):
        bad_requests = [
            (
                "/remote-config",
                {
                    "feature": "credit_limit",
                    "candidates": [{"kind": "integer", "value": True}],
                },
            ),
            (
                "/remote-config",
                {
                    "feature": "credit_limit",
                    "candidates": [{"kind": "integer", "value": 1}],
                    "url": "http://external.invalid",
                },
            ),
            ("/" + str(uuid4()) + "/minimize", {"max_attempts": 17}),
            (
                "/release-plans",
                {
                    "experiment_ids": [],
                    "initial_state_id": "private",
                    "target_state_id": "private",
                },
            ),
        ]
        for path, payload in bad_requests:
            response = self.client.post("/api/experiments" + path, json=payload)
            self.assertEqual(response.status_code, 422, response.text)
            self.assertNotIn("external.invalid", response.text)
            self.assertNotIn("private", response.text)

    def test_disabled_and_browser_boundaries_remain_enforced(self):
        with patch.object(app.state, "experiment_lab", None):
            self.assertEqual(
                self.client.post(
                    "/api/experiments/" + str(uuid4()) + "/replay", json={}
                ).status_code,
                503,
            )
        self.assertEqual(
            self.client.post(
                "/api/experiments/remote-config",
                json={},
                headers={"Origin": "https://external.invalid"},
            ).status_code,
            403,
        )
        response = self.client.post(
            "/api/experiments/failures/group",
            content=b"x" * 4097,
            headers={"Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_missing_ids_duplicate_evidence_and_openapi(self):
        identifier = str(uuid4())
        self.assertEqual(
            self.client.get(
                "/api/experiments/" + identifier + "/fingerprint"
            ).status_code,
            404,
        )
        self.assertEqual(
            self.client.get("/api/experiments/replays/" + identifier).status_code, 404
        )
        self.assertEqual(
            self.client.post(
                "/api/experiments/failures/group",
                json={"experiment_ids": [identifier, identifier]},
            ).status_code,
            422,
        )
        document = app.openapi()
        self.assertIn("/api/experiments/{experiment_id}/replay", document["paths"])
        self.assertIn("ReleasePath", document["components"]["schemas"])

        def check(value):
            if isinstance(value, dict):
                if "$ref" in value:
                    current = document
                    for component in value["$ref"].split("/")[1:]:
                        current = current[component]
                for child in value.values():
                    check(child)
            elif isinstance(value, list):
                for child in value:
                    check(child)

        check(document)


if __name__ == "__main__":
    unittest.main()
