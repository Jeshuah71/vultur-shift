"""Ordered scenario steps; declaration only, without execution."""

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import AssertionId
from app.scenario_configuration import BooleanChange, ScenarioModel
from app.scenario_http import HttpOperation
from app.sequence_generator import MAX_SEQUENCE_LENGTH

MAX_HTTP_OPERATIONS = 32
MAX_SCENARIO_STEPS = MAX_SEQUENCE_LENGTH + MAX_HTTP_OPERATIONS


class ConfigurationStep(ScenarioModel):
    """Declare one Boolean configuration change in the ordered scenario."""

    step_id: AssertionId
    kind: Literal["configuration"] = "configuration"
    change: BooleanChange

    # Reuse BooleanChange so exact types, valid flag IDs and no-op rejection
    # remain consistent with the configuration declaration boundary.
    #
    # The enclosing scenario must check that the flag was declared and that
    # previous_value matches the state reached by preceding changes.


ScenarioStep = Annotated[
    ConfigurationStep | HttpOperation,
    Field(discriminator="kind"),
]


def step_identifier(step: ConfigurationStep | HttpOperation) -> str:
    """Return the shared reference identity of a validated step."""

    if isinstance(step, ConfigurationStep):
        return step.step_id
    return step.operation_id


class ScenarioSteps(ScenarioModel):
    """A bounded ordered sequence with unambiguous step references."""

    steps: tuple[ScenarioStep, ...] = Field(
        min_length=1,
        max_length=MAX_SCENARIO_STEPS,
    )

    @field_validator("steps", mode="before")
    @classmethod
    def normalize_steps(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Scenario steps must be a list or tuple")
        if not 1 <= len(value) <= MAX_SCENARIO_STEPS:
            raise ValueError("Scenario step count is outside allowed limits")
        return tuple(value)

    @model_validator(mode="after")
    def validate_identifiers_and_budgets(self) -> Self:
        identifiers: set[str] = set()
        configuration_count = 0
        http_count = 0

        for step in self.steps:
            identifier = step_identifier(step)
            if identifier in identifiers:
                raise ValueError("Step identifiers must be unique")
            identifiers.add(identifier)

            if isinstance(step, ConfigurationStep):
                configuration_count += 1
            else:
                http_count += 1

        if configuration_count > MAX_SEQUENCE_LENGTH:
            raise ValueError("Too many configuration transitions")
        if http_count > MAX_HTTP_OPERATIONS:
            raise ValueError("Too many HTTP operations")

        return self

    # Unlike assignment or body-field ordering, step ordering changes
    # behavior. Never sort these steps during validation or serialization.
    #
    # Repeated request definitions are allowed with distinct operation IDs:
    # idempotency experiments intentionally submit the same request twice.
    #
    # This collection validates structure and local budgets only.
    # Cross-reference, configuration continuity and target-contract checks
    # belong to complete scenario validation. Authorization and execution
    # remain separate responsibilities of the future runner.
    
