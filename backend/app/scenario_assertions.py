"""Bounded response assertion declarations; no response evaluation."""

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_configuration import ScenarioModel

MAX_ASSERTIONS = 32
MAX_PATH_DEPTH = 16
MAX_EXPECTED_STRING_LENGTH = 4096
MIN_EXPECTED_INTEGER = -(1 << 63)
MAX_EXPECTED_INTEGER = (1 << 63) - 1

AssertionId = Annotated[
    str,
    Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]

ObjectKey = Annotated[
    str,
    Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    ),
]

ArrayIndex = Annotated[int, Field(ge=0, le=1000)]

# These are data segments, not an expression language. No wildcards,
# recursive searches, function calls or Python expressions are supported.
PathSegment = ObjectKey | ArrayIndex

ExpectedString = Annotated[
    str,
    Field(max_length=MAX_EXPECTED_STRING_LENGTH),
]

ExpectedInteger = Annotated[
    int,
    Field(ge=MIN_EXPECTED_INTEGER, le=MAX_EXPECTED_INTEGER),
]

# Initial assertion scope is exact scalar equality. Floating-point
# tolerances and compound-object comparison need separate explicit rules.
ExpectedScalar = ExpectedString | ExpectedInteger | bool | None


class StatusAssertion(ScenarioModel):
    """Expect one exact HTTP response status."""

    assertion_id: AssertionId
    kind: Literal["status"] = "status"
    expected: int = Field(ge=100, le=599)


class JsonValueAssertion(ScenarioModel):
    """Expect an exact scalar value at a structured JSON path."""

    assertion_id: AssertionId
    kind: Literal["json_value"] = "json_value"

    path: tuple[PathSegment, ...] = Field(
        max_length=MAX_PATH_DEPTH,
    )
    expected: ExpectedScalar

    @field_validator("path", mode="before")
    @classmethod
    def normalize_path(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("JSON path must be a list or tuple")
        if len(value) > MAX_PATH_DEPTH:
            raise ValueError("JSON path exceeds the depth limit")
        return tuple(value)

    # An empty path refers to the whole JSON response. The future evaluator
    # must distinguish a missing path from a present JSON null value.
    # Equality must also preserve types: JSON true must not equal integer 1.


# A discriminated union uses a fixed field to select the correct schema.
# Pydantic reads "kind" instead of guessing which assertion was intended.
ResponseAssertion = Annotated[
    StatusAssertion | JsonValueAssertion,
    Field(discriminator="kind"),
]


class ResponseExpectations(ScenarioModel):
    """An immutable, bounded collection of uniquely named assertions."""

    assertions: tuple[ResponseAssertion, ...] = Field(
        default=(),
        max_length=MAX_ASSERTIONS,
    )

    @field_validator("assertions", mode="before")
    @classmethod
    def normalize_assertions(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Assertions must be a list or tuple")
        if len(value) > MAX_ASSERTIONS:
            raise ValueError("Too many response assertions")
        return tuple(value)

    @model_validator(mode="after")
    def reject_duplicate_assertions(self) -> Self:
        identifiers: set[str] = set()
        definitions: set[tuple[object, ...]] = set()

        for assertion in self.assertions:
            if assertion.assertion_id in identifiers:
                raise ValueError("Assertion identifiers must be unique")

            if isinstance(assertion, StatusAssertion):
                definition = (assertion.kind, assertion.expected)
            else:
                # Python considers True == 1. Including the expected type
                # prevents treating these different JSON expectations as
                # identical declarations.
                definition = (
                    assertion.kind,
                    assertion.path,
                    type(assertion.expected).__name__,
                    assertion.expected,
                )

            if definition in definitions:
                raise ValueError("Duplicate assertion definitions are not allowed")

            identifiers.add(assertion.assertion_id)
            definitions.add(definition)

        return self

    # Empty expectations are valid for setup operations. Later scenario
    # composition will require assertions for declared verification steps.
    # Parsing these declarations neither sends HTTP nor verifies safety.
