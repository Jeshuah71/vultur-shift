"""Pure recovery-history validation; no database or external operations."""

import json
from dataclasses import dataclass, replace
from hashlib import sha256
from typing import Literal
from uuid import UUID

from app.recovery_events import JournalEvent, JournalLifecycle
from app.recovery_models import (
    MAX_EVENTS_PER_EXPERIMENT,
    MAX_OPERATIONS_PER_EXPERIMENT,
    MutationIntent,
    RecoveryExperiment,
)
from app.restoration_state import RestorationProgress, RestorationState
from app.snapshot_models import ConfigurationSnapshot, SnapshotValue
from app.snapshot_serialization import serialize_snapshot, snapshot_checksum


class RecoveryStateError(Exception):
    """Fixed errors without recovery values or arbitrary exception messages."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


OperationStatus = Literal["intended", "attempted", "confirmed", "failed", "unknown"]


@dataclass(frozen=True, slots=True)
class OperationProgress:
    intent: MutationIntent
    status: OperationStatus


@dataclass(frozen=True, slots=True)
class RecoveryView:
    lifecycle: JournalLifecycle
    operations: tuple[OperationProgress, ...]
    last_position: int
    restorations: tuple[RestorationProgress, ...] = ()

    @property
    def unresolved_operation_ids(self) -> tuple[UUID, ...]:
        if self.lifecycle == "restored":
            return ()

        mutations = tuple(
            item.intent.operation_id
            for item in self.operations
            if item.status != "confirmed"
        )
        restorations = tuple(
            item.intent.operation_id
            for item in self.restorations
            if item.status != "confirmed"
        )
        return mutations + restorations

    @property
    def requires_recovery(self) -> bool:
        if self.lifecycle in {"cancelled", "restored"}:
            return False
        return bool(self.operations) or self.lifecycle in {
            "recovery_required",
            "manual_required",
            "restoring",
        }


def value_digest(value: SnapshotValue) -> str:
    """Fingerprint a typed field value without adding it to the journal."""

    if type(value) is not SnapshotValue:
        raise RecoveryStateError("invalid_recovery_value")

    try:
        validated = SnapshotValue.model_validate(value.model_dump(warnings="error"))
        payload = json.dumps(
            validated.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
            allow_nan=False,
        ).encode("utf-8")
    except Exception:
        raise RecoveryStateError("invalid_recovery_value") from None

    return sha256(payload).hexdigest()


def replay_recovery(
    experiment: RecoveryExperiment,
    snapshot: ConfigurationSnapshot,
    events: tuple[JournalEvent, ...],
) -> RecoveryView:
    """Reconstruct state deterministically from a complete bounded history."""

    if (
        type(experiment) is not RecoveryExperiment
        or type(snapshot) is not ConfigurationSnapshot
        or type(events) is not tuple
        or not 1 <= len(events) <= MAX_EVENTS_PER_EXPERIMENT
    ):
        raise RecoveryStateError("invalid_recovery_history")

    try:
        header = RecoveryExperiment.model_validate(
            experiment.model_dump(warnings="error")
        )
        original = ConfigurationSnapshot.model_validate(
            snapshot.model_dump(warnings="error")
        )
        digest = snapshot_checksum(serialize_snapshot(original))
    except Exception:
        raise RecoveryStateError("invalid_recovery_history") from None

    if (
        header.snapshot_id != original.snapshot_id
        or header.snapshot_checksum != digest
        or header.scope != original.scope
        or header.target_id != original.target_id
        or header.created_at < original.capture_completed_at
    ):
        raise RecoveryStateError("recovery_snapshot_mismatch")

    features = {feature.feature_id: feature for feature in original.features}

    # Track expected values after confirmed operations. This allows repeated
    # changes to a field without trusting an unrelated "before" fingerprint.
    expected = {}
    for feature in original.features:
        expected[(feature.feature_id, "enabled")] = value_digest(
            SnapshotValue(kind="boolean", value=feature.enabled)
        )
        expected[(feature.feature_id, "remote_value")] = value_digest(
            feature.remote_value
        )

    baseline = dict(expected)
    restoration = RestorationState(original, value_digest)
    lifecycle: JournalLifecycle = "prepared"
    operations: dict[UUID, OperationProgress] = {}
    pending: UUID | None = None
    seen_events: set[UUID] = set()
    previous_time = header.created_at

    # A finite state machine accepts only explicitly permitted transitions.
    # Positions determine ordering; timestamps cannot reorder the history.
    for position, raw_event in enumerate(events, start=1):
        if type(raw_event) is not JournalEvent:
            raise RecoveryStateError("invalid_recovery_history")

        try:
            event = JournalEvent.model_validate(raw_event.model_dump(warnings="error"))
        except Exception:
            raise RecoveryStateError("invalid_recovery_history") from None

        if (
            event.experiment_id != header.experiment_id
            or event.position != position
            or event.event_id in seen_events
            or event.recorded_at < previous_time
        ):
            raise RecoveryStateError("invalid_recovery_history")

        seen_events.add(event.event_id)
        previous_time = event.recorded_at

        if position == 1:
            continue

        if lifecycle in {"cancelled", "manual_required", "restored"}:
            raise RecoveryStateError("invalid_lifecycle_transition")

        if event.kind == "restoration_started":
            if lifecycle not in {"prepared", "running", "recovery_required"}:
                raise RecoveryStateError("invalid_lifecycle_transition")

            allowed_current: dict[tuple[int, str], frozenset[str]] = {}

            for progress in operations.values():
                intent = progress.intent
                key = (intent.feature_id, intent.field_name)

                known = {
                    baseline[key],
                    expected[key],
                }

                # An interrupted operation may have applied its intended value
                # even if confirmation was never persisted.
                if progress.status != "confirmed":
                    known.update(
                        {
                            intent.expected_before_digest,
                            intent.intended_after_digest,
                        }
                    )

                allowed_current[key] = allowed_current.get(
                    key, frozenset()
                ) | frozenset(known)

            restoration.start(
                allowed_current,
                frozenset(operations),
            )
            lifecycle = "restoring"
            continue

        if event.kind.startswith("restoration_"):
            if lifecycle != "restoring":
                raise RecoveryStateError("invalid_lifecycle_transition")

            lifecycle = restoration.apply(event)
            continue

        if event.kind == "mutation_intended":
            if lifecycle not in {"prepared", "running"} or pending is not None:
                raise RecoveryStateError("invalid_lifecycle_transition")

            # Reserve room for attempt/outcome and recovery/manual escalation.
            if position > MAX_EVENTS_PER_EXPERIMENT - 4:
                raise RecoveryStateError("recovery_event_limit_exceeded")
            if len(operations) >= MAX_OPERATIONS_PER_EXPERIMENT:
                raise RecoveryStateError("recovery_operation_limit_exceeded")

            intent = event.intent
            feature = features.get(intent.feature_id)
            if (
                intent.operation_id in operations
                or feature is None
                or feature.feature_state_id != intent.feature_state_id
            ):
                raise RecoveryStateError("invalid_recovery_operation")

            key = (intent.feature_id, intent.field_name)
            if intent.expected_before_digest != expected[key]:
                raise RecoveryStateError("recovery_value_conflict")

            operations[intent.operation_id] = OperationProgress(intent, "intended")
            pending = intent.operation_id
            lifecycle = "running"

        elif event.kind in {
            "mutation_attempted",
            "mutation_confirmed",
            "mutation_failed",
            "mutation_unknown",
        }:
            if lifecycle != "running" or event.operation_id != pending:
                raise RecoveryStateError("invalid_lifecycle_transition")

            progress = operations[pending]

            if event.kind == "mutation_attempted":
                if progress.status != "intended":
                    raise RecoveryStateError("invalid_lifecycle_transition")
                operations[pending] = replace(progress, status="attempted")
                continue

            if progress.status != "attempted":
                raise RecoveryStateError("invalid_lifecycle_transition")

            if event.kind == "mutation_confirmed":
                if event.observed_digest != progress.intent.intended_after_digest:
                    raise RecoveryStateError("recovery_value_conflict")

                operations[pending] = replace(progress, status="confirmed")
                expected[
                    (
                        progress.intent.feature_id,
                        progress.intent.field_name,
                    )
                ] = event.observed_digest
                pending = None
            else:
                outcome = "failed" if event.kind == "mutation_failed" else "unknown"
                operations[pending] = replace(progress, status=outcome)
                lifecycle = "recovery_required"

        elif event.kind == "recovery_requested":
            if lifecycle not in {"prepared", "running"}:
                raise RecoveryStateError("invalid_lifecycle_transition")
            lifecycle = "recovery_required"

        elif event.kind in {"recovery_conflict", "manual_required"}:
            lifecycle = "manual_required"

        elif event.kind == "experiment_cancelled":
            if lifecycle != "prepared" or operations:
                raise RecoveryStateError("invalid_lifecycle_transition")
            lifecycle = "cancelled"

        else:
            raise RecoveryStateError("invalid_lifecycle_transition")

    # O(features + events) work, with bounded operation/event bookkeeping.
    # Dictionary insertion order preserves the original operation order.
    return RecoveryView(
        lifecycle=lifecycle,
        operations=tuple(operations.values()),
        last_position=len(events),
        restorations=restoration.operations,
    )
