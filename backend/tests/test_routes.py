"""In-process route tests never read the real environment or contact Flagsmith."""

import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx
from fastapi.testclient import TestClient

from app.config import Settings
from app.integrations.feature_discovery import list_features
from app.integrations.flagsmith import (
    ConnectionResult,
    FlagsmithReadError,
    check_connection,
    list_environments,
    list_projects,
)
from app.main import app, get_settings


class RouteTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        # Replace the module's os reference, not the process-wide environment.
        environment = patch("app.main.os", SimpleNamespace(environ={}))
        environment.start()
        self.addCleanup(environment.stop)
        self.addCleanup(app.dependency_overrides.clear)
        self.client = self.enterContext(TestClient(app))

    def test_health_does_not_load_settings(self) -> None:
        def forbidden_settings() -> Settings:
            raise AssertionError("Health must not load configuration")

        app.dependency_overrides[get_settings] = forbidden_settings
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_missing_key(self) -> None:
        response = self.client.get("/api/connection")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(), {"connected": False, "code": "missing_credentials"}
        )

    def test_connection_results(self) -> None:
        for result in (
            ConnectionResult(True, "connected"), ConnectionResult(False, "timeout")
        ):
            with self.subTest(result=result), patch(
                "app.main.check_connection", return_value=result
            ) as check:
                response = self.client.get("/api/connection")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(
                    response.json(),
                    {"connected": result.connected, "code": result.code},
                )
                check.assert_called_once()

    def test_invalid_configuration_is_redacted_and_blocks_adapter(self) -> None:
        synthetic_environment = {
            "FLAGSMITH_BASE_URL": "http://user:synthetic-secret@localhost",
            "FLAGSMITH_MANAGEMENT_KEY": "synthetic-private-key",
        }
        with patch(
            "app.main.os", SimpleNamespace(environ=synthetic_environment)
        ), patch("app.main.check_connection") as check:
            response = self.client.get("/api/connection")
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"detail": "invalid_configuration"})
            self.assertNotIn("synthetic", response.text)
            check.assert_not_called()
            self.assertEqual(self.client.get("/health").status_code, 200)

    def test_route_composes_with_real_adapter_and_mock_transport(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            flagsmith_management_key="synthetic-test-key"
        )
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.path, "/api/v1/projects/")
            return httpx.Response(200, json=[])

        # Only inject the transport; retain the actual adapter implementation.
        with patch(
            "app.main.check_connection",
            side_effect=lambda settings: check_connection(
                settings, transport=httpx.MockTransport(handler)
            ),
        ):
            response = self.client.get("/api/connection")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"connected": True, "code": "connected"})
        self.assertEqual(len(calls), 1)

    def test_discovery_missing_credentials(self) -> None:
        for path in (
            "/api/projects", "/api/environments?project_id=1",
            "/api/features?project_id=1&environment_id=10",
        ):
            with self.subTest(path=path):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json(), {"detail": "missing_credentials"})

    def test_discovery_query_validation_blocks_adapters(self) -> None:
        for path, function in (
            ("/api/environments", "list_environments"),
            ("/api/environments?project_id=0", "list_environments"),
            ("/api/environments?project_id=1&page=-1", "list_environments"),
            ("/api/features?project_id=1", "list_features"),
            ("/api/features?project_id=1&environment_id=0", "list_features"),
            ("/api/features?project_id=1&environment_id=10&page=0", "list_features"),
        ):
            with self.subTest(path=path), patch("app.main." + function) as adapter:
                self.assertEqual(self.client.get(path).status_code, 422)
                adapter.assert_not_called()

    def test_discovery_error_mapping(self) -> None:
        for path, function in (
            ("/api/projects", "list_projects"),
            ("/api/environments?project_id=1", "list_environments"),
            ("/api/features?project_id=1&environment_id=10", "list_features"),
        ):
            for code, status in (
                ("timeout", 504), ("rate_limited", 503),
                ("authentication_failed", 502), ("unexpected_response", 502),
            ):
                with self.subTest(path=path, code=code), patch(
                    "app.main." + function, side_effect=FlagsmithReadError(code)
                ):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, status)
                    self.assertEqual(response.json(), {"detail": code})

    def test_discovery_invalid_configuration_is_redacted(self) -> None:
        with patch("app.main.os", SimpleNamespace(environ={
            "FLAGSMITH_BASE_URL": "http://user:synthetic-secret@localhost",
        })):
            for path in (
                "/api/projects", "/api/environments?project_id=1",
                "/api/features?project_id=1&environment_id=10",
            ):
                with self.subTest(path=path):
                    response = self.client.get(path)
                    self.assertEqual(response.status_code, 503)
                    self.assertEqual(
                        response.json(), {"detail": "invalid_configuration"}
                    )

    def test_discovery_routes_with_real_adapters_and_mock_transport(self) -> None:
        app.dependency_overrides[get_settings] = lambda: Settings(
            flagsmith_management_key="synthetic-test-key"
        )
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            self.assertEqual(request.method, "GET")
            self.assertEqual(
                request.headers["Authorization"], "Api-Key synthetic-test-key"
            )
            if request.url.path == "/api/v1/projects/":
                return httpx.Response(200, json=[{
                    "id": 1, "name": "Synthetic", "organisation": 1,
                    "api_key": "synthetic-private-key",
                }])
            if request.url.path == "/api/v1/environments/":
                self.assertEqual(
                    dict(request.url.params), {"project": "1", "page": "2"}
                )
                return httpx.Response(200, json={
                    "count": 1, "next": None, "results": [{
                        "id": 10, "name": "Synthetic", "project": 1,
                        "api_key": "synthetic-private-key",
                    }],
                })
            self.assertEqual(request.url.path, "/api/v1/projects/1/features/")
            self.assertEqual(
                dict(request.url.params), {"environment": "10", "page": "2"}
            )
            return httpx.Response(200, json={
                "count": 1, "next": None, "results": [{
                    "id": 1, "name": "Synthetic", "project": 1,
                    "environment_feature_state": {
                        "enabled": False, "environment": 10,
                        "feature_state_value": "synthetic-private-value",
                    },
                }],
            })

        transport = httpx.MockTransport(handler)
        with patch(
            "app.main.list_projects",
            side_effect=lambda settings: list_projects(settings, transport=transport),
        ), patch(
            "app.main.list_environments",
            side_effect=lambda settings, project, page: list_environments(
                settings, project, page=page, transport=transport
            ),
        ), patch(
            "app.main.list_features",
            side_effect=lambda settings, project, environment, page: list_features(
                settings, project, environment, page=page, transport=transport
            ),
        ):
            projects = self.client.get("/api/projects")
            environments = self.client.get("/api/environments?project_id=1&page=2")
            features = self.client.get(
                "/api/features?project_id=1&environment_id=10&page=2"
            )

        for response in (projects, environments, features):
            self.assertEqual(response.status_code, 200)
            self.assertNotIn("synthetic-private", response.text)
            self.assertNotIn("synthetic-test-key", response.text)
        self.assertEqual(len(calls), 3)
        self.assertEqual(projects.json(), [{
            "id": 1, "name": "Synthetic", "organisation": 1,
        }])
        self.assertEqual(environments.json()["results"], [{
            "id": 10, "name": "Synthetic", "project": 1,
        }])
        self.assertEqual(features.json()["results"], [{
            "id": 1, "name": "Synthetic", "project": 1,
            "state_available": True, "enabled": False, "value_type": "string",
        }])
