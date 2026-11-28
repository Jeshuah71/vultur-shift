"""Safe assertion result models; no HTTP requests or response evaluation."""

from typing import Literal, Self

from pydantic import Field, model_validator

from app.scenario_assertions import (
    AssertionId,
    ExpectedInteger,
    ExpectedScalar,
)
from app.scenario_configuration import ScenarioModel
from app.scenario_http import MAX_RESPONSE_BYTES

ActualKind = Literal[
    "unavailable",
    "missing",
    "null",
    "boolean",
    "integer",
    "number",
    "string",
    "object",
    "array",
]

AssertionCode = Literal[
    "matched",
    "status_mismatch",
    "missing_value",
    "type_mismatch",
    "value_mismatch",
]


class ActualValueSummary(ScenarioModel):
    """Represent an observed value without copying arbitrary response text."""

    kind: ActualKind
    scalar: bool | ExpectedInteger | None = None
    size: int | None = Field(
        default=None,
        ge=0,
        le=MAX_RESPONSE_BYTES,
    )

    @model_validator(mode="after")
    def validate_representation(self) -> Self:
        if self.scalar is not None:
            if self.kind == "boolean":
                if type(self.scalar) is not bool:
                    raise ValueError("Boolean summaries require Boolean values")
            elif self.kind == "integer":
                if type(self.scalar) is not int:
                    raise ValueError("Integer summaries require integer values")
            else:
                raise ValueError("This summary kind cannot expose a scalar")

        if self.size is not None:
            if self.kind not in {"string", "object", "array"}:
                raise ValueError("Only text and containers can declare size")

        return self

    # Strings expose their length, not their content. Objects and arrays
    # expose member counts, not nested values. This prevents accidentally
    # storing a returned token or an entire response in assertion results.
    #
    # Boolean and bounded integer values can be retained for comparisons.
    # Other numbers and out-of-range integers can be represented by kind
    # alone, without copying their raw representation.
    #
    # "missing" differs from "null": an absent key is not a present key
    # whose JSON value is null. "unavailable" means no value was obtained.


class AssertionResult(ScenarioModel):
    """One evaluated assertion with a stable, machine-readable outcome."""

    assertion_id: AssertionId
    kind: Literal["status", "json_value"]
    expected: ExpectedScalar = Field(repr=False)
    actual: ActualValueSummary
    code: AssertionCode

    @model_validator(mode="after")
    def validate_result_shape(self) -> Self:
        if self.kind == "status":
            if type(self.expected) is not int:
                raise ValueError("Status expectations must be integers")
            if not 100 <= self.expected <= 599:
                raise ValueError("Status expectation is outside HTTP bounds")
            if self.code not in {"matched", "status_mismatch"}:
                raise ValueError("Invalid status assertion result code")

            observed = self.actual.scalar
            if (
                self.actual.kind != "integer"
                or type(observed) is not int
                or not 100 <= observed <= 599
            ):
                raise ValueError("Status results require an actual HTTP status")

            matches = observed == self.expected
            if (self.code == "matched") != matches:
                raise ValueError("Status result code contradicts its values")

        elif self.code == "status_mismatch":
            raise ValueError("JSON assertions cannot report status mismatch")

        if self.code == "missing_value" and self.actual.kind != "missing":
            raise ValueError("Missing-value results require a missing summary")

        if self.code == "matched":
            expected_kind = {
                type(None): "null",
                bool: "boolean",
                int: "integer",
                str: "string",
            }[type(self.expected)]

            if self.actual.kind != expected_kind:
                raise ValueError("Matched result has a conflicting actual type")

            # Python considers True == 1. Successful scalar results must
            # agree in both type and value, not just ordinary equality.
            if type(self.expected) in {bool, int}:
                if (
                    type(self.actual.scalar) is not type(self.expected)
                    or self.actual.scalar != self.expected
                ):
                    raise ValueError("Matched result has a conflicting value")

        return self

    @property
    def passed(self) -> bool:
        return self.code == "matched"

    # Expected values come from the scenario declaration. Actual strings
    # remain redacted even when comparison fails. repr=False limits casual
    # display of expectations; it does not remove them from serialization.
    #
    # These models describe evaluator output. They do not themselves compare
    # values, prove an HTTP request occurred, or authorize execution.
