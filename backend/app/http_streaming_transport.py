"""One bounded target request; no assertions, retries or flag mutations."""

import asyncio
from dataclasses import dataclass, field

import httpx

from app.http_operation_results import OperationCode
from app.http_request_preparation import prepare_http_operation
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry


class HttpTransportError(Exception):
    """Fixed failure evidence without raw exceptions, headers or bodies."""

    def __init__(
        self,
        code: OperationCode,
        *,
        status_code: int | None = None,
    ) -> None:
        self.code = code
        self.status_code = status_code
        super().__init__(code)


@dataclass(frozen=True, slots=True)
class BoundedHttpResponse:
    """Internal response bytes for decoding; never a public result object."""

    status_code: int
    body: bytes = field(repr=False)


async def send_target_request(
    operation: HttpOperation,
    target: ScenarioTarget,
    registry: TargetRegistry,
    *,
    transport: httpx.AsyncBaseTransport | None = None,
) -> BoundedHttpResponse:
    """Send once using current trusted registration and bounded streaming."""

    # Preparation occurs at use time, not from a cached preparation token.
    prepared = prepare_http_operation(operation, target, registry)
    declaration = prepared.operation

    # Dependency injection lets tests supply HTTPX MockTransport. This is
    # trusted server/test configuration, never a scenario-controlled object.
    if transport is not None:
        if not isinstance(transport, httpx.AsyncBaseTransport):
            raise ValueError("A trusted asynchronous transport is required")
        selected_transport = transport
    else:
        selected_transport = httpx.AsyncHTTPTransport(
            retries=0,
            trust_env=False,
            limits=httpx.Limits(
                max_connections=1,
                max_keepalive_connections=0,
            ),
        )

    headers = {
        "Accept": "application/json",
        "Accept-Encoding": "identity",
    }
    if declaration.method == "POST":
        headers["Content-Type"] = "application/json"

    status_code: int | None = None

    try:
        # HTTPX timeouts bound network phases. asyncio.timeout additionally
        # bounds the overall asynchronous request, including slow responses
        # that repeatedly deliver data before an inactivity timeout expires.
        # Its deadline uses the event loop's monotonic clock.
        async with asyncio.timeout(declaration.timeout_seconds):
            async with httpx.AsyncClient(
                transport=selected_transport,
                trust_env=False,
                follow_redirects=False,
                timeout=httpx.Timeout(declaration.timeout_seconds),
            ) as client:
                async with client.stream(
                    declaration.method,
                    prepared.url,
                    content=prepared.body,
                    headers=headers,
                ) as response:
                    if not 100 <= response.status_code <= 599:
                        raise HttpTransportError("transport_error")

                    status_code = response.status_code

                    if 300 <= status_code <= 399:
                        raise HttpTransportError(
                            "redirect_rejected",
                            status_code=status_code,
                        )

                    # Reject compression rather than allowing decompression
                    # to expand a small encoded response into a large body.
                    encoding = response.headers.get(
                        "content-encoding", "identity"
                    ).strip().lower()
                    if encoding != "identity":
                        raise HttpTransportError(
                            "unsupported_encoding",
                            status_code=status_code,
                        )

                    # Network transport must supply an unread stream.
                    # Tests should likewise use Response(..., stream=...),
                    # rather than pre-buffered content/json shortcuts.
                    if response.is_stream_consumed:
                        raise HttpTransportError(
                            "invalid_response",
                            status_code=status_code,
                        )

                    body = bytearray()
                    async for chunk in response.aiter_raw():
                        # Check BEFORE appending. Do not download the entire
                        # response and only then inspect its final size.
                        if len(chunk) > declaration.max_response_bytes - len(body):
                            raise HttpTransportError(
                                "response_too_large",
                                status_code=status_code,
                            )
                        body.extend(chunk)

                    return BoundedHttpResponse(
                        status_code=status_code,
                        body=bytes(body),
                    )

    except (TimeoutError, httpx.TimeoutException):
        # A timeout does not cancel effects already performed by the target.
        # The caller must report an unknown outcome and must not auto-retry.
        raise HttpTransportError(
            "request_timeout",
            status_code=status_code,
        ) from None
    except httpx.RequestError:
        raise HttpTransportError(
            "transport_error",
            status_code=status_code,
        ) from None


# Context managers close responses and clients on success or failure.
# This function owns the client and closes its transport after this request.
#
# Raw bytes stay internal for bounded decoding and assertion evaluation.
# Never log them or attach them to public operation results.
#
# Async deadlines require cooperative awaits. Injected test transports must
# not block the event loop with synchronous sleeps or other blocking work.
# This transport does not reset applications or orchestrate experiments.

