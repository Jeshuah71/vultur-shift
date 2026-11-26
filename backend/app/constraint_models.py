"""Bounded declarative Boolean rules; never execute user expressions"""

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.state_generator import MAX_FLAG_ID, MAX_FLAGS

MAX_CONSTRAINTS = 32

class _ConstraintModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    

class FlagCondition(_ConstraintModel):
    """A predicate comparing one flag with a declared Boolean value."""

    flag_id: int = Field(gt=0, le=MAX_FLAG_ID)
    value: bool


class ForbiddenCombination(_ConstraintModel):
    """A configuration violates this rule when every condition matches."""

    rule_id: str = Field(
        min_length=1,
        max_length=64,
        pattern=r"^[A-Za-z0-9_-]+$",
    )
    kind: Literal["forbid"] = "forbid"

    # Boolean algebra: A implies B is equivalent to NOT(A AND NOT B).
    # Mutual exclusion of A and B is equivalent to NOT(A AND B).
    conditions: tuple[FlagCondition, ...] = Field(
        min_length=1,
        max_length=MAX_FLAGS,
    )

    @field_validator("conditions", mode="before")
    @classmethod
    def normalize_conditions(cls, value: object) -> tuple[object, ...]:
        # Bound JSON lists before copying them into immutable tuples.
        # Arbitrary iterators and callbacks are not accepted.
        if type(value) not in (list, tuple) or not 1 <= len(value) <= MAX_FLAGS:
            raise ValueError("Conditions must be a bounded nonempty list or tuple")
        return tuple(value)

    @model_validator(mode="after")
    def reject_duplicate_flags(self) -> Self:
        identifiers = tuple(condition.flag_id for condition in self.conditions)
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("A rule cannot repeat a flag identifier")
        return self


class ConstraintSet(_ConstraintModel):
    """All declared rules must be satisfied; no rules means unrestricted."""

    rules: tuple[ForbiddenCombination, ...] = Field(
        default=(),
        max_length=MAX_CONSTRAINTS,
    )

    @field_validator("rules", mode="before")
    @classmethod
    def normalize_rules(cls, value: object) -> tuple[object, ...]:
        if type(value) not in (list, tuple) or len(value) > MAX_CONSTRAINTS:
            raise ValueError("Rules must be a bounded list or tuple")
        return tuple(value)

    @model_validator(mode="after")
    def reject_duplicate_rules(self) -> Self:
        identifiers: set[str] = set()
        definitions: set[tuple[tuple[int, bool], ...]] = set()

        for rule in self.rules:
            if rule.rule_id in identifiers:
                raise ValueError("Rule identifiers must be unique")

            # Condition order does not change the meaning of a conjunction.
            definition = tuple(sorted(
                (condition.flag_id, condition.value)
                for condition in rule.conditions
            ))
            if definition in definitions:
                raise ValueError("Duplicate constraint definitions are not allowed")

            identifiers.add(rule.rule_id)
            definitions.add(definition)

        return self