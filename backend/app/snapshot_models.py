"""Internal recovery records; never expose these models through public routes."""

from datetime import timezone
from typing import Literal, Self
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
from app.state_generator import MAX_FLAG_ID, MAX_FLAGS

MAX_SNAPSHOT_STRING_LENGTH = 4096


class _SnapshotModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )


class SnapshotValue(_SnapshotModel):
    """Preserve the original value's type, including null versus missing."""

    kind: Literal["string", "integer", "boolean", "null"]

    # Values may be sensitive. Keep them out of ordinary object representations.
    # Persistence will explicitly serialize them for internal recovery only.
    value: str | int | bool | None = Field(repr=False)

    @model_validator(mode="after")
    def validate_typed_value(self) -> Self:
        expected_types = {
            "string": str,
            "integer": int,
            "boolean": bool,
            "null": type(None),
        }

        # bool subclasses int in Python. Exact types prevent conflating
        # True with 1 and False with 0 during recovery.
        if type(self.value) is not expected_types[self.kind]:
            raise ValueError("Snapshot value does not match its declared type")

        if (
            type(self.value) is str
            and len(self.value) > MAX_SNAPSHOT_STRING_LENGTH
        ):
            raise ValueError("Snapshot string exceeds the local limit")

        if (
            type(self.value) is int
            and not -(1 << 63) <= self.value < (1 << 63)
        ):
            raise ValueError("Snapshot integer exceeds the local limit")

        return self


class FeatureSnapshot(_SnapshotModel):
    """Original environment-default fields for one selected standard feature."""

    feature_id: int = Field(gt=0, le=MAX_FLAG_ID)
    feature_state_id: int = Field(gt=0, le=MAX_FLAG_ID)

    feature_kind: Literal["STANDARD"] = "STANDARD"
    scope_kind: Literal["environment_default"] = "environment_default"

    enabled: bool
    remote_value: SnapshotValue = Field(repr=False)


class ConfigurationSnapshot(_SnapshotModel):
    """An immutable local record, not permission to execute or restore."""

    schema_version: Literal[1] = 1
    snapshot_id: UUID
    scope: EnvironmentScope
    target_id: UUID

    capture_started_at: AwareDatetime
    capture_completed_at: AwareDatetime

    # Individual reads do not provide a server-side atomic snapshot.
    # A concurrent external edit can occur even during a short capture.
    consistency: Literal["non_atomic_read"] = "non_atomic_read"

    # Do not imply that an unverified write API can already restore this record.
    restoration_contract: Literal["unverified"] = "unverified"

    features: tuple[FeatureSnapshot, ...] = Field(
        min_length=1,
        max_length=MAX_FLAGS,
        repr=False,
    )

    @field_validator("features", mode="before")
    @classmethod
    def require_bounded_tuple(cls, value: object) -> object:
        # Reject arbitrary iterators before consuming or copying their data.
        if type(value) is not tuple or not 1 <= len(value) <= MAX_FLAGS:
            raise ValueError("Snapshot features must be a bounded nonempty tuple")
        return value

    @field_validator("capture_started_at", "capture_completed_at")
    @classmethod
    def normalize_utc(cls, value: AwareDatetime) -> AwareDatetime:
        # UTC avoids ambiguous local clock times across daylight-saving changes.
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_capture(self) -> Self:
        if self.capture_completed_at < self.capture_started_at:
            raise ValueError("Snapshot capture timestamps are inconsistent")

        feature_ids = tuple(feature.feature_id for feature in self.features)
        state_ids = tuple(feature.feature_state_id for feature in self.features)

        if len(set(feature_ids)) != len(feature_ids):
            raise ValueError("Snapshot contains duplicate feature identifiers")
        if len(set(state_ids)) != len(state_ids):
            raise ValueError("Snapshot contains duplicate feature-state identifiers")

        # Canonical feature ordering makes later JSON serialization reproducible.
        ordered = tuple(sorted(self.features, key=lambda feature: feature.feature_id))
        object.__setattr__(self, "features", ordered)
        return self
    
