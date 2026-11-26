"""HTTPX MockTransport exercises the adapter without a Flagsmith instance."""

import unittest
from unittest.mock import patch

import httpx

from app.config import Settings
from app.integrations.flagsmith import FlagsmithReadError, _get_json, check_connection


class ConnectionTests(unittest.TestCase):
    def setUp(self) -> None:
        # Any accidental fallback to real HTTP transport must fail the test.
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        self.settings = Settings(flagsmith_management_key="synthetic-test-key")

    def test_success_and_request_contract(self) -> None:
        for payload in ([], [{"id": 1, "name": "Synthetic project"}]):
            calls = []

            def handler(request: httpx.Request) -> httpx.Response:
                calls.append(request)
                self.assertEqual(request.method, "GET")
                self.assertEqual(str(request.url), "http://localhost:8000/api/v1/projects/")
                self.assertEqual(
                    request.headers["Authorization"], "Api-Key synthetic-test-key"
                )
                self.assertEqual(request.headers["Accept"], "application/json")
                self.assertEqual(request.extensions["timeout"]["read"], 5.0)
                return httpx.Response(200, json=payload)

            with self.subTest(payload=payload):
                result = check_connection(
                    self.settings, transport=httpx.MockTransport(handler)
                )
                self.assertTrue(result.connected)
                self.assertEqual(result.code, "connected")
                self.assertEqual(len(calls), 1)
                self.assertNotIn("synthetic-test-key", repr(result))

    def test_missing_key_prevents_client_creation(self) -> None:
        with patch("app.integrations.flagsmith.httpx.Client") as client:
            result = check_connection(Settings())
            client.assert_not_called()
        self.assertFalse(result.connected)
        self.assertEqual(result.code, "missing_credentials")

    def test_unsupported_paths_prevent_client_creation(self) -> None:
        for path in (
            "https://example.com", "//example.com", "/api/v1/projects/0/features/",
            "/api/v1/environments/synthetic-key/featurestates/",
        ):
            with self.subTest(path=path), patch(
                "app.integrations.flagsmith.httpx.Client"
            ) as client, self.assertRaises(FlagsmithReadError) as caught:
                _get_json(self.settings, path)
            self.assertEqual(caught.exception.code, "unsupported_path")
            client.assert_not_called()

    def test_invalid_header_encoding_prevents_transport_call(self) -> None:
        calls = []

        def handler(request: httpx.Request) -> httpx.Response:
            calls.append(request)
            return httpx.Response(200, json=[])

        result = check_connection(
            Settings(flagsmith_management_key="synthetic-\u00e9-key"),
            transport=httpx.MockTransport(handler),
        )
        self.assertFalse(result.connected)
        self.assertEqual(result.code, "invalid_request")
        self.assertEqual(calls, [])

    def test_trailing_slash_and_client_safety_options(self) -> None:
        urls = []

        def handler(request: httpx.Request) -> httpx.Response:
            urls.append(str(request.url))
            return httpx.Response(200, json=[])

        with patch(
            "app.integrations.flagsmith.httpx.Client", wraps=httpx.Client
        ) as client:
            result = check_connection(
                Settings(
                    flagsmith_base_url="http://localhost:8000/",
                    flagsmith_management_key="synthetic-test-key",
                    http_timeout_seconds=2.5,
                ),
                transport=httpx.MockTransport(handler),
            )
            self.assertFalse(client.call_args.kwargs["trust_env"])
            self.assertFalse(client.call_args.kwargs["follow_redirects"])
            self.assertEqual(client.call_args.kwargs["timeout"], 2.5)
        self.assertTrue(result.connected)
        self.assertEqual(urls, ["http://localhost:8000/api/v1/projects/"])

    def test_status_errors_and_no_redirect_following(self) -> None:
        for status, expected in (
            (401, "authentication_failed"), (403, "permission_denied"),
            (404, "endpoint_not_found"), (429, "rate_limited"),
            (500, "unexpected_status"), (302, "unexpected_status"),
        ):
            calls = []

            def handler(request: httpx.Request) -> httpx.Response:
                calls.append(request)
                return httpx.Response(
                    status, headers={"Location": "http://example.com"},
                    text="synthetic-private-upstream-body",
                )

            with self.subTest(status=status):
                result = check_connection(
                    self.settings, transport=httpx.MockTransport(handler)
                )
                self.assertFalse(result.connected)
                self.assertEqual(result.code, expected)
                self.assertEqual(len(calls), 1)
                self.assertNotIn("synthetic-private", repr(result))

    def test_transport_errors(self) -> None:
        for error, expected in (
            (httpx.ReadTimeout("synthetic-private-error"), "timeout"),
            (httpx.ConnectError("synthetic-private-error"), "transport_error"),
        ):
            def handler(request: httpx.Request) -> httpx.Response:
                raise error

            with self.subTest(expected=expected):
                result = check_connection(
                    self.settings, transport=httpx.MockTransport(handler)
                )
                self.assertFalse(result.connected)
                self.assertEqual(result.code, expected)
                self.assertNotIn("synthetic-private", repr(result))

    def test_invalid_responses(self) -> None:
        for body, expected in (
            (b"not-json", "invalid_json"), (b"{}", "unexpected_response"),
            (b"[1]", "unexpected_response"), (b"null", "unexpected_response"),
        ):
            with self.subTest(body=body):
                transport = httpx.MockTransport(
                    lambda request: httpx.Response(200, content=body)
                )
                result = check_connection(self.settings, transport=transport)
                self.assertFalse(result.connected)
                self.assertEqual(result.code, expected)
