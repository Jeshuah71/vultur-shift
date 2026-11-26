"""Target registration is metadata-only: no environment or outbound HTTP needed."""

import unittest
from unittest.mock import patch
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from app.main import app, get_settings, get_target_registry
from app.target_registry import TargetRegistry


class TargetRouteTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Target registration must not send HTTP"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        registry = TargetRegistry()
        app.dependency_overrides[get_target_registry] = lambda: registry

        def forbidden_settings():
            raise AssertionError("Target registration must not load Flagsmith settings")

        app.dependency_overrides[get_settings] = forbidden_settings
        self.addCleanup(app.dependency_overrides.clear)
        self.client = self.enterContext(TestClient(app))
        self.payload = {
            "name": "Vultur Bank Sandbox", "base_url": "http://127.0.0.1:8003",
            "reset": {"path": "/reset"}, "observation": {"path": "/observe"},
        }

    def test_register_duplicate_list_and_get(self) -> None:
        response = self.client.post("/api/targets", json=self.payload)
        self.assertEqual(response.status_code, 200)
        first = response.json()
        self.assertEqual(first["registration"]["reset"]["method"], "POST")
        self.assertEqual(first["registration"]["observation"]["method"], "GET")
        duplicate = self.client.post("/api/targets", json=self.payload)
        self.assertEqual(duplicate.status_code, 200)
        self.assertEqual(duplicate.json(), first)
        self.assertEqual(self.client.get("/api/targets").json(), [first])
        self.assertEqual(
            self.client.get("/api/targets/" + first["id"]).json(), first
        )
        self.assertNotIn("authorized", response.text)

    def test_conflict_preserves_original(self) -> None:
        first = self.client.post("/api/targets", json=self.payload).json()
        response = self.client.post(
            "/api/targets", json={**self.payload, "name": "Changed"}
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.json(), {"detail": "target_conflict"})
        self.assertEqual(self.client.get("/api/targets").json(), [first])

    def test_unknown_and_invalid_identifiers(self) -> None:
        missing = self.client.get(f"/api/targets/{uuid4()}")
        self.assertEqual(missing.status_code, 404)
        self.assertEqual(missing.json(), {"detail": "target_not_found"})
        self.assertEqual(self.client.get("/api/targets/not-a-uuid").status_code, 422)

    def test_unapproved_origin_and_media_type_rejected(self) -> None:
        response = self.client.post(
            "/api/targets", json=self.payload, headers={"Origin": "http://example.com"}
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.json(), {"detail": "unapproved_origin"})
        response = self.client.post(
            "/api/targets", content="{}", headers={"Content-Type": "text/plain"}
        )
        self.assertEqual(response.status_code, 415)
        self.assertEqual(response.json(), {"detail": "json_required"})
        self.assertEqual(self.client.get("/api/targets").json(), [])

    def test_approved_browser_origin(self) -> None:
        response = self.client.post(
            "/api/targets", json=self.payload,
            headers={"Origin": "http://localhost:5173"},
        )
        self.assertEqual(response.status_code, 200)

    def test_invalid_destinations_and_authorization_not_stored(self) -> None:
        for override in (
            {"base_url": "http://localhost:8000"},
            {"base_url": "http://example.com"},
            {"reset": {"path": "//example.com/reset"}},
            {"flagsmith_mutations_authorized": True},
        ):
            with self.subTest(override=override):
                response = self.client.post(
                    "/api/targets", json={**self.payload, **override}
                )
                self.assertEqual(response.status_code, 422)
                self.assertEqual(self.client.get("/api/targets").json(), [])

    def test_validation_errors_do_not_echo_submitted_secrets(self) -> None:
        response = self.client.post(
            "/api/targets", json={
                **self.payload, "management_key": "synthetic-private-key",
            },
        )
        self.assertEqual(response.status_code, 422)
        self.assertNotIn("synthetic-private-key", response.text)
        self.assertEqual(self.client.get("/api/targets").json(), [])
