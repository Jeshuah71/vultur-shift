"""Operation outcomes without transport, response bodies or credentials."""

from typing import Literal, Self
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.http_assertion_models import AssertionResult
from app.scenario_assertions import MAX_ASSERTIONS, AssertionId
from app.scenario_configuration import ScenarioModel

OperationStatus = Literal[
    "completed",
    "assertion_failed",
    "safety_rejected",
    "timeout",
    "transport_error",
    "invalid_response",
]

OperationCode = Literal[
    "completed",
    "assertions_failed",
    "invalid_operation",
    "invalid_target",
    "target_not_registered",
    "target_mismatch",
    "unsafe_destination",
    "unsupported_operation",
    "unsupported_context",
    "request_timeout",
    "transport_error",
    "redirect_rejected",
    "response_too_large",
    "unsupported_encoding",
    "invalid_json",
    "invalid_response",
]

SAFETY_CODES = frozenset({
    "invalid_operation",
    "invalid_target",
    "target_not_registered",
    "target_mismatch",
    "unsafe_destination",
    "unsupported_operation",
    "unsupported_context",
})

RESPONSE_CODES = frozenset({
    "redirect_rejected",
    "response_too_large",
    "unsupported_encoding",
    "invalid_json",
    "invalid_response",
})


class HttpOperationResult(ScenarioModel):
    """A bounded result suitable for later reporting and persistence."""

    operation_id: AssertionId | None = None
    target_id: UUID | None = None
    status: OperationStatus
    code: OperationCode

    request_outcome: Literal[
        "not_sent",
        "response_received",
        "unknown",
    ]

    duration_seconds: float = Field(ge=0, allow_inf_nan=False)
    status_code: int | None = Field(default=None, ge=100, le=599)
    assertions: tuple[AssertionResult, ...] = Field(
        default=(),
        max_length=MAX_ASSERTIONS,
    )

    @field_validator("assertions", mode="before")
    @classmethod
    def normalize_assertions(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Assertion results must be a list or tuple")
        if len(value) > MAX_ASSERTIONS:
            raise ValueError("Too many assertion results")
        return tuple(value)

    @model_validator(mode="after")
    def validate_outcome(self) -> Self:
        if self.code in SAFETY_CODES:
            required_status = "safety_rejected"
        elif self.code in RESPONSE_CODES:
            required_status = "invalid_response"
        else:
            required_status = {
                "completed": "completed",
                "assertions_failed": "assertion_failed",
                "request_timeout": "timeout",
                "transport_error": "transport_error",
            }[self.code]

        if self.status != required_status:
            raise ValueError("Operation status and code disagree")

        if self.target_id is not None and self.target_id.int == 0:
            raise ValueError("Target identifier must not be the nil UUID")

        if self.request_outcome == "not_sent":
            if self.status_code is not None:
                raise ValueError("Unsent requests cannot have HTTP status")
        else:
            if self.operation_id is None or self.target_id is None:
                raise ValueError("Attempted operations require identifiers")

        if self.request_outcome == "response_received":
            if self.status_code is None:
                raise ValueError("Received responses require HTTP status")

        if self.status == "safety_rejected":
            if self.request_outcome != "not_sent":
                raise ValueError("Safety rejection must precede dispatch")
        elif self.status in {"timeout", "transport_error"}:
            if self.request_outcome != "unknown":
                raise ValueError("Transport failure requires uncertain outcome")
        elif self.status == "invalid_response":
            if self.request_outcome != "response_received":
                raise ValueError("Invalid responses require response evidence")
        else:
            if self.request_outcome != "response_received":
                raise ValueError("Evaluated operations require a response")
        # Every status assertion describes this same HTTP response.
        # Reject contradictory evidence even when each result is valid alone.
        for assertion in self.assertions:
            if assertion.kind == "status":
                if assertion.actual.scalar != self.status_code:
                    raise ValueError(
                        "Assertion status contradicts the response status"
                    )

        identifiers = tuple(item.assertion_id for item in self.assertions)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Assertion result identifiers must be unique")

        if self.status == "completed":
            if any(not item.passed for item in self.assertions):
                raise ValueError("Completed result contains failed assertions")
        elif self.status == "assertion_failed":
            if not any(not item.passed for item in self.assertions):
                raise ValueError("Assertion failure requires a failed assertion")
        elif self.assertions:
            raise ValueError("Unevaluated operations cannot contain assertions")

        return self

    # A response proves HTTP response evidence, not business correctness.
    # Even status 200 can accompany a failed assertion or broken invariant.
    #
    # A timeout does not prove that a POST had no effect. Conservatively
    # record an unknown outcome; never automatically retry a transfer.
    #
    # The executor will measure duration with a monotonic clock, whose
    # elapsed-time readings are unaffected by wall-clock adjustments.
    # No raw response body, transport exception or headers belong here.
