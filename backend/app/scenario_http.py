"""Bounded HTTP operation declarations; no request are executed."""

import json
from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import (
    AssertionId,
    ExpectedScalar,
    ObjectKey,
    ResponseExpectations,
)
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import EnvironmentEvaluation, EvaluationContext

MAX_BODY_FIELDS = 32
MAX_BODY_BYTES = 8192
MAX_RESPONSE_BYTES = 65536
MAX_OPERATION_TIMEOUT_SECONDS = 10


class BodyField(ScenarioModel):
    """One field in a flat JSON request object."""
    
    name: ObjectKey
    value: ExpectedScalar
    
    # Initial scope covers Bank Sandbox requests. Nested objects, arrays,
    # binary uploads and executable substitutions are deliberately absent.
    

class HttpOperation(ScenarioModel):
    """Describe one request against the scenario's registered target."""
    
    operation_id: AssertionId
    kind: Literal["http"] = "http"
    purpose: Literal["setup", "verification"] = "verification"
    method: Literal["GET", "POST"]
    
    # No URL, hostname, query string, fragment, percent encoding or path
    # traversal is accepted. The enclosing scenario supplies the target.
    path: str = Field(
        min_length=2,
        max_length=200,
        pattern=r"^/[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*$",
    )

    body_fields: tuple[BodyField, ...] = Field(
        default=(),
        max_length=MAX_BODY_FIELDS,
    )
    evaluation: EvaluationContext = Field(
        default_factory=EnvironmentEvaluation,
    )
    expectations: ResponseExpectations = Field(
        default_factory=ResponseExpectations,
    )
    timeout_seconds: int = Field(
        default=5,
        ge=1,
        le=MAX_OPERATION_TIMEOUT_SECONDS,
    )
    max_response_bytes: int = Field(
        default=MAX_RESPONSE_BYTES,
        ge=1,
        le=MAX_RESPONSE_BYTES,
    )

    @field_validator("body_fields", mode="before")
    @classmethod
    def normalize_body_fields(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Body fields must be a list or tuple")
        if len(value) > MAX_BODY_FIELDS:
            raise ValueError("Too many request body fields")
        return tuple(value)

    @model_validator(mode="after")
    def validate_operation(self) -> Self:
        names = tuple(field.name for field in self.body_fields)
        if len(set(names)) != len(names):
            raise ValueError("Request body field names must be unique")

        if self.method == "GET" and self.body_fields:
            raise ValueError("GET operations cannot declare a request body")

        if (
            self.purpose == "verification"
            and not self.expectations.assertions
        ):
            raise ValueError("Verification operations require assertions")

        # Object field order does not change request meaning. Canonicalize
        # it so serialization and later replay are deterministic.
        ordered = tuple(sorted(self.body_fields, key=lambda field: field.name))
        object.__setattr__(self, "body_fields", ordered)

        # Bound actual UTF-8 JSON bytes, not just Python character count.
        # Escaping can make a serialized value larger than its source text.
        encoded = json.dumps(
            self.body_object(),
            ensure_ascii=True,
            allow_nan=False,
            separators=(",", ":"),
        ).encode("utf-8")
        if len(encoded) > MAX_BODY_BYTES:
            raise ValueError("Serialized request body exceeds the byte limit")

        return self

    def body_object(self) -> dict[str, ExpectedScalar]:
        """Build request data without sending it or retaining mutable aliases."""

        return {field.name: field.value for field in self.body_fields}

    # This model grants no permission to contact the target.
    # Scenario composition must resolve its registered target and cohorts.
    # F14 must enforce transport limits, reject redirects, and use the same
    # bounded JSON encoding. It must never interpret fields as commands.
