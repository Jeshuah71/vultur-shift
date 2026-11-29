"""Run explicitly in the existing SDK venv; never silently skip missing SDK."""

import copy
import unittest
from unittest.mock import patch

from flagsmith import Flagsmith
from flagsmith.exceptions import FlagsmithAPIError, FlagsmithFeatureDoesNotExistError

from app.sdk_contract_probe import run_probe, synthetic_environment


class InstalledSdkContractTests(unittest.TestCase):
    def setUp(self):
        for name in (
            "socket.socket.connect",
            "socket.create_connection",
            "threading.Thread.start",
            "requests.sessions.Session.request",
        ):
            guard = patch(
                name, side_effect=AssertionError("Network/background work forbidden")
            )
            guard.start()
            self.addCleanup(guard.stop)

    def test_real_offline_engine_contracts(self):
        report = run_probe()
        self.assertTrue(report["passed"], report["checks"])
        self.assertEqual(len(report["checks"]), 10)
        self.assertFalse(report["live_verified"])
        self.assertEqual(
            report["evidence_mode"], "actual_sdk_offline_synthetic_document"
        )

    def test_fixture_is_detached_and_deterministic(self):
        first = synthetic_environment()
        first["feature_states"][0]["enabled"] = False
        self.assertTrue(synthetic_environment()["feature_states"][0]["enabled"])
        self.assertEqual(
            run_probe()["fixture_fingerprint"], run_probe()["fixture_fingerprint"]
        )

    def test_missing_flag_never_invents_value(self):
        class Handler:
            def get_environment(self):
                return synthetic_environment()

        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            client = Flagsmith(offline_mode=True, offline_handler=Handler())
            with self.assertRaises(FlagsmithFeatureDoesNotExistError):
                client.get_environment_flags().get_feature_value("missing")
            client.close()

    def test_remote_environment_is_get_and_does_not_cache_implicitly(self):
        calls = []
        client = Flagsmith(
            environment_key="synthetic-not-a-key",
            api_url="http://127.0.0.1:8000/api/v1/",
            enable_analytics=False,
        )
        client.session.trust_env = False
        with patch.object(
            client, "_get_json_response", return_value=[], autospec=True
        ) as fetch:
            client.get_environment_flags()
            client.get_environment_flags()
            calls = [c.kwargs["method"] for c in fetch.call_args_list]
        self.assertEqual(calls, ["GET", "GET"])
        client.close()

    def test_remote_identity_method_is_post_even_if_transient(self):
        client = Flagsmith(
            environment_key="synthetic-not-a-key", enable_analytics=False
        )
        client.session.trust_env = False
        with patch.object(
            client, "_get_json_response", return_value={"flags": []}
        ) as fetch:
            client.get_identity_flags(
                "synthetic-person", {"plan": "premium"}, transient=True
            )
        self.assertEqual(fetch.call_args.kwargs["method"], "POST")
        self.assertTrue(fetch.call_args.kwargs["body"]["transient"])
        client.close()

    def test_api_failure_propagates_without_configured_fallback(self):
        client = Flagsmith(
            environment_key="synthetic-not-a-key", enable_analytics=False
        )
        with patch.object(
            client, "_get_json_response", side_effect=FlagsmithAPIError("synthetic")
        ):
            with self.assertRaises(FlagsmithAPIError):
                client.get_environment_flags()
        client.close()

    def test_segments_require_local_context(self):
        client = Flagsmith(
            environment_key="synthetic-not-a-key", enable_analytics=False
        )
        from flagsmith.exceptions import FlagsmithClientError

        with self.assertRaises(FlagsmithClientError):
            client.get_identity_segments("synthetic-person")
        client.close()

    def test_backend_document_change_does_not_change_existing_offline_snapshot(self):
        document = synthetic_environment()

        class Handler:
            def get_environment(self):
                return copy.deepcopy(document)

        with patch("socket.socket.connect", side_effect=AssertionError("No network")):
            client = Flagsmith(offline_mode=True, offline_handler=Handler())
            document["feature_states"][1]["feature_state_value"] = 9999
            self.assertEqual(
                client.get_environment_flags().get_feature_value("credit_limit"), 1000
            )
            client.close()

    def test_remote_timeout_is_an_error_without_synthetic_fallback(self):
        import requests

        client = Flagsmith(
            environment_key="synthetic-not-a-key", enable_analytics=False
        )
        with patch.object(
            client.session, "get", side_effect=requests.Timeout("synthetic")
        ):
            with self.assertRaises(FlagsmithAPIError):
                client.get_environment_flags()
        client.close()
