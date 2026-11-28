"""Destination/body safety checks without DNS or network requests."""

import unittest
from unittest.mock import patch

from app.http_request_preparation import HttpPreparationError, prepare_http_operation
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class HttpRequestPreparationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No network"))
        )
        self.enterContext(
            patch("socket.getaddrinfo", side_effect=AssertionError("No DNS"))
        )
        self.registry = TargetRegistry()
        self.record = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://localhost:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.target = ScenarioTarget(
            target_id=self.record.id, registration=self.record.registration
        )

    def operation(self, **overrides: object) -> HttpOperation:
        return HttpOperation.model_validate(
            {
                "operation_id": "observe",
                "method": "GET",
                "path": "/observe",
                "expectations": {
                    "assertions": [
                        {"kind": "status", "assertion_id": "ok", "expected": 200},
                    ]
                },
                **overrides,
            }
        )

    def reject(
        self, operation=None, target=None, registry=None, code="invalid_operation"
    ):
        with self.assertRaises(HttpPreparationError) as caught:
            prepare_http_operation(
                operation if operation is not None else self.operation(),
                target if target is not None else self.target,
                registry if registry is not None else self.registry,
            )
        self.assertEqual(caught.exception.code, code)
        self.assertEqual(str(caught.exception), code)

    def test_numeric_destination_uses_registered_target_without_dns(self) -> None:
        result = prepare_http_operation(self.operation(), self.target, self.registry)
        self.assertEqual(result.url, "http://127.0.0.1:8003/observe")
        self.assertEqual(result.target_id, self.record.id)
        self.assertEqual(result.body, b"")

    def test_canonical_post_bytes_and_safe_repr(self) -> None:
        operation = self.operation(
            method="POST",
            path="/transactions",
            body_fields=[
                {"name": "source", "value": "synthetic-private"},
                {"name": "amount", "value": 1000},
            ],
        )
        result = prepare_http_operation(operation, self.target, self.registry)
        self.assertEqual(result.body, b'{"amount":1000,"source":"synthetic-private"}')
        self.assertNotIn("synthetic-private", repr(result))
        empty = prepare_http_operation(
            self.operation(method="POST", path="/settle"), self.target, self.registry
        )
        self.assertEqual(empty.body, b"{}")

    def test_unknown_registry_and_contract_mismatch(self) -> None:
        self.reject(registry=TargetRegistry(), code="target_not_registered")
        changed = self.target.model_copy(
            update={
                "registration": self.record.registration.model_copy(
                    update={"name": "Other"}
                )
            }
        )
        self.reject(target=changed, code="target_mismatch")
        self.reject(registry=object(), code="invalid_target")

    def test_control_routes_and_wrong_methods_rejected(self) -> None:
        for path in ("/reset", "/flags", "/admin"):
            self.reject(
                operation=self.operation(path=path), code="unsupported_operation"
            )
        self.reject(
            operation=self.operation(method="POST"), code="unsupported_operation"
        )

    def test_identity_execution_rejected_before_dispatch(self) -> None:
        operation = self.operation(
            evaluation={"kind": "identity", "cohort_id": "premium"}
        )
        self.reject(operation=operation, code="unsupported_context")

    def test_path_escape_bypass_revalidated(self) -> None:
        for path in (
            "https://example.com",
            "//example.com",
            "/../reset",
            "/x%2fy",
            "/observe?secret=x",
            "/observe#x",
        ):
            invalid = self.operation().model_copy(update={"path": path})
            self.reject(operation=invalid)

    def test_unsafe_target_bypass_revalidated(self) -> None:
        for origin in (
            "http://169.254.169.254",
            "http://example.com",
            "http://127.0.0.1:8000",
        ):
            registration = self.record.registration.model_copy(
                update={"base_url": origin}
            )
            self.reject(
                target=self.target.model_copy(update={"registration": registration}),
                code="invalid_target",
            )

    def test_ambiguous_contracts_rejected(self) -> None:
        registry = TargetRegistry()
        record = registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://127.0.0.1:8003",
                reset={"path": "/observe"},
                observation={"path": "/observe"},
            )
        )
        target = ScenarioTarget(target_id=record.id, registration=record.registration)
        self.reject(target=target, registry=registry, code="invalid_target")

    def test_invalid_operation_and_target_are_fixed_errors(self) -> None:
        self.reject(
            operation=self.operation().model_copy(update={"timeout_seconds": True})
        )
        self.reject(
            target=self.target.model_copy(update={"target_id": "invalid"}),
            code="invalid_target",
        )


if __name__ == "__main__":
    unittest.main()
