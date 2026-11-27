"""Synthetic identity declarations; no SDK calls or identity persistence."""

from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator

from app.scenario_assertions import AssertionId, ExpectedScalar, ObjectKey
from app.scenario_configuration import ScenarioModel

MAX_IDENTITIES = 8
MAX_TRAITS_PER_IDENTITY = 16

# Reuse the existing bounded identifier syntax. A cohort ID is a local
# scenario reference, not a Flagsmith segment ID or authorization grant.
CohortId = AssertionId


class TraitDeclaration(ScenarioModel):
    """One explicitly typed synthetic identity attribute."""

    name: ObjectKey
    value: ExpectedScalar

    # This is declarative data. It cannot contain callbacks or expressions.
    # Actual trait persistence requires separate execution authorization.


class ScenarioIdentity(ScenarioModel):
    """A reusable synthetic cohort and its evaluation inputs."""

    cohort_id: CohortId

    # Keep identifiers synthetic and bounded. Never use personal data or
    # credentials as scenario identity identifiers.
    identifier: str = Field(
        min_length=1,
        max_length=128,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    traits: tuple[TraitDeclaration, ...] = Field(
        default=(),
        max_length=MAX_TRAITS_PER_IDENTITY,
    )

    @field_validator("traits", mode="before")
    @classmethod
    def normalize_traits(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Traits must be a list or tuple")
        if len(value) > MAX_TRAITS_PER_IDENTITY:
            raise ValueError("Too many identity traits")
        return tuple(value)

    @model_validator(mode="after")
    def canonicalize_traits(self) -> Self:
        names = tuple(trait.name for trait in self.traits)
        if len(set(names)) != len(names):
            raise ValueError("Trait names must be unique within an identity")

        # Trait order has no declared meaning. Canonical ordering makes
        # equivalent input deterministic for storage and replay.
        ordered = tuple(sorted(self.traits, key=lambda trait: trait.name))
        object.__setattr__(self, "traits", ordered)
        return self


class EnvironmentEvaluation(ScenarioModel):
    """Declare evaluation of environment defaults without an identity."""

    kind: Literal["environment"] = "environment"


class IdentityEvaluation(ScenarioModel):
    """Reference one identity declared by the enclosing scenario."""

    kind: Literal["identity"] = "identity"
    cohort_id: CohortId


# Composition lets operation declarations select an evaluation context
# without duplicating complete identity definitions in every operation.
EvaluationContext = Annotated[
    EnvironmentEvaluation | IdentityEvaluation,
    Field(discriminator="kind"),
]


class ScenarioIdentities(ScenarioModel):
    """Bounded identity definitions with unambiguous local references."""

    identities: tuple[ScenarioIdentity, ...] = Field(
        default=(),
        max_length=MAX_IDENTITIES,
    )

    @field_validator("identities", mode="before")
    @classmethod
    def normalize_identities(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple):
            raise ValueError("Identities must be a list or tuple")
        if len(value) > MAX_IDENTITIES:
            raise ValueError("Too many scenario identities")
        return tuple(value)

    @model_validator(mode="after")
    def reject_duplicate_identities(self) -> Self:
        cohorts = tuple(identity.cohort_id for identity in self.identities)
        identifiers = tuple(identity.identifier for identity in self.identities)

        if len(set(cohorts)) != len(cohorts):
            raise ValueError("Cohort identifiers must be unique")
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Synthetic identity identifiers must be unique")

        return self

    # Validation checks structure, not SDK support or experiment safety.
    # A later executor must validate supported trait semantics explicitly.