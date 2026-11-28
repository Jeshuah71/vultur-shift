"""Single-request streaming tests with no sockets or live services."""

import asyncio
import unittest
from unittest.mock import patch

import httpx

from app.http_request_preparation import HttpPreparationError
from app.http_streaming_transport import HttpTransportError, send_target_request
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import MAX_RESPONSE_BYTES, HttpOperation
from app.target_registry import TargetRegistry
from app.targets import TargetRegistration


class TrackedStream(httpx.AsyncByteStream):
    def __init__(self, chunks: tuple[bytes, ...], error=None) -> None:
        self.chunks = chunks
        self.error = error
        self.pulled = 0
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            self.pulled += 1
            yield chunk
        if self.error is not None:
            raise self.error

    async def aclose(self) -> None:
        self.closed = True


class HttpStreamingTransportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self) -> None:
        self.enterContext(
            patch("socket.socket.connect", side_effect=AssertionError("No sockets"))
        )
        self.enterContext(
            patch("socket.getaddrinfo", side_effect=AssertionError("No DNS"))
        )
        self.registry = TargetRegistry()
        record = self.registry.register(
            TargetRegistration(
                name="Bank",
                base_url="http://localhost:8003",
                reset={"path": "/reset"},
                observation={"path": "/observe"},
            )
        )
        self.target = ScenarioTarget(
            target_id=record.id, registration=record.registration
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

    async def send(self, handler, **overrides: object):
        return await send_target_request(
            self.operation(**overrides),
            self.target,
            self.registry,
            transport=httpx.MockTransport(handler),
        )

    async def test_success_and_fixed_request_headers(self) -> None:
        stream = TrackedStream((b'{"a":', b"null}"))

        def handler(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:8003/observe")
            self.assertEqual(request.headers["accept-encoding"], "identity")
            self.assertEqual(request.headers["accept"], "application/json")
            self.assertNotIn("authorization", request.headers)
            self.assertNotIn("cookie", request.headers)
            return httpx.Response(200, stream=stream)

        result = await self.send(handler)
        self.assertEqual(result.body, b'{"a":null}')
        self.assertTrue(stream.closed)
        self.assertNotIn("null", repr(result))

    async def test_post_is_sent_once_with_canonical_json(self) -> None:
        calls = []

        def handler(request):
            calls.append(request)
            self.assertEqual(request.content, b'{"amount":1000,"source":"alice"}')
            self.assertEqual(request.headers["content-type"], "application/json")
            return httpx.Response(200, stream=TrackedStream((b"{}",)))

        await self.send(
            handler,
            method="POST",
            path="/transactions",
            body_fields=[
                {"name": "source", "value": "alice"},
                {"name": "amount", "value": 1000},
            ],
        )
        self.assertEqual(len(calls), 1)

    async def test_exact_response_limit(self) -> None:
        body = b"x" * MAX_RESPONSE_BYTES
        stream = TrackedStream((body,))
        result = await self.send(lambda request: httpx.Response(200, stream=stream))
        self.assertEqual(len(result.body), MAX_RESPONSE_BYTES)

    async def test_oversized_stream_stops_before_remaining_chunks(self) -> None:
        stream = TrackedStream((b"12345", b"6789", b"must-not-read"))
        with self.assertRaises(HttpTransportError) as caught:
            await self.send(
                lambda request: httpx.Response(200, stream=stream), max_response_bytes=8
            )
        self.assertEqual(caught.exception.code, "response_too_large")
        self.assertEqual(caught.exception.status_code, 200)
        self.assertEqual(stream.pulled, 2)
        self.assertTrue(stream.closed)

    async def test_redirect_is_not_followed_or_read(self) -> None:
        calls = []
        stream = TrackedStream((b"must-not-read",))

        def handler(request):
            calls.append(request)
            return httpx.Response(
                302, headers={"location": "https://example.com"}, stream=stream
            )

        with self.assertRaises(HttpTransportError) as caught:
            await self.send(handler)
        self.assertEqual(caught.exception.code, "redirect_rejected")
        self.assertEqual(len(calls), 1)
        self.assertEqual(stream.pulled, 0)
        self.assertTrue(stream.closed)

    async def test_compression_rejected_before_reading(self) -> None:
        for encoding in ("gzip", "br", "identity, gzip"):
            stream = TrackedStream((b"must-not-read",))
            with self.assertRaises(HttpTransportError) as caught:
                await self.send(
                    lambda request: httpx.Response(
                        200, headers={"content-encoding": encoding}, stream=stream
                    )
                )
            self.assertEqual(caught.exception.code, "unsupported_encoding")
            self.assertEqual(stream.pulled, 0)
            self.assertTrue(stream.closed)

    async def test_timeout_and_transport_failure_do_not_retry(self) -> None:
        for error, code in (
            (httpx.ReadTimeout("synthetic-private"), "request_timeout"),
            (httpx.ConnectError("synthetic-private"), "transport_error"),
        ):
            calls = []

            def handler(request):
                calls.append(request)
                raise error

            with self.assertRaises(HttpTransportError) as caught:
                await self.send(handler, method="POST", path="/transactions")
            self.assertEqual(caught.exception.code, code)
            self.assertIsNone(caught.exception.status_code)
            self.assertNotIn("synthetic-private", str(caught.exception))
            self.assertEqual(len(calls), 1)

    async def test_read_timeout_after_headers_keeps_status(self) -> None:
        stream = TrackedStream((b"partial",), httpx.ReadTimeout("synthetic-private"))
        with self.assertRaises(HttpTransportError) as caught:
            await self.send(lambda request: httpx.Response(200, stream=stream))
        self.assertEqual(caught.exception.code, "request_timeout")
        self.assertEqual(caught.exception.status_code, 200)
        self.assertTrue(stream.closed)

    async def test_overall_deadline_cancels_cooperative_wait(self) -> None:
        cancelled = []

        async def handler(request):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.append(True)

        with self.assertRaises(HttpTransportError) as caught:
            await self.send(handler, timeout_seconds=1)
        self.assertEqual(caught.exception.code, "request_timeout")
        self.assertEqual(cancelled, [True])

    async def test_safety_rejection_never_calls_transport(self) -> None:
        def handler(request):
            raise AssertionError("Rejected requests must not dispatch")

        with self.assertRaises(HttpPreparationError):
            await self.send(handler, path="/flags")

    async def test_prebuffered_injected_response_is_rejected(self) -> None:
        with self.assertRaises(HttpTransportError) as caught:
            await self.send(lambda request: httpx.Response(200, content=b"{}"))
        self.assertEqual(caught.exception.code, "invalid_response")

    async def test_error_http_status_is_response_not_transport_failure(self) -> None:
        result = await self.send(
            lambda request: httpx.Response(500, stream=TrackedStream((b"{}",)))
        )
        self.assertEqual(result.status_code, 500)

    async def test_proxies_redirects_and_default_retries_disabled(self) -> None:
        mock = httpx.MockTransport(
            lambda request: httpx.Response(200, stream=TrackedStream((b"{}",)))
        )
        with (
            patch(
                "app.http_streaming_transport.httpx.AsyncHTTPTransport",
                return_value=mock,
            ) as factory,
            patch(
                "app.http_streaming_transport.httpx.AsyncClient",
                wraps=httpx.AsyncClient,
            ) as client,
        ):
            await send_target_request(self.operation(), self.target, self.registry)
        self.assertEqual(factory.call_args.kwargs["retries"], 0)
        self.assertFalse(factory.call_args.kwargs["trust_env"])
        self.assertFalse(client.call_args.kwargs["trust_env"])
        self.assertFalse(client.call_args.kwargs["follow_redirects"])


if __name__ == "__main__":
    unittest.main()
