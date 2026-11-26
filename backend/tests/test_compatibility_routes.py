"""Compatibility API tests use synthetic settings and block live HTTP."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.compatibility import check_compatibility
from app.config import Settings
from app.main import app, get_settings, get_target_registry
from app.target_registry import TargetRegistry


class CompatibilityRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        registry = TargetRegistry()
        app.dependency_overrides[get_settings] = lambda: Settings()
        app.dependency_overrides[get_target_registry] = lambda: registry
        self.addCleanup(app.dependency_overrides.clear)
        self.client = self.enterContext(TestClient(app))

    def test_missing_credentials_returns_diagnostic_not_server_error(self) -> None:
        response = self.client.get(
            "/api/compatibility?project_id=1&environment_id=1"
        )
        self.assertEqual(response.status_code, 200)
        report = response.json()
        self.assertEqual(report["read_status"], "failed")
        self.assertEqual(report["capabilities"][0]["reason"], "missing_credentials")
        self.assertEqual(report["version"], {
            "value": None, "status": "untested",
            "reason": "no_verified_version_contract",
        })

    def test_invalid_selection_rejected_before_probing_and_redacted(self) -> None:
        for query in (
            "project_id=0&environment_id=1", "project_id=1&environment_id=-1",
            "project_id=1", "project_id=1&environment_id=1&target_id=synthetic-secret",
        ):
            with self.subTest(query=query), patch(
                "app.main.check_compatibility"
            ) as service:
                response = self.client.get("/api/compatibility?" + query)
                self.assertEqual(response.status_code, 422)
                self.assertEqual(response.json(), {"detail": "invalid_request"})
                self.assertNotIn("synthetic-secret", response.text)
                service.assert_not_called()

    def test_invalid_configuration_is_redacted_and_blocks_service(self) -> None:
        app.dependency_overrides.pop(get_settings)
        with patch("app.main.os", SimpleNamespace(environ={
            "FLAGSMITH_BASE_URL": "http://user:synthetic-secret@localhost",
        })), patch("app.main.check_compatibility") as service:
            response = self.client.get(
                "/api/compatibility?project_id=1&environment_id=1"
            )
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "invalid_configuration"})
        service.assert_not_called()

    def test_real_service_reports_verified_partial_and_failed_reads(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            flagsmith_management_key="synthetic-test-key"
        )
        registered = self.client.post("/api/targets", json={
            "name": "Synthetic Bank", "base_url": "http://127.0.0.1:8003",
            "reset": {"path": "/reset"}, "observation": {"path": "/observe"},
        })
        self.assertEqual(registered.status_code, 200)
        target_id = registered.json()["id"]
        payloads = {
            "/api/v1/projects/": [{
                "id": 1, "name": "Synthetic", "organisation": 1,
            }],
            "/api/v1/environments/": {
                "count": 1, "next": None, "results": [{
                    "id": 1, "name": "Synthetic", "project": 1,
                    "api_key": "synthetic-private-key",
                }],
            },
            "/api/v1/projects/1/features/": {
                "count": 1, "next": None, "results": [{
                    "id": 1, "name": "synthetic_flag", "project": 1,
                    "environment_feature_state": {
                        "enabled": True, "environment": 1,
                        "feature_state_value": "synthetic-private-value",
                    },
                }],
            },
        }

        for failing_path, status, expected, count in (
            (None, 200, "verified", 4),
            ("/api/v1/environments/", 403, "partial", 3),
            ("/api/v1/projects/", 401, "failed", 1),
        ):
            calls = []

            def handler(request: httpx.Request) -> httpx.Response:
                calls.append(request)
                self.assertEqual(request.method, "GET")
                self.assertEqual(request.url.host, "localhost")
                self.assertEqual(request.url.port, 8000)
                self.assertIn(request.url.path, payloads)
                return httpx.Response(
                    status if request.url.path == failing_path else 200,
                    json=payloads[request.url.path],
                )

            with self.subTest(read_status=expected), patch(
                "app.main.check_compatibility",
                side_effect=lambda settings, registry, project, environment, target_id:
                    check_compatibility(
                        settings, registry, project, environment,
                        target_id=target_id, transport=httpx.MockTransport(handler),
                    ),
            ):
                response = self.client.get(
                    "/api/compatibility?project_id=1&environment_id=1"
                    + "&target_id=" + target_id
                )
            self.assertEqual(response.status_code, 200)
            report = response.json()
            self.assertEqual(report["read_status"], expected)
            self.assertEqual(report["scope"], "read_only_discovery")
            self.assertEqual(report["target_id"], target_id)
            results = {item["capability"]: item for item in report["capabilities"]}
            self.assertEqual(results["target_registration"]["status"], "verified")
            for name in ("configuration_write", "target_observation", "target_reset"):
                self.assertEqual(results[name]["status"], "untested")
            self.assertNotIn("synthetic-private", response.text)
            self.assertNotIn("synthetic-test-key", response.text)
            self.assertEqual(len(calls), count)
