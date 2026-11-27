"""Internal restoration contracts; no HTTP or configuration mutations."""

from datetime import timezone
from typing import Literal, Protocol, Self
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)

from app.safety_models import EnvironmentScope
from app.snapshot_models import FeatureSnapshot, SnapshotValue
from app.state_generator import MAX_FLAG_ID, MAX_FLAGS

MAX_RESTORATION_ATTEMPTS_PER_FIELD = 2


class _RestorationModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class RestorationChange(_RestorationModel):
    """One explicit desired field value, guarded by its expected current value."""

    feature_id: int = Field(gt=0, le=MAX_FLAG_ID)
    feature_state_id: int = Field(gt=0, le=MAX_FLAG_ID)
    field_name: Literal["enabled", "remote_value"]

    # A compensating transaction requests the original desired value.
    # It does not blindly toggle, or undo unrelated application data.
    expected_current: SnapshotValue = Field(repr=False)
    desired_original: SnapshotValue = Field(repr=False)

    @model_validator(mode="after")
    def validate_field_types(self) -> Self:
        if self.field_name == "enabled" and (
            self.expected_current.kind != "boolean"
            or self.desired_original.kind != "boolean"
        ):
            raise ValueError("Enabled restoration requires Boolean values")
        return self


class RestorationObservation(_RestorationModel):
    """An internal configuration read, bound to the requested resource."""

    scope: EnvironmentScope
    target_id: UUID
    observed_at: AwareDatetime

    features: tuple[FeatureSnapshot, ...] = Field(
        min_length=1,
        max_length=MAX_FLAGS,
        repr=False,
    )

    @field_validator("observed_at")
    @classmethod
    def normalize_utc(cls, value: AwareDatetime) -> AwareDatetime:
        return value.astimezone(timezone.utc)

    @field_validator("features", mode="before")
    @classmethod
    def validate_collection(cls, value: object) -> object:
        if type(value) is not tuple or not 1 <= len(value) <= MAX_FLAGS:
            raise ValueError("Observation requires a bounded feature tuple")
        return value

    @model_validator(mode="after")
    def validate_identifiers(self) -> Self:
        feature_ids = tuple(feature.feature_id for feature in self.features)
        state_ids = tuple(feature.feature_state_id for feature in self.features)

        if len(set(feature_ids)) != len(feature_ids):
            raise ValueError("Duplicate observed feature identifiers")
        if len(set(state_ids)) != len(state_ids):
            raise ValueError("Duplicate observed feature-state identifiers")

        ordered = tuple(sorted(self.features, key=lambda feature: feature.feature_id))
        object.__setattr__(self, "features", ordered)
        return self


class RestorationAdapterError(Exception):
    """Safe adapter failures; transport failure can leave an unknown outcome."""

    def __init__(self, code: str) -> None:
        allowed = {
            "conditional_write_unsupported",
            "configuration_conflict",
            "adapter_unavailable",
            "outcome_unknown",
        }
        self.code = code if code in allowed else "adapter_unavailable"
        super().__init__(self.code)


class RestorationAdapter(Protocol):
    """Dependency injection lets tests supply a controlled in-memory adapter."""

    def read(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        feature_ids: tuple[int, ...],
    ) -> RestorationObservation:
        """Perform a fresh read; never substitute a previous write response."""
        ...

    def compare_and_set(
        self,
        scope: EnvironmentScope,
        target_id: UUID,
        change: RestorationChange,
    ) -> None:
        """Set the desired value only if the current value still matches.

        The comparison and assignment must be atomic at the adapter boundary.
        An implementation lacking that guarantee must fail with
        conditional_write_unsupported.

        Returning normally is an acknowledgment, not proof of restoration.
        The orchestrator must independently read back the configuration.
        """
        ...
        
    