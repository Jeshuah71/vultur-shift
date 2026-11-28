"""Composed F14 behavior with mock/ASGI transports; sockets are forbidden."""

import asyncio
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import httpx
from test_http_streaming_transport import TrackedStream

from app.http_assertion_engine import HttpAssertionEngine
from app.http_operation_results import HttpOperationResult
from app.scenario_bank_fixtures import BANK_FLAG_NAMES, build_bank_scenarios
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class HttpAssertionEngineTests(unittest.IsolatedAsyncioTestCase):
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
                base_url="http://127.0.0.1:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.target = ScenarioTarget(
            target_id=self.record.id, registration=self.record.registration
        )

    def operation(self, *, expected=None, json_path=(), **overrides) -> HttpOperation:
        assertions = [{"kind": "status", "assertion_id": "status", "expected": 200}]
        if expected is not None:
            assertions.append(
                {
                    "kind": "json_value",
                    "assertion_id": "json",
                    "path": json_path,
                    "expected": expected,
                }
            )
        return HttpOperation.model_validate(
            {
                "operation_id": "observe",
                "method": "GET",
                "path": "/observe",
                "expectations": {"assertions": assertions},
                **overrides,
            }
        )

    async def execute(
        self,
        body=b"{}",
        status=200,
        *,
        operation=None,
        require_json=False,
        headers=None,
    ):
        transport = httpx.MockTransport(
            lambda request: httpx.Response(
                status, headers=headers, stream=TrackedStream((body,))
            )
        )
        return await HttpAssertionEngine(self.registry, transport=transport).execute(
            operation or self.operation(), self.target, require_json=require_json
        )

    async def test_success_internal_document_and_safe_result(self) -> None:
        execution = await self.execute(
            b'{"a":[{"value":3}]}',
            operation=self.operation(expected=3, json_path=("a", 0, "value")),
        )
        self.assertEqual(execution.result.status, "completed")
        self.assertEqual(execution.result.request_outcome, "response_received")
        self.assertEqual(execution.document, {"a": [{"value": 3}]})
        self.assertTrue(execution.document_available)
        self.assertEqual(
            HttpOperationResult.model_validate_json(execution.result.model_dump_json()),
            execution.result,
        )

    async def test_http_200_and_incorrect_status_are_assertion_failures(self) -> None:
        execution = await self.execute(
            b'{"balance":98000}',
            operation=self.operation(expected=99000, json_path=("balance",)),
        )
        self.assertEqual(execution.result.status, "assertion_failed")
        self.assertEqual(execution.result.status_code, 200)
        self.assertEqual(execution.result.assertions[1].code, "value_mismatch")
        execution = await self.execute(status=404)
        self.assertEqual(execution.result.status, "assertion_failed")
        self.assertEqual(execution.result.assertions[0].code, "status_mismatch")

    async def test_missing_null_and_strict_boolean_integer(self) -> None:
        for body, expected, code in (
            (b"{}", 1, "missing_value"),
            (b'{"a":null}', 1, "type_mismatch"),
            (b'{"a":true}', 1, "type_mismatch"),
            (b'{"a":1}', True, "type_mismatch"),
        ):
            execution = await self.execute(
                body, operation=self.operation(expected=expected, json_path=("a",))
            )
            self.assertEqual(execution.result.assertions[1].code, code)
        execution = await self.execute(b"null", require_json=True)
        self.assertTrue(execution.document_available)
        self.assertIsNone(execution.document)

    async def test_status_only_does_not_require_json(self) -> None:
        execution = await self.execute(b"not-json")
        self.assertEqual(execution.result.status, "completed")
        self.assertFalse(execution.document_available)

    async def test_invalid_json_classified_without_raw_errors(self) -> None:
        for body in (b'{"synthetic-private":', b'{"a":1,"a":2}', b"NaN"):
            execution = await self.execute(body, require_json=True)
            self.assertEqual(execution.result.status, "invalid_response")
            self.assertEqual(execution.result.code, "invalid_json")
            self.assertEqual(execution.result.assertions, ())
            self.assertFalse(execution.document_available)
            self.assertNotIn("synthetic-private", execution.result.model_dump_json())

    async def test_string_actual_content_is_redacted(self) -> None:
        execution = await self.execute(
            b'{"a":"synthetic-private-response"}',
            operation=self.operation(expected="expected", json_path=("a",)),
        )
        self.assertNotIn(
            "synthetic-private-response", execution.result.model_dump_json()
        )
        self.assertNotIn("synthetic-private-response", repr(execution))
        self.assertEqual(execution.document["a"], "synthetic-private-response")

    async def test_redirect_compression_and_oversize_classifications(self) -> None:
        for status, headers, body, code in (
            (302, {"location": "https://example.com"}, b"", "redirect_rejected"),
            (200, {"content-encoding": "gzip"}, b"x", "unsupported_encoding"),
            (200, {}, b"123456789", "response_too_large"),
        ):
            execution = await self.execute(
                body,
                status,
                headers=headers,
                operation=self.operation(max_response_bytes=8),
            )
            self.assertEqual(execution.result.status, "invalid_response")
            self.assertEqual(execution.result.code, code)
            self.assertEqual(execution.result.request_outcome, "response_received")

    async def test_timeout_transport_errors_preserve_uncertainty_and_do_not_retry(
        self,
    ) -> None:
        for error, status in (
            (httpx.ReadTimeout("private"), "timeout"),
            (httpx.ConnectError("private"), "transport_error"),
        ):
            calls = []

            def handler(request):
                calls.append(request)
                raise error

            engine = HttpAssertionEngine(
                self.registry, transport=httpx.MockTransport(handler)
            )
            execution = await engine.execute(
                self.operation(method="POST", path="/transactions"), self.target
            )
            self.assertEqual(execution.result.status, status)
            self.assertEqual(execution.result.request_outcome, "unknown")
            self.assertEqual(len(calls), 1)
            self.assertNotIn("private", execution.result.model_dump_json())

    async def test_midstream_timeout_preserves_known_status(self) -> None:
        stream = TrackedStream((b"partial",), httpx.ReadTimeout("private"))
        engine = HttpAssertionEngine(
            self.registry,
            transport=httpx.MockTransport(
                lambda request: httpx.Response(200, stream=stream)
            ),
        )
        execution = await engine.execute(self.operation(), self.target)
        self.assertEqual(execution.result.status, "timeout")
        self.assertEqual(execution.result.status_code, 200)
        self.assertEqual(execution.result.request_outcome, "unknown")
        self.assertTrue(stream.closed)

    async def test_safety_errors_never_dispatch(self) -> None:
        def handler(request):
            raise AssertionError("Must not dispatch")

        engine = HttpAssertionEngine(
            self.registry, transport=httpx.MockTransport(handler)
        )
        for operation, target, kwargs, code in (
            (
                self.operation().model_copy(update={"path": "//example.com"}),
                self.target,
                {},
                "invalid_operation",
            ),
            (
                self.operation(),
                self.target.model_copy(update={"target_id": "bad"}),
                {},
                "invalid_target",
            ),
            (self.operation(path="/flags"), self.target, {}, "unsupported_operation"),
            (
                self.operation(evaluation={"kind": "identity", "cohort_id": "premium"}),
                self.target,
                {},
                "unsupported_context",
            ),
            (self.operation(), self.target, {"require_json": 1}, "invalid_operation"),
        ):
            execution = await engine.execute(operation, target, **kwargs)
            self.assertEqual(execution.result.code, code)
            self.assertEqual(execution.result.request_outcome, "not_sent")

    async def test_unknown_registry_and_mismatched_target(self) -> None:
        def handler(request):
            raise AssertionError("Must not dispatch")

        engine = HttpAssertionEngine(
            TargetRegistry(), transport=httpx.MockTransport(handler)
        )
        result = (await engine.execute(self.operation(), self.target)).result
        self.assertEqual(result.code, "target_not_registered")
        changed = self.target.model_copy(
            update={
                "registration": self.record.registration.model_copy(
                    update={"name": "Other"}
                )
            }
        )
        engine = HttpAssertionEngine(
            self.registry, transport=httpx.MockTransport(handler)
        )
        result = (await engine.execute(self.operation(), changed)).result
        self.assertEqual(result.code, "target_mismatch")

    async def test_monotonic_duration_is_deterministic(self) -> None:
        with patch("app.http_assertion_engine.monotonic", side_effect=(100.0, 100.25)):
            execution = await self.execute()
        self.assertEqual(execution.result.duration_seconds, 0.25)

    async def test_cancellation_propagates_without_retry(self) -> None:
        entered = asyncio.Event()
        calls = []

        async def handler(request):
            calls.append(request)
            entered.set()
            await asyncio.Event().wait()

        engine = HttpAssertionEngine(
            self.registry, transport=httpx.MockTransport(handler)
        )
        task = asyncio.create_task(engine.execute(self.operation(), self.target))
        await entered.wait()
        task.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await task
        self.assertEqual(len(calls), 1)

    async def test_bank_fixture_observation_against_real_in_process_handlers(
        self,
    ) -> None:
        root = Path(__file__).resolve().parents[2]
        with patch("sys.path", [str(root / "sandbox-app"), *sys.path]):
            from bank_sandbox.main import create_app

        with TemporaryDirectory(prefix="vultur-f14-bank-") as temporary:
            app = create_app(Path(temporary) / "bank.sqlite3")
            async with app.router.lifespan_context(app):
                scenarios = build_bank_scenarios(
                    self.record, {name: i + 1 for i, name in enumerate(BANK_FLAG_NAMES)}
                )
                engine = HttpAssertionEngine(
                    self.registry, transport=httpx.ASGITransport(app=app)
                )
                operation = scenarios[0].program.steps[-1]
                execution = await engine.execute(
                    operation, self.target, require_json=True
                )
                self.assertEqual(execution.result.status, "completed")
                self.assertEqual(execution.document["fixture"], "bank-v1")
                self.assertEqual(
                    sum(a["balance_cents"] for a in execution.document["accounts"]),
                    150000,
                )

    async def test_empty_setup_and_constructor_contracts(self) -> None:
        execution = await self.execute(
            b"", operation=self.operation(purpose="setup", expectations={})
        )
        self.assertEqual(execution.result.status, "completed")
        self.assertEqual(execution.result.assertions, ())
        for registry, transport in ((object(), None), (self.registry, object())):
            with self.assertRaises(ValueError):
                HttpAssertionEngine(registry, transport=transport)


if __name__ == "__main__":
    unittest.main()
