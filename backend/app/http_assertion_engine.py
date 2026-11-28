"""Execute one target operation; no scenario runner or flag mutations."""

from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

import httpx
from pydantic import ValidationError

from app.http_assertion_evaluator import evaluate_assertions
from app.http_assertion_models import AssertionResult
from app.http_operation_results import (
    HttpOperationResult,
    OperationCode,
    OperationStatus,
)
from app.http_request_preparation import HttpPreparationError
from app.http_response_json import ResponseJsonError, decode_response_json
from app.http_streaming_transport import HttpTransportError, send_target_request
from app.scenario_assertions import JsonValueAssertion
from app.scenario_baseline import ScenarioTarget
from app.scenario_http import HttpOperation
from app.target_registry import TargetRegistry

_NO_DOCUMENT = object()


@dataclass(frozen=True, slots=True)
class HttpAssertionExecution:
    """Internal evidence; expose only result through future public adapters."""

    result: HttpOperationResult
    document: object = field(default=_NO_DOCUMENT, repr=False)

    @property
    def document_available(self) -> bool:
        return self.document is not _NO_DOCUMENT

    # A decoded JSON null is an available document, not missing evidence.
    # Bounded decoded data may support future F15 checks internally.
    # Never serialize this entire record into public results or logs.


class HttpAssertionEngine:
    """Compose trusted preparation, transport, decoding and comparisons."""

    def __init__(
        self,
        registry: TargetRegistry,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if type(registry) is not TargetRegistry:
            raise ValueError("A trusted target registry is required")
        if transport is not None:
            if not isinstance(transport, httpx.AsyncBaseTransport):
                raise ValueError("A trusted asynchronous transport is required")

        self._registry = registry
        self._transport = transport

    async def execute(
        self,
        operation: HttpOperation,
        target: ScenarioTarget,
        *,
        require_json: bool = False,
    ) -> HttpAssertionExecution:
        """Execute once and report evidence without automatic retries."""

        started = monotonic()
        operation_id = None
        target_id = None

        def finish(
            status: OperationStatus,
            code: OperationCode,
            outcome: Literal["not_sent", "response_received", "unknown"],
            *,
            status_code: int | None = None,
            assertions: tuple[AssertionResult, ...] = (),
            document: object = _NO_DOCUMENT,
        ) -> HttpAssertionExecution:
            return HttpAssertionExecution(
                result=HttpOperationResult(
                    operation_id=operation_id,
                    target_id=target_id,
                    status=status,
                    code=code,
                    request_outcome=outcome,
                    duration_seconds=monotonic() - started,
                    status_code=status_code,
                    assertions=assertions,
                ),
                document=document,
            )

        if type(require_json) is not bool:
            return finish(
                "safety_rejected", "invalid_operation", "not_sent"
            )

        try:
            validated_operation = HttpOperation.model_validate(operation)
        except (ValidationError, ValueError, TypeError):
            return finish(
                "safety_rejected", "invalid_operation", "not_sent"
            )
        operation_id = validated_operation.operation_id

        try:
            validated_target = ScenarioTarget.model_validate(target)
        except (ValidationError, ValueError, TypeError):
            return finish("safety_rejected", "invalid_target", "not_sent")
        target_id = validated_target.target_id

        try:
            response = await send_target_request(
                validated_operation,
                validated_target,
                self._registry,
                transport=self._transport,
            )
        except HttpPreparationError as error:
            return finish("safety_rejected", error.code, "not_sent")
        except HttpTransportError as error:
            if error.code in {"request_timeout", "transport_error"}:
                status = (
                    "timeout"
                    if error.code == "request_timeout"
                    else "transport_error"
                )
                return finish(
                    status,
                    error.code,
                    "unknown",
                    status_code=error.status_code,
                )
            return finish(
                "invalid_response",
                error.code,
                "response_received",
                status_code=error.status_code,
            )

        needs_json = require_json or any(
            isinstance(assertion, JsonValueAssertion)
            for assertion in validated_operation.expectations.assertions
        )
        document = _NO_DOCUMENT

        if needs_json:
            try:
                document = decode_response_json(
                    response.body,
                    max_bytes=validated_operation.max_response_bytes,
                )
            except ResponseJsonError as error:
                return finish(
                    "invalid_response",
                    error.code,
                    "response_received",
                    status_code=response.status_code,
                )

        if document is _NO_DOCUMENT:
            assertions = evaluate_assertions(
                validated_operation.expectations,
                status_code=response.status_code,
            )
        else:
            assertions = evaluate_assertions(
                validated_operation.expectations,
                status_code=response.status_code,
                document=document,
            )

        failed = any(not assertion.passed for assertion in assertions)
        return finish(
            "assertion_failed" if failed else "completed",
            "assertions_failed" if failed else "completed",
            "response_received",
            status_code=response.status_code,
            assertions=assertions,
            document=document,
        )


# Elapsed time covers validation, request, decoding and assertion evaluation.
# A monotonic clock measures duration without wall-clock adjustment errors.
#
# Status-only assertions do not require JSON. require_json=True lets trusted
# callers additionally demand decoded observation evidence without evaluating
# business invariants here.
#
# Transport failures have unknown outcomes even if headers were received.
# Cancellation propagates to the caller; this engine never retries.
# Future F10 must supply orchestration, journals and recovery safeguards.
