"""Credential-free real SDK contract probe; run in an SDK-equipped interpreter.

Only synthetic bounded documents enter the actual Flagsmith offline engine.
This standalone process blocks sockets and background threads. Nothing here is
an authenticated live observation or permission to mutate an environment.
"""

import copy
import hashlib
import importlib.metadata
import json
from unittest.mock import patch
from uuid import UUID


def synthetic_environment():
    def state(number, name, value, enabled=True):
        return {
            "enabled": enabled,
            "feature_state_value": value,
            "feature": {"id": number, "name": name},
            "featurestate_uuid": str(UUID(int=number)),
            "multivariate_feature_state_values": [],
        }

    features = [
        state(1, "boolean", True),
        state(2, "credit_limit", 1000),
        state(3, "policy_label", "strict"),
        state(4, "nullable", None),
        state(5, "variant_label", "base"),
        state(6, "disabled", None, False),
        state(7, "floating", 1.25),
    ]
    features[4]["multivariate_feature_state_values"] = [
        {
            "id": number,
            "mv_fs_value_uuid": str(UUID(int=100 + number)),
            "percentage_allocation": 50.0,
            "multivariate_feature_option": {"value": value, "key": value},
        }
        for number, value in ((1, "option-a"), (2, "option-b"))
    ]
    override = state(2, "credit_limit", 2000)
    override["feature_segment"] = {"priority": 0}
    return {
        "api_key": "synthetic-offline-environment-not-a-key",
        "name": "synthetic-environment",
        "feature_states": features,
        "identity_overrides": [
            {
                "identifier": "synthetic-vip",
                "identity_features": [state(2, "credit_limit", 3000)],
            }
        ],
        "project": {
            "segments": [
                {
                    "id": 1,
                    "name": "synthetic-premium",
                    "rules": [
                        {
                            "type": "ALL",
                            "rules": [],
                            "conditions": [
                                {
                                    "operator": "EQUAL",
                                    "property_": "plan",
                                    "value": "premium",
                                }
                            ],
                        }
                    ],
                    "feature_states": [override],
                }
            ]
        },
    }


def _fingerprint(value):
    return hashlib.sha256(
        json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()
    ).hexdigest()


def run_probe():
    """Actual SDK evaluation with a fixed fixture; no user-selected paths/URLs."""
    from flagsmith import Flagsmith
    from flagsmith.exceptions import FlagsmithFeatureDoesNotExistError

    document = synthetic_environment()

    class Handler:
        calls = 0

        def get_environment(self):
            self.calls += 1
            return copy.deepcopy(document)

    handler = Handler()
    checks = {}
    # This probe is intended for a dedicated subprocess. Global guards must not
    # be installed inside a multi-user application or another agent's session.
    with (
        patch("socket.socket.connect", side_effect=RuntimeError("network_forbidden")),
        patch(
            "socket.create_connection", side_effect=RuntimeError("network_forbidden")
        ),
        patch("threading.Thread.start", side_effect=RuntimeError("thread_forbidden")),
    ):
        client = Flagsmith(
            offline_mode=True,
            offline_handler=handler,
            enable_analytics=False,
            enable_events=False,
        )
        environment = client.get_environment_flags()
        typed = {
            name: environment.get_feature_value(name)
            for name in (
                "boolean",
                "credit_limit",
                "policy_label",
                "nullable",
                "floating",
            )
        }
        checks["exact_value_types"] = (
            type(typed["boolean"]) is bool
            and typed["boolean"] is True
            and type(typed["credit_limit"]) is int
            and typed["credit_limit"] == 1000
            and type(typed["policy_label"]) is str
            and typed["policy_label"] == "strict"
            and typed["nullable"] is None
            and type(typed["floating"]) is float
            and typed["floating"] == 1.25
        )
        checks["enablement_separate_from_value"] = (
            environment.is_feature_enabled("boolean") is True
            and environment.is_feature_enabled("disabled") is False
        )
        ordinary = client.get_identity_flags("synthetic-ordinary", {"plan": "standard"})
        premium = client.get_identity_flags("synthetic-premium", {"plan": "premium"})
        checks["identity_trait_segment_evaluation"] = (
            ordinary.get_feature_value("credit_limit") == 1000
            and premium.get_feature_value("credit_limit") == 2000
        )
        checks["segment_membership"] = [
            segment.id
            for segment in client.get_identity_segments(
                "synthetic-premium", {"plan": "premium"}
            )
        ] == [1] and client.get_identity_segments(
            "synthetic-ordinary", {"plan": "standard"}
        ) == []
        checks["identity_override"] = (
            client.get_identity_flags("synthetic-vip").get_feature_value("credit_limit")
            == 3000
        )
        variants = [
            client.get_identity_flags(f"synthetic-{i}").get_feature_value(
                "variant_label"
            )
            for i in range(32)
        ]
        checks["multivariate_selection"] = set(variants) == {"option-a", "option-b"}
        checks["deterministic_identity_bucket"] = variants == [
            client.get_identity_flags(f"synthetic-{i}").get_feature_value(
                "variant_label"
            )
            for i in range(32)
        ]
        checks["missing_flag_raises"] = False
        try:
            environment.get_feature_value("missing_flag")
        except FlagsmithFeatureDoesNotExistError:
            checks["missing_flag_raises"] = True
        document["feature_states"][1]["feature_state_value"] = 1500
        checks["snapshot_retained_without_reload"] = (
            client.get_environment_flags().get_feature_value("credit_limit") == 1000
            and handler.calls == 1
        )
        replacement = Flagsmith(
            offline_mode=True,
            offline_handler=handler,
            enable_analytics=False,
            enable_events=False,
        )
        checks["explicit_reconstruction_reloads"] = (
            replacement.get_environment_flags().get_feature_value("credit_limit")
            == 1500
        )
        client.close()
        replacement.close()
    return {
        "schema_version": "sdk-offline-contract-v1",
        "sdk_version": importlib.metadata.version("flagsmith"),
        "engine_version": importlib.metadata.version("flagsmith-flag-engine"),
        "evidence_mode": "actual_sdk_offline_synthetic_document",
        "checks": checks,
        "passed": all(checks.values()),
        "live_verified": False,
        "network_permitted": False,
        "fixture_fingerprint": _fingerprint(synthetic_environment()),
        "typed_value_fingerprints": {
            name: _fingerprint({"type": type(value).__name__, "value": value})
            for name, value in typed.items()
        },
        "limitations": [
            "Not an authenticated live Flagsmith environment.",
            "No management writes or upstream restoration verification.",
            "Offline retained-document behavior is not live SDK TTL propagation.",
            "SDK float support does not extend Vultur typed snapshots.",
        ],
    }


def main():
    try:
        report = run_probe()
    except ImportError:
        print('{"error":"flagsmith_sdk_dependency_unavailable","live_verified":false}')
        return 4
    except Exception:
        print('{"error":"sdk_contract_probe_failed","live_verified":false}')
        return 1
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
