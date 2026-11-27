"""Structured recovery events; recording intent never proves execution."""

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

from app.recovery_models import MAX_EVENTS_PER_EXPERIMENT, MutationIntent

JournalLifecycle = Literal[
    "prepared",
    "running",
    "recovery_required",
    "manual_required",
    "cancelled",
]

JournalEventKind = Literal[
    "experiment_prepared",
    "mutation_intended",
    "mutation_attempted",
    "mutation_confirmed",
    "mutation_failed",
    "mutation_unknown",
    "recovery_requested",
    "recovery_conflict",
    "manual_required",
    "experiment_cancelled",
]

JournalReason = Literal[
    "external_failure",
    "outcome_unknown",
    "configuration_conflict",
    "operator_required",
]


class JournalEvent(BaseModel):
    """An immutable event belonging to one experiment's ordered history."""

    model_config = ConfigDict(
        strict=True,
        extra="forbid",
        frozen=True,
        hide_input_in_errors=True,
    )

    event_id: UUID
    experiment_id: UUID

    # The SQLite transaction assigns positions, not a caller or wall clock.
    # Timestamps provide context; positions establish deterministic ordering.
    position: int = Field(gt=0, le=MAX_EVENTS_PER_EXPERIMENT)
    recorded_at: AwareDatetime
    kind: JournalEventKind

    # New intents contain their operation ID. Later operation events refer
    # to that ID without repeating the intent or storing raw configuration.
    intent: MutationIntent | None = None
    operation_id: UUID | None = None

    # Confirmation requires evidence of the observed typed value.
    # The lifecycle reducer will compare this with the intended digest.
    observed_digest: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
    )
    reason: JournalReason | None = None

    @field_validator("recorded_at")
    @classmethod
    def normalize_utc(cls, value: AwareDatetime) -> AwareDatetime:
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_event_shape(self) -> Self:
        if (self.position == 1) != (self.kind == "experiment_prepared"):
            raise ValueError("Only the prepared event may occupy position one")

        requires_intent = self.kind == "mutation_intended"
        if (self.intent is not None) != requires_intent:
            raise ValueError("Event intent does not match its kind")

        operation_events = {
            "mutation_attempted",
            "mutation_confirmed",
            "mutation_failed",
            "mutation_unknown",
        }
        if (self.operation_id is not None) != (self.kind in operation_events):
            raise ValueError("Event operation reference does not match its kind")

        if (
            (self.observed_digest is not None)
            != (self.kind == "mutation_confirmed")
        ):
            raise ValueError("Only confirmation events require observed evidence")

        expected_reasons = {
            "mutation_failed": "external_failure",
            "mutation_unknown": "outcome_unknown",
            "recovery_conflict": "configuration_conflict",
            "manual_required": "operator_required",
        }
        if self.reason != expected_reasons.get(self.kind):
            raise ValueError("Event reason does not match its kind")

        return self