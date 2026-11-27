"""Strict Boolean configuration declarations for reusable scenarios."""

from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.state_generator import (
    MAX_FLAG_ID,
    MAX_FLAGS,
    ConfigurationState,
)


class ScenarioModel(BaseModel):
    """Shared validation policy for scenario declarations."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
        revalidate_instances="always",
    )

    # Schema validation is a trust boundary: declarations must have known
    # fields and exact types. For example, integer 1 is not Boolean True.
    # Valid input still grants no permission to execute an experiment.


class BooleanAssignment(ScenarioModel):
    """Declare the value of one selected configuration flag."""

    flag_id: int = Field(gt=0, le=MAX_FLAG_ID)
    value: bool


class ScenarioConfiguration(ScenarioModel):
    """A bounded, canonical Boolean configuration declaration."""

    # Composition means building a larger domain concept from smaller ones:
    # a configuration contains validated flag assignments.
    assignments: tuple[BooleanAssignment, ...] = Field(
        default=(),
        max_length=MAX_FLAGS,
    )

    @field_validator("assignments", mode="before")
    @classmethod
    def normalize_collection(cls, value: object) -> tuple[object, ...]:
        # Accept JSON-style lists and Python tuples, but never consume an
        # arbitrary iterator. Check the size before copying the collection.
        if type(value) not in (list, tuple):
            raise ValueError("Assignments must be a list or tuple")
        if len(value) > MAX_FLAGS:
            raise ValueError("Too many selected flags")
        return tuple(value)

    @model_validator(mode="after")
    def canonicalize_assignments(self) -> Self:
        identifiers = tuple(item.flag_id for item in self.assignments)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("Duplicate flag identifiers are not allowed")

        # Determinism: equivalent declarations produce the same F05 state,
        # regardless of the order in which their assignments were supplied.
        ordered = tuple(
            sorted(self.assignments, key=lambda item: item.flag_id)
        )
        object.__setattr__(self, "assignments", ordered)
        return self

    def to_state(self) -> ConfigurationState:
        """Reuse the existing F05 representation and fingerprint algorithm."""

        # This converts data; it does not enumerate states, access Flagsmith,
        # authorize a scope, or verify that the application is safe.
        return ConfigurationState(
            assignments=tuple(
                (item.flag_id, item.value) for item in self.assignments
            )
        )


class BooleanChange(ScenarioModel):
    """Declare one intended change with an explicit expected prior value."""

    flag_id: int = Field(gt=0, le=MAX_FLAG_ID)
    previous_value: bool
    new_value: bool

    @model_validator(mode="after")
    def reject_unchanged_value(self) -> Self:
        if self.previous_value == self.new_value:
            raise ValueError("A transition must change the Boolean value")
        return self

    # Declarative programming describes what is intended, rather than
    # performing it here. A later scenario validator checks continuity.
    # A future executor must separately enforce authorization and genuine
    # atomic compare-and-set; this declaration cannot provide either.