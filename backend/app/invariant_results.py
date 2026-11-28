"""Application-independent invariant outcomes with bounded diagnostics."""

from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import AssertionId
from app.scenario_configuration import ScenarioModel
from app.scenario_identities import EnvironmentEvaluation, EvaluationContext

MAX_INVARIANT_CHECKS = 32
MAX_CHECKED_ITEMS = 10000

InvariantOutcome = Literal["passed", "violated", "unevaluable"]

InvariantCode = Literal[
    "satisfied",
    "condition_violated",
    "missing_observation",
    "missing_field",
    "null_value",
    "invalid_type",
    "invalid_structure",
    "resource_limit",
    "arithmetic_limit",
    "insufficient_evidence",
    "context_mismatch",
    "unavailable_response",
]


class InvariantCheckResult(ScenarioModel):
    """One business check, without raw account or response data."""

    check_id: AssertionId
    outcome: InvariantOutcome
    code: InvariantCode

    checked_items: int = Field(ge=0, le=MAX_CHECKED_ITEMS)
    violations: int | None = Field(
        default=None,
        ge=0,
        le=MAX_CHECKED_ITEMS,
    )

    @model_validator(mode="after")
    def validate_evidence_shape(self) -> Self:
        if self.code == "satisfied":
            required_outcome = "passed"
        elif self.code == "condition_violated":
            required_outcome = "violated"
        else:
            required_outcome = "unevaluable"

        if self.outcome != required_outcome:
            raise ValueError("Invariant outcome and code disagree")

        if self.outcome == "unevaluable":
            if self.violations is not None:
                raise ValueError("Unevaluable checks cannot claim a violation count")
        else:
            if self.violations is None:
                raise ValueError("Evaluated checks require a violation count")
            if self.violations > self.checked_items:
                raise ValueError("Violations exceed the checked item count")
            if self.outcome == "passed" and self.violations != 0:
                raise ValueError("Passed checks cannot contain violations")
            if self.outcome == "violated" and self.violations == 0:
                raise ValueError("Violated checks require a violation")

        return self

    # checked_items counts business comparisons, not downloaded bytes.
    # An aggregate equality test counts as one comparison even when its
    # calculation reads several records.
    #
    # Unknown evidence must not become zero violations. This is fail-closed
    # evaluation: inability to establish correctness never becomes a pass.
    # Strict inherited validation rejects Boolean values as integer counts.


class InvariantEvaluationResult(ScenarioModel):
    """A complete declared invariant and its component check outcomes."""

    invariant_id: AssertionId
    evaluation: EvaluationContext = Field(
        default_factory=EnvironmentEvaluation,
    )
    outcome: InvariantOutcome
    checks: tuple[InvariantCheckResult, ...] = Field(
        min_length=1,
        max_length=MAX_INVARIANT_CHECKS,
    )

    @field_validator("checks", mode="before")
    @classmethod
    def normalize_checks(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Invariant checks must be a list or tuple")
        if not 1 <= len(value) <= MAX_INVARIANT_CHECKS:
            raise ValueError("Invariant check count is outside allowed limits")
        return tuple(value)

    @model_validator(mode="after")
    def validate_combined_outcome(self) -> Self:
        identifiers = tuple(check.check_id for check in self.checks)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Invariant check identifiers must be unique")

        # Conservative precedence: incomplete evidence prevents a complete
        # conclusion. Individual proven violations remain visible in checks.
        if any(check.outcome == "unevaluable" for check in self.checks):
            required_outcome = "unevaluable"
        elif any(check.outcome == "violated" for check in self.checks):
            required_outcome = "violated"
        else:
            required_outcome = "passed"

        if self.outcome != required_outcome:
            raise ValueError("Combined outcome contradicts component checks")
        return self

    # A software invariant is a condition that should remain true.
    # These models record evaluation evidence; they do not calculate it.
    # Banking-specific algorithms will use this same application-independent
    # result contract without adding account names, keys or raw observations.