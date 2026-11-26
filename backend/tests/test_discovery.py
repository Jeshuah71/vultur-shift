"""Read-only discovery regression tests use synthetic upstream data only."""

import unittest
from unittest.mock import patch

import httpx

from app.config import Settings
from app.integrations.flagsmith import (
    FlagsmithReadError,
    list_environments,
    list_projects,
)


class ProjectDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        self.settings = Settings(flagsmith_management_key="synthetic-test-key")

    def test_projects_are_validated_and_extra_fields_discarded(self) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.path, "/api/v1/projects/")
            return httpx.Response(200, json=[{
                "id": 1, "name": "Synthetic Sandbox", "organisation": 1,
                "api_key": "synthetic-private-value",
            }])

        projects = list_projects(
            self.settings, transport=httpx.MockTransport(handler)
        )
        self.assertEqual([project.model_dump() for project in projects], [{
            "id": 1, "name": "Synthetic Sandbox", "organisation": 1,
        }])
        self.assertNotIn("synthetic-private", repr(projects))

    def test_empty_projects(self) -> None:
        projects = list_projects(
            self.settings,
            transport=httpx.MockTransport(lambda request: httpx.Response(200, json=[])),
        )
        self.assertEqual(projects, [])

    def test_invalid_shapes_and_fields_fail_with_safe_code(self) -> None:
        for payload in ({}, [1], [{}], [{
            "id": "1", "name": "Synthetic", "organisation": 1,
        }], [{"id": 0, "name": "Synthetic", "organisation": 1}]):
            with self.subTest(payload=payload), self.assertRaises(
                FlagsmithReadError
            ) as caught:
                list_projects(
                    self.settings,
                    transport=httpx.MockTransport(
                        lambda request: httpx.Response(200, json=payload)
                    ),
                )
            self.assertEqual(caught.exception.code, "unexpected_response")

    def test_authentication_error_is_preserved(self) -> None:
        with self.assertRaises(FlagsmithReadError) as caught:
            list_projects(
                self.settings,
                transport=httpx.MockTransport(
                    lambda request: httpx.Response(401, text="synthetic-private-body")
                ),
            )
        self.assertEqual(caught.exception.code, "authentication_failed")
        self.assertNotIn("synthetic-private", str(caught.exception))


class EnvironmentDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        self.settings = Settings(flagsmith_management_key="synthetic-test-key")

    def test_page_query_projection_and_no_link_following(self) -> None:
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            self.assertEqual(request.method, "GET")
            self.assertEqual(request.url.path, "/api/v1/environments/")
            self.assertEqual(dict(request.url.params), {"project": "1", "page": "2"})
            return httpx.Response(200, json={
                "count": 3, "next": "http://example.com/synthetic-private-url",
                "results": [{
                    "id": 10, "name": "Synthetic", "project": 1,
                    "api_key": "synthetic-private-key",
                }],
            })

        result = list_environments(
            self.settings, 1, page=2, transport=httpx.MockTransport(handler)
        )
        self.assertEqual(result.model_dump(), {
            "count": 3, "page": 2, "has_next": True,
            "results": [{"id": 10, "name": "Synthetic", "project": 1}],
        })
        self.assertNotIn("synthetic-private", result.model_dump_json())
        self.assertEqual(len(calls), 1)

    def test_empty_final_page(self) -> None:
        result = list_environments(
            self.settings, 1,
            transport=httpx.MockTransport(lambda request: httpx.Response(
                200, json={"count": 0, "next": None, "results": []}
            )),
        )
        self.assertFalse(result.has_next)
        self.assertEqual(result.results, [])

    def test_invalid_arguments_prevent_http(self) -> None:
        for project, page, code in (
            (0, 1, "invalid_project_id"), (True, 1, "invalid_project_id"),
            ("1", 1, "invalid_project_id"), (1, 0, "invalid_page"),
            (1, True, "invalid_page"), (1, "1", "invalid_page"),
        ):
            with self.subTest(project=project, page=page), patch(
                "app.integrations.flagsmith.httpx.Client"
            ) as client, self.assertRaises(FlagsmithReadError) as caught:
                list_environments(self.settings, project, page=page)
            self.assertEqual(caught.exception.code, code)
            client.assert_not_called()

    def test_invalid_upstream_pages_fail_safely(self) -> None:
        environment = {"id": 10, "name": "Synthetic", "project": 1}
        for payload in (
            [], {}, {"count": "1", "results": []},
            {"count": -1, "results": []},
            {"count": 1, "next": 42, "results": []},
            {"count": 1, "next": "", "results": []},
            {"count": 1, "results": [{**environment, "project": 2}]},
            {"count": 0, "results": [environment]},
            {"count": 1, "results": [{**environment, "id": "10"}]},
        ):
            with self.subTest(payload=payload), self.assertRaises(
                FlagsmithReadError
            ) as caught:
                list_environments(
                    self.settings, 1,
                    transport=httpx.MockTransport(
                        lambda request: httpx.Response(200, json=payload)
                    ),
                )
            self.assertEqual(caught.exception.code, "unexpected_response")
