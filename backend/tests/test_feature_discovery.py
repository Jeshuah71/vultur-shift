"""Feature discovery tests use mock HTTP only and never real credentials."""

import unittest
from unittest.mock import patch

import httpx

from app.config import Settings
from app.integrations.feature_discovery import list_features
from app.integrations.feature_models import UpstreamFeature
from app.integrations.flagsmith import FlagsmithReadError


class FeatureDiscoveryTests(unittest.TestCase):
    def setUp(self) -> None:
        blocker = patch.object(
            httpx.HTTPTransport, "handle_request",
            side_effect=AssertionError("Live HTTP forbidden in unit tests"),
        )
        blocker.start()
        self.addCleanup(blocker.stop)
        self.settings = Settings(flagsmith_management_key="synthetic-test-key")

    def feature(self, value: object = "synthetic-private-value") -> dict:
        return {
            "id": 1, "name": "synthetic_feature", "project": 1,
            "environment_feature_state": {
                "enabled": False, "environment": 10,
                "feature_state_value": value,
            },
        }

    def test_query_types_redaction_and_no_link_following(self) -> None:
        for value, label in (
            ("synthetic-private-value", "string"), (42, "integer"),
            (True, "boolean"), (None, "null"),
        ):
            calls = []

            def handler(request: httpx.Request) -> httpx.Response:
                calls.append(request)
                self.assertEqual(request.method, "GET")
                self.assertEqual(request.url.path, "/api/v1/projects/1/features/")
                self.assertEqual(
                    dict(request.url.params), {"environment": "10", "page": "2"}
                )
                return httpx.Response(200, json={
                    "count": 3, "next": "http://example.com/synthetic-private-url",
                    "results": [self.feature(value)],
                })

            with self.subTest(value_type=label):
                result = list_features(
                    self.settings, 1, 10, page=2,
                    transport=httpx.MockTransport(handler),
                )
                self.assertEqual(result.model_dump(), {
                    "count": 3, "page": 2, "has_next": True,
                    "results": [{
                        "id": 1, "name": "synthetic_feature", "project": 1,
                        "state_available": True, "enabled": False,
                        "value_type": label,
                    }],
                })
                self.assertNotIn("synthetic-private", result.model_dump_json())
                self.assertEqual(len(calls), 1)

    def test_unavailable_state_and_empty_page(self) -> None:
        feature = self.feature()
        feature["environment_feature_state"] = None
        for results in ([], [feature]):
            with self.subTest(empty=not results):
                result = list_features(
                    self.settings, 1, 10,
                    transport=httpx.MockTransport(lambda request: httpx.Response(
                        200, json={
                            "count": len(results), "next": None, "results": results,
                        }
                    )),
                )
                self.assertFalse(result.has_next)
                if results:
                    self.assertFalse(result.results[0].state_available)
                    self.assertIsNone(result.results[0].enabled)
                    self.assertIsNone(result.results[0].value_type)

    def test_invalid_arguments_prevent_http(self) -> None:
        for project, environment, page, code in (
            (0, 10, 1, "invalid_project_id"),
            (True, 10, 1, "invalid_project_id"),
            (1, 0, 1, "invalid_environment_id"),
            (1, "10", 1, "invalid_environment_id"),
            (1, True, 1, "invalid_environment_id"),
            (1, 10, 0, "invalid_page"), (1, 10, True, "invalid_page"),
        ):
            with self.subTest(code=code), patch(
                "app.integrations.flagsmith.httpx.Client"
            ) as client, self.assertRaises(FlagsmithReadError) as caught:
                list_features(self.settings, project, environment, page=page)
            self.assertEqual(caught.exception.code, code)
            client.assert_not_called()

    def test_cross_context_and_invalid_responses_rejected(self) -> None:
        changed_states = [
            {**self.feature()["environment_feature_state"], **change}
            for change in (
                {"environment": 11}, {"environment": None},
                {"identity": 4}, {"feature_segment": 3},
                {"enabled": "false"}, {"feature_state_value": 1.5},
            )
        ]
        features = [
            {**self.feature(), "environment_feature_state": state}
            for state in changed_states
        ] + [{**self.feature(), "project": 2}, {}]
        payloads = [
            {"count": 1, "results": [feature]} for feature in features
        ] + [{}, [], {"count": 0, "results": [self.feature()]}]
        for payload in payloads:
            with self.subTest(payload=payload), self.assertRaises(
                FlagsmithReadError
            ) as caught:
                list_features(
                    self.settings, 1, 10,
                    transport=httpx.MockTransport(
                        lambda request: httpx.Response(200, json=payload)
                    ),
                )
            self.assertEqual(caught.exception.code, "unexpected_response")

    def test_internal_model_value_excluded(self) -> None:
        feature = UpstreamFeature.model_validate(self.feature())
        self.assertNotIn("synthetic-private-value", feature.model_dump_json())
        self.assertNotIn("synthetic-private-value", repr(feature))
