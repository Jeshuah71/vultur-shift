"""Read-only compatibility probes use real services with mocked HTTP transport."""

import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from pydantic import ValidationError

from app.compatibility import _failed_result, check_compatibility
from app.config import Settings
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class CompatibilityTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        self.settings = Settings(flagsmith_management_key="synthetic-test-key")
        self.registry = TargetRegistry()
        self.requests = []
        self.statuses = {}
        self.payloads = {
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
                        "enabled": False, "environment": 1,
                        "feature_state_value": "synthetic-private-value",
                    },
                }],
            },
        }

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        self.assertEqual(request.method, "GET")
        self.assertEqual(request.url.host, "localhost")
        self.assertEqual(request.url.port, 8000)
        self.assertIn(request.url.path, self.payloads)
        status = self.statuses.get(request.url.path, 200)
        return httpx.Response(status, json=self.payloads[request.url.path])

    def check(self, **kwargs):
        return check_compatibility(
            self.settings, self.registry, 1, 1,
            transport=httpx.MockTransport(self.handler), **kwargs,
        )

    def register_target(self):
        return self.registry.register(TargetRegistration.model_validate({
            "name": "Synthetic Bank", "base_url": "http://127.0.0.1:8003",
            "reset": {"path": "/reset"}, "observation": {"path": "/observe"},
        }))

    def test_successful_reads_and_registered_target_are_scoped(self) -> None:
        target = self.register_target()
        report = self.check(target_id=target.id)
        results = {result.capability: result for result in report.capabilities}
        self.assertEqual(report.read_status, "verified")
        self.assertEqual(len(results), 8)
        for name in (
            "connection", "projects_read", "environments_read", "feature_states_read",
        ):
            self.assertEqual(results[name].status, "verified")
        self.assertEqual(
            results["target_registration"].reason, "declaration_registered"
        )
        for name in ("configuration_write", "target_observation", "target_reset"):
            self.assertEqual(results[name].status, "untested")
            self.assertEqual(results[name].reason, "not_probed_read_only")
        self.assertIsNone(report.version.value)
        self.assertEqual(report.version.status, "untested")
        self.assertNotIn("synthetic-private", report.model_dump_json())
        self.assertNotIn("synthetic-test-key", report.model_dump_json())
        self.assertEqual(len(self.requests), 4)

    def test_missing_credentials_sends_no_request(self) -> None:
        self.settings = Settings()
        report = self.check()
        self.assertEqual(report.read_status, "failed")
        self.assertEqual(report.capabilities[0].reason, "missing_credentials")
        self.assertTrue(all(
            result.reason == "prerequisite_not_verified"
            for result in report.capabilities[1:4]
        ))
        self.assertEqual(self.requests, [])

    def test_authentication_failure_stops_dependent_probes(self) -> None:
        self.statuses["/api/v1/projects/"] = 401
        report = self.check()
        self.assertEqual(report.read_status, "failed")
        self.assertEqual(report.capabilities[0].reason, "authentication_failed")
        self.assertEqual(len(self.requests), 1)

    def test_partial_environment_failure_does_not_infer_unsupported(self) -> None:
        self.statuses["/api/v1/environments/"] = 403
        report = self.check()
        self.assertEqual(report.read_status, "partial")
        self.assertEqual(report.capabilities[2].status, "failed")
        self.assertEqual(report.capabilities[2].reason, "permission_denied")
        self.assertEqual(report.capabilities[3].status, "untested")
        self.assertEqual(len(self.requests), 3)

    def test_empty_and_unavailable_states_remain_untested(self) -> None:
        page = self.payloads["/api/v1/projects/1/features/"]
        unavailable = {**page["results"][0], "environment_feature_state": None}
        for results in ([], [unavailable]):
            with self.subTest(empty=not results):
                self.payloads["/api/v1/projects/1/features/"] = {
                    "count": len(results), "results": results, "next": None,
                }
                report = self.check()
                self.assertEqual(report.read_status, "partial")
                self.assertEqual(report.capabilities[3].status, "untested")
                self.assertEqual(
                    report.capabilities[3].reason, "no_available_feature_state"
                )

    def test_unobserved_selection_does_not_probe_next_stage(self) -> None:
        self.payloads["/api/v1/environments/"]["results"][0]["id"] = 2
        self.payloads["/api/v1/environments/"]["next"] = "http://example.com/page2"
        report = self.check()
        self.assertEqual(report.read_status, "partial")
        self.assertEqual(report.capabilities[2].reason, "selection_not_observed")
        self.assertEqual(report.capabilities[3].reason, "prerequisite_not_verified")
        self.assertEqual(len(self.requests), 3)

    def test_unknown_target_does_not_change_read_summary(self) -> None:
        report = self.check(target_id=uuid4())
        result = next(
            item for item in report.capabilities
            if item.capability == "target_registration"
        )
        self.assertEqual(report.read_status, "verified")
        self.assertEqual(result.status, "failed")
        self.assertEqual(result.reason, "target_not_found")
        self.assertEqual(len(self.requests), 4)

    def test_target_declaration_independent_of_failed_flagsmith(self) -> None:
        target = self.register_target()
        self.settings = Settings()
        report = self.check(target_id=target.id)
        result = next(
            item for item in report.capabilities
            if item.capability == "target_registration"
        )
        self.assertEqual(report.read_status, "failed")
        self.assertEqual(result.status, "verified")
        self.assertEqual(self.requests, [])

    def test_invalid_selectors_prevent_http(self) -> None:
        for project, environment in ((0, 1), (1, 0), (True, 1), (1, "1")):
            with self.subTest(project=project), self.assertRaises(ValidationError):
                check_compatibility(
                    self.settings, self.registry, project, environment,
                    transport=httpx.MockTransport(self.handler),
                )
        self.assertEqual(self.requests, [])

    def test_unknown_error_text_is_replaced(self) -> None:
        result = _failed_result("projects_read", "synthetic-private-upstream-body")
        self.assertEqual(result.reason, "unexpected_response")
        self.assertNotIn("synthetic-private", result.model_dump_json())
