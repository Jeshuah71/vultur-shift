"""Complete scenario structure; execution and authorization remain separate."""

from typing import Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import AssertionId
from app.scenario_baseline import ScenarioBaseline, ScenarioTarget
from app.scenario_configuration import ScenarioModel
from app.scenario_http import HttpOperation
from app.scenario_identities import ScenarioIdentities
from app.scenario_invariants import MAX_INVARIANTS, InvariantDeclaration
from app.scenario_steps import ScenarioSteps

MAX_TOTAL_ASSERTIONS = 128
MAX_SCENARIO_BYTES = 256 * 1024


class ScenarioDefinition(ScenarioModel):
    """Compose existing declarations into one versioned scenario document."""

    schema_version: Literal["scenario-v1"] = "scenario-v1"
    scenario_id: AssertionId
    target: ScenarioTarget
    baseline: ScenarioBaseline
    identities: ScenarioIdentities = Field(
        default_factory=ScenarioIdentities,
    )
    program: ScenarioSteps
    invariants: tuple[InvariantDeclaration, ...] = Field(
        default=(),
        max_length=MAX_INVARIANTS,
    )

    @field_validator("invariants", mode="before")
    @classmethod
    def normalize_invariants(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Invariants must be a list or tuple")
        if len(value) > MAX_INVARIANTS:
            raise ValueError("Too many scenario invariants")
        return tuple(value)

    @model_validator(mode="after")
    def validate_document_budgets(self) -> Self:
        identifiers: set[str] = set()
        definitions: set[str] = set()

        for invariant in self.invariants:
            if invariant.invariant_id in identifiers:
                raise ValueError("Invariant identifiers must be unique")

            # The identifier names a rule; it does not change its meaning.
            # Compare the remaining typed declaration to reject duplicates.
            definition = invariant.model_dump_json(
                exclude={"invariant_id"},
            )
            if definition in definitions:
                raise ValueError("Duplicate invariant definitions are not allowed")

            identifiers.add(invariant.invariant_id)
            definitions.add(definition)

        # Local limits alone can still produce an oversized combined input.
        # Count baseline and operation assertions together.
        assertion_count = len(
            self.baseline.observation_expectations.assertions
        )
        for step in self.program.steps:
            if isinstance(step, HttpOperation):
                assertion_count += len(step.expectations.assertions)

        if assertion_count > MAX_TOTAL_ASSERTIONS:
            raise ValueError("Scenario assertion budget exceeded")

        # This bounds the serialized declaration accepted by this model.
        # Future HTTP/YAML entry points must also bound raw input BEFORE
        # parsing; a model validator is not a transport-level size limit.
        encoded = self.model_dump_json().encode("utf-8")
        if len(encoded) > MAX_SCENARIO_BYTES:
            raise ValueError("Serialized scenario exceeds the byte limit")

        return self

    # Composition gives us a single reusable schema for future API, YAML,
    # persistence and replay adapters, without duplicating their rules.
    #
    # Structural validation is only the first stage. The next service must
    # check configuration continuity, trusted target registration, cohort
    # references, invariant references and operation ordering.
    #
    # A parsed scenario is not authorized, executed or experimentally safe.
    # No credentials, grants or caller-provided safety results belong here.
