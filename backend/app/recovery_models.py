"""Internal recovery identities and mutation intent; no external operations."""

from datetime import timezone
from typing import Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from app.safety_models import EnvironmentScope
from app.state_generator import MAX_FLAG_ID

MAX_RECOVERY_EXPERIMENTS = 1024
MAX_EVENTS_PER_EXPERIMENT = 256
MAX_OPERATIONS_PER_EXPERIMENT = 64

class _RecoveryModel(BaseModel):
    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )
    

class RecoveryExperiment(_RecoveryModel):
    """Bind one experiment to its exact original recovery snapshot."""

    schema_version: Literal[1] = 1
    experiment_id: UUID
    scope: EnvironmentScope
    target_id: UUID
    snapshot_id: UUID

    # Bind the journal to exact snapshot content, not just its database ID.
    # SHA-256 detects accidental changes; it does not authenticate a writer.
    snapshot_checksum: str = Field(pattern=r"^[0-9a-f]{64}$")

    created_at: AwareDatetime

    @field_validator("created_at")
    @classmethod
    def normalize_utc(cls, value: AwareDatetime) -> AwareDatetime:
        return value.astimezone(timezone.utc)


class MutationIntent(_RecoveryModel):
    """Describe a proposed field change without claiming it was attempted."""

    # Reuse this ID for retries of the same journal submission.
    # Reusing an ID with different content must be rejected by persistence.
    operation_id: UUID

    feature_id: int = Field(gt=0, le=MAX_FLAG_ID)
    feature_state_id: int = Field(gt=0, le=MAX_FLAG_ID)
    field_name: Literal["enabled", "remote_value"]

    # Fingerprints describe expected typed field values, not raw secrets.
    # A later read can be compared with these to detect conflicting changes.
    expected_before_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    intended_after_digest: str = Field(pattern=r"^[0-9a-f]{64}$")

