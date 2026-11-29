"""Additive readiness cannot turn discovery/controlled records into live safety."""

import unittest
from unittest.mock import patch

from pydantic import ValidationError

from app.compatibility import _failed_result, check_compatibility
from app.compatibility_models import CompatibilityReport, IntegrationBoundaries
from app.config import Settings
from app.sdk_contract_probe import synthetic_environment
from app.target_registry import TargetRegistry


class IntegrationBoundaryTests(unittest.TestCase):
    def test_defaults_explicitly_deny_live_readiness(self):
        report = CompatibilityReport(project_id=1, environment_id=1)
        self.assertFalse(report.integration.ready_for_live_execution)
        self.assertEqual(report.integration.atomic_write, "no_verified_contract")
        self.assertEqual(report.integration.authenticated_discovery, "untested")

    def test_readiness_cannot_self_authorize(self):
        with self.assertRaises(ValidationError):
            IntegrationBoundaries(ready_for_live_execution=True)
        with self.assertRaises(ValidationError):
            IntegrationBoundaries(atomic_write="verified")

    def test_missing_credentials_never_contacts_network(self):
        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            report = check_compatibility(Settings(), TargetRegistry(), 1, 1)
        self.assertEqual(report.integration.authenticated_discovery, "failed")
        self.assertFalse(report.integration.ready_for_live_execution)
        self.assertEqual(len(report.capabilities), 8)

    def test_bounded_read_failures_have_precise_allowlisted_reasons(self):
        for code in ("response_too_large", "unsupported_encoding"):
            self.assertEqual(_failed_result("connection", code).reason, code)
        self.assertEqual(
            _failed_result("connection", "private upstream body").reason,
            "unexpected_response",
        )

    def test_synthetic_sdk_fixture_contains_no_external_destinations(self):
        document = synthetic_environment()
        self.assertEqual(len(document["feature_states"]), 7)
        self.assertTrue(document["api_key"].startswith("synthetic-"))
        self.assertNotIn("http", str(document))

    def test_successful_authenticated_mock_reads_still_do_not_enable_execution(self):
        from test_compatibility import CompatibilityTests

        fixture = CompatibilityTests()
        self.addCleanup(fixture.doCleanups)
        fixture.setUp()
        report = fixture.check()
        self.assertEqual(report.read_status, "verified")
        self.assertEqual(report.integration.authenticated_discovery, "verified")
        self.assertFalse(report.integration.ready_for_live_execution)
        self.assertEqual(report.integration.live_restoration, "unverified")
        self.assertEqual(
            report.integration.trusted_target_identity,
            "not_established_by_registration",
        )

    def test_http_contract_is_additive_and_credential_free(self):
        from fastapi.testclient import TestClient

        from app.main import app, get_settings

        with patch.dict(app.dependency_overrides, {get_settings: lambda: Settings()}):
            with TestClient(app) as client:
                response = client.get(
                    "/api/compatibility?project_id=1&environment_id=1"
                )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(len(payload["capabilities"]), 8)
        self.assertEqual(payload["version"]["value"], None)
        self.assertEqual(payload["integration"]["authenticated_discovery"], "failed")
        self.assertFalse(payload["integration"]["ready_for_live_execution"])
